"""The paper metadata that every source provider returns."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
)

# Only the ends are stripped. Collapsing inner whitespace would change the historical prompts.
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _reject_bare_string(value: object) -> object:
    if isinstance(value, str):
        raise ValueError("expected a list of strings, not a single string")
    return value


def _strip_and_drop_blank(items: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(stripped for item in items if (stripped := item.strip()))


TextList = Annotated[
    tuple[str, ...],
    BeforeValidator(_reject_bare_string),
    AfterValidator(_strip_and_drop_blank),
]


class PaperMetadata(BaseModel):
    """One paper. Missing keywords are an empty tuple and are never invented."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    title: Text
    abstract: Text
    source: Literal["arxiv", "openreview"]
    url: HttpUrl
    authors: TextList = ()
    keywords: TextList = ()
    year: int | None = Field(default=None, ge=1900)
