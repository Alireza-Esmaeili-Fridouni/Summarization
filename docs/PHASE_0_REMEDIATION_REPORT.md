# SciSum: Phase 0 remediation report

**Date:** 2026-12-27, second pass the same day · **Branch:** `scisum` · **Base commit:** `6f88710` · **State:** uncommitted

Inputs: [implementation report](PHASE_0_IMPLEMENTATION_REPORT.md), [Codex review](PHASE_0_CODE_REVIEW.md),
and the approved remediation plan with its six clarifications.
A second pass closed M2, L2 and L3, which the first version of this report left open.
Paths are relative to the repository root. Line numbers refer to the working tree after that pass.

**Verified** means a command was run and its output observed. **From code** means it follows from
reading the source and was not executed. **Assumption** is labelled where used.

---

## 1. Executive summary

**Objective:** resolve the review findings without widening Phase 0.

**Done**
- Acceptance settings are fixed and every required value must be finite and compared once.
- Metric code is downloaded anonymously and hash-checked **before** it is imported.
- Inputs cannot sit in the output tree; each run writes a new directory; `latest.json` names the last passing run of the approved baseline.
- Exit 1 now means only "acceptance failed".
- Unit and integration tests are separate. Build tools are locked.
- Scores are byte-identical to those before remediation.

**Status: all 13 findings are resolved in the working tree and await independent re-review.**
Nothing is committed, so a real fresh clone is still not verified.

---

## 2. Findings resolution matrix

| ID | Severity | Status |
| --- | --- | --- |
| H1 Acceptance passes with missing or repeated values | High | **Resolved** |
| H2 Metric code runs before it is verified | High | **Resolved** |
| H3 Output can overwrite an input | High | **Resolved** |
| M1 Row corruption reported as `ok` | Medium | **Resolved** |
| M2 Subset or interrupted runs damage the report | Medium | **Resolved** |
| M3 Manifest does not describe what was used | Medium | **Resolved** |
| M4 Invalid input exits like a metric failure | Medium | **Resolved** |
| M5 Downloads depend on ambient credentials | Medium | **Resolved** |
| M6 No test of the real metrics | Medium | **Resolved** |
| L1 Build tools not locked | Low | **Resolved** (Windows, Python 3.11) |
| L2 Wrong offline flag documented | Low | **Resolved** |
| L3 Placeholders and broken status link | Low | **Resolved** |
| L4 Untracked ZIP and caches | Low | **Resolved** |

"Reproduced" below refers to a script that drove the **original** code in disposable directories
(a copy taken before any edit). Test names are in `scisum/tests/unit/test_rescore.py` unless noted.
`S` = `scisum/scripts/rescore_predictions.py`, `MC` = `scisum/scripts/metric_code.py`.

### H1: acceptance values

| | |
| --- | --- |
| Problem (reproduced) | Blank ROUGE-1 summary cell: exit 0, "3/3 values". One prompt three times: 9 values, exit 0. `tolerance=inf`: exit 0 |
| Root cause | Only `None` was excluded, `max()` can ignore a later `NaN`, comparisons were counted rather than keyed, settings were unchecked |
| Solution | Keyed `(prompt, metric)` comparisons; finite values only; approved model, three prompts and tolerance ≤ 0.001 enforced |
| Changed | `S`: `validate_settings` (143), `load_config` (150), `finite_number` (236), `summary_values` (246), `acceptance` (462) |
| Tests | `test_unusable_required_summary_value_is_rejected` (20 cases), `test_absent_required_summary_row_is_rejected`, `test_duplicate_or_empty_prompts_are_rejected`, `test_repeated_comparison_keys_are_rejected`, `test_unapproved_tolerance_is_rejected`, `test_config_cannot_weaken_the_gate` |
| Evidence | These 34 cases failed on the original code and pass now |

### H2: metric verification order

| | |
| --- | --- |
| Problem (reproduced) | Altered code was rejected, but only after it had executed. An empty hash list was accepted |
| Root cause | `evaluate.load()` imports and instantiates before returning; the check ran afterwards |
| Solution | Require the exact file list, hash bytes as data, then import copies from a new temporary directory. `evaluate.load` is no longer used |
| Changed | New `MC`: `check_pin` (52), `verified_sources` (72), `_import_verified` (115), `load_metric` (154). Removed `verify_metric_files` and the old `load_metric` |
| Tests | `test_metric_code.py`: `test_altered_code_is_rejected_without_running`, `test_file_list_must_be_complete`, `test_revision_must_be_a_commit_id`, `test_bad_download_is_not_cached` |
| Evidence | Pass now. They cannot run on the original code (no `metric_code` module); the reproduction script covers the "before" state |

### H3: output collisions

| | |
| --- | --- |
| Problem (reproduced) | A summary file placed at `<output>/scores.csv` was overwritten; exit 0 |
| Root cause | Only the results and test-data folders were protected |
| Solution | No input may lie in the output tree; `runs/` must be a plain directory; `latest.json` must be unlinked and written by this tool; run files go to new directories |
| Changed | `S`: `check_output_dir` (556), `publish_run` (590); called again before writing |
| Tests | `test_input_inside_the_output_tree_is_refused` (3), `test_hard_linked_pointer_is_refused`, `test_unrelated_latest_json_is_not_overwritten` |
| Evidence | Failed before, pass now. The symlink and junction branches have **no test** |

### M1: row-level corruption

| | |
| --- | --- |
| Problem (reproduced) | A blank stored cell gave 0 differing rows. Cancelling changes gave 2 differing rows with `status=ok` |
| Root cause | `NaN` compares as not different; `status` looked only at means |
| Solution | Blank or non-finite stored cells stop the run (exit 2); any differing row gives `differs`. The gate still uses means |
| Changed | `S`: `stored_values` (363), `compare_file` (379), `add_differences` (432) |
| Tests | `test_unusable_stored_value_is_rejected` (4), `test_cancelling_row_differences_are_not_ok`, `test_absent_optional_summary_field_is_not_compared` |
| Evidence | First two failed before; all pass now. The real data has no blank or non-finite cells (scanned all 16 files) |

### M2: canonical report

| | |
| --- | --- |
| Problem (reproduced) | A subset run cut the report from 10 to 5 rows. An interrupted run left a manifest that did not match its CSV. After the first fix, a custom configuration could still move `latest.json` |
| Root cause | Fixed file names written in place; then a scope rule that trusted the config's own `summary_columns` |
| Solution | Immutable `runs/<id>/` and an atomic pointer. Only the approved baseline may write it: shipped config bytes, effective settings equal to the shipped ones (every path included), exactly the 18 pinned input files, spot check ≥ 10, no override, passed |
| Changed | `S`: constants (71–92), `publish_run` (590), `update_pointer` (613), `approved_baseline` (653), `run_scope` (660–681), `run` (791–795). `configs/phase0.toml` unchanged |
| Tests | `test_subset_run_…`, `test_failed_run_…`, `test_interrupted_run_…` (2), `test_custom_configuration_keeps_the_canonical_report` (7), `test_changed_inputs_or_coverage_…` (2), `test_shorter_mapping_and_fewer_models_…`, `test_smaller_spot_check_…`, `test_other_output_directory_gets_no_pointer`, `test_unapproved_config_creates_no_pointer`, `test_approved_baseline_matches_…`; integration `test_real_metrics_reproduce_fixed_values` |
| Evidence | Before the second fix, 12 of the new cases failed (one only because the function did not exist), and the shorter-mapping case, added afterwards, failed against a copy of the earlier script. All pass now. A real full run of the shipped baseline still took the pointer |
| Note | Re-approving a changed config or input needs an edit to the `APPROVED_*` hashes, by design |

The `other_mapping` variant (an added entry) already passed before the second fix.

### M3: provenance

| | |
| --- | --- |
| Problem (reproduced) | Editing an input during scoring changed the recorded hash; settings were absent; a path on another drive raised `ValueError` |
| Root cause | Files were reopened for hashing after scoring; `os.path.relpath` |
| Solution | Hash the parsed bytes; record settings and scope; record sanitized Git errors; anonymize outside paths |
| Changed | `S`: `run.load` (707–709), `relative` (495), `git_state` (509), manifest (757–758) |
| Tests | `test_manifest_hashes_the_bytes_that_were_parsed`, `test_manifest_records_effective_settings`, `test_path_outside_the_repository_is_anonymised`, `test_path_on_another_drive_does_not_raise`, `test_git_failure_is_recorded_without_paths` |
| Evidence | Failed before, pass now |

### M4: exit codes and invalid input

| | |
| --- | --- |
| Problem (reproduced) | Missing config and missing reference column raised uncaught errors (exit 1). Real BLEU raised `ZeroDivisionError` on a blank reference and on a whitespace prediction |
| Root cause | `main` caught only `RescoreError`; schemas were not validated |
| Solution | Validate early; translate errors; catch everything else in `main` as exit 2; whitespace-only prediction scores 0 |
| Changed | `S`: imports (37–46), `load_config`, `read_input` (204), `parse_csv` (213), `check_test_data` (225), `bleu_score` (294), `rouge_scores` (303), `execute` (809), `main` (837) |
| Tests | `test_bad_config_exits_2` (4), `test_bad_test_data_is_rejected` (4), `test_duplicate_summary_row_is_rejected`, `test_unexpected_failure_exits_2`, `test_missing_dependency_exits_2`, `test_whitespace_only_prediction_scores_zero_and_keeps_word_count`; integration `test_inputs_that_crashed_real_bleu` |
| Evidence | Pass now. Three `bad_test_data` cases already passed before, because the loose match "test data" also matched an alignment error |

### M5: anonymous downloads

| | |
| --- | --- |
| Problem (reproduced) | With an inherited token and `HF_HUB_DISABLE_IMPLICIT_TOKEN=0`, `evaluate`'s header builder added `Authorization` (fake token, no request sent) |
| Root cause | `os.environ.setdefault` keeps an existing value |
| Solution | Plain `urllib` GET with only a `User-Agent`; no Hugging Face client |
| Changed | `MC`: `_download` (62) |
| Tests | `test_download_sends_no_credentials` |
| Evidence | Passes; request headers are exactly `user-agent`. A real `--fetch-metrics` run exited 0 |

### M6: real-metric integration

| | |
| --- | --- |
| Problem | All tests used fakes; the network guard started after imports |
| Solution | Five CLI tests with the real pinned code; sockets blocked before the entry point is imported |
| Changed | New `scisum/tests/integration/test_cli.py`; `scisum/tests/conftest.py`; `scisum/pyproject.toml` |
| Evidence | 5 passed. Without the cache they **fail** with "run --fetch-metrics" (no skip). Fixed expected values include the 0.0875 tie |

### L1–L4

| ID | Root cause | Change | Verification | Status |
| --- | --- | --- | --- | --- |
| L1 | pip chose the `rouge-score` build tools | `scisum/requirements/build.in`, `build.lock`; `--no-build-isolation` in the README | Clean install from both locks, `pip check` clean, both suites passed there | Resolved (Windows 3.11 only) |
| L2 | `HF_HUB_OFFLINE` does not control `evaluate` (`evaluate/config.py:144`) | README and implementation report document `HF_EVALUATE_OFFLINE=1`; the old command 12 is annotated as not being offline evidence | Full runs used both flags and a socket block | Resolved |
| L3 | Report finalized with placeholders; progress file never written | `docs/PROGRESS.md` created. `REPRO_RESULT` marked **not verified** (nothing was recorded); `REPRO_SECTION` replaced with a new scratch-copy reproduction, labelled as such | Link check over five documents: none broken; [5.5](#55-scratch-copy-reproduction) | Resolved |
| L4 | No ignore rule for archives | `/scisum/*.zip`, `/scisum/.cache/` and scoped cache rules | `git check-ignore` matches. The reviewed ZIP was already absent when work began | Resolved |

---

## 3. Detailed code changes

| File | Change |
| --- | --- |
| `scisum/scripts/rescore_predictions.py` | Modified (validation, output, errors, provenance, approved baseline); 872 lines |
| `scisum/scripts/metric_code.py` | New (157 lines) |
| `scisum/tests/unit/test_rescore.py` | Moved from `tests/`, extended |
| `scisum/tests/unit/test_metric_code.py` | New |
| `scisum/tests/integration/test_cli.py` | New |
| `scisum/tests/conftest.py` | Guard moved from a fixture to load time |
| `scisum/pyproject.toml` | `testpaths = ["tests/unit"]`, `integration` marker |
| `scisum/requirements/build.in`, `build.lock` | New |
| `scisum/README.md` | Setup, tests, run layout, download sources |
| `.gitignore` | Rules scoped to `scisum/` |
| `scisum/reports/phase0/` | `latest.json`, `runs/`, links fixed in `BASELINE.md` |
| `docs/PHASE_0_IMPLEMENTATION_REPORT.md`, `docs/PROGRESS.md` | Brought up to date; new |

`local.lock` and `configs/phase0.toml` are unchanged (the lock hash matches the old manifest).

### 3.1 Acceptance rule

```python
# before
compared = [r["diff_vs_summary"] for r in chosen if r["diff_vs_summary"] is not None]
"passed": len(compared) == expected and max(compared) <= config.tolerance,

# after (S:462-489)
expected = {(prompt, metric) for prompt in config.prompts for metric in TEXT_METRICS}
compared = {(r["prompt"], r["metric"]): r["diff_vs_summary"] for r in chosen
            if r["diff_vs_summary"] is not None and math.isfinite(r["diff_vs_summary"])}
"passed": bool(expected) and set(compared) == expected and largest <= config.tolerance,
```

A set comparison answers "was every required pair compared", which a count cannot. The gate
constants live in code (`S:65-73`) so that a settings file cannot weaken them. Trade-off: changing
the gate needs a code change, which is intended.

**Required versus optional values:** BLEU, ROUGE and word counts must be finite. A sentence-count
or BERTScore summary field may be absent or blank (`not_compared`); non-numeric text is still rejected.

### 3.2 Verify, then import

```python
# before
metric = evaluate.load(f"evaluate-metric/{name}", revision=pin.revision)   # executes code
verify_metric_files(Path(inspect.getfile(type(metric))).parent, pin)       # checks later

# after
return _import_verified(name, verified_sources(name, pin, cache_dir, download=download))
```

`_import_verified` writes the verified bytes into a `TemporaryDirectory`, imports them as a
uniquely named package and instantiates the single `evaluate.EvaluationModule` subclass.

| Alternative | Why not |
| --- | --- |
| Commit copies of the metric code | Adds third-party code to the repository |
| Keep `evaluate.load` with a private cache | Its loader still decides what to import |

New names: `check_pin`, `_download`, `verified_sources`, `_import_verified`, `load_metric`,
`REQUIRED_FILES`, `EXTERNAL_URLS`, `CACHE_DIR`. `RescoreError` and `MetricPin` moved here and are
imported back into the scorer.

**Discovered during the work:** `nmt_bleu.py` is not in the Hugging Face space. `bleu.py` imports
it "From:" `tensorflow/nmt`, and `evaluate` had fetched it from `master`, so the pinned revision
never covered it. The first `--fetch-metrics` failed with HTTP 404. It is now fetched from commit
`afd0dfcaa8d57a6a3a4ab84959cfe1721a56b1fd`; the bytes match the existing pinned hash (verified).
This adds GitHub as a download host.

### 3.3 Publication

```python
# before
table.to_csv(config.output_dir / "scores.csv", ...)
(config.output_dir / "manifest.json").write_text(...)

# after (S:791-795)
run_dir = publish_run(output, run_id, table, manifest)   # .staging-<id> then os.rename
canonical = result["passed"] and scope == "full"
if canonical:
    update_pointer(output, run_dir)                      # temp file then os.replace
```

The approved plan proposed a lock and swapping one `run/` folder. Your clarification replaced that
with immutable directories and a pointer, which needs no lock.

### 3.4 Errors

```python
# before
except RescoreError as error: ...; return 2            # anything else exited 1

# after (S:857-868)
try:
    return execute(args)
except RescoreError ...
except KeyboardInterrupt ...
except Exception ... traceback.print_exc()
return 2
```

A broad `except` is normally a smell. Here it sits only at the process boundary, prints the
traceback, and protects the meaning of exit 1.

### 3.5 Other changes

- `parse_csv`, `read_input`: one place reads bytes and translates errors.
- `publish_run`, `update_pointer`, `approved_baseline`, `run_scope`, `execute`: new functions for publication and dispatch.
- `run_scope` compares the whole `Config` for equality and the parsed input hashes. Alternative:
  check only the config path, which an edited input or a `replace()` override would pass.
- `--fetch-metrics`: new flag.
- Manifest adds `run_id`, `scope`, `settings`, `metric_code_sha256`, `git.error`.
- **Dependencies:** no new runtime package. `setuptools 84.2.1`, `wheel 0.48.0` and `packaging 26.4` are build-only.

---

## 4. Architecture changes

```text
scisum/
├── .cache/metrics/<name>/<revision>/      ignored
├── configs/phase0.toml
├── requirements/{build.in, build.lock, local.lock}
├── scripts/{rescore_predictions.py, metric_code.py}
├── tests/{conftest.py, unit/, integration/}
└── reports/phase0/
    ├── BASELINE.md
    ├── latest.json  ──►  runs/20261227T201145307099Z-9bf3
    └── runs/
        ├── 20261225T000000000000Z-pre-remediation/   old files, moved (name timestamp is synthetic)
        ├── 20261227T194448055932Z-7f67/              first-pass verification run 1
        ├── 20261227T195001674944Z-562f/              first-pass verification run 2
        └── 20261227T201145307099Z-9bf3/              canonical (current script)
```

### Metric loading

```mermaid
flowchart TD
    P[check_pin: exact file list, full commit id] --> C{cached?}
    C -- yes --> B[read bytes]
    C -- no, download on --> D[anonymous GET] --> B
    C -- no, download off --> E[exit 2]
    B --> H{all hashes match?}
    H -- no --> E
    H -- yes --> W[cache new files] --> T[copy to temp dir] --> I[import and instantiate]
```

### Report publication

```mermaid
flowchart TD
    S[score] --> G[write runs/.staging-id] --> R[rename to runs/id]
    R --> Q{passed and scope full?}
    Q -- yes, approved baseline --> L[atomically replace latest.json]
    Q -- no --> K[latest.json unchanged]
```

| Scope | When | Can become canonical |
| --- | --- | --- |
| `full` | Shipped config and settings, exactly the pinned inputs, no override, `--sample-size` ≥ 10 | Yes, if passed |
| `subset` | `--files` | No |
| `custom` | Anything else | No |

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Acceptance passed, or `--fetch-metrics` succeeded |
| 1 | Run completed, acceptance failed |
| 2 | Bad usage, settings, input, metric code, dependency, write, interrupt or unexpected error |

### Integrity and provenance

Input hashes come from the parsed bytes; config from parsed bytes; scripts at import; the lock at
run start. `latest.json` stores the manifest and score hashes. All hashes use LF line endings.
Nothing currently **checks** the pointer's hashes; they are for a reader to verify.

---

## 5. Testing and verification

### 5.1 Counts

| Stage | Result |
| --- | --- |
| Before remediation | 39 passed |
| New `test_rescore.py` on original code | **63 failed, 41 passed** (104) |
| `test_metric_code.py` on original code | Collection error: `No module named 'metric_code'` |
| After the main fix | 113 passed, 1 failed (I had renamed the manifest key `script`; restored) |
| Unit suite after the first pass | 115 passed (104 + 11) |
| First integration run | 2 passed, **3 failed** (test fixture put output inside test data) |
| Integration suite after the first pass | 5 passed |
| Second pass: new M2 tests before the fix | **12 failed, 116 passed** |
| Second pass: after the fix | 127 passed, 2 failed (two old test setups now correctly non-canonical; adjusted) |
| **Final unit suite** | **129 passed, 0 failed, 0 skipped** (118 + 11) |
| **Final integration suite** | **5 passed, 0 failed, 0 skipped** |

Of the 63 first-pass failures, 61 show defects; two come from the intended new layout (`git.error`
key, run directories). Both final suites also passed in the scratch-copy environment.
The integration test of a custom config now asserts that no `latest.json` is created.

`test_changed_metric_code_is_refused` was removed with the function it tested.
`test_path_on_another_drive_does_not_raise` skips on non-Windows systems.

### 5.2 Commands (Git Bash, from `scisum/`, `PYTHONDONTWRITEBYTECODE=1`)

```bash
.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q                     # 129 passed
.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q tests/integration   # 5 passed
.venv/Scripts/python.exe scripts/rescore_predictions.py --fetch-metrics       # exit 0
.venv/Scripts/python.exe -m pip check                                         # no broken requirements
HF_EVALUATE_OFFLINE=1 HF_HUB_OFFLINE=1 .venv/Scripts/python.exe <scratch>/guarded_run.py scripts   # twice, then once after the M2 fix

# fresh environment, outside the repository
py -3.11 -m venv <scratch>/venv2
<venv2> -m pip install --no-cache-dir --require-hashes -r requirements/build.lock
<venv2> -m pip install --no-cache-dir --require-hashes --no-build-isolation -r requirements/local.lock
<venv2> -m pip check

git ls-files | grep -v '^\.gitignore$' | tr '\n' '\0' | xargs -0 sha256sum > before.sha   # at start
sha256sum -c before.sha                                                                   # at end
```

`guarded_run.py` replaces `socket.connect`, `connect_ex`, `create_connection` and `getaddrinfo`
with a function that records and raises, then calls `rp.main`. It lived in a session scratch
folder and is not part of the repository.

### 5.3 Offline evidence

All three guarded full runs printed `network attempts: 0; exit 0`. The block is inside the Python process; it
does not cover the `git` subprocess (local commands only).

### 5.4 Fresh environment

| Attempt | Result |
| --- | --- |
| Python 3.11.1 venv, `local.lock` only, `--no-cache-dir` | Success; `rouge-score` built by legacy `setup.py install` |
| Second venv, `build.lock` then `local.lock` | Success; wheel built; `pip check` clean; no torch, transformers, spaCy or BERT packages |

The reviewer's failure (`absl-py==2.5.1` not found) **did not reproduce** here. **Assumption:**
their package index differed or was unreachable. It has not been confirmed.

### 5.5 Scratch-copy reproduction

The files Git would include (without run directories and `latest.json`) were copied outside the
repository; then a new venv, both locks, `pip check`, 129 unit tests, a real `--fetch-metrics`,
5 integration tests and one full run with `HF_EVALUATE_OFFLINE=1`. All exited 0; 9/9 passed;
`latest.json` was written; `scores.csv` matched byte for byte. Sockets were not blocked in this run.
It is not a fresh clone: without Git metadata the manifest records null commit fields and a
sanitized Git error.

---

## 6. Baseline comparison

| Run | `scores.csv` SHA-256 (first 16) | Rows | ok / differs / not compared |
| --- | --- | ---: | --- |
| Before remediation | `4ebfd02bc1c7f0b4` | 432 | 318 / 9 / 105 |
| After, run 1 | `4ebfd02bc1c7f0b4` | 432 | 318 / 9 / 105 |
| After, run 2 | `4ebfd02bc1c7f0b4` | 432 | 318 / 9 / 105 |
| After M2 fix (canonical) | `4ebfd02bc1c7f0b4` | 432 | 318 / 9 / 105 |
| Scratch copy | `4ebfd02bc1c7f0b4` | 432 | (same bytes) |

Full hash: `4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9`.

- **No metric changed.** The files are byte-identical.
- Each run: 9/9 acceptance values, largest difference 0.00043986647371965434; 0 of 434 spot checks differ; 0 differing rows among 427,008 values.
- The 9 `differs` rows are the known word-count rows. The stored-row rule added for M1 changes none.
- Input hashes are identical across the old manifest and both new ones (18 files).
- `manifest.json` differs between runs as expected (run id, time, Git status).
- `latest.json` points to `20261227T201145307099Z-9bf3`; its manifest and score hashes match, and its script hashes equal the current files.
- **Historical artifacts:** all 47 tracked files other than `.gitignore` match their hashes from the start of remediation (re-checked after the second pass), and `git diff` lists only `.gitignore`.

---

## 7. Acceptance criteria

| # | Criterion | Status | Evidence |
| ---: | --- | --- | --- |
| 1 | Exposed tokens revoked | **Passed** | Owner-attested; not independently checked |
| 2 | Clean Python 3.11 install from a lock | **Passed** | [5.4](#54-fresh-environment) |
| 3 | ROUGE and BLEU within 0.001 | **Passed** | 9/9, max 0.00044 |
| 4 | Unit tests pass without network | **Passed** | 129, sockets blocked |
| 5 | Differences reported, tolerance unchanged | **Passed** | `BASELINE.md`; 0.001 is now the enforced maximum |
| 6 | Two runs give identical scores | **Passed** | [Section 6](#6-baseline-comparison) |
| 7 | Historical artifacts unchanged | **Passed** | 47/47 |
| 8 | New work inside `scisum/` | **Passed** | Outside: `docs/` and `.gitignore` |
| 9 | Configurable read-only paths | **Passed** | Inputs only opened for reading; not OS-enforced |
| 10 | New results under `scisum/reports/` | **Passed** | `check_output_dir` and tests |
| 11 | Own `pyproject.toml`, lock, README | **Passed** | Present |
| 12 | `CLAUDE.md` and V2 plan updated | **Passed** | Unchanged in remediation |
| 13 | Manifest records script hash and Git status | **Passed** | Canonical manifest's script hash equals the current file |
| 14 | `docs/PROGRESS.md` exists | **Passed** | Created |
| 15 | No LLM downloaded or trained | **Passed** | Only metric source files fetched |
| 16 | Only Phase 0 directories | **Passed** | No `src/`, `app/`, `notebooks/` |
| 17 | No commit, push or Phase 1 | **Passed** | `HEAD` is `6f88710` |
| 18 | Exit status follows the contract | **Passed** | Unit and integration tests ([limit](#92-technical-debt)) |
| 19 | Works from a real fresh clone | **Not Verified** | Nothing is committed |
| 20 | Works on Linux or Colab | **Not Verified** | Not run |

Remediation requirements added by the clarifications:

| Requirement | Status | Evidence |
| --- | --- | --- |
| Verified-before-import, anonymous downloads | **Passed** | H2, M5 |
| Immutable runs and atomic pointer; only the approved baseline moves it | **Passed** | M2 tests and a real run |
| Whitespace scores zero; history unchanged | **Passed** | Test and identical scores |
| Unit tests need no metric files; integration fails clearly | **Passed** | Ran both with the cache hidden |
| Required values invalid if missing; optional fields distinguished | **Passed** | H1, M1 tests |
| Cache and archives outside the changeset, narrow ignore rules | **Passed** | `git check-ignore` |

---

## 8. Knowledge transfer

### 8.1 Regression testing
Write the failing test first; a test that has never failed may test nothing. Here the
`git_state` interruption case passed on broken code because both runs produced the same bytes.
The fix was to make the second run write something different.

### 8.2 Input validation
Validate at the boundary and reject, not coerce. `float("nan") <= 0.001` is `False`, but
`max([0.0004, float("nan")])` returns `0.0004`, so a `NaN` slipped through the old gate. Count the
*keys* you require, not the number of values you got.

### 8.3 Supply-chain security
Importing a Python file executes it. A check after import detects but does not prevent. Read
bytes, hash, compare, then import **those** bytes. A version pin also covers only what it names:
one BLEU file came from a moving branch of another repository.

### 8.4 Atomic report publication
`os.replace` swaps one file atomically, not a pair. So write the pair into a hidden directory,
rename it, and publish by replacing one small pointer. A crash leaves the old pointer valid.
This does not protect against power loss (no `fsync`).

### 8.5 Integrity and provenance
Hash what you parsed, not what is on disk later. Otherwise an edit during a five-minute run makes
the manifest describe a file that was never scored.

### 8.6 Unit versus integration testing
Fakes make failure cases cheap: a blank cell, an interrupt. They cannot show that real BLEU
divides by zero on a whitespace prediction. The integration tests run the CLI in a child process
with real code and hand-computed expectations, for example BLEU `(5/6·3/5·2/4·1/3)^¼`.

### 8.7 Exception handling
Translate where the context is known ("summary value `cot_prompt_bleu` is not finite"), and catch
broadly only at the top. Exit codes are an API: CI treats 1 and 2 differently.

### 8.8 Interview questions

**Q. Your gate required 9 compared values. How could it still be wrong?**
The same prompt listed three times gave 9 values covering 3 comparisons. I key by `(prompt, metric)` and compare sets.

**Q. You verified hashes already. What was the vulnerability?**
The order. The library imported the code before I could look at it.

**Q. Why not a file lock for concurrent runs?**
Each run has its own immutable directory; only the pointer is shared and it is replaced atomically. The last writer wins, which I accept.

**Q. Did stricter validation change results?**
No. I scanned the 16 files first and the scores are byte-identical.

**Q. What did the refactor expose?**
A dependency on `tensorflow/nmt` master that the revision pin never covered.

**Q. Your first fix for the pointer had a hole. What was it?**
The scope rule trusted the config's own list of models, so a smaller config could call itself full.
The rule now compares against an approved baseline that the config cannot edit: settings equality
plus pinned input hashes.

---

## 9. Remaining issues

### 9.1 Open findings and gaps
No review finding is open. Not verified: a real fresh clone, Linux, Colab, Python 3.12 and 3.13.

### 9.2 Technical debt
- `rescore_predictions.py` is 872 lines in one module.
- Depends on the private `_compute`; importing metric code this way also depends on `evaluate`'s class layout (the lock pins it).
- The `APPROVED_*` hashes must be updated by hand when the baseline legitimately changes.
- Import-time failures other than `ImportError` still exit 1.
- The integration "blank reference" case asserts the exit code but not the message.
- No tests for the symlink or junction branches.
- No linter, type checker or coverage run was performed.

### 9.3 Known limitations
- Concurrent full runs: the last to finish takes the pointer.
- The pointer rule guards against mistakes, not against someone who edits the script or writes `latest.json` by hand. Nothing re-checks the pointer's hashes.
- A killed process can leave `.staging-*` or `.latest-*.tmp` (ignored by Git).
- The first fetch needs `huggingface.co` and `raw.githubusercontent.com`. `urllib` honours proxy settings, including any proxy credentials.
- Sentence counts and BERTScore are not recomputed.
- The canonical manifest was produced from an uncommitted tree (`dirty: true`).

### 9.4 Commit hygiene

Nothing was deleted, staged or committed.

| Item | Recommendation |
| --- | --- |
| `scisum/.venv/`, `.cache/`, `.pytest_cache/`, `__pycache__/` | Do not commit; already ignored |
| `runs/20261227T201145307099Z-9bf3/` and `latest.json` | **Track**: the canonical baseline |
| `runs/20261227T194448055932Z-7f67/`, `runs/20261227T195001674944Z-562f/` | Do not commit: verification repeats, same scores, earlier script |
| `runs/20261225T000000000000Z-pre-remediation/` | Do not commit; keep on disk. It holds the only copy of the original manifest, so decide before removing it |
| `scisum/` sources, tests, configs, locks, `BASELINE.md`, `.gitignore` | Commit |
| `docs/`, `CLAUDE.md` | Your choice. On a public repository they would publish the IDs of the commits that held the revoked tokens |

`git add scisum` would include all four run directories. Stage explicitly, for example:

```bash
git add .gitignore scisum/README.md scisum/pyproject.toml scisum/configs scisum/requirements \
  scisum/scripts scisum/tests scisum/reports/phase0/BASELINE.md scisum/reports/phase0/latest.json \
  scisum/reports/phase0/runs/20261227T201145307099Z-9bf3
```

(`scripts/__pycache__` is ignored, so it is not picked up.)

---

## 10. Final verdict

| Question | Answer |
| --- | --- |
| Ready for independent re-review? | **Yes** |
| Ready for commit? | **After re-review and your approval**, staging as in 9.4 |
| Phase 0 complete? | Implementation and documents: yes. Sign-off awaits the re-review |

**Before Phase 1:** re-review verdict; commit; verify from a real fresh clone; re-run from a clean
tree (this creates a new canonical run whose manifest records the commit); your approval.

**Re-review starting points:** `S:65-92` (approved constants), `S:653-681` (scope), `S:556-585`
(output guard), `metric_code.py:72-151` (verify and import).

**Suggested commit message**

```text
Add reproducible Phase 0 baseline under scisum/

Re-score the 16 stored prediction files in a locked Python 3.11
environment. Recomputed BLEU, ROUGE and word-count values match the
stored per-row values. Nine word-count means in result_summary.csv
differ; counting empty outputs as 0 words reproduces them.

Metric code is hash-checked before import. Each run writes an immutable
report directory; only a passing run of the approved baseline moves
latest.json.

Research code, datasets and results are unchanged.

Co-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>
```
