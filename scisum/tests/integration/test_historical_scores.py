"""The new ROUGE, BLEU and importer against every stored research result. Needs no download."""

from __future__ import annotations

from pathlib import Path
from statistics import fmean

import pytest

from scisum.data.records import canonical_bytes, parse_source
from scisum.evaluation.historical import (
    PROMPTS,
    historical_round,
    load_results,
    load_summary_column,
)
from scisum.evaluation.metrics import corpus_bleu, score_text

pytestmark = pytest.mark.integration
REPOSITORY = Path(__file__).parents[3]
RESULTS = REPOSITORY / "results"
ZERO_TRIPLETS = {  # standard, cot, dsp: from the independent plan review
    "Qwen2.5-0.5B-Instruct": (86, 44, 97),
    "Qwen3-0.6B": (18, 39, 13),
    "Qwen3-1.7B": (5, 1, 1),
    "Qwen3-4B": (440, 254, 618),
    "DeepSeek-R1-Distill-Qwen-14B": (57, 104, 69),
}


@pytest.fixture(scope="module")
def test_records():
    path = REPOSITORY / "dataset" / "test_data.csv"
    return parse_source(canonical_bytes(path), path.name)


@pytest.mark.parametrize("prompt", PROMPTS)
def test_rouge_and_bleu_match_the_stored_rows(test_records, prompt: str) -> None:
    results = load_results(RESULTS / "Qwen2.5-1.5B-Instruct-evaluation.csv", test_records)
    summary = load_summary_column(RESULTS / "result_summary.csv", "Qwen2.5-1.5B")
    rows = score_text(results.examples[prompt])
    assert len(rows) == 2224
    stored = results.stored[prompt]
    rouge1 = [historical_round(row.rouge1) for row in rows]
    rouge_l = [historical_round(row.rougeL) for row in rows]
    bleu = [row.bleu.score for row in rows]
    assert rouge1 == stored["rouge1"]
    assert rouge_l == stored["rougeL"]
    assert max(abs(a - b) for a, b in zip(bleu, stored["bleu"], strict=True)) < 1e-12
    for metric, values in (("rouge1", rouge1), ("rougeL", rouge_l), ("bleu", bleu)):
        assert abs(fmean(values) - summary[f"{prompt}_{metric}"]) <= 0.001
    # From the plan review, computed there with a separate implementation.
    pooled = {"standard_prompt": 0.039423, "cot_prompt": 0.041131, "dsp_prompt": 0.039498}
    assert corpus_bleu(rows) == pytest.approx(pooled[prompt], abs=5e-7)


def test_legacy_bertscore_failures(test_records) -> None:
    papers, total = set(), 0
    files = sorted(RESULTS.glob("*-evaluation.csv"))
    assert len(files) == 16
    for path in files:
        results = load_results(path, test_records)
        failures = [results.legacy_failures(prompt) for prompt in PROMPTS]
        assert tuple(map(len, failures)) == ZERO_TRIPLETS.get(results.model, (0, 0, 0))
        total += sum(map(len, failures))
        papers.update(*failures)
    assert (total, len(papers)) == (1846, 1169)
