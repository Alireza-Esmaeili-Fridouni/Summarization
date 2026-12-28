from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from scisum.ingestion.schemas import PaperMetadata

MINIMAL: dict[str, Any] = {
    "title": "A title",
    "abstract": "An abstract.",
    "source": "arxiv",
    "url": "https://arxiv.org/abs/2401.00001",
}


def test_optional_fields_default_to_absent() -> None:
    paper = PaperMetadata(**MINIMAL)
    assert (paper.authors, paper.keywords, paper.year) == ((), (), None)


def test_full_paper_survives_a_json_round_trip() -> None:
    paper = PaperMetadata(**MINIMAL, authors=["A. Author"], keywords=["nlp"], year=2024)
    assert PaperMetadata.model_validate_json(paper.model_dump_json()) == paper


def test_only_the_ends_of_text_are_stripped() -> None:
    paper = PaperMetadata(**{**MINIMAL, "title": " A title\n", "abstract": " two\n  lines "})
    assert paper.title == "A title"
    assert paper.abstract == "two\n  lines"


def test_blank_list_items_are_dropped() -> None:
    paper = PaperMetadata(**MINIMAL, keywords=[" nlp ", "", "  "], authors=[" "])
    assert paper.keywords == ("nlp",)
    assert paper.authors == ()


@pytest.mark.parametrize(
    "change",
    [
        {"title": "  "},
        {"abstract": ""},
        {"title": None},
        {"url": "not a url"},
        {"url": "ftp://arxiv.org/abs/1"},
        {"source": "pubmed"},
        {"year": 1899},
        {"keywords": "nlp; summarization"},
        {"unknown": "field"},
    ],
)
def test_invalid_metadata_is_rejected(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        PaperMetadata(**{**MINIMAL, **change})


@pytest.mark.parametrize("field", ["title", "abstract", "source", "url"])
def test_required_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        PaperMetadata(**{key: value for key, value in MINIMAL.items() if key != field})


def test_paper_is_immutable() -> None:
    with pytest.raises(ValidationError):
        PaperMetadata(**MINIMAL).title = "Other"
