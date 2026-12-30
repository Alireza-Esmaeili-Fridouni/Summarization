"""One evaluation report from per-paper scores. There is no combined quality score."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from statistics import fmean
from typing import Any

from scisum.evaluation.bertscore import (
    SCIBERT,
    BertScoreConfig,
    BertScores,
    BertStatus,
    require_rows_of,
)
from scisum.evaluation.metrics import Example, TextScores, corpus_bleu, score_text
from scisum.summarization.validation import MAX_WORDS, SummaryIssue, count_words, validate_summary


def _mean(rows: Sequence[Any], value: Callable[[Any], float]) -> float | None:
    """The mean, or ``None`` for an empty subset: "not available" must not look like 0."""
    return fmean(value(row) for row in rows) if rows else None


def _bertscore(rows: Sequence[BertScores], config: BertScoreConfig) -> dict[str, Any]:
    status = Counter(row.status for row in rows)
    clipped = sum(row.prediction_clipped or row.reference_clipped for row in rows)
    return {
        "precision": _mean(rows, lambda row: row.precision),
        "recall": _mean(rows, lambda row: row.recall),
        "f1": _mean(rows, lambda row: row.f1),
        "score_type": "prefix-based" if clipped else "full text",
        "max_tokens": config.max_tokens,
        "clipped_predictions": sum(row.prediction_clipped for row in rows),
        "clipped_references": sum(row.reference_clipped for row in rows),
        "rows_by_status": {value.value: status[value] for value in BertStatus},
    }


def _subset(
    examples: Sequence[Example],
    text: Sequence[TextScores],
    bert: Sequence[BertScores] | None,
    config: BertScoreConfig,
) -> dict[str, Any]:
    return {
        "papers": len(examples),
        "empty_predictions": sum(example.is_empty for example in examples),
        "rouge1_f1": _mean(text, lambda row: row.rouge1),
        "rougeL_f1": _mean(text, lambda row: row.rougeL),
        "bleu_corpus": corpus_bleu(text) if text else None,
        "bleu_sentence_mean": _mean(text, lambda row: row.bleu.score),
        "bertscore": "not computed" if bert is None else _bertscore(bert, config),
    }


def _format_compliance(examples: Sequence[Example]) -> dict[str, Any]:
    results = [validate_summary(example.prediction) for example in examples]
    issues = Counter(issue for result in results for issue in result.issues)
    valid = sum(result.is_valid for result in results)
    return {
        "papers": len(results),
        "compliant": valid,
        "compliance_rate": valid / len(results) if results else None,
        "issues": {issue.value: issues[issue] for issue in SummaryIssue},
        "mean_words": _mean(results, lambda result: result.word_count),
    }


def build_report(
    examples: Sequence[Example],
    bert: Sequence[BertScores] | None = None,
    config: BertScoreConfig = SCIBERT,
) -> dict[str, Any]:
    """Unrounded means over all papers, and over those whose reference fits the word limit."""
    if bert is not None:
        require_rows_of(examples, bert)
    text = score_text(examples)
    short = [i for i, item in enumerate(examples) if count_words(item.reference) <= MAX_WORDS]
    return {
        "all": _subset(examples, text, bert, config),
        f"reference_max_{MAX_WORDS}_words": _subset(
            [examples[i] for i in short],
            [text[i] for i in short],
            None if bert is None else [bert[i] for i in short],
            config,
        ),
        "format_compliance": _format_compliance(examples),
        "factual_consistency": "not assessed: needs the approved human evaluation",
    }
