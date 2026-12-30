"""Dataset rows with stable IDs. Source files are only ever read."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

SOURCE_COLUMNS = ("urls", "titles", "keywords", "abstracts", "one_sentence_summary")
_FORUM_ID = re.compile(r"[A-Za-z0-9_-]+")


class DataError(ValueError):
    """The data is not what it must be. The message names the file or record."""


@dataclass(frozen=True)
class SourceRecord:
    """One dataset row. The text is exactly as stored."""

    id: str
    title: str
    keywords: str
    abstract: str
    reference: str


def canonical_bytes(path: Path) -> bytes:
    """File content with LF line endings, so hashes survive Git's ``core.autocrlf``."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record_id(url: str) -> str:
    """``openreview:<forum id>`` for an OpenReview forum URL. IDs are case-sensitive."""
    parts = urlsplit(url)
    query = parse_qsl(parts.query, keep_blank_values=True)
    if (
        (parts.scheme, parts.netloc, parts.path, parts.fragment)
        != ("https", "openreview.net", "/forum", "")
        or [key for key, _ in query] != ["id"]
        or not _FORUM_ID.fullmatch(query[0][1])
    ):
        raise DataError(f"Not an OpenReview forum URL: {url!r}")
    return f"openreview:{query[0][1]}"


def read_rows(data: bytes, label: str, required: Iterable[str]) -> list[dict[str, str]]:
    """Parse CSV with every cell as text. Header problems and ragged rows are errors."""
    try:
        text = data.decode("utf-8")
        rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error) as error:
        raise DataError(f"{label}: invalid CSV: {error}") from error
    if not rows:
        raise DataError(f"{label}: the file is empty")
    header, body = rows[0], rows[1:]
    repeated = sorted({name for name in header if header.count(name) > 1})
    if repeated:
        raise DataError(f"{label}: duplicate column headers: {', '.join(repeated)}")
    missing = [name for name in required if name not in header]
    if missing:
        raise DataError(f"{label}: missing columns: {', '.join(missing)}")
    for number, row in enumerate(body, start=1):
        if len(row) != len(header):
            raise DataError(f"{label}: row {number} has {len(row)} cells, expected {len(header)}")
    return [dict(zip(header, row, strict=True)) for row in body]


def parse_source(data: bytes, label: str) -> list[SourceRecord]:
    records = []
    for number, row in enumerate(read_rows(data, label, SOURCE_COLUMNS), start=1):
        blank = [name for name in SOURCE_COLUMNS if not row[name].strip()]
        if blank:
            raise DataError(f"{label}: row {number} has blank fields: {', '.join(blank)}")
        records.append(
            SourceRecord(
                id=record_id(row["urls"]),
                title=row["titles"],
                keywords=row["keywords"],
                abstract=row["abstracts"],
                reference=row["one_sentence_summary"],
            )
        )
    if not records:
        raise DataError(f"{label}: no rows")
    require_unique([record.id for record in records], label)
    return records


def require_unique(ids: Sequence[str], label: str) -> None:
    seen: set[str] = set()
    for value in ids:
        if value in seen:
            raise DataError(f"{label}: duplicate ID {value}")
        seen.add(value)
