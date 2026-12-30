"""ROUGE and BLEU with the historical definitions, at full precision.

- ROUGE-1 and ROUGE-L: F1 from ``rouge-score``, without stemming, averaged over papers.
- BLEU: case-sensitive 13a tokens, n-grams up to 4, no smoothing, on a 0-1 scale.
  ``sentence_bleu`` is the historical per-paper score. ``corpus_bleu`` pools the clipped counts
  and lengths of all papers first.

An empty or whitespace-only prediction scores 0. Any other problem raises ``MetricError``.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any

MAX_ORDER = 4


class MetricError(RuntimeError):
    """A score could not be computed. ``ids`` names the affected records."""

    def __init__(self, message: str, ids: Sequence[str] = ()) -> None:
        shown = ", ".join(ids[:10]) + (f" and {len(ids) - 10} more" if len(ids) > 10 else "")
        super().__init__(f"{message} (records: {shown})" if ids else message)
        self.ids = tuple(ids)


@dataclass(frozen=True)
class Example:
    """One prediction with its reference."""

    id: str
    prediction: str
    reference: str

    def __post_init__(self) -> None:
        if not isinstance(self.prediction, str):
            raise MetricError("The prediction is missing or not text", [self.id])
        if not isinstance(self.reference, str) or not self.reference.strip():
            raise MetricError("The reference is missing or blank", [self.id])

    @property
    def is_empty(self) -> bool:
        return not self.prediction.strip()


def require_unique_ids(rows: Sequence[Any]) -> None:
    """A repeated record would count twice in every mean."""
    if repeated := [key for key, count in Counter(row.id for row in rows).items() if count > 1]:
        raise MetricError(f"{len(repeated)} record IDs are repeated", repeated)


def require_batch_size(value: Any) -> None:
    """``range`` with a negative step would silently do no work, so check first."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"The batch size must be a positive integer, not {value!r}")


def pair_examples(predictions: Mapping[str, str], references: Mapping[str, str]) -> list[Example]:
    """Join by ID, in the order of ``references``. Both sides must have the same IDs."""
    if missing := [key for key in references if key not in predictions]:
        raise MetricError(f"{len(missing)} predictions are missing", missing)
    if unknown := [key for key in predictions if key not in references]:
        raise MetricError(f"{len(unknown)} predictions have an unknown ID", unknown)
    return [Example(key, predictions[key], text) for key, text in references.items()]


# --- BLEU ---------------------------------------------------------------------

# The 13a rules of sacrebleu (Apache 2.0), as used by the historical ``evaluate`` metric.
_13A_RULES = (
    (re.compile(r"([\{-\~\[-\` -\&\(-\+\:-\@\/])"), r" \1 "),
    (re.compile(r"([^0-9])([\.,])"), r"\1 \2 "),
    (re.compile(r"([\.,])([^0-9])"), r" \1 \2"),
    (re.compile(r"([0-9])(-)"), r"\1 \2 "),
)


def tokenize_13a(text: str) -> list[str]:
    text = text.replace("<skipped>", "").replace("-\n", "").replace("\n", " ")
    for entity, character in (("&quot;", '"'), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">")):
        text = text.replace(entity, character)
    text = f" {text} "
    for pattern, replacement in _13A_RULES:
        text = pattern.sub(replacement, text)
    return text.split()


@dataclass(frozen=True)
class BleuCounts:
    """Clipped matches and possible n-grams by order, and the token lengths."""

    matches: tuple[int, ...] = (0,) * MAX_ORDER
    possible: tuple[int, ...] = (0,) * MAX_ORDER
    prediction_length: int = 0
    reference_length: int = 0

    def __add__(self, other: BleuCounts) -> BleuCounts:
        return BleuCounts(
            tuple(a + b for a, b in zip(self.matches, other.matches, strict=True)),
            tuple(a + b for a, b in zip(self.possible, other.possible, strict=True)),
            self.prediction_length + other.prediction_length,
            self.reference_length + other.reference_length,
        )

    @property
    def score(self) -> float:
        if not all(self.matches):  # also covers predictions without any token
            return 0.0
        log_mean = sum(
            (1.0 / MAX_ORDER) * math.log(m / p)
            for m, p in zip(self.matches, self.possible, strict=True)
        )
        ratio = self.prediction_length / self.reference_length
        brevity = 1.0 if ratio > 1.0 else math.exp(1 - 1.0 / ratio)
        return math.exp(log_mean) * brevity


def bleu_counts(example: Example) -> BleuCounts:
    prediction, reference = tokenize_13a(example.prediction), tokenize_13a(example.reference)
    if not reference:
        raise MetricError("The reference has no BLEU tokens", [example.id])

    def ngrams(tokens: list[str], order: int) -> Counter[tuple[str, ...]]:
        return Counter(tuple(tokens[i : i + order]) for i in range(len(tokens) - order + 1))

    orders = range(1, MAX_ORDER + 1)
    return BleuCounts(
        tuple((ngrams(prediction, n) & ngrams(reference, n)).total() for n in orders),
        tuple(max(len(prediction) - n + 1, 0) for n in orders),
        len(prediction),
        len(reference),
    )


# --- ROUGE and rows -------------------------------------------------------------


@cache
def _rouge_scorer() -> Any:
    from rouge_score.rouge_scorer import RougeScorer

    return RougeScorer(["rouge1", "rougeL"], use_stemmer=False)


@dataclass(frozen=True)
class TextScores:
    """ROUGE F1 and BLEU for one prediction, unrounded."""

    id: str
    rouge1: float
    rougeL: float  # noqa: N815 - the historical column name
    bleu: BleuCounts


def score_text(examples: Sequence[Example]) -> list[TextScores]:
    require_unique_ids(examples)
    scorer = _rouge_scorer()
    rows = []
    for example in examples:
        rouge1 = rouge_l = 0.0
        if not example.is_empty:
            try:
                scores = scorer.score(example.reference, example.prediction)
                rouge1, rouge_l = scores["rouge1"].fmeasure, scores["rougeL"].fmeasure
            except Exception as error:
                raise MetricError(f"ROUGE failed: {error!r}", [example.id]) from error
        rows.append(TextScores(example.id, rouge1, rouge_l, bleu_counts(example)))
        require_finite((rouge1, rouge_l, rows[-1].bleu.score), example.id, "ROUGE or BLEU")
    return rows


def corpus_bleu(rows: Sequence[TextScores]) -> float:
    if not rows:
        raise MetricError("Corpus BLEU of no predictions is undefined")
    require_unique_ids(rows)
    return sum((row.bleu for row in rows), BleuCounts()).score


def require_finite(values: Sequence[float], record: str, what: str) -> None:
    if not all(math.isfinite(value) for value in values):
        raise MetricError(f"{what} returned a non-finite score: {tuple(values)}", [record])
