"""Re-score stored research predictions and compare them with the stored metrics.

The scoring rules replicate ``evaluation.py`` in the research code, which is not
imported because it needs torch, spaCy and a BERT model at import time.

Inputs are only read. Each run writes a new directory under
``<output-dir>/runs/``. ``latest.json`` points to the last passing run of the
approved baseline; no other run writes it. The output directory must be under ``scisum/reports/``.

Exit status: 0 acceptance passed, 1 acceptance failed, 2 the run could not be done.
Once a run has been published, a failure to report it does not change the status.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import traceback
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

try:
    import numpy as np
    import pandas as pd

    import metric_code
    from metric_code import MetricPin, RescoreError
except Exception as error:  # ImportError, or anything a dependency raises on import
    # Without this, Python would exit 1, which means "acceptance failed".
    traceback.print_exc()
    print(
        f"Error: a dependency could not be loaded: {type(error).__name__}: {error}",
        file=sys.stderr,
    )
    raise SystemExit(2)

SCISUM_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SCISUM_ROOT.parent
REPORTS_ROOT = SCISUM_ROOT / "reports"
DEFAULT_CONFIG = SCISUM_ROOT / "configs" / "phase0.toml"
LOCK_FILE = SCISUM_ROOT / "requirements" / "local.lock"

RESULT_SUFFIX = "-evaluation.csv"
REFERENCE_COLUMN = "one_sentence_summary"
TEXT_METRICS = ("bleu", "rouge1", "rougeL")
STORED_ONLY_METRICS = (
    "sentences_count",
    "bert_score_precision",
    "bert_score_recall",
    "bert_score_f1",
)
ROW_EPSILON = 1e-9
# The Phase 0 gate. A config file cannot weaken it.
APPROVED_ACCEPTANCE_FILE = "Qwen2.5-1.5B-Instruct"
APPROVED_PROMPTS = ("standard_prompt", "cot_prompt", "dsp_prompt")
MAX_TOLERANCE = 0.001
POINTER_NAME = "latest.json"
# Only a run of exactly these settings on exactly these files may move latest.json.
# Hashes are of LF-normalized bytes. Changing either needs a reviewed code change.
APPROVED_SAMPLE_SIZE = 10
APPROVED_CONFIG_SHA256 = "2c90da86cffb2ba268aeccab403c2f089cad03f9efc1cf923f05a915e07934e1"
APPROVED_INPUTS_SHA256 = {
    "test_data.csv": "299ed5723f6f7c81ccbdb971feece8eedb0ecee9695f25ffdf93c18e08aed072",
    "result_summary.csv": "eff95f8bab0685b4d0012ae492d8fe58d8ad64f78569223f54744a18e6207dde",
    "DeepSeek-R1-Distill-Qwen-14B-evaluation.csv": "97b80b3bbc9f986733b4edf45bfeef95c136da5ad927c9041e989d124ea62ec0",
    "Falcon3-1B-Instruct-evaluation.csv": "584293c741dda0313af09286e5056fbeff264ed43960d362b12e7beb8da4b5cb",
    "Falcon3-7B-Instruct-evaluation.csv": "03db2c3c5e9f328d177bc87f210ab5c9b31db66011d1008d3c16ec74aba25b97",
    "Falcon3-Mamba-7B-Instruct-evaluation.csv": "7b863ee177bb8c0926ba1a8cc3470144797c04eaed6a08bf9f35cb9af7208ebd",
    "gemma-3-1b-it-evaluation.csv": "25d2c6544f92183ff66001af0f00c06f7a05e5651e2085cea14ae52ba01c308a",
    "Llama-3.1-8B-Instruct-evaluation.csv": "8feb562a0e9b8105eb8232f43a57afd471d57cef1e9fb7495967ed3d7a031d76",
    "Llama-3.2-1B-Instruct-evaluation.csv": "99a655791a1d5b13036a506abc65e93144543b8e2dd3837a73909708112ed3a2",
    "Llama-3.2-3B-Instruct-evaluation.csv": "996f764cafd103a64709e070394ee8d3b125799778fb81319ed0ed0b049a60c5",
    "Mistral-7B-Instruct-v0.3-evaluation.csv": "d1fddbb02e2906a16ed2177fd31e1f21e48b08bc2c6165d7dff63e73035017e9",
    "Phi-3.5-mini-instruct-evaluation.csv": "db30c2859065756f3bf1397541055eb1851916bea6bbff5ed1d3aff0d3825776",
    "Qwen2.5-0.5B-Instruct-evaluation.csv": "0539f0dffec52b7fc7c7750acba232d0970b757e8aa94617596f29a8f0f1a1bf",
    "Qwen2.5-1.5B-Instruct-evaluation.csv": "378993f72532b51a2d821a36ffc90e0b7a0984017453e7c1fe6f89a4c2928d06",
    "Qwen2.5-7B-Instruct-evaluation.csv": "7aedb171c4a44e460ed62b3c75dabe0875063d31c7193ed6efffdbaa833324fc",
    "Qwen3-0.6B-evaluation.csv": "63d372e4b2e5aca6be05427dcb5cc66c079b435f842fd65aa205c572a68a895b",
    "Qwen3-1.7B-evaluation.csv": "386490603038398a1aa7c7417c4c52d931893997292ca59d03ab42ffa9df6d3d",
    "Qwen3-4B-evaluation.csv": "94431c7f1e90e26a8255039f1e544a71bfa27f01baab0dd22f1e78de31dddca5",
}
PACKAGES = (
    "absl-py",
    "datasets",
    "evaluate",
    "huggingface_hub",
    "nltk",
    "numpy",
    "pandas",
    "rouge-score",
)


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(path: Path) -> bytes:
    """File content with LF line endings.

    Git's ``core.autocrlf`` rewrites LF as CRLF on Windows, including inside
    quoted CSV fields. Undoing it gives the same text and hashes on every machine.
    """
    return path.read_bytes().replace(b"\r\n", b"\n")


def sha256_file(path: Path) -> str:
    return file_hash(canonical_bytes(path))


# Hashed at import, so the manifest names the code that is running.
SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_SHA256 = sha256_file(SCRIPT_PATH)
METRIC_CODE_SHA256 = sha256_file(Path(metric_code.__file__))


@dataclass(frozen=True)
class Config:
    source: Path
    results_dir: Path
    test_data: Path
    summary: Path
    output_dir: Path
    acceptance_file: str
    tolerance: float
    prompts: tuple[str, ...]
    summary_columns: Mapping[str, str]
    metrics: Mapping[str, MetricPin]
    source_sha256: str | None = None  # of the bytes that were parsed


def validate_settings(config: Config) -> None:
    if not config.prompts or len(set(config.prompts)) != len(config.prompts):
        raise RescoreError("Settings: prompts must be non-empty and distinct")
    if not (math.isfinite(config.tolerance) and 0 <= config.tolerance <= MAX_TOLERANCE):
        raise RescoreError(f"Settings: tolerance must be between 0 and {MAX_TOLERANCE}")


def load_config(path: Path) -> Config:
    path = path.resolve()

    def resolve(value: str) -> Path:
        return (path.parent / value).resolve()

    try:
        raw = canonical_bytes(path)
        data = tomllib.loads(raw.decode("utf-8"))
        paths, scoring = data["paths"], data["scoring"]
        prompts = scoring["prompts"]
        summary_columns = data.get("summary_columns", {})
        if not isinstance(prompts, list) or not all(isinstance(p, str) for p in prompts):
            raise TypeError("scoring.prompts must be a list of names")
        if not all(isinstance(v, str) for v in summary_columns.values()):
            raise TypeError("summary_columns values must be names")
        config = Config(
            source=path,
            results_dir=resolve(paths["results_dir"]),
            test_data=resolve(paths["test_data"]),
            summary=resolve(paths["summary"]),
            output_dir=resolve(paths["output_dir"]),
            acceptance_file=scoring["acceptance_file"],
            tolerance=float(scoring["tolerance"]),
            prompts=tuple(prompts),
            summary_columns=summary_columns,
            metrics={
                name: MetricPin(pin["revision"], pin["sha256"])
                for name, pin in data["metrics"].items()
            },
            source_sha256=file_hash(raw),
        )
    except OSError as error:
        raise RescoreError(f"Cannot read config {path}: {error}") from error
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise RescoreError(f"Invalid config {path}: {type(error).__name__}: {error}") from error

    validate_settings(config)
    if config.acceptance_file != APPROVED_ACCEPTANCE_FILE:
        raise RescoreError(f"Settings: the acceptance file must be {APPROVED_ACCEPTANCE_FILE}")
    if sorted(config.prompts) != sorted(APPROVED_PROMPTS):
        raise RescoreError(f"Settings: prompts must be {', '.join(APPROVED_PROMPTS)}")
    if config.acceptance_file not in config.summary_columns:
        raise RescoreError("Settings: the acceptance file needs a summary column")
    if set(config.metrics) != set(metric_code.REQUIRED_FILES):
        raise RescoreError("Settings: metrics must be bleu and rouge")
    for name, pin in config.metrics.items():
        metric_code.check_pin(name, pin)
    return config


# --- reading -----------------------------------------------------------------


def read_input(path: Path, label: str) -> bytes:
    if not path.is_file():
        raise RescoreError(f"{label} file not found: {path}")
    try:
        return canonical_bytes(path)
    except OSError as error:
        raise RescoreError(f"Cannot read {label} file {path}: {error}") from error


def check_summary_header(data: bytes) -> None:
    """Reject a model column that appears twice; pandas would silently rename it.

    Reading the header as a data row keeps the names exactly as written, with the
    same tokenizer as the real parse.
    """
    names = parse_csv(data, "summary", header=None, nrows=1).iloc[0, 1:]
    repeated = sorted(set(names[names.duplicated()]))
    if repeated:
        listed = ", ".join(repr(name) for name in repeated)
        raise RescoreError(f"The summary has duplicate column headers: {listed}")


def parse_csv(data: bytes, label: str, **options: Any) -> pd.DataFrame:
    """Read every cell as text, so that "", "nan", "NA" and "None" stay themselves."""
    try:
        return pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False, **options)
    except ValueError as error:  # includes parser, empty-file and encoding errors
        raise RescoreError(f"Invalid {label} CSV: {error}") from error


def read_text_csv(path: Path) -> pd.DataFrame:
    return parse_csv(read_input(path, "Input"), "input")


def check_test_data(test: pd.DataFrame) -> None:
    missing = [c for c in ("urls", REFERENCE_COLUMN) if c not in test.columns]
    if missing:
        raise RescoreError(f"The test data lacks columns: {', '.join(missing)}")
    if test.empty:
        raise RescoreError("The test data has no rows")
    blank = int((test[REFERENCE_COLUMN].str.strip() == "").sum())
    if blank:
        raise RescoreError(f"The test data has {blank} blank references")


def finite_number(text: str, what: str) -> float:
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise RescoreError(f"{what} is not a finite number: {text!r}")
    return value


def summary_values(
    summary: pd.DataFrame, name: str, config: Config
) -> dict[str, float | None]:
    """The summary values for one result file, keyed by ``<prompt>_<metric>``.

    BLEU, ROUGE and word counts are required for a covered file. A sentence count
    or BERTScore field may be absent or blank, which means "not available".
    """
    column = config.summary_columns.get(name)
    if column is None:
        return {}
    if column not in summary.columns:
        raise RescoreError(f"The summary has no column '{column}'")
    values: dict[str, float | None] = {}
    for prompt in config.prompts:
        for metric in (*TEXT_METRICS, "words_count", *STORED_ONLY_METRICS):
            key = f"{prompt}_{metric}"
            required = metric not in STORED_ONLY_METRICS
            text = summary.loc[key, column].strip() if key in summary.index else ""
            if not text and not required:
                values[key] = None
            else:
                values[key] = finite_number(text, f"summary value {key} for {column}")
    return values


def check_alignment(results: pd.DataFrame, test: pd.DataFrame, prompts: Sequence[str]) -> None:
    """Require the result rows to be the test rows, in the same order."""
    needed = ["urls", REFERENCE_COLUMN]
    needed += [f"{p}{s}" for p in prompts for s in ("", "_bleu", "_rouge1", "_rougeL", "_words_count")]
    missing = [column for column in needed if column not in results.columns]
    if missing:
        raise RescoreError(f"missing columns: {', '.join(missing)}")
    if len(results) != len(test):
        raise RescoreError(f"has {len(results)} rows, the test data has {len(test)}")
    for column in ("urls", REFERENCE_COLUMN):
        differing = int((results[column].to_numpy() != test[column].to_numpy()).sum())
        if differing:
            raise RescoreError(f"'{column}' differs from the test data in {differing} rows")


# --- scoring (same rules as evaluation.py) -----------------------------------


def word_count(text: str) -> int:
    return len(str(text).split(" "))


def bleu_score(metric: Any, reference: str, prediction: str) -> float:
    """Per-row BLEU, unrounded. An empty or whitespace-only prediction scores 0."""
    if not prediction.strip():
        return 0.0
    # _compute is what compute() runs after writing its inputs to a cache file.
    result = metric._compute(predictions=[str(prediction)], references=[str(reference)])
    return result["bleu"]


def rouge_scores(metric: Any, reference: str, prediction: str) -> tuple[float, float]:
    """Per-row ROUGE-1 and ROUGE-L F-measure, rounded to 3 decimals."""
    if not prediction.strip():
        return 0.0, 0.0
    # compute() bootstraps 1000 resamples; with one example they all equal the
    # score itself, so the aggregator can be turned off.
    result = metric._compute(
        predictions=[str(prediction)],
        references=[str(reference)],
        rouge_types=["rouge1", "rougeL"],
        use_aggregator=False,
    )
    return _round3(result["rouge1"][0]), _round3(result["rougeL"][0])


def _round3(value: float) -> float:
    """Round as evaluation.py did: on the NumPy float that compute() returns.

    NumPy and Python differ on ties: 0.0875 becomes 0.088 in NumPy, 0.087 in Python.
    """
    return float(np.round(np.float64(value), 3))


def public_api_mismatches(
    bleu: Any, rouge: Any, pairs: Iterable[tuple[str, str]]
) -> tuple[int, int]:
    """Compare the fast path with the exact calls in evaluation.py.

    Returns (rows checked, rows that differ).
    """
    checked = differing = 0
    for reference, prediction in pairs:
        if not prediction.strip():
            continue
        checked += 1
        exact_bleu = bleu.compute(predictions=[prediction], references=[reference])["bleu"]
        exact = rouge.compute(predictions=[prediction], references=[reference])
        exact_rouge = (_round3(exact["rouge1"]), _round3(exact["rougeL"]))
        if (
            abs(exact_bleu - bleu_score(bleu, reference, prediction)) > ROW_EPSILON
            or exact_rouge != rouge_scores(rouge, reference, prediction)
        ):
            differing += 1
    return checked, differing


def recompute(df: pd.DataFrame, prompt: str, bleu: Any, rouge: Any) -> dict[str, list[float]]:
    pairs = list(zip(df[REFERENCE_COLUMN], df[prompt]))
    rouge_pairs = [rouge_scores(rouge, reference, prediction) for reference, prediction in pairs]
    return {
        "bleu": [bleu_score(bleu, reference, prediction) for reference, prediction in pairs],
        "rouge1": [first for first, _ in rouge_pairs],
        "rougeL": [second for _, second in rouge_pairs],
        "words_count": [word_count(prediction) for _, prediction in pairs],
    }


# --- comparison --------------------------------------------------------------


def stored_values(df: pd.DataFrame, prompts: Sequence[str]) -> dict[str, pd.Series]:
    """Every stored metric column as numbers. Blank or non-finite cells are rejected."""
    stored: dict[str, pd.Series] = {}
    for prompt in prompts:
        for metric in (*TEXT_METRICS, "words_count", *STORED_ONLY_METRICS):
            column = f"{prompt}_{metric}"
            if column not in df.columns:
                continue  # only the stored-only columns can be absent here
            values = pd.to_numeric(df[column], errors="coerce").astype(float)
            unusable = int((~np.isfinite(values)).sum())
            if unusable:
                raise RescoreError(f"column {column} has {unusable} blank or non-finite cells")
            stored[column] = values
    return stored


def compare_file(
    name: str,
    df: pd.DataFrame,
    stored: Mapping[str, pd.Series],
    targets: Mapping[str, float | None],
    config: Config,
    bleu: Any,
    rouge: Any,
) -> list[dict[str, Any]]:
    """One record per prompt and metric for a single result file."""
    records: list[dict[str, Any]] = []
    for prompt in config.prompts:
        empty = df[prompt] == ""
        scores = recompute(df, prompt, bleu, rouge)

        def record(metric: str, recomputed: list[float] | None, stored_column: str) -> None:
            column = stored[stored_column]
            entry: dict[str, Any] = {
                "file": name,
                "prompt": prompt,
                "metric": metric,
                "rows": len(df),
                "empty_outputs": int(empty.sum()),
                "recomputed_mean": None,
                "stored_mean": float(column.mean()),
                "summary_value": targets.get(f"{prompt}_{metric.removesuffix('_empty_as_zero')}"),
                "rows_differing_from_stored": None,
                "max_row_difference": None,
            }
            if recomputed is not None:
                series = pd.Series(recomputed, index=df.index, dtype=float)
                if not np.isfinite(series).all():
                    raise RescoreError(f"{name}: {metric} produced a non-finite score")
                difference = (series - column).abs()
                entry["recomputed_mean"] = float(series.mean())
                entry["rows_differing_from_stored"] = int((difference > ROW_EPSILON).sum())
                entry["max_row_difference"] = float(difference.max())
            records.append(entry)

        for metric in (*TEXT_METRICS, "words_count"):
            record(metric, scores[metric], f"{prompt}_{metric}")
        # result_summary.csv appears to count an empty output as 0 words.
        as_zero = [0 if is_empty else n for is_empty, n in zip(empty, scores["words_count"])]
        record("words_count_empty_as_zero", as_zero, f"{prompt}_words_count")
        for metric in STORED_ONLY_METRICS:
            if f"{prompt}_{metric}" in stored:
                record(metric, None, f"{prompt}_{metric}")

    for entry in records:
        add_differences(entry, config.tolerance)
    return records


def add_differences(entry: dict[str, Any], tolerance: float) -> None:
    """Add the difference in means against the summary and the stored column."""

    def gap(left: float | None, right: float | None) -> float | None:
        return None if left is None or right is None else abs(left - right)

    value = entry["recomputed_mean"]
    if value is None:
        value = entry["stored_mean"]
    entry["diff_vs_summary"] = gap(value, entry["summary_value"])
    # The empty-as-zero variant is meant to differ from the stored column.
    entry["diff_vs_stored"] = (
        None
        if entry["metric"].endswith("_empty_as_zero")
        else gap(entry["recomputed_mean"], entry["stored_mean"])
    )
    gaps = [g for g in (entry["diff_vs_summary"], entry["diff_vs_stored"]) if g is not None]
    # Equal and opposite row changes leave the means alone, so look at rows too.
    rows_differ = (
        not entry["metric"].endswith("_empty_as_zero")
        and (entry.get("rows_differing_from_stored") or 0) > 0
    )
    if rows_differ:
        entry["status"] = "differs"
    elif not gaps:
        entry["status"] = "not_compared"
    else:
        entry["status"] = "ok" if max(gaps) <= tolerance else "differs"


def acceptance(records: Sequence[Mapping[str, Any]], config: Config) -> dict[str, Any]:
    """BLEU and ROUGE of the acceptance file must match result_summary.csv.

    Each (prompt, metric) pair must be compared exactly once.
    """
    chosen = [
        r
        for r in records
        if r["file"] == config.acceptance_file and r["metric"] in TEXT_METRICS
    ]
    keys = [(r["prompt"], r["metric"]) for r in chosen]
    if len(keys) != len(set(keys)):
        raise RescoreError("Acceptance: a prompt and metric was compared more than once")
    expected = {(prompt, metric) for prompt in config.prompts for metric in TEXT_METRICS}
    compared = {
        (r["prompt"], r["metric"]): r["diff_vs_summary"]
        for r in chosen
        if r["diff_vs_summary"] is not None and math.isfinite(r["diff_vs_summary"])
    }
    largest = max(compared.values(), default=None)
    return {
        "file": config.acceptance_file,
        "tolerance": config.tolerance,
        "values_expected": len(expected),
        "values_compared": len(compared),
        "max_difference": largest,
        "passed": bool(expected) and set(compared) == expected and largest <= config.tolerance,
    }


# --- provenance --------------------------------------------------------------


def relative(path: Path, root: Path) -> str:
    """Repository-relative form of a path.

    A path outside the repository, or on another drive, becomes
    ``external/<8 hex digits of its hash>/<file name>``, so that no user or
    directory names reach a report.
    """
    resolved = path.resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        return f"external/{file_hash(str(resolved).encode())[:8]}/{resolved.name}"


def git_state(root: Path) -> dict[str, Any]:
    errors: list[str] = []

    def run_git(*args: str) -> str | None:
        try:
            done = subprocess.run(
                ["git", "-c", "core.quotepath=false", *args],
                cwd=root,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                check=True,
            )
        except subprocess.CalledProcessError as error:
            first = next(iter((error.stderr or "").strip().splitlines()), "")
            # Drop quoted text and anything that looks like a path.
            first = re.sub(r"'[^']*'|\"[^\"]*\"|\S*[\\/]\S*", "<path>", first)
            errors.append(f"git {args[0]} exited {error.returncode}: {first}")
            return None
        except OSError as error:
            errors.append(f"git could not be run: {type(error).__name__}")
            return None
        return done.stdout.rstrip("\n")

    status = run_git("status", "--porcelain", "--untracked-files=all")
    return {
        "commit": run_git("rev-parse", "HEAD"),
        "branch": run_git("rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": None if status is None else bool(status),
        "status": None if status is None else status.splitlines(),
        "error": "; ".join(dict.fromkeys(errors)) or None,
    }


def package_versions(names: Sequence[str] = PACKAGES) -> dict[str, str | None]:
    versions: dict[str, str | None] = {}
    for name in names:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


# --- output ------------------------------------------------------------------


def check_output_dir(config: Config, reports_root: Path) -> None:
    """The output tree must be under reports/ and share nothing with any input."""
    output = config.output_dir.resolve()
    if not output.is_relative_to(reports_root.resolve()):
        raise RescoreError(f"Output must be inside {reports_root}")
    for protected in (config.results_dir, config.test_data.parent):
        if output.is_relative_to(protected.resolve()):
            raise RescoreError(f"Output must not be inside the input directory {protected}")
    inputs = (config.source, config.results_dir, config.test_data, config.summary, LOCK_FILE)
    for path in inputs:
        if path.resolve().is_relative_to(output):
            raise RescoreError(f"An input must not be inside the output directory: {path}")

    runs = output / "runs"
    if runs.exists() and (not runs.is_dir() or runs.resolve() != runs):
        raise RescoreError(f"{runs} must be a plain directory, not a link")
    pointer = output / POINTER_NAME
    if not pointer.exists() and not pointer.is_symlink():
        return
    if pointer.is_symlink() or not pointer.is_file() or pointer.stat().st_nlink > 1:
        raise RescoreError(f"{pointer} is a link or not a regular file")
    try:
        content = json.loads(pointer.read_text(encoding="utf-8"))
        ours = str(content["run"]).startswith("runs/") and "manifest_sha256" in content
    except (OSError, ValueError, KeyError, TypeError):
        ours = False
    if not ours:
        raise RescoreError(f"{pointer} was not written by this tool; it is left alone")


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def discard_stream(stream: Any) -> None:
    """Point a broken output stream at the null device.

    What it still buffers is then dropped quietly. Otherwise the flush at shutdown
    fails again and Python exits 120, whatever the run returned.
    """
    with contextlib.suppress(OSError, ValueError, AttributeError):
        null = os.open(os.devnull, os.O_WRONLY)
        os.dup2(null, stream.fileno())
        os.close(null)
        stream.flush()


def flush_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except (OSError, ValueError):
            discard_stream(stream)


def warn(text: str) -> None:
    """A diagnostic on stderr. Failing to show it must not change the exit status."""
    with contextlib.suppress(OSError, ValueError):
        print(text, file=sys.stderr)


def report(text: str) -> None:
    """Announce finished work, as far as the terminal allows. Never raises for output."""
    try:
        print(text, flush=True)
    except (OSError, ValueError, KeyboardInterrupt):
        discard_stream(sys.stdout)
        warn("Warning: the work is complete, but its result could not be printed")


def publish_run(
    output: Path, run_id: str, table: pd.DataFrame, manifest: dict[str, Any]
) -> Path:
    """Write one run into a hidden directory, then rename it into place.

    A run directory is therefore complete or absent, and is never rewritten.
    """
    runs = output / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    staging = runs / f".staging-{run_id}"
    staging.mkdir()
    try:
        scores_path = staging / "scores.csv"
        table.to_csv(scores_path, index=False, float_format="%.6f", lineterminator="\n")
        manifest["scores_sha256"] = sha256_file(scores_path)
        write_text(staging / "manifest.json", json.dumps(manifest, indent=2) + "\n")
        final = runs / run_id
        os.rename(staging, final)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return final


def update_pointer(output: Path, run_dir: Path) -> None:
    """Point latest.json at a finished run, in one atomic replace.

    The replace is the publication commit point: once it has happened, nothing here
    may report a failure. It is not rolled back, since another run may have
    published in the meantime.
    """
    content = {
        "run": run_dir.relative_to(output).as_posix(),
        "manifest_sha256": sha256_file(run_dir / "manifest.json"),
        "scores_sha256": sha256_file(run_dir / "scores.csv"),
    }
    handle, name = tempfile.mkstemp(dir=output, prefix=".latest-", suffix=".tmp")
    os.close(handle)
    partial = Path(name)
    try:
        write_text(partial, json.dumps(content, indent=2) + "\n")
        os.replace(partial, output / POINTER_NAME)  # the commit point
    finally:
        with contextlib.suppress(OSError):  # a leftover temporary file is harmless
            partial.unlink(missing_ok=True)


# --- run ---------------------------------------------------------------------


def result_files(config: Config, names: Sequence[str] | None) -> dict[str, Path]:
    if names:
        files = {name: config.results_dir / f"{name}{RESULT_SUFFIX}" for name in names}
    else:
        files = {
            path.name.removesuffix(RESULT_SUFFIX): path
            for path in sorted(config.results_dir.glob(f"*{RESULT_SUFFIX}"))
        }
    if config.acceptance_file not in files:
        raise RescoreError(f"The acceptance file '{config.acceptance_file}' is not selected")
    return files


def sample_positions(rows: int, size: int) -> list[int]:
    """Up to ``size`` evenly spaced row positions."""
    if size <= 0 or rows == 0:
        return []
    return list(range(0, rows, max(rows // size, 1)))[:size]


def approved_baseline() -> tuple[Config, Mapping[str, str]] | None:
    """The shipped settings and input hashes, or None if the config file was changed."""
    if not DEFAULT_CONFIG.is_file() or sha256_file(DEFAULT_CONFIG) != APPROVED_CONFIG_SHA256:
        return None
    return load_config(DEFAULT_CONFIG), APPROVED_INPUTS_SHA256


def run_scope(
    config: Config,
    inputs: Mapping[Path, str],
    files: Sequence[str] | None,
    sample_size: int,
    paths_overridden: bool,
) -> str:
    """Only a "full" run, of the approved baseline, may become the canonical report.

    No path may have been given explicitly, even one equal to the default. The
    effective settings must equal the shipped ones, including every path, and the
    files actually parsed must be the approved ones, no more or fewer.
    """
    if files:
        return "subset"
    baseline = approved_baseline()
    if baseline is None or paths_overridden or sample_size < APPROVED_SAMPLE_SIZE:
        return "custom"
    approved_config, approved_inputs = baseline
    parsed = {path.name: digest for path, digest in inputs.items()}
    if config != approved_config or len(parsed) != len(inputs) or parsed != approved_inputs:
        return "custom"
    return "full"


def run(
    config: Config,
    bleu: Any,
    rouge: Any,
    *,
    files: Sequence[str] | None = None,
    sample_size: int = APPROVED_SAMPLE_SIZE,
    reports_root: Path | None = None,
    repo_root: Path | None = None,
    paths_overridden: bool = False,
) -> int:
    reports_root = reports_root or REPORTS_ROOT
    repo_root = repo_root or REPO_ROOT
    validate_settings(config)
    check_output_dir(config, reports_root)
    created = datetime.now(timezone.utc)
    run_id = f"{created:%Y%m%dT%H%M%S%fZ}-{uuid.uuid4().hex[:4]}"
    lock_sha256 = sha256_file(LOCK_FILE) if LOCK_FILE.is_file() else None
    config_sha256 = config.source_sha256 or sha256_file(config.source)

    # Every hash is taken from the same bytes that are parsed.
    inputs: dict[Path, str] = {}

    def load(path: Path, label: str, **options: Any) -> pd.DataFrame:
        data = read_input(path, label)
        inputs[path] = file_hash(data)
        if label == "summary":
            check_summary_header(data)
        return parse_csv(data, label, **options)

    test = load(config.test_data, "test data")
    check_test_data(test)
    summary = load(config.summary, "summary", index_col=0)
    if not summary.index.is_unique:
        raise RescoreError("The summary has duplicate row names")

    # Read and validate everything before the slow scoring starts.
    loaded = {}
    for name, path in result_files(config, files).items():
        df = load(path, "result")
        try:
            check_alignment(df, test, config.prompts)
            stored = stored_values(df, config.prompts)
        except RescoreError as error:
            raise RescoreError(f"{path.name} {error}") from error
        loaded[name] = (df, stored, summary_values(summary, name, config))

    records: list[dict[str, Any]] = []
    checked = differing = 0
    for name, (df, stored, targets) in loaded.items():
        print(f"Scoring {name}", flush=True)
        try:
            records.extend(compare_file(name, df, stored, targets, config, bleu, rouge))
            for prompt in config.prompts:
                rows = df.iloc[sample_positions(len(df), sample_size)]
                pairs = zip(rows[REFERENCE_COLUMN], rows[prompt])
                done, bad = public_api_mismatches(bleu, rouge, pairs)
                checked += done
                differing += bad
        except (ArithmeticError, LookupError, TypeError, ValueError) as error:
            raise RescoreError(
                f"{name}: scoring failed: {type(error).__name__}: {error}"
            ) from error

    result = acceptance(records, config)
    if differing:
        result["passed"] = False
    scope = run_scope(config, inputs, files, sample_size, paths_overridden)

    table = pd.DataFrame(records)
    table["rows_differing_from_stored"] = table["rows_differing_from_stored"].astype("Int64")

    manifest = {
        "run_id": run_id,
        "created_utc": created.isoformat(timespec="seconds"),
        "scope": scope,
        "settings": {
            "acceptance_file": config.acceptance_file,
            "tolerance": config.tolerance,
            "prompts": list(config.prompts),
            "summary_columns": dict(config.summary_columns),
            "sample_size": sample_size,
            "files": list(loaded),
            "results_dir": relative(config.results_dir, repo_root),
            "test_data": relative(config.test_data, repo_root),
            "summary": relative(config.summary, repo_root),
            "output_dir": relative(config.output_dir, repo_root),
        },
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": package_versions(),
        "git": git_state(repo_root),
        "script": {"path": relative(SCRIPT_PATH, repo_root), "sha256": SCRIPT_SHA256},
        "metric_code_sha256": METRIC_CODE_SHA256,
        "config": {"path": relative(config.source, repo_root), "sha256": config_sha256},
        "lock_sha256": lock_sha256,
        "hashes_use_lf_line_endings": True,
        "inputs_sha256": {relative(p, repo_root): inputs[p] for p in sorted(inputs)},
        "metrics": {
            name: {"revision": pin.revision, "sha256": dict(pin.sha256)}
            for name, pin in config.metrics.items()
        },
        "public_api_check": {"rows_checked": checked, "rows_differing": differing},
        "acceptance": result,
    }

    try:
        check_output_dir(config, reports_root)  # again: scoring takes minutes
        output = config.output_dir.resolve()
        run_dir = publish_run(output, run_id, table, manifest)
        canonical = result["passed"] and scope == "full"
        if canonical:
            update_pointer(output, run_dir)
    except OSError as error:
        raise RescoreError(f"Could not write the report: {error}") from error

    # The run is published from here on, so its status no longer depends on output.
    report(
        f"Public API check: {differing} of {checked} sampled rows differ.\n"
        f"Acceptance ({result['file']}): {'PASS' if result['passed'] else 'FAIL'}, "
        f"{result['values_compared']}/{result['values_expected']} values, "
        f"max difference {result['max_difference']}\n"
        f"Report ({scope}): {run_dir}\n"
        + (f"{POINTER_NAME} now points to it." if canonical else f"{POINTER_NAME} is unchanged.")
    )
    return 0 if result["passed"] else 1


def execute(args: argparse.Namespace) -> int:
    config = load_config(DEFAULT_CONFIG if args.config is None else args.config)
    if args.fetch_metrics:
        for name, pin in config.metrics.items():
            metric_code.verified_sources(name, pin, metric_code.CACHE_DIR, download=True)
        report(f"Metric code verified in {metric_code.CACHE_DIR}")
        return 0
    if args.sample_size < 0:
        raise RescoreError("--sample-size must not be negative")
    overrides = {
        key: value.resolve()
        for key in ("results_dir", "test_data", "summary", "output_dir")
        if (value := getattr(args, key)) is not None
    }
    config = replace(config, **overrides)
    check_output_dir(config, REPORTS_ROOT)
    bleu = metric_code.load_metric("bleu", config.metrics["bleu"])
    rouge = metric_code.load_metric("rouge", config.metrics["rouge"])
    return run(
        config,
        bleu,
        rouge,
        files=args.files,
        sample_size=args.sample_size,
        paths_overridden=args.config is not None or bool(overrides),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--config", type=Path, help="settings file (default: phase0.toml)")
    parser.add_argument("--results-dir", type=Path, help="read-only predictions directory")
    parser.add_argument("--test-data", type=Path, help="read-only test CSV")
    parser.add_argument("--summary", type=Path, help="read-only result_summary.csv")
    parser.add_argument("--output-dir", type=Path, help="directory under scisum/reports/")
    parser.add_argument("--files", nargs="+", help="result names to score (default: all)")
    parser.add_argument(
        "--sample-size",
        type=int,
        default=APPROVED_SAMPLE_SIZE,
        help="rows per file and prompt also scored through compute()",
    )
    parser.add_argument(
        "--fetch-metrics",
        action="store_true",
        help="download and verify the metric code, then stop",
    )
    args = parser.parse_args(argv)  # usage errors exit 2

    # Exit 1 is reserved for "acceptance failed": every other stop is 2.
    try:
        return execute(args)
    except RescoreError as error:
        warn(f"Error: {error}")
    except KeyboardInterrupt:
        warn("Error: interrupted")
    except Exception as error:
        warn(f"{traceback.format_exc()}Error: unexpected {type(error).__name__}")
    finally:
        flush_streams()  # here, not at shutdown, so a broken stream keeps the status
    return 2


if __name__ == "__main__":
    sys.exit(main())
