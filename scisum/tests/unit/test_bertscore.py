from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fakes import FakeScorer

from scisum.evaluation.bertscore import (
    SCIBERT,
    BertStatus,
    limit_tokenizer,
    load_scorer,
    score_bert,
)
from scisum.evaluation.metrics import Example, MetricError


@pytest.fixture
def scorer() -> FakeScorer:
    fake = FakeScorer()
    limit_tokenizer(fake)
    return fake


def example(key: str, prediction: str, reference: str = "a b c d") -> Example:
    return Example(key, prediction, reference)


def test_scores_keep_order_across_batches(scorer: FakeScorer) -> None:
    rows = score_bert(
        [example("1", "a b"), example("2", ""), example("3", "a b c d"), example("4", "x a")],
        scorer,
        batch_size=2,
    )
    assert [row.id for row in rows] == ["1", "2", "3", "4"]
    assert [(row.precision, row.recall) for row in rows] == [(1, 0.5), (0, 0), (1, 1), (0.5, 0.25)]
    assert scorer.batches == [["a b", "a b c d"], ["x a"]]


def test_empty_and_contentless_predictions_never_reach_the_scorer(scorer: FakeScorer) -> None:
    rows = score_bert(
        [example("1", ""), example("2", " \n"), example("3", "\x00"), example("4", "x")], scorer
    )
    empty, none, scored = (
        BertStatus.EMPTY_PREDICTION,
        BertStatus.NO_CONTENT_TOKENS,
        BertStatus.SCORED,
    )
    assert [row.status for row in rows] == [empty, empty, none, scored]
    assert all((row.precision, row.recall, row.f1) == (0, 0, 0) for row in rows)
    assert scorer.batches == [["x"]]


@pytest.mark.parametrize(("words", "clipped"), [(509, False), (510, False), (511, True)])
def test_limit_includes_the_special_tokens(scorer: FakeScorer, words: int, clipped: bool) -> None:
    text = "w " * words
    (row,) = score_bert([Example("1", text, text)], scorer)
    assert (row.prediction_tokens, row.reference_tokens) == (words + 2, words + 2)
    assert (row.prediction_clipped, row.reference_clipped) == (clipped, clipped)


def test_the_real_tokenizer_limit_must_be_set() -> None:
    with pytest.raises(MetricError, match="limit is not 512"):
        score_bert([example("1", "a")], FakeScorer())


def test_failing_rows_are_named(scorer: FakeScorer, monkeypatch: pytest.MonkeyPatch) -> None:
    original = scorer.one

    def one(candidate: str, reference: str) -> tuple[float, float, float]:
        if candidate == "bad":
            raise OverflowError("int too big to convert")
        return original(candidate, reference)

    monkeypatch.setattr(scorer, "one", one)
    with pytest.raises(MetricError, match="for these records: OverflowError") as caught:
        score_bert([example("1", "a"), example("2", "bad"), example("3", "b")], scorer)
    assert caught.value.ids == ("2",)
    assert isinstance(caught.value.__cause__, OverflowError)


def test_a_failure_of_the_whole_batch_still_stops(scorer: FakeScorer, monkeypatch) -> None:
    original = scorer.score

    def score(cands: list[str], refs: list[str], batch_size: int):
        if len(cands) > 1:
            raise RuntimeError("out of memory")
        return original(cands, refs, batch_size)

    monkeypatch.setattr(scorer, "score", score)
    with pytest.raises(MetricError, match="only for the whole batch") as caught:
        score_bert([example("1", "a"), example("2", "b")], scorer)
    assert caught.value.ids == ("1", "2")


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_non_finite_scores_are_rejected(scorer: FakeScorer, monkeypatch, value: float) -> None:
    monkeypatch.setattr(scorer, "one", lambda *_: (value, 0.5, 0.0))
    with pytest.raises(MetricError, match="non-finite.*7"):
        score_bert([example("7", "a")], scorer)


def test_wrong_number_of_scores_is_rejected(scorer: FakeScorer, monkeypatch) -> None:
    monkeypatch.setattr(scorer, "score", lambda **_: ([0.5], [0.5], [0.5]))
    with pytest.raises(MetricError, match="wrong number"):
        score_bert([example("1", "a"), example("2", "b")], scorer)


@pytest.mark.parametrize("size", [-1, 0, 1.5, True, "2", None])
def test_batch_size_must_be_a_positive_integer(scorer: FakeScorer, size: object) -> None:
    for examples in ([example("1", "a")], []):
        with pytest.raises(ValueError, match="batch size must be a positive integer"):
            score_bert(examples, scorer, batch_size=size)
    assert scorer.batches == []


def test_repeated_records_are_rejected(scorer: FakeScorer) -> None:
    with pytest.raises(MetricError, match="repeated.*1"):
        score_bert([example("1", "a"), example("1", "b")], scorer)
    assert scorer.batches == []
    assert score_bert([], scorer) == []


def test_contentless_reference_is_rejected(scorer: FakeScorer) -> None:
    with pytest.raises(MetricError, match="no BERTScore tokens.*1"):
        score_bert([example("1", "a", "\x00")], scorer)


def test_loading_uses_one_pinned_snapshot(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls = {}

    def snapshot_download(model: str, revision: str, allow_patterns: list[str]) -> str:
        calls["download"] = (model, revision)
        return str(tmp_path / revision)

    def scorer(**options: object) -> FakeScorer:
        calls["scorer"] = options
        return FakeScorer()

    monkeypatch.setitem(
        sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=snapshot_download)
    )
    monkeypatch.setitem(sys.modules, "bert_score", SimpleNamespace(BERTScorer=scorer))
    loaded = load_scorer(device="cpu")
    assert calls["download"] == (SCIBERT.model, SCIBERT.revision)
    assert calls["scorer"] == {
        "model_type": str(tmp_path / SCIBERT.revision),
        "num_layers": 8,
        "idf": False,
        "rescale_with_baseline": False,
        "device": "cpu",
    }
    assert loaded._tokenizer.model_max_length == 512
    assert loaded._tokenizer.truncation_side == "right"
