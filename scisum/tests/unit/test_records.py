from __future__ import annotations

from pathlib import Path

import pytest

from scisum.data.records import DataError, canonical_bytes, parse_source, read_rows, record_id

HEADER = "urls,titles,keywords,abstracts,one_sentence_summary\n"
URL = "https://openreview.net/forum?id="


def test_record_id_is_case_sensitive() -> None:
    assert record_id(URL + "aB_c-1") == "openreview:aB_c-1"
    assert record_id(URL + "ab") != record_id(URL + "aB")


@pytest.mark.parametrize(
    "url",
    [
        "http://openreview.net/forum?id=a",
        "https://openreview.net.evil.org/forum?id=a",
        "https://openreview.net/pdf?id=a",
        "https://openreview.net/forum",
        URL,
        URL + "a&id=b",
        URL + "a&noteId=b",
        URL + "a#x",
        URL + "a%20b",
    ],
)
def test_other_urls_are_rejected(url: str) -> None:
    with pytest.raises(DataError, match="forum URL"):
        record_id(url)


def test_source_text_is_kept_exactly() -> None:
    data = f'{HEADER}{URL}a, T ,k,"line one\nline  two","A, b."\n'.encode()
    (record,) = parse_source(data, "x.csv")
    assert (record.title, record.abstract, record.reference) == (
        " T ",
        "line one\nline  two",
        "A, b.",
    )


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "empty"),
        ("a,a\n1,2\n", "duplicate column headers: a"),
        ("a\n1\n", "missing columns: b"),
        ("a,b\n1\n", "row 1 has 1 cells"),
        ('a,b\n1,"2\n', "invalid CSV"),
    ],
)
def test_bad_csv_is_rejected(text: str, message: str) -> None:
    with pytest.raises(DataError, match=message):
        read_rows(text.encode(), "x.csv", ["a", "b"])


def test_blank_fields_and_duplicate_ids_are_rejected() -> None:
    row = f"{URL}a,T,k,A,S\n"
    with pytest.raises(DataError, match="duplicate ID openreview:a"):
        parse_source((HEADER + row + row).encode(), "x.csv")
    with pytest.raises(DataError, match="row 1 has blank fields: abstracts"):
        parse_source(f"{HEADER}{URL}a,T,k, ,S\n".encode(), "x.csv")


def test_line_endings_do_not_change_the_content(tmp_path: Path) -> None:
    path = tmp_path / "x"
    path.write_bytes(b"a\r\nb\r\n")
    assert canonical_bytes(path) == b"a\nb\n"
