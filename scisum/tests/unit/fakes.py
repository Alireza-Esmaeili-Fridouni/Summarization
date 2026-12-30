"""A stand-in for ``bert_score.BERTScorer`` with a whitespace tokenizer. No model."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any


class FakeTokenizer:
    """One token per word, plus two special tokens. ``\\x00`` is dropped, as BERT does."""

    model_max_length = 10**30
    truncation_side = "left"

    def num_special_tokens_to_add(self) -> int:
        return 2

    def encode(self, text: str, **options: Any) -> list[str]:
        assert options == {"add_special_tokens": True, "truncation": False}
        return ["[CLS]", *text.replace("\x00", "").split(), "[SEP]"]


class FakeScorer:
    """Word-overlap precision, recall and F1 on clipped text."""

    def __init__(self, layers: int = 8) -> None:
        self._tokenizer = FakeTokenizer()
        self._model = SimpleNamespace(
            encoder=SimpleNamespace(layer=[None] * layers),
            config=SimpleNamespace(_attn_implementation="fake"),
            parameters=lambda: iter(
                [SimpleNamespace(device=SimpleNamespace(type="cpu"), dtype="fake.float32")]
            ),
        )
        self.batches: list[list[str]] = []

    def one(self, candidate: str, reference: str) -> tuple[float, float, float]:
        limit = self._tokenizer.model_max_length - 2
        left, right = (set(text.split()[:limit]) for text in (candidate, reference))
        shared = len(left & right)
        if not shared:
            return 0.0, 0.0, 0.0
        precision, recall = shared / len(left), shared / len(right)
        return precision, recall, 2 * precision * recall / (precision + recall)

    def score(self, cands: list[str], refs: list[str], batch_size: int) -> tuple[list[float], ...]:
        assert all(text.strip() for text in [*cands, *refs]), "bert-score fails on empty text"
        assert batch_size == len(cands)
        self.batches.append(cands)
        rows = [self.one(c, r) for c, r in zip(cands, refs, strict=True)]
        return tuple(list(column) for column in zip(*rows, strict=True))
