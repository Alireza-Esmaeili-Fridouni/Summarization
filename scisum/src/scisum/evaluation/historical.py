"""Strict reading of the stored research results, and the rounding used to compare with them.

Files in ``results/`` are read only. Unlike the frozen Phase 0 scorer, a missing or repeated
column, an unknown or repeated ID, a changed reference or a non-finite stored score is an error.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from scisum.data.records import (
    DataError,
    SourceRecord,
    canonical_bytes,
    read_rows,
    record_id,
    require_unique,
)
from scisum.evaluation.metrics import Example

PROMPTS = ("standard_prompt", "cot_prompt", "dsp_prompt")
BERT_METRICS = ("bert_score_precision", "bert_score_recall", "bert_score_f1")
STORED_METRICS = ("words_count", "sentences_count", "bleu", "rouge1", "rougeL", *BERT_METRICS)
ZERO = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class HistoricalResults:
    """One model's stored predictions and scores, in the order of the test records."""

    model: str
    ids: tuple[str, ...]
    examples: dict[str, list[Example]]  # by prompt
    stored: dict[str, dict[str, list[float]]]  # by prompt, then metric

    def bert_triplets(self, prompt: str) -> list[tuple[float, ...]]:
        columns = [self.stored[prompt][metric] for metric in BERT_METRICS]
        return list(zip(*columns, strict=True))

    def legacy_failures(self, prompt: str) -> list[str]:
        """IDs of non-empty predictions stored with P = R = F1 = 0: hidden scorer errors."""
        return [
            example.id
            for example, triplet in zip(
                self.examples[prompt], self.bert_triplets(prompt), strict=True
            )
            if not example.is_empty and triplet == ZERO
        ]


def _number(text: str, what: str) -> float:
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise DataError(f"{what} is not a finite number: {text!r}")
    return value


def load_results(path: Path, test: Sequence[SourceRecord]) -> HistoricalResults:
    """Read ``<model>-evaluation.csv`` and align it with the test records by ID."""
    required = ["urls", "one_sentence_summary", *PROMPTS]
    required += [f"{prompt}_{metric}" for prompt in PROMPTS for metric in STORED_METRICS]
    rows = read_rows(canonical_bytes(path), path.name, required)
    ids = [record_id(row["urls"]) for row in rows]
    require_unique(ids, path.name)
    by_id = dict(zip(ids, rows, strict=True))
    if by_id.keys() != {record.id for record in test}:
        raise DataError(f"{path.name}: the IDs are not those of the test data")
    for record in test:
        if by_id[record.id]["one_sentence_summary"] != record.reference:
            raise DataError(f"{path.name}: the reference of {record.id} differs from the test data")

    return HistoricalResults(
        model=path.name.removesuffix("-evaluation.csv"),
        ids=tuple(record.id for record in test),
        examples={
            prompt: [Example(r.id, by_id[r.id][prompt], r.reference) for r in test]
            for prompt in PROMPTS
        },
        stored={
            prompt: {
                metric: [
                    _number(
                        by_id[r.id][f"{prompt}_{metric}"],
                        f"{path.name}: {prompt}_{metric} of {r.id}",
                    )
                    for r in test
                ]
                for metric in STORED_METRICS
            }
            for prompt in PROMPTS
        },
    )


def load_summary_column(path: Path, column: str) -> dict[str, float]:
    """One model's column of ``result_summary.csv``, keyed by ``<prompt>_<metric>``."""
    rows = read_rows(canonical_bytes(path), path.name, ["", column])
    require_unique([row[""] for row in rows], path.name)
    values = {row[""]: _number(row[column], f"{path.name}: {row['']}") for row in rows}
    expected = [f"{prompt}_{metric}" for prompt in PROMPTS for metric in STORED_METRICS]
    if missing := [key for key in expected if key not in values]:
        raise DataError(f"{path.name}: missing rows: {', '.join(missing)}")
    return values


def historical_bert_round(value: float) -> float:
    """BERTScore: the research evaluator rounded with Python, so 0.0875 becomes 0.087."""
    return round(value, 3)


def historical_round(value: float) -> float:
    """ROUGE: three decimals with NumPy's rule for ties, so 0.0875 becomes 0.088."""
    import numpy as np

    return float(np.round(np.float64(value), 3))
