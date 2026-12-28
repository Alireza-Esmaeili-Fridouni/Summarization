"""Tests of the re-scoring logic on tiny synthetic data, with fake metrics."""

from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import rescore_predictions as rp

PROMPT = "standard_prompt"
REAL_BASELINE = getattr(rp, "approved_baseline", None)


class FakeBleu:
    """1.0 for an exact match, otherwise 0.123456."""

    def __init__(self) -> None:
        self.calls = 0

    def _compute(self, predictions: list[str], references: list[str]) -> dict[str, Any]:
        self.calls += 1
        return {"bleu": 1.0 if predictions == references else 0.123456}

    compute = _compute


class FakeRouge:
    """1.0 for an exact match, otherwise 0.123456 and 0.654321."""

    def __init__(self) -> None:
        self.calls = 0

    def _compute(
        self, predictions: list[str], references: list[str], **kwargs: Any
    ) -> dict[str, list[float]]:
        self.calls += 1
        same = predictions == references
        return {"rouge1": [1.0 if same else 0.123456], "rougeL": [1.0 if same else 0.654321]}

    def compute(self, predictions: list[str], references: list[str]) -> dict[str, float]:
        scores = self._compute(predictions, references)
        return {key: value[0] for key, value in scores.items()}


REFERENCES = ["a short reference", "another reference", "third one"]
PREDICTIONS = ["a short reference", "something else\nentirely", ""]
# What evaluation.py would have stored for the rows above with the fake metrics.
STORED = {
    "bleu": [1.0, 0.123456, 0.0],
    "rouge1": [1.0, 0.123, 0.0],
    "rougeL": [1.0, 0.654, 0.0],
    "words_count": [3, 2, 1],
}


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def approve(monkeypatch: pytest.MonkeyPatch, config: rp.Config) -> None:
    """Declare this synthetic config and its current files to be the approved baseline."""
    files = [config.test_data, config.summary, *config.results_dir.glob("*-evaluation.csv")]
    hashes = {path.name: rp.sha256_file(path) for path in files}
    monkeypatch.setattr(rp, "approved_baseline", lambda: (config, hashes), raising=False)


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> rp.Config:
    """A small repository layout: inputs under data/, reports under reports/."""
    results_dir = tmp_path / "data" / "results"
    results_dir.mkdir(parents=True)
    test = pd.DataFrame({"urls": ["u1", "u2", "u3"], "one_sentence_summary": REFERENCES})
    test.to_csv(tmp_path / "data" / "test.csv", index=False)

    results = test.assign(**{PROMPT: PREDICTIONS})
    for metric, values in STORED.items():
        results[f"{PROMPT}_{metric}"] = values
    results.to_csv(results_dir / "Model-evaluation.csv", index=False, lineterminator="\n")

    summary = pd.DataFrame(
        {"M": [round(mean(values), 3) for values in STORED.values()]},
        index=[f"{PROMPT}_{metric}" for metric in STORED],
    )
    summary.to_csv(results_dir / "result_summary.csv")

    source = tmp_path / "config.toml"
    source.write_text("# test\n", encoding="utf-8")
    built = rp.Config(
        source=source,
        results_dir=results_dir,
        test_data=tmp_path / "data" / "test.csv",
        summary=results_dir / "result_summary.csv",
        output_dir=tmp_path / "reports" / "run",
        acceptance_file="Model",
        tolerance=0.001,
        prompts=(PROMPT,),
        summary_columns={"Model": "M"},
        metrics={},
    )
    approve(monkeypatch, built)
    return built


def run(config: rp.Config, tmp_path: Path, **kwargs: Any) -> int:
    return rp.run(
        config,
        FakeBleu(),
        FakeRouge(),
        reports_root=tmp_path / "reports",
        repo_root=tmp_path,
        **kwargs,
    )


def run_dirs(config: rp.Config) -> list[Path]:
    return sorted((config.output_dir / "runs").glob("[!.]*"))


def newest(config: rp.Config) -> Path:
    found = run_dirs(config)
    return found[-1] if found else config.output_dir


def canonical(config: rp.Config) -> Path:
    """The last successful full run."""
    pointer = config.output_dir / "latest.json"
    if not pointer.is_file():
        return config.output_dir
    return config.output_dir / json.loads(pointer.read_text(encoding="utf-8"))["run"]


def scores(config: rp.Config) -> pd.DataFrame:
    return pd.read_csv(newest(config) / "scores.csv").set_index("metric")


def manifest(config: rp.Config) -> dict[str, Any]:
    return json.loads((newest(config) / "manifest.json").read_text(encoding="utf-8"))


def snapshot(directory: Path) -> dict[str, str]:
    return {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


# --- network -----------------------------------------------------------------


def test_network_is_blocked() -> None:
    with pytest.raises(RuntimeError, match="must not use the network"):
        socket.create_connection(("example.org", 443))


# --- reading -----------------------------------------------------------------


@pytest.mark.parametrize("value", ["nan", "NA", "None", "null", "N/A"])
def test_missing_value_lookalikes_stay_text(tmp_path: Path, value: str) -> None:
    path = tmp_path / "a.csv"
    path.write_text(f"text,n\n{value},1\n,2\n", encoding="utf-8")
    assert rp.read_text_csv(path)["text"].tolist() == [value, ""]


def test_crlf_and_lf_files_read_and_hash_the_same(tmp_path: Path) -> None:
    lf, crlf = tmp_path / "lf.csv", tmp_path / "crlf.csv"
    lf.write_bytes(b'text\n"two\nlines"\n')
    crlf.write_bytes(b'text\r\n"two\r\nlines"\r\n')
    pd.testing.assert_frame_equal(rp.read_text_csv(lf), rp.read_text_csv(crlf))
    assert rp.read_text_csv(crlf)["text"][0] == "two\nlines"
    assert rp.sha256_file(lf) == rp.sha256_file(crlf)


def test_missing_input_is_reported(tmp_path: Path) -> None:
    with pytest.raises(rp.RescoreError, match="not found"):
        rp.read_text_csv(tmp_path / "absent.csv")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda df: df.iloc[:2], "has 2 rows"),
        (lambda df: df.iloc[::-1].reset_index(drop=True), "'urls' differs"),
        (lambda df: df.assign(one_sentence_summary="x"), "'one_sentence_summary' differs"),
        (lambda df: df.drop(columns=f"{PROMPT}_bleu"), "missing columns"),
    ],
)
def test_misaligned_results_are_rejected(config: rp.Config, change: Any, message: str) -> None:
    results = rp.read_text_csv(config.results_dir / "Model-evaluation.csv")
    test = rp.read_text_csv(config.test_data)
    with pytest.raises(rp.RescoreError, match=message):
        rp.check_alignment(change(results), test, config.prompts)


# --- scoring rules -----------------------------------------------------------


@pytest.mark.parametrize(("raw", "rounded"), [(0.0875, 0.088), (0.1125, 0.112), (0.1625, 0.162)])
def test_rouge_ties_round_as_in_the_stored_results(raw: float, rounded: float) -> None:
    class Tied(FakeRouge):
        def _compute(
            self, predictions: list[str], references: list[str], **kwargs: Any
        ) -> dict[str, list[float]]:
            return {"rouge1": [raw], "rougeL": [raw]}

    assert rp.rouge_scores(Tied(), "reference", "other") == (rounded, rounded)


def test_empty_prediction_scores_zero_without_calling_the_metric() -> None:
    bleu, rouge = FakeBleu(), FakeRouge()
    assert rp.bleu_score(bleu, "reference", "") == 0.0
    assert rp.rouge_scores(rouge, "reference", "") == (0.0, 0.0)
    assert bleu.calls == rouge.calls == 0


def test_rouge_is_rounded_per_row_and_bleu_is_not() -> None:
    assert rp.rouge_scores(FakeRouge(), "reference", "other") == (0.123, 0.654)
    assert rp.bleu_score(FakeBleu(), "reference", "other") == 0.123456


@pytest.mark.parametrize(("text", "count"), [("", 1), ("a b", 2), ("a  b", 3), ("a\nb", 1)])
def test_word_count_splits_on_single_spaces(text: str, count: int) -> None:
    assert rp.word_count(text) == count


def test_public_api_check_finds_a_differing_row() -> None:
    class Drifting(FakeBleu):
        def compute(self, predictions: list[str], references: list[str]) -> dict[str, Any]:
            return {"bleu": 0.5}

    pairs = [("reference", "other"), ("reference", "")]
    assert rp.public_api_mismatches(FakeBleu(), FakeRouge(), pairs) == (1, 0)
    assert rp.public_api_mismatches(Drifting(), FakeRouge(), pairs) == (1, 1)


@pytest.mark.parametrize(
    ("rows", "size", "expected"),
    [(10, 0, []), (0, 5, []), (3, 5, [0, 1, 2]), (10, 3, [0, 3, 6])],
)
def test_sample_positions(rows: int, size: int, expected: list[int]) -> None:
    assert rp.sample_positions(rows, size) == expected


# --- full run ----------------------------------------------------------------


def test_matching_scores_pass_and_inputs_are_untouched(config: rp.Config, tmp_path: Path) -> None:
    before = snapshot(tmp_path / "data")
    assert run(config, tmp_path) == 0
    assert snapshot(tmp_path / "data") == before

    table = scores(config)
    assert set(table.loc[list(rp.TEXT_METRICS), "status"]) == {"ok"}
    assert table.loc["bleu", "rows_differing_from_stored"] == 0
    assert table.loc["bleu", "empty_outputs"] == 1


def test_manifest_records_script_hash_and_git_state(config: rp.Config, tmp_path: Path) -> None:
    run(config, tmp_path)
    data = manifest(config)
    assert data["script"]["sha256"] == rp.sha256_file(Path(rp.__file__))
    assert set(data["git"]) == {"commit", "branch", "dirty", "status", "error"}
    assert data["inputs_sha256"]["data/test.csv"] == rp.sha256_file(config.test_data)
    assert data["acceptance"]["passed"] is True
    assert str(tmp_path) not in json.dumps(data["inputs_sha256"])


def test_two_runs_write_identical_scores(config: rp.Config, tmp_path: Path) -> None:
    run(config, tmp_path)
    first = (newest(config) / "scores.csv").read_bytes()
    first_dir = newest(config)
    run(config, tmp_path)
    assert newest(config) != first_dir
    assert (newest(config) / "scores.csv").read_bytes() == first
    assert canonical(config) == newest(config)


def test_difference_beyond_tolerance_fails(config: rp.Config, tmp_path: Path) -> None:
    summary = pd.read_csv(config.summary, index_col=0)
    summary.loc[f"{PROMPT}_bleu", "M"] += 0.002
    summary.to_csv(config.summary)
    assert run(config, tmp_path) == 1
    assert scores(config).loc["bleu", "status"] == "differs"
    assert manifest(config)["acceptance"]["passed"] is False


def test_acceptance_needs_every_value_compared(config: rp.Config, tmp_path: Path) -> None:
    assert run(replace(config, summary_columns={}), tmp_path) == 1
    assert manifest(config)["acceptance"]["values_compared"] == 0


def test_stored_column_that_disagrees_is_counted(config: rp.Config, tmp_path: Path) -> None:
    path = config.results_dir / "Model-evaluation.csv"
    results = rp.read_text_csv(path)
    results.loc[1, f"{PROMPT}_rouge1"] = "0.5"
    results.to_csv(path, index=False)
    run(config, tmp_path)
    row = scores(config).loc["rouge1"]
    assert row["rows_differing_from_stored"] == 1
    assert row["status"] == "differs"


def test_empty_outputs_counted_as_zero_words(config: rp.Config, tmp_path: Path) -> None:
    run(config, tmp_path)
    table = scores(config)
    assert table.loc["words_count", "recomputed_mean"] == pytest.approx(2.0)
    assert table.loc["words_count_empty_as_zero", "recomputed_mean"] == pytest.approx(5 / 3)


# --- safety ------------------------------------------------------------------


@pytest.mark.parametrize("target", ["data/results/out", "elsewhere", "reports/../data"])
def test_output_outside_reports_is_refused(
    config: rp.Config, tmp_path: Path, target: str
) -> None:
    with pytest.raises(rp.RescoreError, match="Output must be inside"):
        run(replace(config, output_dir=tmp_path / target), tmp_path)


def test_output_inside_an_input_directory_is_refused(config: rp.Config, tmp_path: Path) -> None:
    with pytest.raises(rp.RescoreError, match="input directory"):
        rp.check_output_dir(replace(config, output_dir=config.results_dir / "out"), tmp_path)


def test_shipped_config_loads_and_points_at_the_research_files() -> None:
    config = rp.load_config(rp.DEFAULT_CONFIG)
    assert config.results_dir == rp.REPO_ROOT / "results"
    assert config.output_dir == rp.REPORTS_ROOT / "phase0"
    assert set(config.metrics) == {"bleu", "rouge"}
    assert config.acceptance_file in config.summary_columns


# --- regressions: H1, acceptance values --------------------------------------


def edit_summary(config: rp.Config, key: str, value: str) -> None:
    summary = pd.read_csv(config.summary, index_col=0, dtype=str, keep_default_na=False)
    summary.loc[key, "M"] = value
    summary.to_csv(config.summary)


@pytest.mark.parametrize("value", ["", "nan", "inf", "-inf", "abc"])
@pytest.mark.parametrize("metric", ["bleu", "rouge1", "rougeL", "words_count"])
def test_unusable_required_summary_value_is_rejected(
    config: rp.Config, tmp_path: Path, metric: str, value: str
) -> None:
    edit_summary(config, f"{PROMPT}_{metric}", value)
    with pytest.raises(rp.RescoreError, match="summary"):
        run(config, tmp_path)
    assert not run_dirs(config)


def test_absent_required_summary_row_is_rejected(config: rp.Config, tmp_path: Path) -> None:
    summary = pd.read_csv(config.summary, index_col=0).drop(index=f"{PROMPT}_rouge1")
    summary.to_csv(config.summary)
    with pytest.raises(rp.RescoreError, match="summary"):
        run(config, tmp_path)


@pytest.mark.parametrize("prompts", [(PROMPT, PROMPT, PROMPT), ()])
def test_duplicate_or_empty_prompts_are_rejected(
    config: rp.Config, tmp_path: Path, prompts: tuple[str, ...]
) -> None:
    with pytest.raises(rp.RescoreError, match="prompts"):
        run(replace(config, prompts=prompts), tmp_path)


def test_repeated_comparison_keys_are_rejected(config: rp.Config) -> None:
    record = {"file": "Model", "prompt": PROMPT, "metric": "bleu", "diff_vs_summary": 0.0}
    with pytest.raises(rp.RescoreError, match="more than once"):
        rp.acceptance([record, dict(record)], config)


@pytest.mark.parametrize("tolerance", [float("inf"), float("nan"), -0.1, 0.002])
def test_unapproved_tolerance_is_rejected(
    config: rp.Config, tmp_path: Path, tolerance: float
) -> None:
    with pytest.raises(rp.RescoreError, match="tolerance"):
        run(replace(config, tolerance=tolerance), tmp_path)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('acceptance_file = "Qwen2.5-1.5B-Instruct"', 'acceptance_file = "Qwen2.5-7B-Instruct"'),
        ('"cot_prompt", "dsp_prompt"]', '"cot_prompt", "cot_prompt"]'),
        ('"cot_prompt", "dsp_prompt"]', '"cot_prompt"]'),
        ("tolerance = 0.001", "tolerance = 0.01"),
        ("tolerance = 0.001", "tolerance = nan"),
        ('"Qwen2.5-1.5B-Instruct" = "Qwen2.5-1.5B"\n', ""),
    ],
)
def test_config_cannot_weaken_the_gate(tmp_path: Path, old: str, new: str) -> None:
    text = rp.DEFAULT_CONFIG.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "c.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(rp.RescoreError):
        rp.load_config(path)


# --- regressions: M1, stored rows --------------------------------------------


def edit_results(config: rp.Config, column: str, values: dict[int, str]) -> None:
    path = config.results_dir / "Model-evaluation.csv"
    results = rp.read_text_csv(path)
    for row, value in values.items():
        results.loc[row, f"{PROMPT}_{column}"] = value
    results.to_csv(path, index=False)


@pytest.mark.parametrize("value", ["", "nan", "inf", "abc"])
def test_unusable_stored_value_is_rejected(
    config: rp.Config, tmp_path: Path, value: str
) -> None:
    edit_results(config, "bleu", {1: value})
    with pytest.raises(rp.RescoreError, match="standard_prompt_bleu"):
        run(config, tmp_path)


def test_cancelling_row_differences_are_not_ok(config: rp.Config, tmp_path: Path) -> None:
    edit_results(config, "bleu", {0: "0.9", 1: "0.223456"})
    assert run(config, tmp_path) == 0  # the gate is still on means
    row = scores(config).loc["bleu"]
    assert row["rows_differing_from_stored"] == 2
    assert row["status"] == "differs"


def test_absent_optional_summary_field_is_not_compared(
    config: rp.Config, tmp_path: Path
) -> None:
    edit_results(config, "sentences_count", {0: "1", 1: "1", 2: "0"})
    assert run(config, tmp_path) == 0
    assert scores(config).loc["sentences_count", "status"] == "not_compared"


# --- regressions: H3, output collisions --------------------------------------


@pytest.mark.parametrize("name", ["scores.csv", "latest.json", "runs/x/scores.csv"])
def test_input_inside_the_output_tree_is_refused(
    config: rp.Config, tmp_path: Path, name: str
) -> None:
    target = config.output_dir / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(config.summary.read_bytes())
    before = target.read_bytes()
    with pytest.raises(rp.RescoreError, match="input"):
        run(replace(config, summary=target), tmp_path)
    assert target.read_bytes() == before


def test_hard_linked_pointer_is_refused(config: rp.Config, tmp_path: Path) -> None:
    config.output_dir.mkdir(parents=True)
    os.link(config.summary, config.output_dir / "latest.json")
    before = config.summary.read_bytes()
    with pytest.raises(rp.RescoreError, match="latest.json"):
        run(config, tmp_path)
    assert config.summary.read_bytes() == before


def test_unrelated_latest_json_is_not_overwritten(config: rp.Config, tmp_path: Path) -> None:
    config.output_dir.mkdir(parents=True)
    (config.output_dir / "latest.json").write_text('{"mine": 1}', encoding="utf-8")
    with pytest.raises(rp.RescoreError, match="latest.json"):
        run(config, tmp_path)
    assert (config.output_dir / "latest.json").read_text(encoding="utf-8") == '{"mine": 1}'


# --- regressions: M2, the canonical report -----------------------------------


def state(config: rp.Config) -> tuple[Path, dict[str, str]]:
    return canonical(config), snapshot(canonical(config))


def test_subset_run_keeps_the_canonical_report(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = config.results_dir / "Model-evaluation.csv"
    (config.results_dir / "Other-evaluation.csv").write_bytes(source.read_bytes())
    approve(monkeypatch, config)
    run(config, tmp_path)
    before = state(config)
    assert run(config, tmp_path, files=["Model"]) == 0
    assert state(config) == before
    assert manifest(config)["scope"] == "subset"


def test_failed_run_keeps_the_canonical_report(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(config, tmp_path)
    before = state(config)
    edit_summary(config, f"{PROMPT}_bleu", "0.9")
    approve(monkeypatch, config)
    assert run(config, tmp_path) == 1
    assert state(config) == before


@pytest.mark.parametrize("step", ["git_state", "os.replace"])
def test_interrupted_run_keeps_the_canonical_report(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    run(config, tmp_path)
    before = state(config)

    def interrupted(*args: Any, **kwargs: Any) -> None:
        raise KeyboardInterrupt

    owner, attribute = (rp, step) if step == "git_state" else (os, "replace")
    monkeypatch.setattr(owner, attribute, interrupted)
    edit_summary(config, f"{PROMPT}_bleu", "0.3747")  # passes, but writes other bytes
    approve(monkeypatch, config)
    with pytest.raises(KeyboardInterrupt):
        run(config, tmp_path)
    assert state(config) == before
    assert not list(config.output_dir.rglob("*.tmp"))
    assert not list((config.output_dir / "runs").glob(".staging-*"))


# --- regressions: M3, provenance ---------------------------------------------


def test_manifest_hashes_the_bytes_that_were_parsed(
    config: rp.Config, tmp_path: Path
) -> None:
    parsed = rp.sha256_file(config.test_data)

    class Editing(FakeBleu):
        def _compute(self, predictions: list[str], references: list[str]) -> dict[str, Any]:
            config.test_data.write_text("edited\n", encoding="utf-8")
            return super()._compute(predictions, references)

    rp.run(config, Editing(), FakeRouge(), reports_root=tmp_path / "reports", repo_root=tmp_path)
    assert manifest(config)["inputs_sha256"]["data/test.csv"] == parsed


def test_manifest_records_effective_settings(config: rp.Config, tmp_path: Path) -> None:
    run(config, tmp_path, sample_size=12)
    data = manifest(config)
    assert data["scope"] == "full"
    assert data["settings"]["sample_size"] == 12
    assert data["settings"]["tolerance"] == 0.001
    assert data["settings"]["files"] == ["Model"]
    assert data["settings"]["summary"] == "data/results/result_summary.csv"


def test_path_outside_the_repository_is_anonymised(tmp_path: Path) -> None:
    shown = rp.relative(tmp_path / "secret-user" / "a.csv", tmp_path / "repo")
    assert shown.startswith("external/") and shown.endswith("/a.csv")
    assert "secret-user" not in shown


@pytest.mark.skipif(os.name != "nt", reason="drive letters are a Windows concept")
def test_path_on_another_drive_does_not_raise() -> None:
    assert rp.relative(Path("Z:/x/a.csv"), rp.REPO_ROOT).startswith("external/")


def test_git_failure_is_recorded_without_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise subprocess.CalledProcessError(
            128, "git", stderr="fatal: detected dubious ownership in repository at 'C:/Users/me/x'"
        )

    monkeypatch.setattr(rp.subprocess, "run", fail)
    result = rp.git_state(tmp_path)
    assert result["commit"] is None
    assert "dubious ownership" in result["error"]
    assert "Users" not in result["error"]


# --- regressions: M4, exit codes and invalid input ---------------------------


@pytest.mark.parametrize(
    "content", [None, "not = [toml", "[paths]\n", "paths = 1\nscoring = 2\n"]
)
def test_bad_config_exits_2(
    tmp_path: Path, content: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "c.toml"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    assert rp.main(["--config", str(path)]) == 2
    assert "Error" in capsys.readouterr().err


def test_unexpected_failure_exits_2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rp, "load_config", lambda path: 1 / 0)
    assert rp.main([]) == 2


def test_missing_dependency_exits_2() -> None:
    script = Path(rp.__file__)
    done = subprocess.run([sys.executable, "-S", str(script)], capture_output=True)
    assert done.returncode == 2, done.stderr


@pytest.mark.parametrize(
    "content",
    ["", "urls\nu1\n", "urls,one_sentence_summary\nu1,\n", "urls,one_sentence_summary\nu1,  \n"],
)
def test_bad_test_data_is_rejected(config: rp.Config, tmp_path: Path, content: str) -> None:
    config.test_data.write_text(content, encoding="utf-8")
    with pytest.raises(rp.RescoreError, match="test data"):
        run(config, tmp_path)


def test_duplicate_summary_row_is_rejected(config: rp.Config, tmp_path: Path) -> None:
    text = config.summary.read_text(encoding="utf-8")
    config.summary.write_text(text + f"{PROMPT}_bleu,0.1\n", encoding="utf-8")
    with pytest.raises(rp.RescoreError, match="summary"):
        run(config, tmp_path)


def test_whitespace_only_prediction_scores_zero_and_keeps_word_count() -> None:
    bleu, rouge = FakeBleu(), FakeRouge()
    assert rp.bleu_score(bleu, "reference", "  \n ") == 0.0
    assert rp.rouge_scores(rouge, "reference", " ") == (0.0, 0.0)
    assert bleu.calls == rouge.calls == 0
    assert rp.word_count("  ") == 3


# --- regressions: M2, only the approved baseline is canonical ----------------


def copy_to(path: Path, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / path.name
    target.write_bytes(path.read_bytes())
    return target


def other_source(config: rp.Config, root: Path) -> rp.Config:
    return replace(config, source=copy_to(config.source, root / "custom"))


def other_mapping(config: rp.Config, root: Path) -> rp.Config:
    return replace(config, summary_columns={**config.summary_columns, "Absent": "M"})


def other_results_dir(config: rp.Config, root: Path) -> rp.Config:
    for path in config.results_dir.glob("*-evaluation.csv"):
        copy_to(path, root / "custom")
    return replace(config, results_dir=root / "custom")


def other_test_data(config: rp.Config, root: Path) -> rp.Config:
    return replace(config, test_data=copy_to(config.test_data, root / "custom"))


def other_summary(config: rp.Config, root: Path) -> rp.Config:
    return replace(config, summary=copy_to(config.summary, root / "custom"))


def other_tolerance(config: rp.Config, root: Path) -> rp.Config:
    return replace(config, tolerance=0.0009)


def other_metrics(config: rp.Config, root: Path) -> rp.Config:
    return replace(config, metrics={"bleu": rp.MetricPin("a" * 40, {})})


@pytest.mark.parametrize(
    "customise",
    [
        other_source,
        other_mapping,
        other_results_dir,
        other_test_data,
        other_summary,
        other_tolerance,
        other_metrics,
    ],
)
def test_custom_configuration_keeps_the_canonical_report(
    config: rp.Config, tmp_path: Path, customise: Any
) -> None:
    run(config, tmp_path)
    before = state(config)
    assert run(customise(config, tmp_path), tmp_path) == 0
    assert state(config) == before
    assert manifest(config)["scope"] == "custom"


def edited_input(config: rp.Config) -> None:
    edit_summary(config, f"{PROMPT}_bleu", "0.3747")


def extra_model(config: rp.Config) -> None:
    source = config.results_dir / "Model-evaluation.csv"
    copy_to(source, config.results_dir / "tmp").replace(
        config.results_dir / "Other-evaluation.csv"
    )


@pytest.mark.parametrize("change", [edited_input, extra_model])
def test_changed_inputs_or_coverage_keep_the_canonical_report(
    config: rp.Config, tmp_path: Path, change: Any
) -> None:
    run(config, tmp_path)
    before = state(config)
    change(config)
    assert run(config, tmp_path) == 0
    assert state(config) == before
    assert manifest(config)["scope"] == "custom"


def test_shorter_mapping_and_fewer_models_keep_the_canonical_report(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = config.results_dir / "Model-evaluation.csv"
    (config.results_dir / "Other-evaluation.csv").write_bytes(source.read_bytes())
    both = replace(config, summary_columns={"Model": "M", "Other": "M"})
    approve(monkeypatch, both)
    run(both, tmp_path)
    before = state(both)
    smaller = copy_to(source, tmp_path / "custom").parent
    assert run(replace(config, results_dir=smaller), tmp_path) == 0
    assert state(both) == before


def test_smaller_spot_check_keeps_the_canonical_report(
    config: rp.Config, tmp_path: Path
) -> None:
    run(config, tmp_path)
    before = state(config)
    assert run(config, tmp_path, sample_size=1) == 0
    assert state(config) == before


def test_other_output_directory_gets_no_pointer(config: rp.Config, tmp_path: Path) -> None:
    other = replace(config, output_dir=tmp_path / "reports" / "elsewhere")
    assert run(other, tmp_path) == 0
    assert not (other.output_dir / "latest.json").exists()


def test_unapproved_config_creates_no_pointer(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rp, "approved_baseline", REAL_BASELINE, raising=False)
    assert run(config, tmp_path) == 0
    assert not (config.output_dir / "latest.json").exists()


def test_approved_baseline_matches_the_shipped_config_and_research_files() -> None:
    baseline = rp.approved_baseline()
    assert baseline is not None, "configs/phase0.toml changed without approving it"
    config, hashes = baseline
    results = sorted(config.results_dir.glob("*-evaluation.csv"))
    files = [config.test_data, config.summary, *results]
    assert len(results) == 16
    assert {path.name: rp.sha256_file(path) for path in files} == dict(hashes)


# --- regressions: R1, duplicate summary model headers ------------------------


def add_summary_column(config: rp.Config, header: str, value: str, before: str = "") -> None:
    """Append one raw CSV column to the summary, without pandas renaming anything."""
    head, *rows = config.summary.read_text(encoding="utf-8").splitlines()
    lines = [f"{head},{header}", *(f"{row},{value}" for row in rows)]
    config.summary.write_text(before + "\n".join(lines) + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    ("header", "value", "before"),
    [("M", "0.9", ""), ('"M"', "0.9", ""), ("M", "0.9", "\n"), ("M", "0.375", "")],
    ids=["conflicting", "quoted", "blank first line", "same values"],
)
def test_duplicate_summary_model_header_is_rejected(
    config: rp.Config,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    header: str,
    value: str,
    before: str,
) -> None:
    run(config, tmp_path)
    kept = state(config)
    add_summary_column(config, header, value, before)
    approve(monkeypatch, config)  # even an approved file must not be ambiguous
    with pytest.raises(rp.RescoreError, match="duplicate column.*'M'"):
        run(config, tmp_path)
    assert state(config) == kept
    assert len(run_dirs(config)) == 1


def test_model_names_that_only_look_renamed_are_accepted(
    config: rp.Config, tmp_path: Path
) -> None:
    add_summary_column(config, "M.1", "0.9")
    assert run(config, tmp_path) == 0


# --- regressions: R2a, the publication commit point --------------------------


def assert_complete_pointer(output: Path) -> None:
    pointer = json.loads((output / "latest.json").read_text(encoding="utf-8"))
    target = output / pointer["run"]
    assert rp.sha256_file(target / "manifest.json") == pointer["manifest_sha256"]
    assert rp.sha256_file(target / "scores.csv") == pointer["scores_sha256"]


def fail_the_result_message(monkeypatch: pytest.MonkeyPatch, error: BaseException) -> None:
    real = print

    def failing(*args: Any, **kwargs: Any) -> None:
        if args and "Acceptance" in str(args[0]):
            raise error
        real(*args, **kwargs)

    monkeypatch.setattr("builtins.print", failing)


@pytest.mark.parametrize(
    "error", [BrokenPipeError(), ValueError("closed file"), KeyboardInterrupt()],
    ids=["broken pipe", "closed stream", "interrupt"],
)
def test_output_failure_after_commit_is_not_a_failed_run(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    fail_the_result_message(monkeypatch, error)
    try:
        code = run(config, tmp_path)
    except KeyboardInterrupt:  # would otherwise abort the whole pytest session
        pytest.fail("the interrupt escaped after the commit")
    assert code == 0
    assert canonical(config) == newest(config)
    assert_complete_pointer(config.output_dir)


def test_cleanup_failure_after_commit_is_not_a_failed_run(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Path.unlink

    def failing(path: Path, missing_ok: bool = False) -> None:
        if path.name.startswith(".latest-"):
            raise PermissionError("locked")
        real(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", failing)
    assert run(config, tmp_path) == 0
    assert_complete_pointer(config.output_dir)


def test_failed_pointer_replace_keeps_the_previous_pointer(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(config, tmp_path)
    before = (config.output_dir / "latest.json").read_bytes()

    def failing(*args: Any) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr(os, "replace", failing)
    with pytest.raises(rp.RescoreError, match="Could not write"):
        run(config, tmp_path)
    assert (config.output_dir / "latest.json").read_bytes() == before
    assert_complete_pointer(config.output_dir)


# --- regressions: R2b, explicit path overrides -------------------------------


def cli_on_fixture(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> int:
    """main() with the synthetic fixture standing in for the shipped baseline."""
    monkeypatch.setattr(rp, "DEFAULT_CONFIG", config.source)
    monkeypatch.setattr(rp, "REPORTS_ROOT", tmp_path / "reports")
    monkeypatch.setattr(rp, "REPO_ROOT", tmp_path)
    fakes = {"bleu": FakeBleu(), "rouge": FakeRouge()}
    monkeypatch.setattr(rp.metric_code, "load_metric", lambda name, pin: fakes[name])
    pins = {name: rp.MetricPin("a" * 40, {}) for name in fakes}
    monkeypatch.setattr(rp, "load_config", lambda path: replace(config, metrics=pins))
    approve(monkeypatch, replace(config, metrics=pins))
    return rp.main(argv)


def test_run_without_path_overrides_is_canonical(
    config: rp.Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert cli_on_fixture(config, tmp_path, monkeypatch, ["--sample-size", "10"]) == 0
    assert manifest(config)["scope"] == "full"
    assert_complete_pointer(config.output_dir)


@pytest.mark.parametrize(
    ("flag", "field"),
    [
        ("--config", "source"),
        ("--results-dir", "results_dir"),
        ("--test-data", "test_data"),
        ("--summary", "summary"),
        ("--output-dir", "output_dir"),
        ("--output", "output_dir"),  # argparse accepts the abbreviation
    ],
)
def test_explicit_default_path_is_not_canonical(
    config: rp.Config,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    flag: str,
    field: str,
) -> None:
    argv = [flag, str(getattr(config, field))]
    assert cli_on_fixture(config, tmp_path, monkeypatch, argv) == 0
    assert manifest(config)["scope"] == "custom"
    assert not (config.output_dir / "latest.json").exists()


# --- regressions: R3, dependency initialization ------------------------------


@pytest.mark.parametrize("error", ["ValueError", "RuntimeError", "OSError"])
def test_broken_dependency_exits_2(tmp_path: Path, error: str) -> None:
    for name in ("rescore_predictions.py", "metric_code.py"):
        (tmp_path / name).write_bytes((Path(rp.__file__).parent / name).read_bytes())
    (tmp_path / "pandas.py").write_text(f"raise {error}('simulated init failure')\n")
    done = subprocess.run(
        [sys.executable, "-B", str(tmp_path / "rescore_predictions.py")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 2, done.stderr
    assert "Traceback" in done.stderr
    assert f"{error}: simulated init failure" in done.stderr.splitlines()[-1]
