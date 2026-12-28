"""Checks that a generated summary is one sentence of at most 30 words.

Conventions:

- Words are separated by whitespace, so ``state-of-the-art`` is one word.
- A sentence boundary is ``.``, ``!`` or ``?``, optional closing quotes or brackets, whitespace,
  then a capital letter or digit. Common abbreviations and single initials do not end a sentence.
- Final punctuation is not required.

Known limits: a second sentence that starts in lower case, or that directly follows an exempt
abbreviation or initial, is missed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

MAX_WORDS = 30

_BOUNDARY = re.compile(
    r"""[.!?]["')\]\u201d\u2019]*\s+(?=["'(\[\u201c\u2018]*[A-Z0-9])""",
)
_ABBREVIATION = re.compile(
    r"(?:\b(?:e\.g|i\.e|et al|etc|vs|cf|Fig|Eq|Sec|Dr|Prof|No|approx|resp|w\.r\.t|a\.k\.a)|\b[A-Z])"
    r"""\.["')\]\u201d\u2019]*\s+$"""
)


class SummaryIssue(StrEnum):
    EMPTY = "empty"
    TOO_MANY_WORDS = "too_many_words"
    MULTIPLE_SENTENCES = "multiple_sentences"
    MULTIPLE_LINES = "multiple_lines"


@dataclass(frozen=True)
class SummaryValidation:
    text: str
    word_count: int
    sentence_count: int
    issues: tuple[SummaryIssue, ...]

    @property
    def is_valid(self) -> bool:
        return not self.issues


def count_words(text: str) -> int:
    return len(text.split())


def count_sentences(text: str) -> int:
    text = text.strip()
    if not text:
        return 0
    boundaries = sum(
        not _ABBREVIATION.search(text[: match.end()]) for match in _BOUNDARY.finditer(text)
    )
    return boundaries + 1


def validate_summary(text: str) -> SummaryValidation:
    """Report every problem found. The text is only stripped, never shortened or rewritten."""
    text = text.strip()
    words, sentences = count_words(text), count_sentences(text)
    issues = []
    if not any(character.isalnum() for character in text):
        issues.append(SummaryIssue.EMPTY)
    if words > MAX_WORDS:
        issues.append(SummaryIssue.TOO_MANY_WORDS)
    if sentences > 1:
        issues.append(SummaryIssue.MULTIPLE_SENTENCES)
    if len(text.splitlines()) > 1:
        issues.append(SummaryIssue.MULTIPLE_LINES)
    return SummaryValidation(text, words, sentences, tuple(issues))
