from __future__ import annotations

import csv
from pathlib import Path

import pytest

from scisum.data.records import DataError, SourceRecord
from scisum.evaluation.historical import (
    PROMPTS,
    STORED_METRICS,
    historical_bert_round,
    historical_round,
    load_results,
    load_summary_column,
)

TEST = [SourceRecord(f"openreview:{k}", "t", "k", "a", f"reference {k}") for k in ("a", "b")]


def rows() -> list[dict[str, str]]:
    result = []
    for record in TEST:
        url = f"https://openreview.net/forum?id={record.id.removeprefix('openreview:')}"
        row = {"urls": url, "one_sentence_summary": record.reference}
        for prompt in PROMPTS:
            row[prompt] = f"{prompt} text"
            row |= {f"{prompt}_{metric}": "0.5" for metric in STORED_METRICS}
        result.append(row)
    return result


def write(path: Path, data: list[dict[str, str]]) -> Path:
    path = path / "M-evaluation.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, data[0])
        writer.writeheader()
        writer.writerows(data)
    return path


def test_results_follow_the_test_order(tmp_path: Path) -> None:
    results = load_results(write(tmp_path, rows()[::-1]), TEST)
    assert results.model == "M"
    assert results.ids == ("openreview:a", "openreview:b")
    assert [e.reference for e in results.examples["cot_prompt"]] == ["reference a", "reference b"]


@pytest.mark.parametrize("metric", STORED_METRICS)
def test_every_stored_column_is_required(tmp_path: Path, metric: str) -> None:
    # The Phase 0 scorer skips the comparison silently here (R4).
    data = [{k: v for k, v in row.items() if k != f"dsp_prompt_{metric}"} for row in rows()]
    with pytest.raises(DataError, match=f"missing columns: dsp_prompt_{metric}"):
        load_results(write(tmp_path, data), TEST)


@pytest.mark.parametrize("value", ["", "nan", "inf", "x"])
def test_unusable_stored_values_are_rejected(tmp_path: Path, value: str) -> None:
    data = rows()
    data[1]["cot_prompt_bleu"] = value
    with pytest.raises(DataError, match="cot_prompt_bleu of openreview:b is not a finite"):
        load_results(write(tmp_path, data), TEST)


def test_rows_must_be_the_test_rows(tmp_path: Path) -> None:
    data = rows()
    data[1]["one_sentence_summary"] = "changed"
    with pytest.raises(DataError, match="reference of openreview:b differs"):
        load_results(write(tmp_path, data), TEST)
    with pytest.raises(DataError, match="IDs are not those"):
        load_results(write(tmp_path, rows()[:1]), TEST)
    with pytest.raises(DataError, match="duplicate ID"):
        load_results(write(tmp_path, [rows()[0]] * 2), TEST)


def test_duplicate_headers_are_rejected(tmp_path: Path) -> None:
    path = write(tmp_path, rows())
    path.write_text(path.read_text().replace("dsp_prompt_bleu", "cot_prompt_bleu", 1))
    with pytest.raises(DataError, match="duplicate column headers: cot_prompt_bleu"):
        load_results(path, TEST)


def test_legacy_failures_exclude_empty_predictions(tmp_path: Path) -> None:
    data = rows()
    for row in data:
        row |= {f"cot_prompt_bert_score_{part}": "0.0" for part in ("precision", "recall", "f1")}
    data[0]["cot_prompt"] = " "
    results = load_results(write(tmp_path, data), TEST)
    assert results.legacy_failures("cot_prompt") == ["openreview:b"]
    assert results.legacy_failures("dsp_prompt") == []


def test_rouge_rounds_like_numpy_and_bertscore_like_python() -> None:
    assert (historical_round(0.0875), historical_bert_round(0.0875)) == (0.088, 0.087)


def test_summary_column(tmp_path: Path) -> None:
    keys = [f"{prompt}_{metric}" for prompt in PROMPTS for metric in STORED_METRICS]
    path = tmp_path / "s.csv"
    path.write_text(",M\n" + "".join(f"{key},0.25\n" for key in keys))
    assert load_summary_column(path, "M")["cot_prompt_bleu"] == 0.25
    path.write_text(",M\n" + "".join(f"{key},0.25\n" for key in keys[1:]))
    with pytest.raises(DataError, match=f"missing rows: {keys[0]}"):
        load_summary_column(path, "M")
    with pytest.raises(DataError, match="missing columns: N"):
        load_summary_column(path, "N")
