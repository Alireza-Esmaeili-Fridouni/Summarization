# SciSum Phase 0 final targeted remediation report

**Date:** 2026-12-28 · **Branch:** `scisum` · **HEAD:** `6f887105813ff743524930665a81060ac2248319`

**Status: R1, R2a, R2b and R3 fixed and verified. Ready for focused independent Codex re-review.**
Phase 0 is not approved. Nothing is staged or committed. Phase 1 has not started.

Paths are relative to the repository root. "Script" means `scisum/scripts/rescore_predictions.py`.

## 1. Executive summary

- All four blocking findings have regression tests that failed on the unfixed code and pass now.
- 149 unit and 21 integration tests pass, in the existing environment and in a fresh one.
- Three full baseline runs on the final script reproduce the historical `scores.csv` byte for byte,
  one of them with sockets blocked and 0 network attempts.
- A fresh Python 3.11 install from both hashed locks succeeded here. It is not a fresh Git clone,
  and both independent reviewers could not perform this install.
- `latest.json` now points to a new run made by the final script.

This report replaces an earlier version of the same file that recorded the state before
implementation, after only the plan had been presented. The owner then approved the plan.
The independent reviews ([final](PHASE_0_FINAL_REVIEW.md),
[sign-off](PHASE_0_FINAL_SIGNOFF_REVIEW.md)) are unchanged and still read CHANGES REQUESTED;
they describe the code before this work.

## 2. Initial Git working-tree state

Branch `scisum` at `6f88710`, nothing staged, `.gitignore` the only modified tracked file, all
other Phase 0 files untracked. 129 unit and 5 integration tests passed and `pip check` was clean.
Before implementation, hashes were recorded for the 47 other tracked files and all untracked
files, and the pre-fix scripts, tests and README were copied to a temporary directory.

## 3. Resolution matrix

| Finding | Status | Failing before | After |
| --- | --- | ---: | --- |
| **R1** Duplicate summary model headers pass acceptance | Fixed | 5 | Pass |
| **R2a** Failure reported after publication | Fixed | 13 | Pass |
| **R2b** Explicit same-path override counted as canonical | Fixed | 5 | Pass |
| **R3** Dependency initialization error exits 1 | Fixed | 3 | Pass |

"Fixed" is this implementation's own assessment. It has not been re-reviewed.

## 4. Root causes and fixes

### R1

- **Cause:** pandas renamed a second `Qwen` header to `Qwen.1`; only row names were checked.
- **Fix:** `check_summary_header` reads the header as a data row (`header=None, nrows=1`), which
  keeps names as written and uses the same tokenizer as the real parse. A repeated model name
  stops the run with exit 2, even when the two columns hold equal values.

### R2a

- **Causes:** the result was printed after `os.replace`; temporary-file cleanup could raise after
  it; a buffered stream failed again at interpreter shutdown.
- **Found while reproducing:** with stderr also broken, the unfixed code exited **1**, the code
  reserved for acceptance failure.
- **Fix:** the replace is the commit point. Cleanup is best-effort. `report` prints and flushes
  without raising; `warn` does the same for diagnostics; `main` flushes both streams itself and
  `discard_stream` points a broken one at the null device. The pointer is never rolled back.
- **Other runs:** once a non-canonical run directory is in place, an output failure keeps its
  exit code, 0 or 1. Output failures before publication still give 2.

### R2b

- **Cause:** `--output-dir` was left out of the override flag, and the `--config` default made an
  explicit default path look like no flag.
- **Fix:** `--config` defaults to `None`. Any of `--config`, `--results-dir`, `--test-data`,
  `--summary` or `--output-dir` makes the run `custom`, whatever its value.
- **Behaviour change:** `--config scisum/configs/phase0.toml` no longer moves the pointer.
  `--sample-size` and `--files` behave as before.

### R3

- **Cause:** the startup import block caught only `ImportError`.
- **Fix:** it catches `Exception`, around those imports only, prints the traceback and
  `a dependency could not be loaded: <type>: <message>`, and exits 2.

## 5. Files and functions changed

| File | Change |
| --- | --- |
| Script | New: `check_summary_header`, `discard_stream`, `flush_streams`, `warn`, `report`. Changed: import guard, module docstring, `update_pointer`, `run_scope`, `run`, `execute`, `main` |
| `scisum/tests/unit/test_rescore.py` | 20 new test cases |
| `scisum/tests/integration/test_cli.py` | 16 new test cases |
| `scisum/README.md` | Canonical eligibility, exit codes, commit point and its limits |
| `scisum/reports/phase0/` | Three new run directories; `latest.json` advanced by the tool |
| `docs/` | This report and `PROGRESS.md` |

The parameter `inputs_overridden` is now `paths_overridden`. `metric_code.py`, the config, the
locks, `pyproject.toml`, the approved hashes, metric definitions and tolerance are unchanged.
No dependency was added.

## 6. Regression tests, before and after

| Stage | Result |
| --- | --- |
| Existing tests before any edit | 129 unit and 5 integration passed |
| New tests on the unfixed script | **26 failed, 144 passed** (170) |
| After the fixes | **170 passed** |

The first pre-fix attempt stopped early: the injected `KeyboardInterrupt` escaped and aborted the
pytest session. The test was changed to report that as a failure and the whole set was re-run.
One redundant line in a test helper was removed after the fixes; assertions did not change.

| Finding | Tests (`[n]` = cases that failed before) | Observed before |
| --- | --- | --- |
| R1 | `test_duplicate_summary_model_header_is_rejected` [4], `test_duplicate_summary_header_exits_2` [1] | No error; the CLI completed the run |
| R2a | `test_output_failure_after_commit_is_not_a_failed_run` [3], `test_cleanup_failure_after_commit_is_not_a_failed_run` [1] | `BrokenPipeError`, `ValueError`, `KeyboardInterrupt` or "Could not write the report" after the pointer moved |
| R2a, child process | `test_broken_output_after_commit_exits_0` [4] | Non-zero exit, including 120 and 1 |
| Same area, before publication | `test_broken_output_before_commit_exits_2` [3] | 120 or 1 instead of 2 |
| Same area, failed acceptance | `test_broken_output_keeps_the_acceptance_failure_code` [2] | Not 1 |
| R2b | `test_explicit_default_path_is_not_canonical` [3: `--config`, `--output-dir`, `--output`], `test_explicit_default_path_keeps_the_pointer` [2] | Scope `full`, pointer moved |
| R3 | `test_broken_dependency_exits_2` [3: `ValueError`, `RuntimeError`, `OSError`] | Exit 1 |

The child-process tests run the real CLI with the pinned metrics, replace the output descriptors
with a pipe that has no reader, and assert the process exit code, buffered and unbuffered.

New tests that already passed before are guards, not reproductions: `--results-dir`,
`--test-data` and `--summary` overrides; the no-flag run staying `full`; a failed pointer
replace keeping the old pointer; an unbuffered stdout failure before publication; and `M.1` not
being mistaken for a duplicate of `M`.

## 7. Verification commands and results

Run from `scisum/` in Git Bash on Windows, Python 3.11.1, `PYTHONDONTWRITEBYTECODE=1`.
`<tmp>` is a temporary directory outside the repository.

| Command | Result |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q --basetemp=<tmp> tests/unit tests/integration -k "duplicate or renamed or commit or replace or cleanup or broken or explicit or path_overrides or interrupted"` | 43 passed, 127 deselected |
| `.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q --basetemp=<tmp>` | 149 passed |
| `.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q tests/integration --basetemp=<tmp>` | 21 passed |
| `.venv/Scripts/python.exe -m pip check` | No broken requirements |
| `.venv/Scripts/python.exe scripts/rescore_predictions.py` (twice) | Exit 0, 9/9, `full` |
| `.venv/Scripts/python.exe <tmp>/guarded_run.py scripts` | Exit 0, 9/9, `full`, 0 network attempts |

`guarded_run.py` sets `HF_EVALUATE_OFFLINE=1`, `HF_HUB_OFFLINE=1` and `HF_DATASETS_OFFLINE=1`,
blocks and counts socket connections, then calls `main`. The block is inside the Python process.

Each of the three runs, checked from its files:

- 16 result files, 2,224 rows each.
- 427,008 recomputed values, 0 differing from the stored ones.
- 432 records: 318 `ok`, 9 `differs` (the known word counts), 105 `not_compared`.
- 9 of 9 acceptance values at tolerance 0.001; largest difference 0.00043986647371965434.
- 434 public API spot checks, 0 differing.
- Manifest: scope `full`, sample size 10, the default paths, 18 input hashes equal to the approved
  ones, script, metric code, config and lock hashes equal to the current files, commit `6f88710`,
  `dirty: true`, no Git error.

## 8. Historical score checksums

```text
4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9
```

All three new `scores.csv` files and the fresh-environment run have this SHA-256. The three new
files are byte-identical to the previous canonical file.

## 9. Protected research artifact integrity

- All 47 tracked files other than `.gitignore` equal their `6f88710` blobs after CRLF
  normalization, and match the hashes recorded before implementation.
- `git diff --name-only HEAD` lists only `.gitignore`; nothing is staged; `git diff --check` is clean.
- Before the documents were updated, the only pre-existing untracked files that had changed were
  the script, its two test files, the README and `latest.json`.
- No run directory was deleted. The three independent reviews were not edited.

## 10. Canonical publication and exit codes

`latest.json` points to `runs/20261227T235554556361Z-8e37` (the guarded offline run). Its
manifest and score hashes match. The script's LF-normalized SHA-256 is
`c53f1f0770ddb453edef94d2e307e2dd5adbf72500afccf6f805ac39bb5724e8`.

Checked on the real historical data in a scratch copy, sockets blocked, after one approved run:

| Case | Exit | Scope | Pointer |
| --- | ---: | --- | --- |
| Acceptance-model subset | 0 | `subset` | Unchanged |
| `--output-dir` with the default path | 0 | `custom` | Unchanged |
| `--config` with the default path | 0 | `custom` | Unchanged |
| Duplicate summary header | 2 | No run written | Unchanged |
| Full run failing acceptance (edited scratch summary) | 1 | `custom` | Unchanged |

| Exit | Meaning |
| ---: | --- |
| 0 | Acceptance passed, or metric code fetched |
| 1 | Completed run that failed acceptance |
| 2 | Operational, configuration, input, dependency or publication failure before publication |

## 11. Fresh environment

A new virtual environment outside the repository, over a copy of the application, datasets and
results, with no metric cache.

| Step | Result |
| --- | --- |
| `py -3.11 -m venv <tmp>/venv` | Python 3.11.1 |
| `pip install --no-cache-dir --require-hashes -r requirements/build.lock` | Exit 0 |
| `pip install --no-cache-dir --require-hashes --no-build-isolation -r requirements/local.lock` | Exit 0 |
| `pip check` | No broken requirements |
| `scripts/rescore_predictions.py --fetch-metrics` | Exit 0 from an empty cache |
| `pytest tests/unit`, `pytest tests/integration` | 149 passed, 21 passed |
| Full run with sockets blocked | Exit 0, `full`, historical score hash |

The install used this machine's configured package index. Both independent reviews could not
obtain `packaging==26.4` and `absl-py==2.5.1` from theirs, so the gate is verified by the author
only. This is not a fresh Git clone.

## 12. Unresolved limitations

- **R4 (unchanged):** a summary metric with no stored column is silently left out.
- **R5 (unchanged):** no build-lock digest or per-file upstream revision in the manifest; power-loss
  durability, a real fresh clone, Linux and Python 3.12/3.13 are unverified.
- **Abrupt termination:** a killed process, or a Ctrl+C in the instant between the replace and the
  guard around the message, can end with a non-zero status after publication. Check `latest.json`.
- **Broken stderr at startup** (from reading the code, not tested): if a dependency fails to load
  and stderr is also unusable, printing the traceback can itself raise and exit 1.
- `discard_stream` redirects a broken stream's descriptor for the whole process, which also affects
  a program that calls `main()` itself.
- Result and test CSVs are parsed like the summary was, so duplicate headers there are still renamed
  silently (from reading the code). Altered files do not match the pinned hashes, so they cannot
  become canonical.

## 13. Remaining release and reproducibility requirements

1. Focused independent re-review.
2. Owner approval, then commit.
3. From a real fresh clone: install, fetch, test and run on a clean tree, confirming the manifest
   names the commit and the score hash is unchanged.
4. Phase 0 closure is a separate owner decision.

## 14. Recommended explicit commit contents

- `.gitignore`, `CLAUDE.md` and the documents in `docs/`.
- `scisum/README.md`, `scisum/pyproject.toml`, `scisum/configs/`, `scisum/requirements/`,
  `scisum/scripts/`, `scisum/tests/` (ignored caches stay out).
- `scisum/reports/phase0/BASELINE.md`, `scisum/reports/phase0/latest.json` and only
  `scisum/reports/phase0/runs/20261227T235554556361Z-8e37/`.

The other six run directories stay local. `git add scisum` would include them. Publishing the
documents would expose the IDs of the commits that held the revoked tokens; that is your choice.

## 15. Technical lessons

- **Check raw input before a library normalizes it.** A renamed column turned two conflicting
  values into a clean pass.
- **Define the commit point.** After it, reporting failure tells the caller nothing was published
  when it was.
- **Test the process, not only the function.** `main()` returned 0 while the process exited 120.
- **Presence is not value.** Whether a flag was given cannot be recovered by comparing paths.
- **Exit codes are an interface.** Exit 1 must mean only that a completed comparison failed.
