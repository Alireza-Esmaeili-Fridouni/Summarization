"""BERTScore with SciBERT, pinned to one model snapshot, with explicit clipping.

Contract:

- Both texts are cut on the right to 512 tokens *including* the two special tokens. A clipped
  result describes only the start of the text, so every row records its original lengths.
- An empty or whitespace-only prediction, or one that the tokenizer reduces to nothing (for
  example only control characters), scores 0. The two cases are counted separately.
- Anything else that goes wrong raises ``MetricError`` with the record IDs. No score is replaced.

``bert-score`` 0.3.13 has no revision argument, so the snapshot is resolved first and its local
path is passed as the model. It also trusts the tokenizer's own length limit, which SciBERT does
not declare, so the limit is set on the scorer's tokenizer.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from scisum.evaluation.metrics import (
    Example,
    MetricError,
    require_batch_size,
    require_finite,
    require_unique_ids,
)


@dataclass(frozen=True)
class BertScoreConfig:
    model: str = "allenai/scibert_scivocab_uncased"
    revision: str = "24f92d32b1bfb0bcaf9ab193ff3ad01e87732fc1"
    num_layers: int = 8
    max_tokens: int = 512  # including special tokens


SCIBERT = BertScoreConfig()


class BertStatus(StrEnum):
    SCORED = "scored"
    EMPTY_PREDICTION = "empty_prediction"
    NO_CONTENT_TOKENS = "no_content_tokens"


@dataclass(frozen=True)
class BertScores:
    """Unrounded scores for one prediction. Token counts include the special tokens."""

    id: str
    status: BertStatus
    precision: float
    recall: float
    f1: float
    prediction_tokens: int
    reference_tokens: int
    prediction_clipped: bool
    reference_clipped: bool

    @property
    def values(self) -> tuple[float, float, float]:
        return self.precision, self.recall, self.f1


def require_rows_of(examples: Sequence[Example], rows: Sequence[BertScores]) -> None:
    """Rows computed earlier must be those of ``examples``, in order, unique and finite."""
    require_unique_ids(examples)
    if [row.id for row in rows] != [example.id for example in examples]:
        raise MetricError("The BERTScore rows are not those of the examples")
    for row in rows:
        require_finite(row.values, row.id, "BERTScore")


def load_scorer(config: BertScoreConfig = SCIBERT, device: str | None = None) -> Any:
    """A ``BERTScorer`` whose model and tokenizer come from the same pinned snapshot."""
    from bert_score import BERTScorer
    from huggingface_hub import snapshot_download

    snapshot = Path(
        snapshot_download(
            config.model,
            revision=config.revision,
            allow_patterns=["config.json", "vocab.txt", "tokenizer*", "pytorch_model.bin"],
        )
    )
    if snapshot.name != config.revision:
        raise MetricError(f"Expected snapshot {config.revision}, got {snapshot}")
    scorer = BERTScorer(
        model_type=str(snapshot),
        num_layers=config.num_layers,
        idf=False,
        rescale_with_baseline=False,
        device=device,
    )
    limit_tokenizer(scorer, config)
    return scorer


def limit_tokenizer(scorer: Any, config: BertScoreConfig = SCIBERT) -> None:
    """Cut on the right at the model's limit, on the tokenizer that really scores."""
    scorer._tokenizer.model_max_length = config.max_tokens
    scorer._tokenizer.truncation_side = "right"


def token_count(tokenizer: Any, text: str) -> int:
    """Length before clipping, encoded the way ``bert-score`` encodes (it strips first)."""
    return len(tokenizer.encode(text.strip(), add_special_tokens=True, truncation=False))


def score_bert(
    examples: Sequence[Example],
    scorer: Any,
    config: BertScoreConfig = SCIBERT,
    batch_size: int = 64,
) -> list[BertScores]:
    """Score every example, in order. ``scorer`` comes from ``load_scorer``."""
    require_batch_size(batch_size)
    require_unique_ids(examples)
    tokenizer = scorer._tokenizer
    if tokenizer.model_max_length != config.max_tokens:
        raise MetricError(f"The scorer's tokenizer limit is not {config.max_tokens}")

    rows: list[BertScores | None] = []
    pending: list[tuple[int, Example, int, int]] = []
    for index, example in enumerate(examples):
        try:
            special = tokenizer.num_special_tokens_to_add()
            reference_tokens = token_count(tokenizer, example.reference)
            tokens = 0 if example.is_empty else token_count(tokenizer, example.prediction)
        except Exception as error:
            raise MetricError(f"Tokenization failed: {error!r}", [example.id]) from error
        if reference_tokens <= special:
            raise MetricError("The reference has no BERTScore tokens", [example.id])
        if tokens > special:
            pending.append((index, example, tokens, reference_tokens))
            rows.append(None)
            continue
        status = BertStatus.EMPTY_PREDICTION if example.is_empty else BertStatus.NO_CONTENT_TOKENS
        clipped = reference_tokens > config.max_tokens
        rows.append(
            BertScores(example.id, status, 0.0, 0.0, 0.0, tokens, reference_tokens, False, clipped)
        )

    for start in range(0, len(pending), batch_size):
        batch = pending[start : start + batch_size]
        scores = _score_batch(scorer, [example for _, example, _, _ in batch])
        for (index, example, tokens, reference_tokens), values in zip(batch, scores, strict=True):
            require_finite(values, example.id, "BERTScore")
            rows[index] = BertScores(
                example.id,
                BertStatus.SCORED,
                *values,
                tokens,
                reference_tokens,
                tokens > config.max_tokens,
                reference_tokens > config.max_tokens,
            )
    return [row for row in rows if row is not None]


def _score_batch(scorer: Any, batch: Sequence[Example]) -> list[tuple[float, float, float]]:
    def score(items: Sequence[Example]) -> list[tuple[float, float, float]]:
        result = scorer.score(
            cands=[item.prediction for item in items],
            refs=[item.reference for item in items],
            batch_size=len(items),
        )
        columns = [[float(value) for value in column] for column in result]
        if len(columns) != 3 or any(len(column) != len(items) for column in columns):
            raise ValueError("the scorer returned the wrong number of scores")
        return list(zip(*columns, strict=True))

    try:
        return score(batch)
    except Exception as error:
        # Score each row once on its own, only to name the bad ones. The run stops either way.
        failing = []
        for item in batch:
            try:
                score([item])
            except Exception:
                failing.append(item.id)
        where = "for these records" if failing else "only for the whole batch"
        ids = failing or [item.id for item in batch]
        raise MetricError(f"BERTScore failed {where}: {error!r}", ids) from error
