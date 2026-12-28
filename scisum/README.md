# SciSum

The end-to-end application built on the research code in the parent directory.
It will take a paper URL and return a one-sentence summary. Today it contains:

- **The `scisum` package** (`src/scisum/`): the paper metadata schema, the prompt builder and the
  summary validator.
- **The Phase 0 baseline** (`scripts/`): re-scoring the stored research predictions.

There is no API, UI or model code yet, and nothing here loads an LLM.

Plan: [`../docs/SCISUM_MVP_PLAN_V2.md`](../docs/SCISUM_MVP_PLAN_V2.md).
Status: [`../docs/PROGRESS.md`](../docs/PROGRESS.md).

## Setup

Needs Python 3.11 to 3.13; CI is set up for 3.11 and 3.13. Run from this directory (PowerShell):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements\build.lock
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements\dev.lock
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
```

`build.lock` pins the tools that build this package, and `rouge-score` from source.
Always install the package: without it, `import scisum` from the repository root finds this
directory as an empty namespace package.

To re-score predictions or run the integration tests, also install the frozen Phase 0
environment (Python 3.11). It can share the same `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes --no-build-isolation -r requirements\local.lock
```

On Linux or macOS use `python3.11 -m venv .venv` and `.venv/bin/python`.

In VS Code, select `scisum/.venv` as the interpreter.

## Use the package

```python
from scisum.ingestion.schemas import PaperMetadata
from scisum.summarization.prompts import build_messages
from scisum.summarization.validation import validate_summary

paper = PaperMetadata(
    title="A title",
    abstract="An abstract.",
    source="arxiv",
    url="https://arxiv.org/abs/2401.00001",
)
messages = build_messages(paper)  # system and user messages for a chat template
result = validate_summary("We propose a method.")
result.is_valid, result.word_count, result.issues  # (True, 4, ())
```

The validator reports problems and never shortens a summary. Its counting rules are in
`src/scisum/summarization/validation.py`. The `dsp` prompt needs keywords and raises an error
without them.

## Tests and lint

```powershell
.\.venv\Scripts\python.exe -m pytest                     # unit tests
.\.venv\Scripts\python.exe -m pytest tests\integration   # real metric code
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

Lint skips the frozen Phase 0 files. `../.github/workflows/ci.yml` runs lint and the unit tests.

Both block network connections. Unit tests use synthetic data and fake metrics and need
no downloaded files. Integration tests run the real CLI with the pinned BLEU and ROUGE
code; fetch it once first, or they fail:

```powershell
.\.venv\Scripts\python.exe scripts\rescore_predictions.py --fetch-metrics
```

## Re-score the stored predictions

```powershell
.\.venv\Scripts\python.exe scripts\rescore_predictions.py
```

- Reads `../results/` and `../dataset/test_data.csv`, and never writes to them.
- Writes a new directory `reports/phase0/runs/<id>/` with `scores.csv` and `manifest.json`.
  Existing run directories are never rewritten.
- `reports/phase0/latest.json` points to the last passing run of the **approved baseline**:
  the shipped `configs/phase0.toml`, no `--config`, `--results-dir`, `--test-data`, `--summary`
  or `--output-dir` (not even with the default path), exactly the 16 result files, test data
  and summary whose hashes are pinned in the script, and `--sample-size` of at least 10.
  Every other run (custom, subset, failed, interrupted) leaves it alone.
- Changing the config or a pinned input therefore needs a reviewed change to the
  `APPROVED_*` hashes in `scripts/rescore_predictions.py`. A unit test fails until then.
- Exit status: 0 passed (or metric code fetched), 1 acceptance failed, 2 could not run.
- Replacing `latest.json` is the publication commit point. A terminal or cleanup failure after
  it (for other runs: after the run directory is in place) keeps the status 0 or 1; the message
  may be lost. A process that is killed, or interrupted in the instant after the replace, can
  still end with another status, so check `latest.json` then. Power loss is not covered.

Metric code is downloaded anonymously (no Hugging Face client or token) into
`.cache/metrics/`, at fixed commits, and every file is hash-checked before it is
imported. Three files come from the Hugging Face Hub; `nmt_bleu.py` comes from
`tensorflow/nmt` on GitHub, which `bleu.py` imports from. After the first download a
run needs no network. Set `HF_EVALUATE_OFFLINE=1` to keep `evaluate` itself offline
(`HF_HUB_OFFLINE` does not control it).

Paths come from `configs/phase0.toml` and can be overridden with `--results-dir`,
`--test-data`, `--summary` and `--output-dir`. Output must stay under `reports/` and
must not contain any input. The config cannot change the acceptance file or the three
prompts, or raise the tolerance above 0.001.

Commit only the run that `latest.json` points to.

Findings: [`reports/phase0/BASELINE.md`](reports/phase0/BASELINE.md).

## Dependencies

`pyproject.toml` declares what is needed; `requirements/dev.lock` pins it with hashes.
To change a dependency, edit `pyproject.toml`, then:

```powershell
.\.venv\Scripts\uv.exe pip compile pyproject.toml --universal --extra dev --generate-hashes -c requirements/local.lock -o requirements/dev.lock
```

`local.lock` is the frozen Phase 0 environment, and the baseline manifest records its digest.
Do not regenerate it. It also constrains `dev.lock`, so shared packages keep the same versions.

**Colab (from Phase 2):** do not install the lock files there. Keep Colab's CUDA build of
torch, install only the extras a run needs, and record the installed versions with the run.
