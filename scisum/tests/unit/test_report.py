from __future__ import annotations

import dataclasses
import json
import math

import pytest
from fakes import FakeScorer

from scisum.evaluation.bertscore import limit_tokenizer, score_bert
from scisum.evaluation.metrics import Example, MetricError
from scisum.evaluation.report import build_report

SHORT = "we propose a model for papers"
LONG = " ".join(f"w{i}" for i in range(31))


def test_report_sections() -> None:
    examples = [
        Example("a", SHORT, SHORT),
        Example("b", "", SHORT),
        Example("c", LONG, LONG),
    ]
    scorer = FakeScorer()
    limit_tokenizer(scorer)
    report = build_report(examples, score_bert(examples, scorer))
    every, short = report["all"], report["reference_max_30_words"]
    assert (every["papers"], short["papers"]) == (3, 2)
    assert (every["empty_predictions"], short["empty_predictions"]) == (1, 1)
    assert every["rouge1_f1"] == pytest.approx(2 / 3)  # full precision, empties included
    assert short["rougeL_f1"] == 0.5
    assert short["bleu_sentence_mean"] == 0.5
    assert 0 < short["bleu_corpus"] < 1
    assert every["bertscore"]["rows_by_status"] == {
        "scored": 2,
        "empty_prediction": 1,
        "no_content_tokens": 0,
    }
    assert every["bertscore"]["score_type"] == "full text"
    compliance = report["format_compliance"]
    assert (compliance["compliant"], compliance["papers"]) == (1, 3)
    assert compliance["issues"]["empty"] == compliance["issues"]["too_many_words"] == 1
    assert report["factual_consistency"].startswith("not assessed")
    json.dumps(report, allow_nan=False)


def test_clipped_scores_are_labelled() -> None:
    examples = [Example("a", "w " * 600, SHORT), Example("b", SHORT, SHORT)]
    scorer = FakeScorer()
    limit_tokenizer(scorer)
    bert = build_report(examples, score_bert(examples, scorer))["all"]["bertscore"]
    assert (bert["score_type"], bert["clipped_predictions"]) == ("prefix-based", 1)


def test_an_empty_subset_is_not_available_rather_than_zero() -> None:
    subset = build_report([Example("a", SHORT, LONG)])["reference_max_30_words"]
    assert subset["papers"] == 0
    assert subset["rouge1_f1"] is subset["bleu_corpus"] is subset["bleu_sentence_mean"] is None
    assert subset["bertscore"] == "not computed"


def test_an_empty_cohort_is_still_valid() -> None:
    assert build_report([], [])["all"]["papers"] == 0


def test_bertscore_rows_must_belong_to_the_examples() -> None:
    with pytest.raises(MetricError):
        build_report([Example("a", SHORT, SHORT)], [])


def test_repeated_papers_are_rejected() -> None:
    examples = [Example("a", SHORT, SHORT)] * 2
    scorer = FakeScorer()
    limit_tokenizer(scorer)
    row = score_bert(examples[:1], scorer)[0]
    for bert in (None, [row, row]):
        with pytest.raises(MetricError, match="repeated.*a"):
            build_report(examples, bert)


@pytest.mark.parametrize("field", ["precision", "recall", "f1"])
@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_bertscore_rows_are_rejected(field: str, value: float) -> None:
    examples = [Example("a", SHORT, SHORT), Example("b", SHORT, SHORT)]
    scorer = FakeScorer()
    limit_tokenizer(scorer)
    rows = score_bert(examples, scorer)
    rows[1] = dataclasses.replace(rows[1], **{field: value})
    with pytest.raises(MetricError, match="non-finite.*b") as caught:
        build_report(examples, rows)
    assert caught.value.ids == ("b",)
