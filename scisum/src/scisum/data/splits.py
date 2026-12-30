"""Deterministic train, validation and test splits that keep related papers together.

The recipe (``RULES`` records it in the manifest):

1. Two records are linked when their normalized titles are equal, or when the sets of
   consecutive five-word sequences in their normalized abstracts have a Jaccard similarity of at
   least 0.20. Linked records form groups (connected components) over *all* source rows.
2. Training rows in a group with a historical test record are excluded. Every test row is kept.
3. The other groups are ordered by the SHA-256 of ``42:<smallest record ID in the group>``.
   Whole groups go to validation until it has 10% of the training rows, rounded up. A group that
   would overshoot is skipped. If no combination reached in this order fills the target,
   validation stays smaller and the manifest records the shortfall; a group is never divided.
4. The rest is training, minus rows whose reference has more than 30 words.

Normalization is for comparison only. The rule is lexical: a paraphrased, translated or heavily
rewritten resubmission can be missed, and shared boilerplate can link distinct papers.
"""

from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

from scisum.data.records import (
    DataError,
    SourceRecord,
    canonical_bytes,
    parse_source,
    require_unique,
    sha256_hex,
)
from scisum.summarization.validation import MAX_WORDS, count_words

SCHEMA_VERSION = 1
SPLIT_VERSION = "v1"
SEED = 42
SHINGLE_WORDS = 5
VALIDATION_PERCENT = 10
TRAIN_CSV, TEST_CSV = "train_data.csv", "test_data.csv"
MANIFEST = "manifest.json"
EXCLUDED = "excluded.csv"
SPLIT_NAMES = ("train", "validation", "test")
OVERLAP, TOO_LONG = "overlaps_historical_test", "reference_over_30_words"

RULES = {
    "record_id": "openreview:<case-sensitive forum id>",
    "normalization": "NFKC; lower case; [^\\w\\s]+ to space; collapse whitespace",
    "link": "equal normalized title, or abstract similarity at or above the threshold",
    "abstract_similarity": "Jaccard over sets of consecutive five-word sequences",
    "abstract_similarity_threshold": "1/5 (inclusive)",
    "group": "connected components over all source rows",
    "group_order": "sha256(utf8('42:' + smallest record ID in the group)), then that ID",
    "validation_target": "10% of the source training rows, rounded up; whole groups only",
    "training_reference_limit": "30 whitespace-delimited words, training only",
    "file_order": "ascending record ID, one per line, UTF-8, LF",
    "hashes": "SHA-256 after converting CRLF to LF",
}


@dataclass(frozen=True, order=True)
class Link:
    """Two related records, ``first < second``, with the evidence."""

    first: str
    second: str
    same_title: bool
    shared: int  # five-word sequences in both abstracts
    total: int  # five-word sequences in either abstract

    @property
    def jaccard(self) -> float:
        return self.shared / self.total if self.total else 0.0


@dataclass(frozen=True)
class Exclusion:
    id: str
    reason: str
    link: Link | None = None  # the strongest direct link to a test record
    related_id: str = ""


@dataclass(frozen=True)
class Splits:
    train: tuple[str, ...]
    validation: tuple[str, ...]
    test: tuple[str, ...]
    excluded: tuple[Exclusion, ...]
    links: tuple[Link, ...]
    validation_target: int


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    return " ".join(re.sub(r"[^\w\s]+", " ", text).split())


def shingles(text: str) -> set[tuple[str, ...]]:
    words = normalize(text).split()
    return {tuple(words[i : i + SHINGLE_WORDS]) for i in range(len(words) - SHINGLE_WORDS + 1)}


def find_links(records: Iterable[SourceRecord]) -> list[Link]:
    """Every linked pair, by exact comparison through an index of shared sequences."""
    records = sorted(records, key=lambda record: record.id)
    sizes: dict[str, int] = {}
    by_shingle: dict[tuple[str, ...], list[str]] = defaultdict(list)
    by_title: dict[str, list[str]] = defaultdict(list)
    for record in records:
        found = shingles(record.abstract)
        sizes[record.id] = len(found)
        for shingle in found:
            by_shingle[shingle].append(record.id)
        if title := normalize(record.title):
            by_title[title].append(record.id)

    # Lists are in ID order, so every pair is (smaller, larger).
    shared: Counter[tuple[str, str]] = Counter()
    for ids in by_shingle.values():
        shared.update(combinations(ids, 2))
    same_title = {pair for ids in by_title.values() for pair in combinations(ids, 2)}

    links = []
    for pair in same_title | shared.keys():
        first, second = pair
        both = shared[pair]
        total = sizes[first] + sizes[second] - both
        # Integer form of both / total >= 1/5.
        if pair in same_title or (both and 5 * both >= total):
            links.append(Link(first, second, pair in same_title, both, total))
    return sorted(links)


def group_records(ids: Iterable[str], links: Iterable[Link]) -> list[tuple[str, ...]]:
    """Connected components, each in ascending ID order."""
    parent = {value: value for value in ids}

    def root(value: str) -> str:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    for link in links:
        low, high = sorted((root(link.first), root(link.second)))
        parent[high] = low
    groups: dict[str, list[str]] = defaultdict(list)
    for value in sorted(parent):
        groups[root(value)].append(value)
    return [tuple(group) for group in groups.values()]


def _rank(group: Sequence[str]) -> tuple[str, str]:
    smallest = min(group)
    return sha256_hex(f"{SEED}:{smallest}".encode()), smallest


def make_splits(train: Sequence[SourceRecord], test: Sequence[SourceRecord]) -> Splits:
    require_unique([record.id for record in [*train, *test]], "train and test data")
    test_ids = {record.id for record in test}
    links = find_links([*train, *test])
    direct: dict[str, list[tuple[Link, str]]] = defaultdict(list)
    for link in links:
        direct[link.first].append((link, link.second))
        direct[link.second].append((link, link.first))

    excluded, candidates = [], []
    for group in group_records([record.id for record in [*train, *test]], links):
        tests = [value for value in group if value in test_ids]
        if not tests:
            candidates.append(group)
            continue
        for value in group:
            if value in test_ids:
                continue
            to_test = [(link, other) for link, other in direct[value] if other in test_ids]
            link, related = max(
                to_test, key=lambda pair: (pair[0].jaccard, pair[1]), default=(None, tests[0])
            )
            excluded.append(Exclusion(value, OVERLAP, link, related))

    target = (len(train) * VALIDATION_PERCENT + 99) // 100
    validation: set[str] = set()
    for group in sorted(candidates, key=_rank):
        if len(validation) + len(group) <= target:
            validation.update(group)

    excluded_ids = {item.id for item in excluded}
    training = []
    for record in train:
        if record.id in excluded_ids or record.id in validation:
            continue
        if count_words(record.reference) > MAX_WORDS:
            excluded.append(Exclusion(record.id, TOO_LONG))
        else:
            training.append(record.id)
    return Splits(
        train=tuple(sorted(training)),
        validation=tuple(sorted(validation)),
        test=tuple(sorted(test_ids)),
        excluded=tuple(sorted(excluded, key=lambda item: item.id)),
        links=tuple(links),
        validation_target=target,
    )


def check_splits(
    splits: Splits, train: Sequence[SourceRecord], test: Sequence[SourceRecord]
) -> None:
    """Check coverage, disjointness and leakage against the source rows themselves."""
    excluded = [item.id for item in splits.excluded]
    from_train = [*splits.train, *splits.validation, *excluded]
    require_unique([*from_train, *splits.test], "splits")
    if set(from_train) != {record.id for record in train}:
        raise DataError("splits: training, validation and excluded IDs do not cover the train data")
    if set(splits.test) != {record.id for record in test}:
        raise DataError("splits: the test IDs are not the historical test data")

    records = {record.id: record for record in [*train, *test]}
    long = [value for value in splits.train if count_words(records[value].reference) > MAX_WORDS]
    if long:
        raise DataError(f"splits: training references over {MAX_WORDS} words: {long[:5]}")

    where = {value: name for name in SPLIT_NAMES for value in getattr(splits, name)}
    for link in find_links(records[value] for value in where):
        if where[link.first] != where[link.second]:
            raise DataError(f"splits: {link.first} and {link.second} are related but separated")
    # Implied by the similarity rule for all but very short abstracts.
    abstracts: dict[str, str] = {}
    for value, name in where.items():
        if abstracts.setdefault(normalize(records[value].abstract), name) != name:
            raise DataError(f"splits: {value} shares its abstract with another split")


# --- files -------------------------------------------------------------------


def _excluded_csv(excluded: Iterable[Exclusion]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["id", "reason", "related_test_id", "same_title", "abstract_jaccard"])
    for item in excluded:
        evidence = (
            (str(item.link.same_title).lower(), f"{item.link.jaccard:.5f}")
            if item.link
            else ("", "")
        )
        writer.writerow([item.id, item.reason, item.related_id, *evidence])
    return out.getvalue().encode()


def render(splits: Splits, sources: Mapping[str, bytes], records: Sequence[SourceRecord]) -> dict:
    """The bytes of every split file. Nothing in them depends on time or machine."""
    files = {
        f"{name}.txt": "".join(f"{value}\n" for value in getattr(splits, name)).encode()
        for name in SPLIT_NAMES
    }
    files[EXCLUDED] = _excluded_csv(splits.excluded)

    words = {record.id: count_words(record.reference) for record in records}
    reasons = Counter(item.reason for item in splits.excluded)
    group_sizes = Counter(len(group) for group in group_records(words, splits.links))

    def short(ids: Iterable[str]) -> int:
        return sum(words[value] <= MAX_WORDS for value in ids)

    test_ids = set(splits.test)
    source_rows = {TRAIN_CSV: len(words) - len(test_ids), TEST_CSV: len(test_ids)}
    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "split_version": SPLIT_VERSION,
        "seed": SEED,
        "rules": RULES,
        "sources": {
            name: {"rows": source_rows[name], "sha256": sha256_hex(data)}
            for name, data in sources.items()
        },
        "counts": {
            "train": len(splits.train),
            "validation": len(splits.validation),
            "validation_target": splits.validation_target,
            "validation_shortfall": splits.validation_target - len(splits.validation),
            "validation_reference_max_30_words": short(splits.validation),
            "test": len(splits.test),
            "test_reference_max_30_words": short(splits.test),
            f"excluded_{OVERLAP}": reasons[OVERLAP],
            f"excluded_{TOO_LONG}": reasons[TOO_LONG],
        },
        "groups_by_size": {str(size): group_sizes[size] for size in sorted(group_sizes)},
        "links": [
            {
                "ids": [link.first, link.second],
                "sources": [
                    "test" if i in test_ids else "train" for i in (link.first, link.second)
                ],
                "same_title": link.same_title,
                "shared_sequences": link.shared,
                "total_sequences": link.total,
                "abstract_jaccard": round(link.jaccard, 5),
            }
            for link in splits.links
        ],
        "files": {name: {"sha256": sha256_hex(data)} for name, data in files.items()},
    }
    files[MANIFEST] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
    return files


def generate(dataset_dir: Path) -> dict[str, bytes]:
    """Build, check and render the splits from the two source CSV files."""
    sources = {name: canonical_bytes(dataset_dir / name) for name in (TRAIN_CSV, TEST_CSV)}
    train = parse_source(sources[TRAIN_CSV], TRAIN_CSV)
    test = parse_source(sources[TEST_CSV], TEST_CSV)
    splits = make_splits(train, test)
    check_splits(splits, train, test)
    return render(splits, sources, [*train, *test])


def differing_files(expected: Mapping[str, bytes], directory: Path) -> list[str]:
    """Files that are missing or differ, ignoring CRLF conversion by Git."""
    return [
        name
        for name, data in expected.items()
        if not (directory / name).is_file() or canonical_bytes(directory / name) != data
    ]


# --- use by later phases -----------------------------------------------------


def _read_manifest(splits_dir: Path) -> dict[str, Any]:
    path = splits_dir / MANIFEST
    try:
        manifest = json.loads(canonical_bytes(path))
    except (OSError, ValueError) as error:
        raise DataError(f"Cannot read {path}: {error}") from error
    if not isinstance(manifest, dict) or manifest.get("schema_version") != SCHEMA_VERSION:
        raise DataError(f"{path}: unsupported split manifest")
    return manifest


def load_split_ids(splits_dir: Path, name: str) -> tuple[str, ...]:
    """The IDs of one split, after checking the file against the manifest."""
    if name not in SPLIT_NAMES:
        raise DataError(f"Unknown split {name!r}")
    manifest = _read_manifest(splits_dir)
    path = splits_dir / f"{name}.txt"
    try:
        data = canonical_bytes(path)
    except OSError as error:
        raise DataError(f"Cannot read {path}: {error}") from error
    if sha256_hex(data) != manifest["files"][path.name]["sha256"]:
        raise DataError(f"{path}: the content does not match the manifest")
    ids = tuple(data.decode().splitlines())
    require_unique(ids, path.name)
    if len(ids) != manifest["counts"][name]:
        raise DataError(f"{path}: {len(ids)} IDs, the manifest says {manifest['counts'][name]}")
    return ids


def load_split(splits_dir: Path, name: str, dataset_dir: Path) -> list[SourceRecord]:
    """The records of one split, in ID order, from a source file that must be unchanged."""
    ids = load_split_ids(splits_dir, name)
    source = TEST_CSV if name == "test" else TRAIN_CSV
    data = canonical_bytes(dataset_dir / source)
    if sha256_hex(data) != _read_manifest(splits_dir)["sources"][source]["sha256"]:
        raise DataError(f"{source}: not the file the splits were made from")
    records = {record.id: record for record in parse_source(data, source)}
    missing = [value for value in ids if value not in records]
    if missing:
        raise DataError(f"{source}: {len(missing)} split IDs not found, first {missing[0]}")
    return [records[value] for value in ids]
