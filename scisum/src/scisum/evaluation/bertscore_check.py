"""Checks of the BERTScore setup against the stored research values.

Valid stored scores and legacy scorer failures are different things:

- ``check_means``: the nine means of the reference file must match ``result_summary.csv``.
- ``check_legacy``: for predictions within the token limit, every single precision, recall and F1
  must match its stored value, so errors in opposite directions cannot cancel. The longer ones
  were stored as zeros, which is only confirmed; their new scores are reported apart.

New scores are rounded as the research evaluator did before they are compared.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from fractions import Fraction
from statistics import fmean
from typing import Any

from scisum.evaluation.bertscore import (
    SCIBERT,
    BertScoreConfig,
    BertScores,
    BertStatus,
    require_rows_of,
    score_bert,
)
from scisum.evaluation.historical import BERT_METRICS, HistoricalResults, historical_bert_round
from scisum.evaluation.metrics import Example

TOLERANCE = 0.001  # for each of the nine means
ROW_TOLERANCE = 0.001  # for each metric of each in-limit row, approved 2026-12-30
MEAN_MODEL, MEAN_COLUMN = "Qwen2.5-1.5B-Instruct", "Qwen2.5-1.5B"
LEGACY_MODEL, LEGACY_PROMPT = "Qwen3-4B", "standard_prompt"
LEGACY_IN_LIMIT, LEGACY_OVER_LIMIT = 1784, 440  # independently verified in the plan review
ROW_THRESHOLDS = (0.0005, 0.001, 0.005, 0.01)


def _row_difference(new: float, stored: float) -> float:
    """Absolute, without float noise: 0.501 - 0.5 must count as exactly 0.001."""
    return round(abs(historical_bert_round(new) - stored), 9)


def compare(rows: Sequence[BertScores], stored: Sequence[Sequence[float]]) -> dict[str, Any]:
    """Per metric: means with historical per-row rounding, unrounded means, row differences."""
    result = {}
    for position, metric in enumerate(BERT_METRICS):
        new = [row.values[position] for row in rows]
        old = [triplet[position] for triplet in stored]
        rounded = [historical_bert_round(value) for value in new]
        differences = [_row_difference(a, b) for a, b in zip(new, old, strict=True)]
        worst = max(range(len(rows)), key=differences.__getitem__)
        result[metric] = {
            "rows": len(rows),
            "stored_mean": fmean(old),
            "rescored_mean": fmean(rounded),
            "rescored_mean_unrounded": fmean(new),
            "mean_difference": fmean(rounded) - fmean(old),
            "max_row_difference": differences[worst],
            "max_row_difference_id": rows[worst].id,
            "rows_differing_by_more_than": {
                str(limit): sum(d > limit for d in differences) for limit in ROW_THRESHOLDS
            },
        }
    return result


def row_mismatches(
    rows: Sequence[BertScores], stored: Sequence[Sequence[float]]
) -> list[dict[str, Any]]:
    """Every single value outside ``ROW_TOLERANCE``, with what is needed to diagnose it."""
    return [
        {
            "id": row.id,
            "metric": metric,
            "stored": old,
            "new": historical_bert_round(new),
            "new_unrounded": new,
            "difference": _row_difference(new, old),
        }
        for row, triplet in zip(rows, stored, strict=True)
        for metric, new, old in zip(BERT_METRICS, row.values, triplet, strict=True)
        if _row_difference(new, old) > ROW_TOLERANCE
    ]


def _exact(value: float) -> Fraction:
    """The decimal number that is written, so 0.634 is 634/1000 and not its binary neighbour."""
    return Fraction(str(value))


def _mean_within_tolerance(rounded: Sequence[float], target: float) -> bool:
    """Exact: a difference of 0.001 passes, and anything greater fails, however little."""
    mean = sum(map(_exact, rounded), Fraction(0)) / len(rounded)
    return abs(mean - _exact(target)) <= _exact(TOLERANCE)


def check_means(
    results: HistoricalResults, scores: Mapping[str, Sequence[BertScores]], summary: Mapping
) -> dict[str, Any]:
    """The nine means against the historical summary, within ``TOLERANCE``.

    The reported means and differences are floats, so at the boundary a passing
    ``summary_difference`` can read 0.0010000000000000009. Exact arithmetic decides, not they.
    """
    prompts = {}
    for prompt, rows in scores.items():
        require_rows_of(results.examples[prompt], rows)
        metrics = compare(rows, results.bert_triplets(prompt))
        for position, (metric, values) in enumerate(metrics.items()):
            rounded = [historical_bert_round(row.values[position]) for row in rows]
            values["summary_value"] = summary[f"{prompt}_{metric}"]
            values["summary_difference"] = values["rescored_mean"] - values["summary_value"]
            values["passed"] = _mean_within_tolerance(rounded, values["summary_value"])
        prompts[prompt] = metrics
    checks = [values["passed"] for metrics in prompts.values() for values in metrics.values()]
    return {
        "model": results.model,
        "tolerance": TOLERANCE,
        "prompts": prompts,
        "passed": len(checks) == len(results.examples) * len(BERT_METRICS) and all(checks),
    }


def check_legacy(results: HistoricalResults, rows: Sequence[BertScores]) -> dict[str, Any]:
    """Row by row within the limit; the over-limit rows are never compared with their zeros."""
    require_rows_of(results.examples[LEGACY_PROMPT], rows)
    stored = results.bert_triplets(LEGACY_PROMPT)
    fits = [not (row.prediction_clipped or row.reference_clipped) for row in rows]
    in_limit = [i for i, fit in enumerate(fits) if fit]
    over = [i for i, fit in enumerate(fits) if not fit]
    compared = [rows[i] for i in in_limit], [stored[i] for i in in_limit]
    parity = compare(*compared) if in_limit else {}
    mismatches = row_mismatches(*compared)
    for metric, values in parity.items():
        values["mismatches"] = sum(item["metric"] == metric for item in mismatches)
        values["passed"] = values["mismatches"] == 0
    zeros_are_the_long_ones = {rows[i].id for i in over} == set(
        results.legacy_failures(LEGACY_PROMPT)
    )
    return {
        "model": results.model,
        "prompt": LEGACY_PROMPT,
        "in_limit": {
            "rows": len(in_limit),
            "expected_rows": LEGACY_IN_LIMIT,
            "row_tolerance": ROW_TOLERANCE,
            "parity": parity,
            "mismatching_values": len(mismatches),
            "mismatching_rows": len({item["id"] for item in mismatches}),
            "mismatches": mismatches,
        },
        "over_limit": {
            "rows": len(over),
            "expected_rows": LEGACY_OVER_LIMIT,
            "stored_values": "zeros from a hidden scorer error, not scores",
            "stored_zeros_are_exactly_these_rows": zeros_are_the_long_ones,
            "new_prefix_based_means": {
                metric: fmean(rows[i].values[position] for i in over) if over else None
                for position, metric in enumerate(BERT_METRICS)
            },
        },
        "passed": (len(in_limit), len(over)) == (LEGACY_IN_LIMIT, LEGACY_OVER_LIMIT)
        and zeros_are_the_long_ones
        and not mismatches,
    }


def smoke_check(scorer: Any, config: BertScoreConfig = SCIBERT) -> dict[str, Any]:
    """A minute of checks with the real model before the long comparison."""
    reference = "We propose a neural network for protein folding."
    texts = {
        "identical": reference,
        "related": "A neural model predicts how proteins fold.",
        "unrelated": "The committee postponed the budget vote until March.",
        "content_509": "cell " * 509,
        "content_510": "cell " * 510,
        "content_511": "cell " * 511,
        "content_600": "cell " * 600,
        "empty": "",
        "whitespace": " \n\t",
    }
    examples = [Example(name, text, reference) for name, text in texts.items()]
    first = score_bert(examples, scorer, config)
    second = score_bert(examples, scorer, config)
    alone = [score_bert([example], scorer, config)[0] for example in examples]
    rows = {row.id: row for row in first}

    def close(a: Sequence[BertScores], b: Sequence[BertScores], tolerance: float) -> bool:
        return all(
            math.isclose(x, y, abs_tol=tolerance)
            for left, right in zip(a, b, strict=True)
            for x, y in zip(left.values, right.values, strict=True)
        )

    checks = {
        "layers": len(scorer._model.encoder.layer) == config.num_layers,
        "identical_text_scores_1": math.isclose(rows["identical"].f1, 1.0, abs_tol=1e-3),
        "related_beats_unrelated": rows["related"].f1 > rows["unrelated"].f1,
        "token_counts": [rows[f"content_{n}"].prediction_tokens for n in (509, 510, 511, 600)]
        == [511, 512, 513, 602],
        "clipping": [rows[f"content_{n}"].prediction_clipped for n in (509, 510, 511, 600)]
        == [False, False, True, True],
        "clipped_text_equals_its_prefix": close([rows["content_600"]], [rows["content_510"]], 1e-4),
        "empty_is_zero": all(
            rows[name].status is BertStatus.EMPTY_PREDICTION and rows[name].values == (0, 0, 0)
            for name in ("empty", "whitespace")
        ),
        "repeatable": close(first, second, 1e-6),
        "batching_does_not_matter": close(first, alone, 1e-3),
    }
    return {
        "checks": checks,
        "f1": {name: row.f1 for name, row in rows.items()},
        "passed": all(checks.values()),
    }
