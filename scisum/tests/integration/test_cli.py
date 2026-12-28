"""The real CLI with the real pinned BLEU and ROUGE code, offline.

Run explicitly: ``pytest tests/integration``. The metric files must have been
fetched once with ``rescore_predictions.py --fetch-metrics``; a missing or
altered file fails these tests, it does not skip them.

Each CLI call is a child process that blocks the network before it imports the
entry point. Only the reports and repository roots are redirected to a temporary
directory.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

SCISUM = Path(__file__).resolve().parents[2]
PROMPTS = ("standard_prompt", "cot_prompt", "dsp_prompt")
pytestmark = pytest.mark.integration

LAUNCHER = """
import socket, sys
from pathlib import Path

def blocked(*args, **kwargs):
    raise RuntimeError("NETWORK ATTEMPT")

socket.socket.connect = socket.socket.connect_ex = blocked
socket.create_connection = socket.getaddrinfo = blocked

scripts, root = sys.argv[1], Path(sys.argv[2])
sys.path.insert(0, scripts)
import metric_code

def no_download(url):
    raise metric_code.RescoreError("integration tests never download: run --fetch-metrics")

metric_code._download = no_download
import rescore_predictions as rp

rp.REPORTS_ROOT, rp.REPO_ROOT = root / "reports", root
sys.exit(rp.main(sys.argv[3:]))
"""

# Row 1: 5 of 6 words match, so the n-gram precisions are 5/6, 3/5, 2/4, 1/3 and
# ROUGE F is 5/6. Row 2: 7 of 80 words match, so ROUGE-1 F is the tie 0.0875,
# which NumPy rounds to 0.088 and Python to 0.087; no 4-gram matches, so BLEU is 0.
SHARED = [f"s{i}" for i in range(7)]
REFERENCES = [
    "the cat sat on the mat",
    " ".join(SHARED + [f"r{i}" for i in range(73)]),
]
PREDICTIONS = [
    "the cat sat on a mat",
    " ".join([w for i, s in enumerate(SHARED) for w in (s, f"p{i}")] + [f"q{i}" for i in range(66)]),
]
BLEU = [(5 / 6 * 3 / 5 * 2 / 4 * 1 / 3) ** 0.25, 0.0]
ROUGE1 = [0.833, 0.088]
ROUGEL = [0.833, 0.088]


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    results = tmp_path / "results"
    results.mkdir()
    (tmp_path / "data").mkdir()
    test = pd.DataFrame({"urls": ["u1", "u2"], "one_sentence_summary": REFERENCES})
    test.to_csv(tmp_path / "data" / "test.csv", index=False)
    table, summary = test.copy(), {}
    for prompt in PROMPTS:
        table[prompt] = PREDICTIONS
        for metric, values in {
            "bleu": BLEU,
            "rouge1": ROUGE1,
            "rougeL": ROUGEL,
            "words_count": [len(p.split(" ")) for p in PREDICTIONS],
        }.items():
            table[f"{prompt}_{metric}"] = values
            summary[f"{prompt}_{metric}"] = round(sum(values) / len(values), 3)
    table.to_csv(results / "Qwen2.5-1.5B-Instruct-evaluation.csv", index=False)
    pd.DataFrame({"Qwen": summary}).to_csv(results / "summary.csv")

    shipped = (SCISUM / "configs" / "phase0.toml").read_text(encoding="utf-8")
    metrics = shipped[shipped.index("# Metric code is downloaded") :]
    (tmp_path / "config.toml").write_text(
        f"""[paths]
results_dir = "results"
test_data = "data/test.csv"
summary = "results/summary.csv"
output_dir = "reports/run"
[scoring]
acceptance_file = "Qwen2.5-1.5B-Instruct"
tolerance = 0.001
prompts = {json.dumps(list(PROMPTS))}
[summary_columns]
"Qwen2.5-1.5B-Instruct" = "Qwen"
{metrics}""",
        encoding="utf-8",
    )
    return tmp_path


def cli(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ | {"HF_EVALUATE_OFFLINE": "1", "HF_HUB_OFFLINE": "1"}
    return subprocess.run(
        [sys.executable, "-B", "-c", LAUNCHER, str(SCISUM / "scripts"), str(repo),
         "--config", str(repo / "config.toml"), *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
    )


def test_real_metrics_reproduce_fixed_values(repo: Path) -> None:
    done = cli(repo)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "NETWORK ATTEMPT" not in done.stdout + done.stderr

    # A custom configuration must never create the canonical pointer.
    assert not (repo / "reports/run/latest.json").exists()
    (run_dir,) = (repo / "reports/run/runs").iterdir()
    scores = pd.read_csv(run_dir / "scores.csv").set_index(["prompt", "metric"])
    for prompt in PROMPTS:
        for metric, values in {"bleu": BLEU, "rouge1": ROUGE1, "rougeL": ROUGEL}.items():
            row = scores.loc[(prompt, metric)]
            assert row["recomputed_mean"] == pytest.approx(sum(values) / 2, abs=1e-6)
            assert row["rows_differing_from_stored"] == 0
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["scope"] == "custom"
    assert manifest["public_api_check"] == {"rows_checked": 6, "rows_differing": 0}


def test_wrong_summary_value_exits_1(repo: Path) -> None:
    path = repo / "results" / "summary.csv"
    summary = pd.read_csv(path, index_col=0)
    summary.loc["cot_prompt_bleu", "Qwen"] += 0.01
    summary.to_csv(path)
    done = cli(repo)
    assert done.returncode == 1, done.stdout + done.stderr
    assert not (repo / "reports/run/latest.json").exists()
    assert len(list((repo / "reports/run/runs").iterdir())) == 1


@pytest.mark.parametrize(
    ("reference", "prediction", "code"),
    [("   ", "some words", 2), ("a reference", "   ", 1)],
    ids=["blank reference", "whitespace prediction"],
)
def test_inputs_that_crashed_real_bleu(
    repo: Path, reference: str, prediction: str, code: int
) -> None:
    for path, column, value in [
        (repo / "data/test.csv", "one_sentence_summary", reference),
        (repo / "results/Qwen2.5-1.5B-Instruct-evaluation.csv", "one_sentence_summary", reference),
        (repo / "results/Qwen2.5-1.5B-Instruct-evaluation.csv", "standard_prompt", prediction),
    ]:
        table = pd.read_csv(path, dtype=str, keep_default_na=False)
        table.loc[0, column] = value
        table.to_csv(path, index=False)
    done = cli(repo)
    assert done.returncode == code, done.stdout + done.stderr
    assert "Traceback" not in done.stderr


def test_missing_config_exits_2(repo: Path) -> None:
    (repo / "config.toml").unlink()
    done = cli(repo)
    assert done.returncode == 2
    assert "Traceback" not in done.stderr


# --- the canonical pointer through the real CLI ------------------------------

# Declares the fixture to be the approved baseline, so that a run without flags may
# publish. FAULT breaks the output streams at OS level, before the run or right
# after the run has been published.
CANONICAL_LAUNCHER = LAUNCHER.replace(
    "sys.exit(rp.main(sys.argv[3:]))",
    """
import os

rp.DEFAULT_CONFIG = root / "config.toml"
files = [root / "data/test.csv", *(root / "results").glob("*.csv")]
hashes = {path.name: rp.sha256_file(path) for path in files}
rp.approved_baseline = lambda: (rp.load_config(rp.DEFAULT_CONFIG), hashes)

fault = os.environ.get("FAULT", "")

def break_streams():
    reader, writer = os.pipe()
    os.close(reader)
    os.dup2(writer, 1)
    if "stderr" in fault:
        os.dup2(writer, 2)

def breaking_after(function):
    def wrapper(*args):
        result = function(*args)
        break_streams()
        return result
    return wrapper

if fault.startswith("before"):
    break_streams()
elif fault.startswith("committed"):
    rp.update_pointer = breaking_after(rp.update_pointer)
elif fault.startswith("run-written"):
    rp.publish_run = breaking_after(rp.publish_run)
sys.exit(rp.main(sys.argv[3:]))
""",
)


def canonical_cli(
    repo: Path, *args: str, fault: str = "", buffered: bool = True
) -> subprocess.CompletedProcess[str]:
    env = os.environ | {"HF_EVALUATE_OFFLINE": "1", "HF_HUB_OFFLINE": "1", "FAULT": fault}
    env.pop("PYTHONUNBUFFERED", None)
    flags = ["-B"] if buffered else ["-B", "-u"]
    return subprocess.run(
        [sys.executable, *flags, "-c", CANONICAL_LAUNCHER, str(SCISUM / "scripts"), str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
    )


def pointer_bytes(repo: Path) -> bytes:
    """The pointer, after checking that it names a complete score and manifest pair."""
    raw = (repo / "reports/run/latest.json").read_bytes()
    pointer = json.loads(raw)
    for name in ("manifest", "scores"):
        suffix = "json" if name == "manifest" else "csv"
        content = (repo / "reports/run" / pointer["run"] / f"{name}.{suffix}").read_bytes()
        assert hashlib.sha256(content).hexdigest() == pointer[f"{name}_sha256"]
    return raw


def run_count(repo: Path) -> int:
    return len(list((repo / "reports/run/runs").iterdir()))


def test_duplicate_summary_header_exits_2(repo: Path) -> None:
    assert canonical_cli(repo).returncode == 0
    before = pointer_bytes(repo)
    path = repo / "results" / "summary.csv"
    head, *rows = path.read_text(encoding="utf-8").splitlines()
    lines = [f"{head},Qwen", *(f"{row},0.9" for row in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    done = canonical_cli(repo)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "duplicate column" in done.stderr
    assert pointer_bytes(repo) == before
    assert run_count(repo) == 1


@pytest.mark.parametrize("buffered", [True, False], ids=["buffered", "unbuffered"])
@pytest.mark.parametrize("fault", ["committed", "committed+stderr"])
def test_broken_output_after_commit_exits_0(repo: Path, fault: str, buffered: bool) -> None:
    done = canonical_cli(repo, fault=fault, buffered=buffered)
    assert done.returncode == 0, done.stderr
    pointer_bytes(repo)


@pytest.mark.parametrize("buffered", [True, False], ids=["buffered", "unbuffered"])
@pytest.mark.parametrize("fault", ["before", "before+stderr"])
def test_broken_output_before_commit_exits_2(repo: Path, fault: str, buffered: bool) -> None:
    assert canonical_cli(repo).returncode == 0
    before = pointer_bytes(repo)
    done = canonical_cli(repo, fault=fault, buffered=buffered)
    assert done.returncode == 2, done.stderr
    assert pointer_bytes(repo) == before


@pytest.mark.parametrize("buffered", [True, False], ids=["buffered", "unbuffered"])
def test_broken_output_keeps_the_acceptance_failure_code(repo: Path, buffered: bool) -> None:
    path = repo / "results" / "summary.csv"
    summary = pd.read_csv(path, index_col=0)
    summary.loc["cot_prompt_bleu", "Qwen"] += 0.01
    summary.to_csv(path)
    done = canonical_cli(repo, fault="run-written", buffered=buffered)
    assert done.returncode == 1, done.stderr
    assert not (repo / "reports/run/latest.json").exists()


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        ("--config", "config.toml"),
        ("--results-dir", "results"),
        ("--test-data", "data/test.csv"),
        ("--summary", "results/summary.csv"),
        ("--output-dir", "reports/run"),
    ],
)
def test_explicit_default_path_keeps_the_pointer(repo: Path, flag: str, value: str) -> None:
    assert canonical_cli(repo).returncode == 0
    before = pointer_bytes(repo)
    done = canonical_cli(repo, flag, str(repo / value))
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Report (custom)" in done.stdout
    assert pointer_bytes(repo) == before
