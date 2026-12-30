from __future__ import annotations

import csv
import dataclasses
import hashlib
import io
import json
import random
import shutil
from itertools import combinations
from pathlib import Path

import make_splits as command
import pytest

from scisum.data import splits as module
from scisum.data.records import DataError, SourceRecord
from scisum.data.splits import (
    OVERLAP,
    TOO_LONG,
    check_splits,
    differing_files,
    find_links,
    generate,
    group_records,
    load_split,
    load_split_ids,
    make_splits,
    normalize,
    shingles,
)

SCISUM = Path(__file__).parents[2]
SPLITS = SCISUM / "splits"
DATASET = SCISUM.parent / "dataset"


def words(prefix: str, count: int) -> str:
    return " ".join(f"{prefix}{i}" for i in range(count))


def record(
    key: str, abstract: str | None = None, title: str = "", length: int = 20
) -> SourceRecord:
    return SourceRecord(
        id=f"openreview:{key}",
        title=title or f"title {key}",
        keywords="k",
        abstract=abstract if abstract is not None else words(f"{key}x", 40),
        reference=words("r", length),
    )


def test_normalization() -> None:
    assert normalize("  The \ufb01rst:\u00a0A-B_c,\n(D) \u00c9! ") == "the first a b_c d \u00e9"


def test_shingles_are_sets_of_five_consecutive_words() -> None:
    assert shingles("a b c d") == set()
    assert shingles("A, b c d e f") == {tuple("abcde"), tuple("bcdef")}
    assert len(shingles("a a a a a a a")) == 1


def test_similarity_threshold_is_inclusive() -> None:
    # 9 words give 5 sequences. One shared of 5 + 1 - 1 = 5 is exactly 0.20.
    base = record("a", "a b c d e f g h i")
    exact = record("b", "a b c d e")
    (link,) = find_links([base, exact])
    assert (link.shared, link.total, link.jaccard) == (1, 5, 0.2)
    below = record("c", "a b c d e z")  # one shared of six
    assert find_links([base, below]) == []


def test_links_match_a_direct_comparison() -> None:
    rng = random.Random(0)
    records = [
        record(
            f"r{i:02}", " ".join(rng.choices("ab", k=rng.randint(3, 14))), f"t{rng.randrange(20)}"
        )
        for i in range(40)
    ]
    expected = set()
    for a, b in combinations(records, 2):
        left, right = shingles(a.abstract), shingles(b.abstract)
        union = left | right
        if a.title == b.title or (union and len(left & right) / len(union) >= 0.2):
            expected.add((a.id, b.id))
    assert expected
    assert {(link.first, link.second) for link in find_links(records)} == expected


def test_titles_link_and_blank_normalized_titles_do_not() -> None:
    assert len(find_links([record("a", title="Deep, Nets"), record("b", title="deep nets!")])) == 1
    assert find_links([record("a", title="?!"), record("b", title="...")]) == []


def test_groups_are_transitive() -> None:
    chain = [record("a", title="x"), record("b", words("s", 40), "x"), record("c", words("s", 40))]
    links = find_links(chain)
    assert len(links) == 2
    assert group_records([r.id for r in chain], links) == [tuple(r.id for r in chain)]


@pytest.fixture
def dataset() -> tuple[list[SourceRecord], list[SourceRecord]]:
    train = [record(f"t{i:03}") for i in range(96)]
    train += [
        record("dup1", title="same"),
        record("dup2", title="Same!"),
        record("over", title="shared with test", length=35),
        record("chain", record("z").abstract),
    ]
    train[0] = record("t000", train[-1].abstract, title="shared with test 2")
    train[5] = dataclasses.replace(train[5], reference=words("r", 31))
    test = [record("e1", title="Shared with TEST"), record("e2", title="shared with test 2")]
    test.append(record("e3", length=40))
    return train, test


def test_recipe(dataset) -> None:
    train, test = dataset
    splits = make_splits(train, test)
    check_splits(splits, train, test)
    assert splits.test == ("openreview:e1", "openreview:e2", "openreview:e3")
    overlap = {item.id: item for item in splits.excluded if item.reason == OVERLAP}
    # "chain" is related to the test record only through t000.
    assert set(overlap) == {f"openreview:{key}" for key in ("over", "t000", "chain")}
    assert overlap["openreview:over"].related_id == "openreview:e1"
    assert overlap["openreview:chain"].link is None
    assert overlap["openreview:chain"].related_id == "openreview:e2"
    assert len(splits.validation) == splits.validation_target == 10
    assert ("openreview:dup1" in splits.validation) == ("openreview:dup2" in splits.validation)
    long = [item.id for item in splits.excluded if item.reason == TOO_LONG]
    assert long == ["openreview:t005"] or "openreview:t005" in splits.validation


def test_order_and_hash_input() -> None:
    train = [record(f"t{i:02}") for i in range(20)]
    ranked = sorted(train, key=lambda r: hashlib.sha256(f"42:{r.id}".encode()).hexdigest())
    assert set(make_splits(train, [record("e")]).validation) == {r.id for r in ranked[:2]}


def test_a_group_is_skipped_rather_than_divided() -> None:
    train = [record(f"g{i}{j}", title=f"group {i}") for i in range(4) for j in range(3)]
    splits = make_splits(train, [record("e")])
    assert (splits.validation_target, splits.validation) == (2, ())
    manifest = json.loads(module.render(splits, {}, [*train, record("e")])["manifest.json"])
    assert manifest["counts"]["validation_shortfall"] == 2


def test_long_validation_and_test_references_stay() -> None:
    train = [record(f"t{i:02}", length=35) for i in range(20)]
    splits = make_splits(train, [record("e", length=35)])
    assert (len(splits.validation), len(splits.train), len(splits.test)) == (2, 0, 1)


def test_check_catches_a_broken_split(dataset) -> None:
    train, test = dataset
    splits = make_splits(train, test)
    moved = splits.train[0]
    with pytest.raises(DataError, match="duplicate ID"):
        check_splits(dataclasses.replace(splits, validation=(moved,)), train, test)
    with pytest.raises(DataError, match="do not cover"):
        check_splits(dataclasses.replace(splits, train=splits.train[1:]), train, test)
    with pytest.raises(DataError, match="historical test"):
        check_splits(dataclasses.replace(splits, test=splits.test[1:]), train, test)
    back = tuple(item for item in splits.excluded if item.id != "openreview:t000")
    with pytest.raises(DataError, match="related but separated"):
        leaky = (*splits.train, "openreview:t000")
        check_splits(dataclasses.replace(splits, train=leaky, excluded=back), train, test)
    kept = tuple(item for item in splits.excluded if item.id != "openreview:over")
    with pytest.raises(DataError, match="over 30 words"):
        long = (*splits.train, "openreview:over")
        check_splits(dataclasses.replace(splits, train=long, excluded=kept), train, test)


# --- the committed files -------------------------------------------------------


@pytest.fixture(scope="module")
def regenerated() -> dict[str, bytes]:
    return generate(DATASET)


def test_committed_splits_regenerate_exactly(regenerated) -> None:
    assert differing_files(regenerated, SPLITS) == []
    assert all(b"\r" not in data for data in regenerated.values())


def test_shuffled_source_rows_give_the_same_membership(tmp_path: Path, regenerated) -> None:
    for name in (module.TRAIN_CSV, module.TEST_CSV):
        text = (DATASET / name).read_bytes().replace(b"\r\n", b"\n").decode()
        header, *rows = csv.reader(io.StringIO(text, newline=""))
        random.Random(1).shuffle(rows)
        with (tmp_path / name).open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle, lineterminator="\n").writerows([header, *rows])
    shuffled = generate(tmp_path)
    same = {name for name in regenerated if shuffled[name] == regenerated[name]}
    assert same == set(regenerated) - {"manifest.json"}  # it holds the source hashes
    first, second = (json.loads(files["manifest.json"]) for files in (regenerated, shuffled))
    first.pop("sources"), second.pop("sources")
    assert first == second


def test_reviewed_counts() -> None:
    # Derived by the independent plan review. The generator does not know these numbers.
    counts = json.loads((SPLITS / "manifest.json").read_bytes())["counts"]
    assert counts == {
        "train": 6891,
        "validation": 890,
        "validation_target": 890,
        "validation_shortfall": 0,
        "validation_reference_max_30_words": 784,
        "test": 2224,
        "test_reference_max_30_words": 1957,
        "excluded_overlaps_historical_test": 13,
        "excluded_reference_over_30_words": 1102,
    }


def test_loading(tmp_path: Path) -> None:
    records = load_split(SPLITS, "validation", DATASET)
    assert [r.id for r in records] == list(load_split_ids(SPLITS, "validation"))
    with pytest.raises(DataError, match="Unknown split"):
        load_split_ids(SPLITS, "dev")

    copy = tmp_path / "splits"
    shutil.copytree(SPLITS, copy)
    with (copy / "train.txt").open("ab") as handle:
        handle.write(b"openreview:extra\n")
    with pytest.raises(DataError, match="does not match the manifest"):
        load_split_ids(copy, "train")
    shutil.copy(DATASET / "test_data.csv", tmp_path / "train_data.csv")
    with pytest.raises(DataError, match="not the file the splits were made from"):
        load_split(SPLITS, "validation", tmp_path)
    (copy / "manifest.json").write_text('{"schema_version": 99}')
    with pytest.raises(DataError, match="unsupported"):
        load_split_ids(copy, "test")


def test_command_never_replaces_different_files_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, regenerated
) -> None:
    monkeypatch.setattr(command, "generate", lambda _: regenerated)
    args = ["--splits-dir", str(tmp_path / "s")]
    assert command.main([*args, "--verify"]) == 1
    assert not (tmp_path / "s").exists()
    assert command.main(args) == 0
    assert command.main([*args, "--verify"]) == 0
    (tmp_path / "s" / "test.txt").write_text("changed")
    assert command.main(args) == 1
    assert (tmp_path / "s" / "test.txt").read_text() == "changed"
    assert command.main([*args, "--overwrite"]) == 0
    assert command.main([*args, "--verify"]) == 0


def test_command_reports_unusable_data(tmp_path: Path) -> None:
    assert command.main(["--dataset-dir", str(tmp_path)]) == 2
