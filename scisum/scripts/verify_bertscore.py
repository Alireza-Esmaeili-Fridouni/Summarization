"""Check the pinned SciBERT BERTScore setup against the stored research values.

Needs the ``metrics`` and ``bertscore`` extras and downloads the model, so it is meant for a GPU
runtime; see ``notebooks/phase2_bertscore.ipynb``. It runs a smoke check first and stops there if
that fails. Research files are only read.

The device is CUDA unless another one is named; there is no fallback. ``--expected-commit`` also
requires that exact commit, checked out without any modified or untracked file. Ignored files, such
as those of a package build, do not count; the default output directory is not ignored.

Exit status: 0 all checks passed, 1 a check failed (see the report), 2 the run could not be done.
A failed comparison still writes ``report.json`` and every row score in ``rows.csv``.
"""

from __future__ import annotations

import argparse
import csv
import json
import platform
import re
import subprocess
import sys
import time
import traceback
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from scisum.data.records import DataError, canonical_bytes, parse_source, sha256_hex
from scisum.data.splits import TEST_CSV, load_split_ids
from scisum.evaluation import bertscore_check as check
from scisum.evaluation.bertscore import SCIBERT, BertScores, load_scorer, score_bert
from scisum.evaluation.historical import PROMPTS, load_results, load_summary_column
from scisum.evaluation.metrics import MetricError

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = ROOT.parent
PACKAGES = ("scisum", "bert-score", "torch", "transformers", "tokenizers", "huggingface_hub")


class SetupError(RuntimeError):
    """The checkout or the device is not the one that was asked for."""


def git(*arguments: str) -> str | None:
    done = subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def package_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def commit_id(text: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", text):
        raise argparse.ArgumentTypeError("must be a full commit ID: 40 lower-case hex digits")
    return text


def positive_int(text: str) -> int:
    if not re.fullmatch(r"[0-9]+", text) or int(text) < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return int(text)


def worktree_changes() -> str | None:
    """Modified and untracked files, but not ignored ones. Empty if clean, None if unknown."""
    # Explicit, because status.showUntrackedFiles=no in a Git configuration would hide them.
    return git("status", "--porcelain", "--untracked-files=normal")


def require_commit(expected: str) -> None:
    head = git("rev-parse", "HEAD")
    if head != expected:
        raise SetupError(f"The checkout is at {head}, not at the expected commit {expected}")
    changes = worktree_changes()
    if changes != "":
        raise SetupError(
            f"The checkout has modified or untracked files, or cannot be checked: {changes}"
        )


def require_cuda() -> None:
    import torch

    if not torch.cuda.is_available():
        raise SetupError("No CUDA GPU is available. Choose a GPU runtime, or name another --device")


def environment(scorer: Any) -> dict[str, Any]:
    tokenizer = scorer._tokenizer
    parameter = next(scorer._model.parameters())
    gpu = None
    if parameter.device.type == "cuda":
        import torch

        gpu = torch.cuda.get_device_name(parameter.device)
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {name: package_version(name) for name in (*PACKAGES, "numpy")},
        "device": str(parameter.device),
        "gpu": gpu,
        "dtype": str(parameter.dtype),
        "attention": getattr(scorer._model.config, "_attn_implementation", None),
        "tokenizer_class": type(tokenizer).__name__,
        "tokenizer_is_fast": getattr(tokenizer, "is_fast", None),
        "tokenizer_max_length": tokenizer.model_max_length,
        "model": SCIBERT.model,
        "model_revision": SCIBERT.revision,
        "num_layers": SCIBERT.num_layers,
        "git_commit": git("rev-parse", "HEAD"),
        "git_modified_files": worktree_changes(),
    }


def write_rows(path: Path, scored: Sequence[tuple[str, str, Sequence[BertScores], Any]]) -> None:
    fields = ("id", "status", "precision", "recall", "f1", "prediction_tokens")
    fields += ("reference_tokens", "prediction_clipped", "reference_clipped")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        stored_columns = ("stored_precision", "stored_recall", "stored_f1")
        writer.writerow(["model", "prompt", *fields, *stored_columns])
        for model, prompt, rows, stored in scored:
            for row, old in zip(rows, stored, strict=True):
                writer.writerow([model, prompt, *(getattr(row, name) for name in fields), *old])


def run(args: argparse.Namespace, load: Callable[..., Any]) -> int:
    if args.expected_commit:
        require_commit(args.expected_commit)
    requested = args.device.split(":")[0]
    if requested == "cuda":
        require_cuda()
    results_dir = REPOSITORY / "results"
    paths = {
        TEST_CSV: REPOSITORY / "dataset" / TEST_CSV,
        "result_summary.csv": results_dir / "result_summary.csv",
        **{
            f"{model}-evaluation.csv": results_dir / f"{model}-evaluation.csv"
            for model in (check.MEAN_MODEL, check.LEGACY_MODEL)
        },
    }
    test = parse_source(canonical_bytes(paths[TEST_CSV]), TEST_CSV)
    if {record.id for record in test} != set(load_split_ids(ROOT / "splits", "test")):
        raise DataError("The test data does not match splits/test.txt")
    mean_file = load_results(paths[f"{check.MEAN_MODEL}-evaluation.csv"], test)
    legacy_file = load_results(paths[f"{check.LEGACY_MODEL}-evaluation.csv"], test)
    summary = load_summary_column(paths["result_summary.csv"], check.MEAN_COLUMN)

    started = time.perf_counter()
    scorer = load(device=args.device)
    actual = next(scorer._model.parameters()).device.type
    if actual != requested:
        raise SetupError(f"The model is on {actual}, not on {args.device}")
    report: dict[str, Any] = {
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "environment": environment(scorer),
        "expected_commit": args.expected_commit,
        "batch_size": args.batch_size,
        "input_sha256": {name: sha256_hex(canonical_bytes(path)) for name, path in paths.items()},
        "smoke": check.smoke_check(scorer),
    }
    scored = []
    if report["smoke"]["passed"] and not args.smoke_only:
        rows = {}
        for prompt in PROMPTS:
            print(f"Scoring {mean_file.model}, {prompt}", flush=True)
            rows[prompt] = score_bert(
                mean_file.examples[prompt], scorer, batch_size=args.batch_size
            )
            stored = mean_file.bert_triplets(prompt)
            scored.append((mean_file.model, prompt, rows[prompt], stored))
        print(f"Scoring {legacy_file.model}, {check.LEGACY_PROMPT}", flush=True)
        legacy = score_bert(
            legacy_file.examples[check.LEGACY_PROMPT], scorer, batch_size=args.batch_size
        )
        stored = legacy_file.bert_triplets(check.LEGACY_PROMPT)
        scored.append((legacy_file.model, check.LEGACY_PROMPT, legacy, stored))
        # Before the checks, so that the scores survive whatever the checks find.
        args.output_dir.mkdir(parents=True)
        write_rows(args.output_dir / "rows.csv", scored)
        report["historical_means"] = check.check_means(mean_file, rows, summary)
        report["legacy_zeros"] = check.check_legacy(legacy_file, legacy)
    names = ("smoke", "historical_means", "legacy_zeros")
    sections = [report[name] for name in names if name in report]
    report["passed"] = all(section["passed"] for section in sections)
    report["complete"] = len(sections) == len(names)
    report["seconds"] = round(time.perf_counter() - started, 1)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    (args.output_dir / "report.json").write_text(text, encoding="utf-8", newline="\n")
    if "legacy_zeros" in report:
        in_limit = report["legacy_zeros"]["in_limit"]
        print(
            f"{legacy_file.model}, {in_limit['rows']} rows within the token limit: "
            f"{in_limit['mismatching_values']} values in {in_limit['mismatching_rows']} rows "
            f"differ by more than {in_limit['row_tolerance']}"
        )
    outcome = "passed" if report["passed"] else "FAILED"
    print(f"{outcome} (complete: {report['complete']}). Report: {args.output_dir}")
    return 0 if report["passed"] else 1


def main(argv: list[str] | None = None, load: Callable[..., Any] = load_scorer) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    default = ROOT / "reports" / "phase2" / "bertscore" / stamp
    parser.add_argument("--output-dir", type=Path, default=default, help="must not exist yet")
    parser.add_argument("--smoke-only", action="store_true")
    parser.add_argument("--batch-size", type=positive_int, default=64)
    parser.add_argument("--device", default="cuda", help="default: cuda, without any fallback")
    parser.add_argument(
        "--expected-commit", type=commit_id, help="stop at any other, or if unclean"
    )
    args = parser.parse_args(argv)
    if args.output_dir.exists():
        parser.error(f"{args.output_dir} already exists")
    try:
        return run(args, load)
    except (DataError, MetricError, SetupError, OSError, ImportError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except Exception:
        # For example a model that cannot be loaded. Status 1 would read as a failed check.
        traceback.print_exc()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
