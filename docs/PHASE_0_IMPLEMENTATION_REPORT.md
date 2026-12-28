# SciSum: Phase 0 implementation report

**Date:** 2026-12-25, updated 2026-12-27 · **Branch:** `scisum` · **Base commit:** `6f88710` · **State:** uncommitted

This report describes what was built and verified, including what went wrong and what is missing.
It describes the implementation **after** the review fixes. Results from the first version are kept
and marked as historical. Fix details are in
[`PHASE_0_REMEDIATION_REPORT.md`](PHASE_0_REMEDIATION_REPORT.md).
All paths are relative to the repository root unless stated otherwise.

**Contents:** [1 Summary](#1-executive-summary) · [2 Structure](#2-project-structure) ·
[3 Implementation](#3-detailed-implementation) · [4 Environment](#4-environment-and-dependency-management) ·
[5 Pipeline](#5-evaluation-pipeline) · [6 Testing](#6-testing-and-verification) ·
[7 Results](#7-experimental-results) · [8 Reproduction](#8-reproducibility-guide) ·
[9 Acceptance](#9-acceptance-criteria) · [10 Limitations](#10-limitations-and-remaining-issues) ·
[11 Knowledge transfer](#11-knowledge-transfer) · [12 Next steps](#12-next-steps)

---

## 1. Executive summary

### Objective

Establish a **reproducible baseline** before building the product: show that the evaluation
numbers in the research repository can be recomputed from the stored predictions, in a pinned
environment, without loading any language model.

### What was implemented, and why

| What | Why |
| --- | --- |
| A new application root, `scisum/` | Keeps product code apart from research history |
| A locked Python 3.11 environment with package hashes | The research code pinned nothing |
| `scisum/scripts/rescore_predictions.py` | Recomputes BLEU, ROUGE and word counts for 16 stored result files |
| `scisum/scripts/metric_code.py` | Downloads metric code anonymously and verifies it before import |
| 129 unit and 5 integration tests with network access blocked | Protects the scoring rules and safety guards |
| Immutable run directories and a `latest.json` pointer | Makes each run auditable and protects the baseline |
| Layout rules added to `CLAUDE.md` and the V2 plan | Records the structural decision |

### Status

**Implemented and remediated; awaiting independent re-review.**

- The first version had defects found by an independent review ([section 10](#10-limitations-and-remaining-issues)).
- Nothing is committed, so reproduction from a real fresh clone is **not verified**.

### Headline results

- All 9 acceptance values are within 0.001 of `results/result_summary.csv` (largest difference 0.00044).
- All **427,008** recomputed per-row values equal the stored ones, across 16 files.
- Nine summary word counts differ. An "empty output = 0 words" rule accounts for them.

---

## 2. Project structure

```text
scisum/
├── README.md
├── pyproject.toml
├── configs/phase0.toml
├── requirements/{build.in, build.lock, local.lock}
├── scripts/{rescore_predictions.py, metric_code.py}
├── tests/{conftest.py, unit/, integration/}
└── reports/phase0/
    ├── BASELINE.md
    ├── latest.json          names the canonical run
    └── runs/<run id>/{scores.csv, manifest.json}
```

Git ignores `scisum/.venv/`, `scisum/.cache/`, test and bytecode caches, and `scisum/*.zip`.
Outside `scisum/`, Phase 0 touches only `.gitignore`, `CLAUDE.md` and `docs/`
(including [`PROGRESS.md`](PROGRESS.md)).

| | Research (historical) | SciSum (new) |
| --- | --- | --- |
| Location | Repository root, `dataset/`, `results/` | `scisum/` |
| Dependencies | Unpinned, listed in the root README | `scisum/pyproject.toml` and locks |
| Access | Source of truth, never written | Reads research files through configurable paths |
| Imports | Unchanged | Does not import research modules |

`scisum/src/scisum/` does **not** exist yet. It is created in Phase 1.

---

## 3. Detailed implementation

```mermaid
flowchart LR
    CFG[configs/phase0.toml] --> S[rescore_predictions.py]
    D[(dataset, results)] -->|read only| S
    HUB[HF Hub and tensorflow/nmt] -->|fixed commits| M[metric_code.py]
    M -->|verified, then imported| S
    S --> R[reports/phase0/runs/id]
    S -->|approved baseline only| L[latest.json]
```

| Part | Responsibility |
| --- | --- |
| `load_config`, `validate_settings` | Parse TOML; reject anything that weakens the gate |
| `read_input`, `parse_csv`, `check_*`, `stored_values`, `summary_values` | Read text, hash the parsed bytes, validate before scoring |
| `bleu_score`, `rouge_scores`, `word_count` | The scoring rules of `evaluation.py` |
| `compare_file`, `acceptance` | Per-row and mean comparison; the pass or fail decision |
| `check_output_dir`, `publish_run`, `update_pointer` | Protect inputs; write one immutable run; move the pointer |
| `approved_baseline`, `run_scope` | Decide whether a run is `full`, `subset` or `custom` |
| `metric_code.verified_sources`, `load_metric` | Anonymous download, hash check, import |

**Scope rule.** A run is `full` only with the shipped config, no path overrides, a spot check of
at least 10, and exactly the pinned result, test and summary files. Only a passing `full` run
writes `latest.json`. The pins are the `APPROVED_*` constants in the script.

**Gate.** Acceptance file `Qwen2.5-1.5B-Instruct`, the three prompts, tolerance at most 0.001,
each of the nine values compared exactly once.

**Configuration.** `configs/phase0.toml` holds paths, gate settings, the summary column mapping,
and the revision and file hashes of both metrics. TOML is used because `tomllib` is standard.

**Tests.** `tests/unit` uses synthetic data and fake metrics. `tests/integration` runs the CLI in
a child process with the real metric code. `tests/conftest.py` blocks sockets at load time.

| Decision | Alternative | Trade-off |
| --- | --- | --- |
| Re-implement the scoring rules | Import `evaluation.py` | Importing needs torch and SciBERT. Cost: duplicated rules |
| Call `_compute` | Call `compute()` | About 0.3 s per ROUGE row with `compute()`. Cost: a private method |
| Import verified metric files directly | `evaluate.load` | `evaluate.load` runs code before it can be checked |
| Immutable runs and a pointer | Overwrite fixed files | No mismatched pairs. Cost: run directories accumulate |
| Pin the approved inputs in code | Trust the config | A config cannot claim to be the baseline. Cost: a code change to re-approve |
| `uv pip compile --universal` | `pip-tools`, `pip freeze` | One lock for Windows and Linux |
| Normalize CRLF when reading | Add `.gitattributes` | Leaves existing checkouts untouched |

---

## 4. Environment and dependency management

### Python

Python **3.11.1**, in `scisum/.venv`. The machine's default is 3.15, so `py -3.11` must be used.

### Dependencies

| Package | Locked | Why it is needed |
| --- | --- | --- |
| `evaluate` | 0.4.6 | Loads the BLEU and ROUGE metrics, as the research code did |
| `rouge-score` | 0.1.2 | ROUGE implementation used by `evaluate` |
| `nltk` | 3.10.4 | Required by the ROUGE stack |
| `absl-py` | 2.5.1 | The ROUGE metric script requires it |
| `numpy` | 2.4.6 (Python < 3.12), 2.5.5 (3.12+) | Rounding rule; also used by pandas |
| `pandas` | 3.1.2 | CSV reading and reporting |
| `pytest` (dev) | 9.2.0 | Tests |
| `uv` (dev) | 0.14.0 | Generates the lock |

Important transitive packages: `datasets` 5.2.0, `huggingface-hub` 2.8.0, `pyarrow` 27.0.0.
**Not installed:** torch, transformers, spaCy, bert-score.

### Lock generation

```bash
uv pip compile pyproject.toml --universal --extra eval --extra dev \
  --generate-hashes -o requirements/local.lock
uv pip compile requirements/build.in --universal --generate-hashes -o requirements/build.lock
```

`pyproject.toml` states what the project needs; the lock states exactly what gets installed.
`pip install --require-hashes` rejects any file whose hash differs from the lock.

`build.lock` pins the tools that build `rouge-score` from source; install it first, then
`local.lock` with `--no-build-isolation`. The metric files are outside both locks; they are
pinned by hash in `phase0.toml`.

### Local CPU and Google Colab

| | Local CPU (implemented) | Colab GPU (planned, not tested) |
| --- | --- | --- |
| Work | Scoring, tests | Benchmarking, training, BERTScore |
| Torch | Not installed | Keep Colab's CUDA build |
| Install | `local.lock` | Only the extras a run needs, **never** `local.lock` |
| Record | `manifest.json` | Installed versions per run |

---

## 5. Evaluation pipeline

### 5.1 Execution flow

```mermaid
sequenceDiagram
    participant U as User
    participant M as main()
    participant E as evaluate
    participant R as run()
    participant D as Disk
    U->>M: rescore_predictions.py
    Note over M,E: metric files are verified first
    M->>D: load_config(phase0.toml)
    M->>M: check_output_dir
    M->>E: metric_code.load_metric(bleu, rouge)
    M->>R: run(config, bleu, rouge)
    R->>D: read test data and summary
    loop 16 result files
        R->>D: read_text_csv
        R->>R: check_alignment
        R->>R: compare_file (recompute, aggregate)
        R->>E: spot check through compute()
    end
    R->>R: acceptance()
    R->>D: write runs/id, then latest.json if approved and passed
    R-->>U: PASS or FAIL, exit status
```

### 5.2 Loading

Each `results/<model>-evaluation.csv` holds the test rows, one output column per prompt
(`standard_prompt`, `cot_prompt`, `dsp_prompt`) and the stored metric columns.

### 5.3 Preprocessing and normalization

| Step | Problem it solves |
| --- | --- |
| CRLF to LF | Git rewrites line endings on this machine, including inside quoted fields |
| `dtype=str`, `keep_default_na=False` | pandas would turn an empty cell or the text `NA` into `NaN`, later scored as the string `nan` |
| Alignment check | Scoring against the wrong reference would give plausible but wrong numbers |

No text cleaning is applied: no lowercasing, stripping or removal of reasoning text. The aim is
to reproduce history, not improve it.

### 5.4 Metrics

| Metric | Rule |
| --- | --- |
| BLEU | Sentence-level, up to 4-grams, no smoothing, `tokenizer_13a`, unrounded per row |
| ROUGE-1 / ROUGE-L | F-measure, no stemming, rounded to 3 decimals per row |
| Word count | Split on a single space; an empty string counts as 1 |
| Empty or whitespace-only output | BLEU and ROUGE are 0 |

### 5.5 Aggregation and comparison

The mean of each per-row column over all 2,224 rows is compared with the summary value, and each
recomputed row with its stored value (threshold `1e-9`). `status` is `ok`, `differs` or
`not_compared`.

A second word-count record, `words_count_empty_as_zero`, tests the explanation in section 7.

Sentence counts and BERTScore are **not recomputed**. Only the means of their stored columns are
compared with the summary.

### 5.6 Error handling

| Situation | Exit |
| --- | --- |
| Acceptance passes | 0 |
| Run completes, acceptance fails (reports written) | 1 |
| Bad usage, config, schema, blank or non-finite value, metric code, output path, missing dependency, interrupt, unexpected error | 2 |

---

## 6. Testing and verification

### 6.1 Tests

Current: **129 unit tests and 5 integration tests passed, 0 failed, 0 skipped** (2026-12-27).
`tests/unit/test_rescore.py` has 118 cases, `tests/unit/test_metric_code.py` 11 and
`tests/integration/test_cli.py` 5.

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest tests\integration
```

Code coverage was not measured. No linter or type checker was run.

#### Historical: the first version


39 test cases in `scisum/tests/test_rescore.py`. **39 passed, 0 failed, 0 skipped.**

| Test | Cases | Verifies |
| --- | ---: | --- |
| `test_network_is_blocked` | 1 | The network guard works |
| `test_missing_value_lookalikes_stay_text` | 5 | `nan`, `NA`, `None`, `null`, `N/A` stay text |
| `test_crlf_and_lf_files_read_and_hash_the_same` | 1 | Line-ending independence |
| `test_missing_input_is_reported` | 1 | Clear error for a missing file |
| `test_misaligned_results_are_rejected` | 4 | Row count, URL order, reference, missing column |
| `test_rouge_ties_round_as_in_the_stored_results` | 3 | NumPy tie rounding |
| `test_empty_prediction_scores_zero_without_calling_the_metric` | 1 | Empty-output rule |
| `test_rouge_is_rounded_per_row_and_bleu_is_not` | 1 | Rounding asymmetry |
| `test_word_count_splits_on_single_spaces` | 4 | Exact word-count rule |
| `test_public_api_check_finds_a_differing_row` | 1 | The spot check can fail |
| `test_sample_positions` | 4 | Sample selection edge cases |
| `test_matching_scores_pass_and_inputs_are_untouched` | 1 | Passing run; inputs byte-identical |
| `test_manifest_records_script_hash_and_git_state` | 1 | Provenance fields; no absolute input paths |
| `test_two_runs_write_identical_scores` | 1 | Deterministic output |
| `test_difference_beyond_tolerance_fails` | 1 | Exit 1 and `differs` |
| `test_acceptance_needs_every_value_compared` | 1 | No pass by omission |
| `test_stored_column_that_disagrees_is_counted` | 1 | Per-row mismatch detection |
| `test_empty_outputs_counted_as_zero_words` | 1 | Both word-count variants |
| `test_output_outside_reports_is_refused` | 3 | Output guard, including `..` |
| `test_output_inside_an_input_directory_is_refused` | 1 | Inputs protected |
| `test_changed_metric_code_is_refused` | 1 | Hash check |
| `test_shipped_config_loads_and_points_at_the_research_files` | 1 | The real config is wired correctly |

The first version did not test `main()`, metric loading or the real BLEU and ROUGE code.

### 6.2 Commands executed and results (historical, first version)

Run from `scisum/` unless noted, mostly in Git Bash. Read-only inspection commands are omitted.

| # | Command | Result |
| ---: | --- | --- |
| 1 | `py -3.11 -m venv .venv`, `pip install uv` | Python 3.11.1, uv 0.14.0 |
| 2 | `uv pip compile ... -o requirements/local.lock` | 53 packages resolved |
| 3 | `pip install --require-hashes -r requirements/local.lock`, `pip check` | Installed; no broken requirements |
| 4 | Download and read the two metric scripts | No network or process calls found in their imports and code |
| 5 | Timing on 100 rows | ROUGE `compute()` 294 ms/row, `_compute` 0.76 ms/row, identical on the sample |
| 6 | `python -m pytest -q` | 36 passed |
| 7 | `python scripts/rescore_predictions.py` | PASS, but 18 ROUGE rows differed from stored values; 4 min 51 s |
| 8 | Investigation of those rows | All 18 on a .0005 tie; `compute()` matched history, the shortcut did not |
| 9 | Fix, re-lock, `pytest -q` | 39 passed |
| 10 | Full run 1 | PASS, 0 per-row differences |
| 11 | New venv from the lock, `pip check`, `pytest` | 39 passed; no torch, transformers, spaCy or bert-score |
| 12 | Full run 2 with `HF_HUB_OFFLINE=1`, `cmp` | PASS, `scores.csv` identical. That flag does **not** make `evaluate` offline, so this run is not offline evidence |
| 13 | `sha256sum -c` over 48 tracked files (root) | Only `.gitignore` differs |
| 14 | Input hashes against `git show HEAD:<path>` | All 18 identical |
| 15 | `python -m pytest -v -p no:cacheprovider` (for this report) | 39 passed in 2.95 s |
| 16 | `--config does-not-exist.toml` | Traceback, **exit 1** (should be 2) |
| 17 | `--files nope` | Clear error, exit 2 |
| 18 | Reproduction from a scratch copy | **Not verified:** no result was recorded. See 6.4 |

No unit test failed at any point. The defect in row 7 passed the unit tests and the acceptance
check; the all-row comparison exposed it.

### 6.3 Reproducibility evidence

- Two full runs in the repository produced byte-identical `scores.csv`, SHA-256
  `4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9`.
- The canonical `manifest.json` records the hash of the script that produced it.
- Offline evidence: with `HF_EVALUATE_OFFLINE=1`, `HF_HUB_OFFLINE=1` and sockets blocked in the
  process, full runs passed with 0 network attempts.
- Inputs hash identically to the committed files.

### 6.4 Reproduction from a scratch copy

The original attempt left no recorded result, so it is **not verified**.

Performed on 2026-12-27, after the review fixes:

The working-tree files that Git would include (tracked and untracked, without the run
directories and `latest.json`) were copied to an empty directory outside the repository, and the
steps of section 8 were followed with a new virtual environment and an empty metric cache.

| Step | Result |
| --- | --- |
| Install `build.lock`, then `local.lock`; `pip check` | Exit 0; no broken requirements |
| Unit tests | 129 passed |
| `--fetch-metrics` (real anonymous download) | Exit 0 |
| Integration tests | 5 passed |
| Full run with `HF_EVALUATE_OFFLINE=1` | PASS, 9/9; `latest.json` written |
| `scores.csv` SHA-256 | `4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9`, equal to the canonical one |

This is **not** a fresh clone: the copy has no Git metadata, so its manifest records null commit
fields and a Git error. Sockets were not blocked in this run.

---

## 7. Experimental results

### 7.1 Acceptance values: Qwen2.5-1.5B-Instruct

| Prompt | Metric | Recalculated | Historical | Difference |
| --- | --- | ---: | ---: | ---: |
| standard | ROUGE-1 | 0.280368 | 0.280 | 0.000368 |
| standard | ROUGE-L | 0.207955 | 0.208 | 0.000045 |
| standard | BLEU | 0.018411 | 0.018 | 0.000411 |
| CoT | ROUGE-1 | 0.281937 | 0.282 | 0.000063 |
| CoT | ROUGE-L | 0.210308 | 0.210 | 0.000308 |
| CoT | BLEU | 0.019368 | 0.019 | 0.000368 |
| DSP | ROUGE-1 | 0.280344 | 0.280 | 0.000344 |
| DSP | ROUGE-L | 0.207347 | 0.207 | 0.000347 |
| DSP | BLEU | 0.019440 | 0.019 | 0.000440 |

### 7.2 All nine summary-covered models

Each cell is **recalculated / historical**. "Max diff" is over the three prompts.

**ROUGE-1**

| Model | Standard | CoT | DSP | Max diff |
| --- | --- | --- | --- | ---: |
| Falcon3-1B | 0.083 / 0.083 | 0.084 / 0.084 | 0.085 / 0.085 | 0.000442 |
| Falcon3-7B | 0.083 / 0.083 | 0.083 / 0.083 | 0.084 / 0.084 | 0.000405 |
| Falcon3-Mamba-7B | 0.326 / 0.326 | 0.326 / 0.326 | 0.331 / 0.331 | 0.000488 |
| Llama-3.1-8B | 0.356 / 0.356 | 0.355 / 0.355 | 0.360 / 0.360 | 0.000231 |
| Llama-3.2-1B | 0.339 / 0.339 | 0.340 / 0.340 | 0.338 / 0.338 | 0.000460 |
| Mistral-7B | 0.330 / 0.330 | 0.332 / 0.332 | 0.332 / 0.332 | 0.000353 |
| Phi-3.5-mini | 0.304 / 0.304 | 0.307 / 0.307 | 0.314 / 0.314 | 0.000293 |
| Qwen2.5-1.5B | 0.280 / 0.280 | 0.282 / 0.282 | 0.280 / 0.280 | 0.000368 |
| Qwen2.5-7B | 0.306 / 0.306 | 0.316 / 0.316 | 0.312 / 0.312 | 0.000331 |

**ROUGE-L**

| Model | Standard | CoT | DSP | Max diff |
| --- | --- | --- | --- | ---: |
| Falcon3-1B | 0.065 / 0.065 | 0.065 / 0.065 | 0.067 / 0.067 | 0.000468 |
| Falcon3-7B | 0.062 / 0.062 | 0.062 / 0.062 | 0.062 / 0.062 | 0.000149 |
| Falcon3-Mamba-7B | 0.252 / 0.252 | 0.250 / 0.250 | 0.257 / 0.257 | 0.000461 |
| Llama-3.1-8B | 0.274 / 0.274 | 0.275 / 0.275 | 0.279 / 0.279 | 0.000495 |
| Llama-3.2-1B | 0.258 / 0.258 | 0.257 / 0.257 | 0.253 / 0.253 | 0.000132 |
| Mistral-7B | 0.246 / 0.246 | 0.250 / 0.250 | 0.247 / 0.247 | 0.000352 |
| Phi-3.5-mini | 0.229 / 0.229 | 0.230 / 0.230 | 0.236 / 0.236 | 0.000195 |
| Qwen2.5-1.5B | 0.208 / 0.208 | 0.210 / 0.210 | 0.207 / 0.207 | 0.000347 |
| Qwen2.5-7B | 0.237 / 0.237 | 0.245 / 0.245 | 0.239 / 0.239 | 0.000414 |

**BLEU**

| Model | Standard | CoT | DSP | Max diff |
| --- | --- | --- | --- | ---: |
| Falcon3-1B | 0.008 / 0.008 | 0.008 / 0.008 | 0.008 / 0.008 | 0.000457 |
| Falcon3-7B | 0.007 / 0.007 | 0.008 / 0.008 | 0.008 / 0.008 | 0.000385 |
| Falcon3-Mamba-7B | 0.034 / 0.034 | 0.034 / 0.034 | 0.035 / 0.035 | 0.000304 |
| Llama-3.1-8B | 0.048 / 0.048 | 0.049 / 0.049 | 0.051 / 0.051 | 0.000495 |
| Llama-3.2-1B | 0.043 / 0.043 | 0.041 / 0.041 | 0.038 / 0.038 | 0.000463 |
| Mistral-7B | 0.040 / 0.040 | 0.041 / 0.041 | 0.039 / 0.039 | 0.000496 |
| Phi-3.5-mini | 0.020 / 0.020 | 0.022 / 0.022 | 0.023 / 0.023 | 0.000485 |
| Qwen2.5-1.5B | 0.018 / 0.018 | 0.019 / 0.019 | 0.019 / 0.019 | 0.000440 |
| Qwen2.5-7B | 0.025 / 0.025 | 0.029 / 0.029 | 0.025 / 0.025 | 0.000179 |

The other seven files (DeepSeek-R1-Distill-Qwen-14B, gemma-3-1b-it, Llama-3.2-3B,
Qwen2.5-0.5B, Qwen3-0.6B, 1.7B and 4B) have no historical summary. Their scores are in
[`BASELINE.md`](../scisum/reports/phase0/BASELINE.md) and equal their stored per-row values.

### 7.3 Record counts

432 records (16 files × 3 prompts × 9 metrics): **318 `ok`, 9 `differs`, 105 `not_compared`**.
The 105 are stored-only metrics and the empty-as-zero variant for the seven files without a
summary.

### 7.4 Discrepancy: word counts

| Model | Prompt | Empty outputs | Stored mean | Empty as 0 | Historical |
| --- | --- | ---: | ---: | ---: | ---: |
| Falcon3-1B | standard | 1663 | 5.8970 | 5.1493 | 5.149 |
| Falcon3-1B | CoT | 1663 | 6.5184 | 5.7707 | 5.771 |
| Falcon3-1B | DSP | 1665 | 6.6326 | 5.8840 | 5.884 |
| Falcon3-7B | standard | 1662 | 8.2936 | 7.5463 | 7.546 |
| Falcon3-7B | CoT | 1662 | 8.5283 | 7.7810 | 7.781 |
| Falcon3-7B | DSP | 1665 | 8.3170 | 7.5683 | 7.568 |
| Qwen2.5-7B | standard | 5 | 20.2986 | 20.2963 | 20.296 |
| Qwen2.5-7B | CoT | 12 | 21.2199 | 21.2145 | 21.214 |
| Qwen2.5-7B | DSP | 2 | 19.8381 | 19.8372 | 19.837 |

### 7.5 Confirmed findings and hypotheses

**Confirmed by measurement**

- The stored per-row BLEU, ROUGE and word counts follow from the stored predictions.
- Counting empty outputs as 0 words reproduces all nine historical means within 0.0005. Plain
  `str.split()` does not (Qwen2.5-7B standard gives 20.326, not 20.296).
- Every other mean, including BERTScore and sentence counts from stored columns, is within
  0.0005, consistent with 3-decimal rounding of the summary.
- The 18 early ROUGE differences came from tie rounding in the new script.
- Falcon3 1B and 7B returned nothing for about 75% of papers.
- DeepSeek and Qwen3 outputs contain `<think>` tags (about 96% to 100% of rows).
- Llama 3.2 outputs often begin with a stray `assistant` header (1,659 to 1,666 rows for 1B,
  2,206 for 3B).

**Hypotheses (not confirmed)**

- *How the summary was built.* The script or notebook step is not in the repository, so the
  empty-as-zero rule is inferred from the numbers.
- *Why Falcon outputs are empty.* The likely cause is batched generation with **right padding**
  at batch size 4. Supporting evidence, for the standard prompt: in 551 of 556 blocks of four rows
  exactly one output is non-empty, and in 462 blocks it is the row with the longest title plus
  abstract (25% would be expected by chance). Character length only approximates token length,
  and no model was run, so this remains a hypothesis. Neither `summarizer.py` nor `llm_loader.py`
  sets `padding_side`. The checked-in `main.py` uses `batch_size=128`, so the run behind these files
  must have used a different setting.

### 7.6 What these numbers do not mean

They show that the arithmetic is reproducible, **not** that the summaries are good or that
generation is reproducible. Model revisions and generation settings were never saved. The test
split was already used to compare prompts and models, so treat the figures as historical.

---

## 8. Reproducibility guide

> **A fresh clone does not yet contain `scisum/`.** These steps work after the Phase 0 files are
> committed (and pushed, if cloning from GitHub).

Needs Git, Python 3.11, and network access for packages and the first metric download
(`huggingface.co` and `raw.githubusercontent.com`).

```powershell
git clone https://github.com/Alireza-Esmaeili-Fridouni/Summarization.git
cd Summarization
git checkout scisum
cd scisum

py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements\build.lock
.\.venv\Scripts\python.exe -m pip install --require-hashes --no-build-isolation -r requirements\local.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\rescore_predictions.py --fetch-metrics
.\.venv\Scripts\python.exe -m pytest tests\integration

$env:HF_EVALUATE_OFFLINE = "1"   # keeps evaluate offline; HF_HUB_OFFLINE does not
.\.venv\Scripts\python.exe scripts\rescore_predictions.py
```

Expected: 129 and 5 tests pass, and the run ends with
`Acceptance (Qwen2.5-1.5B-Instruct): PASS, 9/9 values` after about 5 minutes. On Linux or macOS
use `python3.11` and `.venv/bin/python` (**not tested**).

| Option | Effect |
| --- | --- |
| `--config`, `--results-dir`, `--test-data`, `--summary` | Other settings or read-only inputs; the run is not canonical |
| `--output-dir` | Must stay under `scisum/reports/` |
| `--files NAME ...` | A subset including the acceptance file; not canonical |
| `--sample-size` | Spot-check rows per file and prompt (default 10; lower is not canonical) |
| `--fetch-metrics` | Download and verify the metric code, then stop |

**`scores.csv` columns:** `file`, `prompt`, `metric`, `rows`, `empty_outputs`, `recomputed_mean`,
`stored_mean`, `summary_value`, `rows_differing_from_stored`, `max_row_difference`,
`diff_vs_summary`, `diff_vs_stored`, `status` (`ok`, `differs`, `not_compared`). Differing rows
are expected for `words_count_empty_as_zero`.

**`manifest.json` keys:** `run_id`, `created_utc`, `scope`, `settings`, `python`, `platform`,
`packages`, `git`, `script`, `metric_code_sha256`, `config`, `lock_sha256`, `inputs_sha256`,
`metrics`, `public_api_check`, `acceptance`, `scores_sha256`. The current canonical manifest says
`dirty: true` because nothing is committed.

---

## 9. Acceptance criteria

Current status. Criteria 14 and 18 **failed** in the first version.

| # | Criterion | Status | Evidence |
| ---: | --- | --- | --- |
| 1 | Exposed tokens confirmed revoked | **Passed** | Your confirmation; not independently checked |
| 2 | Clean Python 3.11 environment installs from a lock | **Passed** | New environment from both locks; `pip check` clean |
| 3 | ROUGE and BLEU match the summary within 0.001 | **Passed** | 9/9, maximum 0.00044 |
| 4 | Unit tests pass without network | **Passed** | 129 passed with sockets blocked |
| 5 | Other differences reported; tolerance unchanged | **Passed** | Section 7; tolerance is still 0.001 |
| 6 | Two runs give identical scores | **Passed** | Section 6.3 |
| 7 | Historical artifacts unchanged, not moved or duplicated | **Passed** | 47 of 48 tracked files identical; the 48th is `.gitignore` |
| 8 | New work inside `scisum/` | **Passed** | Outside it: planning docs and `.gitignore`, as allowed |
| 9 | Configurable read-only paths | **Passed** | Config and options; inputs only opened for reading (not OS-enforced) |
| 10 | New results in `scisum/reports/` | **Passed** | `check_output_dir` |
| 11 | Own `pyproject.toml`, lock and README | **Passed** | Present |
| 12 | `CLAUDE.md` and V2 plan updated | **Passed** | Layout sections |
| 13 | Manifest records script hash and Git status | **Passed** | Canonical `manifest.json` |
| 14 | `docs/PROGRESS.md` created | **Passed** | [`PROGRESS.md`](PROGRESS.md) |
| 15 | No LLM downloaded or trained | **Passed** | No torch or transformers; only metric scripts fetched |
| 16 | Only Phase 0 directories | **Passed** | No `src/`, `app/` or `notebooks/` |
| 17 | No commit, push or Phase 1 | **Passed** | `HEAD` is still `6f88710` |
| 18 | Exit status follows the documented contract | **Passed** | Unit and integration tests |
| 19 | Works from a real fresh clone | **Not verified** | Files are uncommitted |
| 20 | Works on Linux or Colab | **Not verified** | Not run |

---

## 10. Limitations and remaining issues

### Defects found in the first version (historical, since fixed)

| Defect | Source |
| --- | --- |
| Acceptance could pass with missing or repeated values | Review H1 |
| Metric code ran before it was verified | Review H2 |
| A configured input could be overwritten | Review H3 |
| Blank or cancelling row differences reported as `ok` | Review M1 |
| Subset or interrupted runs damaged the report | Review M2 |
| Manifest did not describe the parsed bytes or settings | Review M3 |
| Invalid input exited 1, the code for failed acceptance | Original report, review M4 |
| Downloads could use a cached token | Review M5 |
| No test of the real metrics | Review M6 |
| Missing `PROGRESS.md`, placeholders, wrong offline flag | Original report, review L2, L3 |

### Current limitations

- Depends on the private `_compute` method and on `evaluate`'s class layout; the lock pins both.
- Scoring rules are duplicated from `evaluation.py`; a change there would not propagate.
- The spot check alone is weak: 434 rows missed the tie defect.
- Sentence counts and BERTScore are not recomputed.
- Concurrent full runs: the last to finish takes the pointer. No protection against power loss.
- A killed process can leave `.staging-*` or `.latest-*.tmp` (ignored by Git).
- Import-time errors other than a missing dependency still exit 1.
- The symlink and junction branches of the output guard have no test.
- Only Windows and Python 3.11 were run.
- A root folder named `scisum/` could shadow the future package. Check this in Phase 1.
- No LICENSE; dataset and model licences are unchecked.

---

## 11. Knowledge transfer

### 11.1 For a developer new to the codebase

The research code asked many models to summarize 2,224 papers in one sentence and saved every
output with its scores. Phase 0 asks a narrow question: *if we score those saved outputs again,
do we get the same numbers?*

1. Read `scisum/configs/phase0.toml` to see what goes in and out.
2. Read `run()` in `scisum/scripts/rescore_predictions.py`; it is the table of contents.
3. Read `bleu_score`, `rouge_scores` and `word_count` for the scoring rules.
4. Read `compare_file` and `acceptance` for how pass or fail is decided.
5. Read the tests as executable examples.

### 11.2 Software engineering concepts used

| Concept | Where |
| --- | --- |
| Separating declared from locked dependencies | `pyproject.toml` and `local.lock` |
| Supply-chain pinning by hash | Lock hashes; verify-before-import of metric files |
| Configuration outside code | `phase0.toml` with command-line overrides |
| Dependency injection and test doubles | `run(config, bleu, rouge)`, `FakeBleu`, `FakeRouge` |
| Immutable data objects | `@dataclass(frozen=True)` |
| Fail-fast validation | `check_alignment` |
| Data provenance | `manifest.json` |
| Deterministic output | Sorted files, fixed float format, LF endings |
| Defensive path handling | `resolve()` then `is_relative_to()` |
| Domain exception and exit codes | `RescoreError` (with the gap noted above) |

### 11.3 Concepts to understand for an interview

- **BLEU:** n-gram precision with a brevity penalty. Without smoothing, one sentence with no
  matching 4-gram scores 0, which is why the means here are so low. A mean of sentence BLEU is not
  corpus BLEU.
- **ROUGE-1 and ROUGE-L:** unigram overlap, and longest common subsequence.
- **BERTScore:** similarity of contextual embeddings. Similarity is not factual correctness.
- **Reproducibility levels:** recomputing metrics is weaker than regenerating outputs.
- **Floating point and ties:** `0.0875` is stored slightly below its decimal value; NumPy and
  Python round it differently.
- **Test set contamination:** a split used for selection is no longer unbiased.
- **Padding side:** decoder-only models need left padding for batched generation.

### 11.4 Interview questions and answers

**Q1. What did you do before building the product, and why?**
I re-scored 16 files of stored predictions in a locked environment. Without a trustworthy
baseline, later comparisons with a fine-tuned model would mean little.

**Q2. Did you reproduce the research results?**
The metrics, yes: all 427,008 recomputed per-row values matched. The generation, no: I ran no
model, and the original revisions and settings were not recorded.

**Q3. Tell me about a bug you found.**
My faster scoring path disagreed with history by 0.001 on 18 rows. All sat on a .0005 tie.
`evaluate` returns a NumPy float, which rounds 0.0875 to 0.088; Python gives 0.087. Unit tests,
the acceptance check and a 434-row spot check had all passed. Comparing every row found it.

**Q4. Why not call `compute()` directly?**
It took about 0.3 s per ROUGE row, mostly bootstrap resampling that does nothing for one example.
`_compute` was hundreds of times faster. It is private, so I pinned the version, spot-check against
`compute()`, and compare every row with history.

**Q5. How do you test code that depends on downloaded metrics?**
Unit tests pass fake metric objects. Separate integration tests run the CLI with the real,
verified code. Both block sockets.

**Q6. What is the difference between `pyproject.toml` and the lock file?**
The first states direct requirements; the second pins every package, including transitive ones,
with hashes.

**Q7. What data problems did you handle?**
Git converting LF to CRLF inside CSV fields, and pandas reading empty or `NA` text as missing
values. Either can silently change what is scored.

**Q8. A summary table disagreed with your numbers. What did you do?**
I located it to word counts in three models, tested a rule (empty counts as 0) that reproduces all
nine values, checked that a simpler alternative does not, and labelled it an inference. I did not
edit the historical files or loosen the tolerance.

**Q9. Why were most Falcon outputs empty?**
My hypothesis is right padding in batched generation: usually only one row in each block of four
has output, mostly the longest input. I have not rerun the model, so it is unproven.

**Q10. How do you know you did not damage the research data?**
I hashed all tracked files before implementing and compared afterwards: only `.gitignore` changed.

**Q11. What would you improve?**
Run it on Linux in CI, test the link branches of the output guard, and split the script into
the package in Phase 1.

**Q12. Why is the existing test split not enough to claim the fine-tuned model is better?**
It was already used to choose prompts and models. The plan adds a validation split and an
independent external set.

---

## 12. Next steps

1. Independent re-review.
2. Approve the commit, then push.
3. Verify from a real fresh clone and re-run from a committed tree.

Before pushing to a public repository, note that the planning documents would become public,
including the IDs of the commits that held the (now revoked) tokens.

Phase 1 (not started): create `scisum/src/scisum/` with prompts, metadata schema and output
validation; add CI on Python 3.11 and Colab's current version; test that the package never
depends on Colab.
