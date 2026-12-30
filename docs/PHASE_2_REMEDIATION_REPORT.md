# Phase 2 remediation report

2026-12-30. Answers the four material findings in section 12 of [`PHASE_2_CODE_REVIEW.md`](PHASE_2_CODE_REVIEW.md)
(CONDITIONAL GO). That review, the plan review and the implementation report are unchanged.

## 1. Executive summary

- **All four findings are corrected and covered by regression tests.** The failures the review demonstrated were
  reproduced first, and no longer occur.
- **Verified locally** on clean Python 3.11.1 and 3.13.18 environments: 397 unit tests and 4 integration tests on each.
- **Still not run:** the real SciBERT model, Colab and GitHub Actions. Phase 2 is not closed.
- Nothing is staged, committed or pushed.

## 2. Repository verification

| Check | Result |
| --- | --- |
| Branch, `HEAD` | `scisum-phase-2-data-evaluation`, `87982e9106352e1bcb51c82e174f5bd57cd3be5b`, at start and end |
| Index | Same digest at start and end; no staged change |
| Six older Phase 0 run directories | Still untracked, every file hash unchanged |

## 3. Findings and corrections

| Finding | Correction |
| --- | --- |
| **1. Row errors could cancel in the Qwen3-4B check** | `check_legacy` accepts only if no single value is out of tolerance (section 5). Means are still reported, but no longer decide |
| **2. Invalid input reached the scores** | `score_text`, `corpus_bleu`, `score_bert` and `build_report` reject repeated IDs. `build_report` and both historical checks reject non-finite or foreign BERTScore rows. `score_bert` and `--batch-size` need a positive integer |
| **3. Invalid generator output could be committed** | `run_predictions` checks the batch size first, then the whole batch: a list or tuple, the right length, only strings. Nothing is written otherwise, and the run can be resumed |
| **4. The notebook continued after failures** | Every command is checked; commit, CUDA, torch and smoke check are gates (section 6) |

Found while reproducing finding 3: a `dict` return value also passed, and its keys were stored as predictions. It is now
rejected too.

**Behaviour that stays:** an empty cohort gives 0 papers and no scores; an empty prediction scores 0 and is counted;
locking, the newline commit rule and restart recovery are untouched. The nine Qwen2.5-1.5B means keep their absolute
tolerance of 0.001.

**Rounding:** BERTScore comparisons now use Python `round(value, 3)`, as the research evaluator did. ROUGE keeps NumPy
rounding.

**Error types:** a bad batch size raises `ValueError`; a bad generator batch raises `StoreError`; bad scores or IDs
raise `MetricError` with the record IDs.

## 4. Regression tests and results

Tests were added for each finding:

| Finding | Covered |
| --- | --- |
| 1 | Cancelling errors of +0.02 and -0.02; one bad value in P, R or F1; shifts of 0.0004 to 0.002 in both directions; float noise at all 1,000 steps; rounding ties; the full command on all stored rows, with and without two cancelling errors |
| 2 | Repeated IDs at each entry point; NaN and both infinities in P, R and F1; batch sizes -1, 0, 1.5, `True`, `"2"`, `None`; valid empty input |
| 3 | `"xy"`, bytes, dict, iterator, `None`, wrong counts, wrong element types, text that cannot be encoded; the file is compared byte for byte, then the run is finished |
| 4 | The notebook cells are executed with scripted commands: each step failing in turn, wrong commit, changed torch, going on by hand after a failure, comparison status 1 and 2 |

**The parity tests detect the old rules.** With mean-based acceptance and NumPy rounding put back in a scratch copy, 3 tests
failed.

| Check, in clean environments | Python 3.11.1 | Python 3.13.18 |
| --- | --- | --- |
| Hashed install, `pip check`, non-editable package import | Passed | Passed |
| Torch and NumPy not loaded by importing the evaluation code | Confirmed | Confirmed |
| Ruff lint and format | Passed, 37 files | Passed, 37 files |
| `test_splits.py` | 17 passed | 17 passed |
| Other unit tests | 380 passed | 380 passed |
| `test_historical_scores.py` (ROUGE and BLEU, all 6,672 rows) | 4 passed | 4 passed |
| `make_splits.py --verify` | Identical | Identical |

These ran on LF clones of `HEAD` with the working-tree changes copied in. From `scisum/` in each clone, with `PYTHONPATH` and
`PYTHONSTARTUP` cleared and `PYTHONDONTWRITEBYTECODE=1`:

```text
python -m pip install --require-hashes -r requirements/build.lock
python -m pip install --require-hashes --no-build-isolation -r requirements/dev.lock
python -m pip install --no-deps --no-build-isolation .
python -m pip check
ruff check --no-cache .
ruff format --check --no-cache .
python -m pytest -q -p no:cacheprovider --basetemp <dir> tests/unit/test_splits.py
python -m pytest -q -p no:cacheprovider --basetemp <dir> tests/unit --ignore tests/unit/test_splits.py
python -m pytest -q -p no:cacheprovider --basetemp <dir> tests/integration/test_historical_scores.py
python scripts/make_splits.py --verify
```

The Phase 0 baseline and its integration tests were not repeated: their code, inputs and locks did not change.

## 5. Row-level BERTScore acceptance rule

For Qwen3-4B, standard prompt. The check passes only if all of these hold:

1. Exactly 1,784 rows are within 512 tokens and exactly 440 are over it.
2. The non-empty rows stored as zero triplets are exactly those 440.
3. For each of the 1,784 rows, and for precision, recall and F1 separately (5,352 values):
   `|round(new, 3) - stored| <= 0.001`. A difference of exactly 0.001 passes and 0.002 fails; float noise is removed first.

**One value outside the tolerance fails the check.** The report lists every such value with ID, metric, stored value, new
value (rounded and unrounded) and difference. Per metric it gives the count and the largest difference with its ID.

The new prefix-based scores of the 440 long rows are reported apart and never compared with the stored zeros.

All 40,032 stored BERTScore values of the two files have at most three decimals, so the rule loses nothing by rounding.

## 6. Colab preflight

| Requirement | How it is enforced |
| --- | --- |
| Full approved commit | `COMMIT` must be 40 hex digits. No commit is built into the notebook |
| Exact checkout | `git rev-parse HEAD` in the notebook, and again in the command through `--expected-commit`, which also rejects modified files |
| Failed clone, checkout or install | Raises, which stops *Run all*. Later cells also refuse to run by hand |
| CUDA | Checked before cloning. The command defaults to `cuda`, checks that it is available, and checks where the model really is |
| Colab's torch | Version, CUDA version and GPU must be the same before and after the installation |
| Approved scoring setup | The command always uses the pinned snapshot, layer 8 and 512 tokens |
| Smoke check first | The comparison cell needs a passed smoke check for the same commit; the command repeats it |
| Evidence | Every command is logged. Row scores are written before the checks. The download cell comes before the cell that reports failure |

**Two changes in `verify_bertscore.py` to know about:** CPU now has to be requested with `--device cpu`, and an
unexpected exception exits with 2 instead of 1, so that 1 always means a failed check.

**Checked without a model:** the cells were also run with real Git against this repository, and a stand-in for torch. The
right commit was checked out; an unknown commit, a failed clone and the missing GPU of this machine each stopped the run.

## 7. Protected files

SHA-256 of every tracked and visible untracked file, before and after:

| Group | Files | Changed |
| --- | ---: | ---: |
| Research code, `dataset/`, `results/` | 48 | 0 |
| `scisum/splits/` | 5 | 0 |
| `scisum/reports/`, with the six untracked runs | 16 | 0 |
| Phase 0 scripts, configuration and locks | 6 | 0 |
| Phase 1 source | 6 | 0 |
| Split code and `make_splits.py` | 4 | 0 |
| Both reviews and the implementation report | 3 | 0 |

The five split hashes are those listed in the implementation report.

## 8. Remaining limitations and deferred items

- **The real model has not been run.** The full command was tested with stored scores fed back through a fake scorer. That
  tests the acceptance logic, not SciBERT.
- **The row rule may fail on Colab for harmless numerical reasons.** The original versions and hardware are unknown. A few
  small mismatches would then need your decision, based on the reported rows. The tolerance is not widened automatically.
- **The notebook has not run on Colab.** Its GPU, pip and download steps were simulated.
- **Linux** runs, including the writer lock, wait for GitHub Actions.
- **Metric adoption thresholds** (5%, -0.05, 0.9) are now marked in the study as provisional and needing your approval.
- **Deferred,** as the review allows (P2-3 in `PROGRESS.md`): importer errors that name the wrong IDs, stricter JSON checks of
  run settings, the `dev` extra without `rouge-score`, and one overstated sentence about Longformer in the study.

## 9. Changed files

Compared with the reviewed state:

- **Package,** `scisum/src/scisum/evaluation/`: `metrics.py`, `bertscore.py`, `bertscore_check.py`, `historical.py`,
  `predictions.py`, `report.py`
- **Command and notebook:** `scisum/scripts/verify_bertscore.py`, `scisum/notebooks/phase2_bertscore.ipynb`
- **Tests,** `scisum/tests/unit/`: `test_metrics.py`, `test_bertscore.py`, `test_historical.py`, `test_predictions.py`,
  `test_report.py`, `test_verify_bertscore.py`, and the new `test_notebook.py`
- **Documents:** `scisum/README.md`, `docs/EVALUATION_METRICS_EXTENSION_STUDY.md`, `docs/PROGRESS.md`, and this new report

No dependency, lock file or CI change.

## 10. Readiness

**Ready for a focused independent check of the four corrections, and then for a local commit if you approve it.** Stage files by
name, so that the six old run directories stay out.

After that, each with your approval: push and GitHub Actions, then the Colab run with the pushed commit.

## 11. Final safeguards (2026-12-30)

Answers section 4 of [`PHASE_2_REMEDIATION_REVIEW.md`](PHASE_2_REMEDIATION_REVIEW.md) (CONDITIONAL GO). Sections 1 to 10
above are unchanged and describe the state before this step.

### The two corrections

**A. Qwen2.5-1.5B means at exactly 0.001.** `check_means` now decides with exact fractions: the mean of the rounded row
scores, the target and the tolerance are taken as the decimals they are written as. A difference of 0.001 passes and
anything greater fails. The tolerance, the Python rounding per row and all reported values are unchanged, and the mean
itself is not rounded. The Qwen3-4B rule was not touched.

The reviewed case, target 0.634 and mean 0.635, now passes. Its reported `summary_difference` is still the float
0.0010000000000000009, so `passed` and not that number is the decision.

**B. Clean checkout.** `require_commit` now also rejects untracked files that Git does not ignore. It asks for them
explicitly, so a Git setting that hides untracked files cannot weaken it. It runs at the start of every call with
`--expected-commit`, before the model is loaded; the notebook passes that option to both the smoke check and the
comparison. `git_modified_files` in the report uses the same status, so it now lists untracked files too.

### Changed files

- `scisum/src/scisum/evaluation/bertscore_check.py`
- `scisum/scripts/verify_bertscore.py`
- `scisum/tests/unit/test_verify_bertscore.py`
- `docs/PROGRESS.md` and this section

### Tests and results

27 test cases were added:

- **A:** for each of the nine real targets and on both sides, a mean of 2,224 rows exactly 0.001 away passes, and the next
  mean that rounded rows can have (one row, one thousandth further) fails. The 0.634 and 0.635 case has its own test.
- **B:** in a real Git repository with this project's `.gitignore`: a clean checkout passes; a wrong commit, a modified
  file and an untracked file fail; ignored build files do not matter. Both kinds of call stop before loading the model.

| Check | Python 3.11.1 | Python 3.13.18 |
| --- | --- | --- |
| Locked install, non-editable package, `pip check` | Passed | Passed |
| Ruff lint and format | Passed, 37 files | Passed, 37 files |
| Seven test files: `test_verify_bertscore`, `test_notebook`, `test_bertscore`, `test_historical`, `test_metrics`, `test_predictions`, `test_report` | 191 passed | 191 passed |
| Full command on the stored scores, with a fake scorer and `--expected-commit` in a real clone after `pip install .` | Smoke and comparison exit 0 | Smoke and comparison exit 0 |
| The same clone with one untracked file | Both exit 2 | Both exit 2 |

The smoke check itself was replaced by a stand-in there, because it needs the real model. The install left only ignored
files in the clone.

**The tests detect the old behaviour.** In a scratch copy, the old float comparison made 16 tests fail (the 15 false
rejections the review counted, and the 0.634 case), and ignoring
untracked files made 4 fail. A tolerance widened by one millionth was detected too.

Not repeated: the other unit tests, the historical integration tests, the split reconstruction and the Phase 0 baseline.
Their code did not change.

**Protected files:** SHA-256 of all 140 tracked and visible untracked files before and after. Only the five files above
changed. The six old Phase 0 run directories, all reviews, `results/`, `dataset/` and `scisum/splits/` are identical.

### Remaining limitations

- Section 8 still applies: no real model, Colab or GitHub Actions run yet.
- The default output directory, `scisum/reports/phase2/`, is not ignored by Git. Reports written there make the next call with
  `--expected-commit` stop. The notebook writes outside the checkout and is not affected.
- Ignored files are not checked, as intended.

### Readiness

**Ready for the final focused confirmation of these two safeguards.** Nothing is staged, committed or pushed, and Phase 2
stays open.
