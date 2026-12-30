"""The verification command from start to end, with a fake scorer."""

from __future__ import annotations

import csv
import dataclasses
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import verify_bertscore as command
from fakes import FakeScorer

from scisum.evaluation import bertscore_check as check
from scisum.evaluation.bertscore import BertScores, BertStatus, limit_tokenizer, score_bert
from scisum.evaluation.historical import (
    BERT_METRICS,
    PROMPTS,
    HistoricalResults,
    historical_bert_round,
    load_results,
    load_summary_column,
)
from scisum.evaluation.metrics import Example, MetricError

COMMIT = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def scorer() -> FakeScorer:
    fake = FakeScorer()
    limit_tokenizer(fake)
    return fake


def history(
    scorer: FakeScorer, texts: list[str], failed: tuple[int, ...] = ()
) -> HistoricalResults:
    """Stored values that agree with the fake scorer, except zeros at ``failed``."""
    examples = [Example(f"id{i}", text, "a b c d e f g") for i, text in enumerate(texts)]
    rows = score_bert(examples, scorer)
    columns = {}
    for position, metric in enumerate(BERT_METRICS):
        values = [(row.precision, row.recall, row.f1)[position] for row in rows]
        columns[metric] = [
            0.0 if i in failed else historical_bert_round(value) for i, value in enumerate(values)
        ]
    return HistoricalResults(
        "M",
        tuple(e.id for e in examples),
        dict.fromkeys(PROMPTS, examples),
        dict.fromkeys(PROMPTS, columns),
    )


def scored(results: HistoricalResults, scorer: FakeScorer) -> dict:
    return {prompt: score_bert(results.examples[prompt], scorer) for prompt in PROMPTS}


def test_means_must_match_the_summary(scorer: FakeScorer) -> None:
    results = history(scorer, ["a b", "a b c x", "c d e"])
    rows = scored(results, scorer)
    summary = {
        f"{prompt}_{metric}": round(sum(results.stored[prompt][metric]) / 3, 3)
        for prompt in PROMPTS
        for metric in BERT_METRICS
    }
    report = check.check_means(results, rows, summary)
    assert report["passed"]
    assert sum(len(metrics) for metrics in report["prompts"].values()) == 9
    summary["dsp_prompt_bert_score_recall"] += 0.0025
    report = check.check_means(results, rows, summary)
    assert not report["passed"]
    failed = report["prompts"]["dsp_prompt"]["bert_score_recall"]
    assert (failed["passed"], failed["max_row_difference"]) == (False, 0)
    assert not check.check_means(results, {"cot_prompt": rows["cot_prompt"]}, summary)["passed"]


ROWS = 2224
TARGETS = [(prompt, metric) for prompt in PROMPTS for metric in BERT_METRICS]


@pytest.fixture(scope="module")
def summary() -> dict[str, float]:
    path = command.REPOSITORY / "results" / "result_summary.csv"
    return load_summary_column(path, check.MEAN_COLUMN)


def column(total: int) -> list[float]:
    """Varied three-decimal row scores that add up to exactly ``total`` thousandths."""
    base, extra = divmod(total, ROWS)
    steps = [base + (i < extra) + (100 if i % 2 else -100) for i in range(ROWS)]
    assert sum(steps) == total
    return [step / 1000 for step in steps]


def means_report(summary: dict[str, float], prompt: str, metric: str, total: int) -> dict:
    """``check_means`` with every mean exactly on its target, except for the named one."""
    examples = [Example(f"id{i}", "a", "a") for i in range(ROWS)]
    scores, stored = {}, {}
    for p in PROMPTS:
        totals = {m: round(summary[f"{p}_{m}"] * 1000) * ROWS for m in BERT_METRICS}
        stored[p] = {m: column(value) for m, value in totals.items()}
        if p == prompt:
            totals[metric] = total
        columns = [column(value) for value in totals.values()]
        scores[p] = [
            BertScores(example.id, BertStatus.SCORED, *values, 3, 3, False, False)
            for example, values in zip(examples, zip(*columns, strict=True), strict=True)
        ]
    ids = tuple(example.id for example in examples)
    results = HistoricalResults("M", ids, dict.fromkeys(PROMPTS, examples), stored)
    return check.check_means(results, scores, summary)


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize(("prompt", "metric"), TARGETS)
def test_mean_tolerance_is_exact(
    summary: dict[str, float], prompt: str, metric: str, side: int
) -> None:
    target = round(summary[f"{prompt}_{metric}"] * 1000)
    boundary = (target + side) * ROWS
    # One row, one thousandth further out: the next mean that rounded rows can have.
    for total, accepted in ((boundary, True), (boundary + side, False)):
        report = means_report(summary, prompt, metric, total)
        failed = [(p, m) for p, m in TARGETS if not report["prompts"][p][m]["passed"]]
        assert failed == ([] if accepted else [(prompt, metric)])
        assert report["passed"] is accepted
        difference = report["prompts"][prompt][metric]["summary_difference"]
        assert difference == pytest.approx((total / ROWS - target) / 1000, abs=1e-12)


def test_float_noise_does_not_reject_the_reviewed_case(summary: dict[str, float]) -> None:
    prompt, metric = "standard_prompt", "bert_score_precision"
    assert summary[f"{prompt}_{metric}"] == 0.634
    report = means_report(summary, prompt, metric, 635 * ROWS)
    values = report["prompts"][prompt][metric]
    assert (values["rescored_mean"], values["summary_value"]) == (0.635, 0.634)
    # Still reported as computed. Compared as a float, it was more than 0.001.
    assert values["summary_difference"] == 0.0010000000000000009
    assert values["passed"] and report["passed"]


def test_row_differences_reveal_cancellation(scorer: FakeScorer) -> None:
    results = history(scorer, ["a b c", "a b c"])
    rows = score_bert(results.examples["cot_prompt"], scorer)
    rows = [
        dataclasses.replace(rows[0], recall=rows[0].recall + 0.02),
        dataclasses.replace(rows[1], recall=rows[1].recall - 0.02),
    ]
    recall = check.compare(rows, results.bert_triplets("cot_prompt"))["bert_score_recall"]
    assert abs(recall["mean_difference"]) <= 0.001
    assert recall["max_row_difference"] == pytest.approx(0.02, abs=1e-3)
    assert recall["rows_differing_by_more_than"]["0.01"] == 2


def test_legacy_zeros_are_not_parity_targets(scorer: FakeScorer, monkeypatch) -> None:
    monkeypatch.setattr(check, "LEGACY_IN_LIMIT", 2)
    monkeypatch.setattr(check, "LEGACY_OVER_LIMIT", 1)
    texts = ["a b", "a " * 600, "a b c x"]
    results = history(scorer, texts, failed=(1,))
    rows = score_bert(results.examples[check.LEGACY_PROMPT], scorer)
    report = check.check_legacy(results, rows)
    assert report["passed"]
    assert report["in_limit"]["rows"] == 2
    assert report["over_limit"]["new_prefix_based_means"]["bert_score_precision"] == 1.0

    # A stored score on a long row, or a zero on a short one, contradicts the explanation.
    for failed in ((), (0, 1)):
        other = history(scorer, texts, failed=failed)
        assert not check.check_legacy(other, rows)["passed"]
    monkeypatch.setattr(check, "LEGACY_OVER_LIMIT", 2)
    assert not check.check_legacy(results, rows)["passed"]


@pytest.fixture
def legacy(scorer: FakeScorer, monkeypatch):
    """Two in-limit rows and one long legacy zero, and a way to shift single scores."""
    monkeypatch.setattr(check, "LEGACY_IN_LIMIT", 2)
    monkeypatch.setattr(check, "LEGACY_OVER_LIMIT", 1)
    results = history(scorer, ["a b c x", "a " * 600, "a b c x"], failed=(1,))
    rows = score_bert(results.examples[check.LEGACY_PROMPT], scorer)
    stored = results.bert_triplets(check.LEGACY_PROMPT)
    fields = ("precision", "recall", "f1")
    # Start from exactly the stored values, so that a shift is the whole difference.
    for i in (0, 2):
        rows[i] = dataclasses.replace(rows[i], **dict(zip(fields, stored[i], strict=True)))

    def shifted(shifts: dict[tuple[int, str], float]) -> dict:
        changed = list(rows)
        for (i, field), shift in shifts.items():
            value = getattr(changed[i], field) + shift
            changed[i] = dataclasses.replace(changed[i], **{field: value})
        return check.check_legacy(results, changed)

    return shifted


def test_cancelling_row_errors_fail(legacy) -> None:
    assert legacy({})["passed"]
    report = legacy({(0, "recall"): 0.02, (2, "recall"): -0.02})
    recall = report["in_limit"]["parity"]["bert_score_recall"]
    assert abs(recall["mean_difference"]) <= 1e-9  # the old criterion saw nothing
    assert not report["passed"]
    assert (recall["passed"], recall["mismatches"]) == (False, 2)
    assert recall["max_row_difference"] == 0.02
    in_limit = report["in_limit"]
    assert (in_limit["mismatching_values"], in_limit["mismatching_rows"]) == (2, 2)
    assert in_limit["mismatches"][0] == {
        "id": "id0",
        "metric": "bert_score_recall",
        "stored": 0.429,
        "new": 0.449,
        "new_unrounded": pytest.approx(0.449),
        "difference": 0.02,
    }


@pytest.mark.parametrize("field", ["precision", "recall", "f1"])
def test_one_bad_value_in_any_metric_fails(legacy, field: str) -> None:
    report = legacy({(2, field): 0.002})
    assert not report["passed"]
    passed = {name: values["passed"] for name, values in report["in_limit"]["parity"].items()}
    assert passed == {name: name != f"bert_score_{field}" for name in BERT_METRICS}


@pytest.mark.parametrize(
    ("shift", "passed"),
    # Rounded first: 0.0014 becomes a difference of 0.001, and 0.0016 one of 0.002.
    [(0.0004, True), (0.001, True), (0.0014, True), (0.0016, False), (0.002, False)],
)
def test_row_tolerance_boundary(legacy, shift: float, passed: bool) -> None:
    for sign in (1, -1):
        assert legacy({(0, "precision"): sign * shift})["passed"] is passed


def test_tolerance_ignores_float_noise_at_every_step(scorer: FakeScorer) -> None:
    (row,) = score_bert([Example("a", "x", "x")], scorer)
    for step in range(1000):
        stored = [(step / 1000,) * 3]
        for shift, count in ((1, 0), (2, 3)):
            new = dataclasses.replace(row, **dict.fromkeys(["precision", "recall", "f1"], 0.0))
            value = (step + shift) / 1000
            new = dataclasses.replace(new, precision=value, recall=value, f1=value)
            assert len(check.row_mismatches([new], stored)) == count


def test_comparison_uses_python_rounding(scorer: FakeScorer) -> None:
    (row,) = score_bert([Example("a", "x", "x")], scorer)
    row = dataclasses.replace(row, precision=0.0875)  # 0.087 in Python, 0.088 in NumPy
    stored = [(0.087, 1.0, 1.0)]
    assert check.compare([row], stored)["bert_score_precision"]["max_row_difference"] == 0
    assert check.row_mismatches([row], [(0.086, 1.0, 1.0)]) == []
    assert len(check.row_mismatches([row], [(0.089, 1.0, 1.0)])) == 1


def test_checks_reject_foreign_and_non_finite_rows(scorer: FakeScorer, monkeypatch) -> None:
    results = history(scorer, ["a b", "a b c"])
    rows = score_bert(results.examples[check.LEGACY_PROMPT], scorer)
    broken = [rows[0], dataclasses.replace(rows[1], f1=float("nan"))]
    for bad, message in ((rows[::-1], "not those of"), (broken, "non-finite.*id1")):
        with pytest.raises(MetricError, match=message):
            check.check_legacy(results, bad)
        with pytest.raises(MetricError, match=message):
            check.check_means(results, {"cot_prompt": bad}, {})


def test_smoke_check_detects_a_wrong_layer(scorer: FakeScorer) -> None:
    checks = check.smoke_check(scorer)["checks"]
    # A word-overlap fake cannot satisfy the one check that needs meaning.
    assert {name for name, passed in checks.items() if not passed} <= {"related_beats_unrelated"}
    wrong = FakeScorer(layers=12)
    limit_tokenizer(wrong)
    assert not check.smoke_check(wrong)["checks"]["layers"]


CPU = ["--device", "cpu"]


def load(device: str) -> FakeScorer:
    fake = FakeScorer()
    limit_tokenizer(fake)
    return fake


def test_command_stops_after_a_failed_smoke_check(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(command.check, "smoke_check", lambda _: {"passed": False, "checks": {}})
    out = tmp_path / "run"
    assert command.main([*CPU, "--output-dir", str(out)], load=load) == 1
    report = json.loads((out / "report.json").read_bytes())
    assert (report["passed"], report["complete"]) == (False, False)
    assert "historical_means" not in report
    assert not (out / "rows.csv").exists()


def test_command_reports_a_failed_comparison(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(command.check, "smoke_check", lambda _: {"passed": True, "checks": {}})
    out = tmp_path / "run"
    # Word overlap is not BERTScore.
    assert command.main([*CPU, "--output-dir", str(out)], load=load) == 1
    report = json.loads((out / "report.json").read_bytes())
    assert (report["passed"], report["complete"]) == (False, True)
    environment = report["environment"]
    assert environment["model_revision"].startswith("24f92d32")
    assert (environment["dtype"], environment["tokenizer_max_length"]) == ("fake.float32", 512)
    assert len(report["input_sha256"]) == 4
    with (out / "rows.csv").open(encoding="utf-8", newline="") as handle:
        assert sum(1 for _ in csv.DictReader(handle)) == 4 * 2224
    with pytest.raises(SystemExit):
        command.main([*CPU, "--output-dir", str(out)], load=load)


class StoredScorer(FakeScorer):
    """Returns the stored research scores. Legacy zeros get 600 tokens and a real score."""

    def __init__(self) -> None:
        super().__init__()
        test = command.parse_source(
            command.canonical_bytes(command.REPOSITORY / "dataset" / command.TEST_CSV), "test"
        )
        self.known, long = {}, set()
        for model in (check.MEAN_MODEL, check.LEGACY_MODEL):
            path = command.REPOSITORY / "results" / f"{model}-evaluation.csv"
            results = load_results(path, test)
            for prompt in PROMPTS if model == check.MEAN_MODEL else [check.LEGACY_PROMPT]:
                failed = set(results.legacy_failures(prompt))
                for item, scores in zip(
                    results.examples[prompt], results.bert_triplets(prompt), strict=True
                ):
                    if item.id in failed:
                        long.add(item.prediction.strip())
                        scores = (0.5, 0.5, 0.5)
                    self.known[item.prediction, item.reference] = scores
                if model == check.LEGACY_MODEL:
                    self.legacy = [e for e in results.examples[prompt] if e.id not in failed]
        self._tokenizer.encode = lambda text, **_: [0] * (600 if text in long else 40)
        limit_tokenizer(self)

    def one(self, candidate: str, reference: str) -> tuple[float, float, float]:
        return self.known[candidate, reference]


def test_command_accepts_the_stored_scores_and_reports_cancelling_errors(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(command.check, "smoke_check", lambda _: {"passed": True, "checks": {}})
    scorer = StoredScorer()
    good, bad = tmp_path / "good", tmp_path / "bad"
    assert command.main([*CPU, "--output-dir", str(good)], load=lambda device: scorer) == 0
    report = json.loads((good / "report.json").read_bytes())
    assert (report["passed"], report["complete"]) == (True, True)
    assert report["legacy_zeros"]["in_limit"]["rows"] == 1784
    assert report["legacy_zeros"]["over_limit"]["rows"] == 440

    first, second = scorer.legacy[:2]
    for item, shift in ((first, 0.02), (second, -0.02)):
        p, r, f = scorer.known[item.prediction, item.reference]
        scorer.known[item.prediction, item.reference] = (p, r + shift, f)
    assert command.main([*CPU, "--output-dir", str(bad)], load=lambda device: scorer) == 1
    assert "2 values in 2 rows differ by more than 0.001" in capsys.readouterr().out
    report = json.loads((bad / "report.json").read_bytes())
    assert report["historical_means"]["passed"]
    in_limit = report["legacy_zeros"]["in_limit"]
    assert abs(in_limit["parity"]["bert_score_recall"]["mean_difference"]) < 1e-9
    assert [(item["id"], item["difference"]) for item in in_limit["mismatches"]] == [
        (first.id, 0.02),
        (second.id, 0.02),
    ]
    with (bad / "rows.csv").open(encoding="utf-8", newline="") as handle:
        assert sum(1 for _ in csv.DictReader(handle)) == 4 * 2224


def test_scores_survive_a_crash_in_the_checks(tmp_path: Path, monkeypatch, capsys) -> None:
    def broken(*_: object) -> None:
        raise KeyError("boom")

    monkeypatch.setattr(command.check, "smoke_check", lambda _: {"passed": True, "checks": {}})
    monkeypatch.setattr(command.check, "check_means", broken)
    out = tmp_path / "run"
    assert command.main([*CPU, "--output-dir", str(out)], load=load) == 2
    assert "boom" in capsys.readouterr().err
    assert (out / "rows.csv").exists()


@pytest.mark.parametrize("error", [ImportError("No module named 'bert_score'"), ValueError("bin")])
def test_a_model_that_cannot_be_loaded_is_not_a_failed_check(
    tmp_path: Path, capsys, error: Exception
) -> None:
    def broken(device: str) -> None:
        raise error

    assert command.main([*CPU, "--output-dir", str(tmp_path / "run")], load=broken) == 2
    assert str(error) in capsys.readouterr().err
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize("size", ["0", "-1", "1.5", "x", ""])
def test_command_needs_a_positive_batch_size(tmp_path: Path, capsys, size: str) -> None:
    with pytest.raises(SystemExit) as caught:
        command.main([*CPU, f"--batch-size={size}", "--output-dir", str(tmp_path / "x")], load=load)
    assert caught.value.code == 2
    assert "must be a positive integer" in capsys.readouterr().err


@pytest.mark.parametrize("available", [False, True])
def test_command_never_falls_back_to_the_cpu(
    tmp_path: Path, monkeypatch, capsys, available: bool
) -> None:
    cuda = SimpleNamespace(is_available=lambda: available)
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=cuda))
    devices = []

    def on_cpu(device: str) -> FakeScorer:
        devices.append(device)
        return load(device)

    assert command.main(["--output-dir", str(tmp_path / "run")], load=on_cpu) == 2
    message = "The model is on cpu, not on cuda" if available else "No CUDA GPU is available"
    assert message in capsys.readouterr().err
    assert devices == (["cuda"] if available else [])


@pytest.mark.parametrize(
    ("head", "modified", "message"),
    [
        ("f" * 40, "", "not at the expected commit"),
        (None, "", "not at the expected commit"),
        (COMMIT, "M x.py", "modified or untracked files"),
        (COMMIT, "?? x.py", "modified or untracked files"),
        (COMMIT, None, "or cannot be checked"),
    ],
)
def test_command_needs_the_expected_clean_commit(
    tmp_path: Path, monkeypatch, capsys, head: str | None, modified: str | None, message: str
) -> None:
    monkeypatch.setattr(command, "git", lambda *a: head if a[0] == "rev-parse" else modified)
    arguments = [*CPU, "--expected-commit", COMMIT, "--output-dir", str(tmp_path / "run")]
    assert command.main(arguments, load=load) == 2
    assert message in capsys.readouterr().err


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch) -> tuple[Path, str]:
    """A real repository with this project's ignore rules, and its commit."""
    root = tmp_path / "checkout"
    (root / "scisum" / "src").mkdir(parents=True)
    shutil.copyfile(command.REPOSITORY / ".gitignore", root / ".gitignore")
    (root / "scisum" / "tracked.py").write_text("x = 1\n")
    # Independent of the Git configuration of the machine.
    (tmp_path / "gitconfig").write_text("")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setattr(command, "ROOT", root / "scisum")
    identity = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
    for arguments in (["init", "--quiet"], ["add", "."], ["commit", "--quiet", "-m", "x"]):
        subprocess.run(["git", *identity, *arguments], cwd=root, check=True)
    return root, command.git("rev-parse", "HEAD")


def test_a_clean_checkout_passes_and_a_wrong_commit_fails(checkout) -> None:
    _, head = checkout
    command.require_commit(head)
    with pytest.raises(command.SetupError, match="not at the expected commit"):
        command.require_commit(COMMIT)


@pytest.mark.parametrize("path", ["scisum/tracked.py", "scisum/new.py", "new.py"])
def test_a_modified_or_untracked_file_fails(checkout, path: str) -> None:
    root, head = checkout
    (root / path).write_text("x = 2\n")
    with pytest.raises(command.SetupError, match=f"modified or untracked files.*{path}"):
        command.require_commit(head)
    subprocess.run(["git", "config", "status.showUntrackedFiles", "no"], cwd=root, check=True)
    with pytest.raises(command.SetupError, match=path):
        command.require_commit(head)


def test_ignored_build_files_do_not_matter(checkout) -> None:
    root, head = checkout
    for path in (
        "scisum/build/lib/scisum/x.py",
        "scisum/src/scisum.egg-info/PKG-INFO",
        "scisum/scripts/__pycache__/x.pyc",
    ):
        (root / path).parent.mkdir(parents=True)
        (root / path).write_text("x")
    command.require_commit(head)


@pytest.mark.parametrize("mode", [["--smoke-only"], []], ids=["smoke", "comparison"])
def test_both_invocations_check_the_worktree_before_loading(
    checkout, tmp_path: Path, capsys, mode: list[str]
) -> None:
    root, head = checkout
    (root / "scisum" / "new.py").write_text("")

    def never(device: str) -> None:
        raise AssertionError("the model was loaded")

    out = tmp_path / "run"
    arguments = [*CPU, *mode, "--expected-commit", head, "--output-dir", str(out)]
    assert command.main(arguments, load=never) == 2
    assert "?? scisum/new.py" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize("commit", ["", COMMIT[:7], COMMIT.upper(), COMMIT + "\n", "main"])
def test_expected_commit_must_be_a_full_id(tmp_path: Path, commit: str) -> None:
    with pytest.raises(SystemExit):
        command.main([*CPU, "--expected-commit", commit, "--output-dir", str(tmp_path)], load=load)
