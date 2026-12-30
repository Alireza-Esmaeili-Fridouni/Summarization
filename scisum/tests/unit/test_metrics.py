from __future__ import annotations

import math

import pytest

from scisum.evaluation import metrics
from scisum.evaluation.metrics import (
    BleuCounts,
    Example,
    MetricError,
    bleu_counts,
    corpus_bleu,
    pair_examples,
    score_text,
    tokenize_13a,
)

TEXT = "we train a small model on papers"


def score(prediction: str, reference: str = TEXT) -> metrics.TextScores:
    return score_text([Example("p", prediction, reference)])[0]


def test_tokenizer_13a() -> None:
    assert tokenize_13a("State-of-the-art, 3.5% (e.g. 1,000)!") == [
        *("State-of-the-art", ",", "3.5", "%", "(", "e", ".", "g", ".", "1,000", ")", "!")
    ]
    assert tokenize_13a("A &amp; B&quot;s 3-x\ny") == ["A", "&", "B", '"', "s", "3", "-", "x", "y"]
    assert tokenize_13a("<skipped>") == []


def test_identical_text_scores_one() -> None:
    row = score(TEXT)
    assert (row.rouge1, row.rougeL, row.bleu.score) == (1.0, 1.0, 1.0)


def test_known_values() -> None:
    row = score("we train a small model")  # 5 of 7 tokens, all matching
    assert row.rouge1 == pytest.approx(2 * 5 / 12)
    assert row.rougeL == pytest.approx(2 * 5 / 12)
    assert row.bleu.score == pytest.approx(math.exp(1 - 7 / 5))
    reordered = score("papers on model small a train we")
    assert reordered.rouge1 == 1.0
    assert reordered.rougeL == pytest.approx(1 / 7)


def test_no_stemming_and_bleu_is_case_sensitive() -> None:
    assert score("training", "trained").rouge1 == 0.0
    row = score(TEXT.upper())
    assert row.rouge1 == 1.0
    assert row.bleu.score == 0.0


def test_repeated_words_are_clipped() -> None:
    counts = bleu_counts(Example("p", "the the the the", "the cat"))
    assert (counts.matches[0], counts.possible) == (1, (4, 3, 2, 1))


def test_corpus_bleu_pools_counts_before_the_score() -> None:
    rows = score_text(
        [
            Example("a", "one two three four", "one two three four"),
            Example("b", "five six seven", "five six eight nine ten"),
        ]
    )
    assert rows[1].bleu.score == 0.0  # no matching trigram on its own
    # Matches 6/7, 4/5, 2/3, 1/1; lengths 7 against 9.
    expected = (6 / 7 * 4 / 5 * 2 / 3 * 1) ** 0.25 * math.exp(1 - 9 / 7)
    assert corpus_bleu(rows) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["", " \n\t"])
def test_empty_predictions_score_zero(text: str) -> None:
    row = score(text)
    assert (row.rouge1, row.rougeL, row.bleu.score) == (0.0, 0.0, 0.0)
    assert corpus_bleu([row]) == 0.0
    assert row.bleu.reference_length == 7  # still counts against corpus BLEU


def test_empty_cohort_has_no_corpus_bleu() -> None:
    with pytest.raises(MetricError):
        corpus_bleu([])
    assert BleuCounts().score == 0.0


def test_invalid_input_names_the_record() -> None:
    with pytest.raises(MetricError, match="reference is missing or blank.*p1"):
        Example("p1", "text", " ")
    with pytest.raises(MetricError, match="prediction is missing.*p1"):
        Example("p1", None, "text")  # type: ignore[arg-type]
    with pytest.raises(MetricError, match="no BLEU tokens.*p1"):
        score_text([Example("p1", "text", "<skipped>")])


def test_pairing_needs_the_same_ids() -> None:
    assert [e.id for e in pair_examples({"b": "x", "a": "y"}, {"a": "r", "b": "s"})] == ["a", "b"]
    with pytest.raises(MetricError, match="missing.*b") as caught:
        pair_examples({"a": "x"}, {"a": "r", "b": "s"})
    assert caught.value.ids == ("b",)
    with pytest.raises(MetricError, match="unknown ID.*c"):
        pair_examples({"a": "x", "c": "y"}, {"a": "r"})


def test_repeated_records_are_rejected() -> None:
    twice = [Example("a", "x", TEXT), Example("b", "x", TEXT), Example("a", "y", TEXT)]
    with pytest.raises(MetricError, match="1 record IDs are repeated.*a") as caught:
        score_text(twice)
    assert caught.value.ids == ("a",)
    with pytest.raises(MetricError, match="repeated"):
        corpus_bleu([score("x")] * 2)
    assert score_text([]) == []


def test_library_failures_are_not_turned_into_zeros(monkeypatch: pytest.MonkeyPatch) -> None:
    class Broken:
        def score(self, *_: str) -> None:
            raise RuntimeError("boom")

    monkeypatch.setattr(metrics, "_rouge_scorer", Broken)
    with pytest.raises(MetricError, match="boom.*p") as caught:
        score("text")
    assert isinstance(caught.value.__cause__, RuntimeError)


def test_non_finite_scores_are_rejected() -> None:
    for value in (math.nan, math.inf):
        with pytest.raises(MetricError, match="non-finite.*p"):
            metrics.require_finite([0.5, value], "p", "X")


def test_long_id_lists_are_shortened_in_messages_only() -> None:
    error = MetricError("bad", [str(i) for i in range(12)])
    assert str(error).endswith("9 and 2 more)")
    assert len(error.ids) == 12
