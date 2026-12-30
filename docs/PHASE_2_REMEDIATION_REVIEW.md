# SciSum Phase 2 focused remediation review

2026-12-30 · **CONDITIONAL GO**

## 1. Repository state and scope

The branch is `scisum-phase-2-data-evaluation`. `HEAD`, local `scisum` and the local tracking ref
`origin/scisum` all resolve to `87982e9106352e1bcb51c82e174f5bd57cd3be5b`. The phase branch
reflog records its creation from `scisum` and contains no Phase 2 commits. There are no staged
changes. The five tracked working-tree changes match the original implementation review's
inventory. The remediation changed 17 existing visible files and added its report and the
notebook test, matching the remediation report.

| Preservation check | Independent evidence |
| --- | --- |
| Research files, datasets and historical results | Empty protected Git diff against `6f88710`. All 21 dataset and results files match the earlier raw SHA-256 and UTC timestamp inventory. |
| Frozen Phase 0 files and Phase 1 implementation | Empty scoped Git diffs against `d38d700` and `fad3e28`, respectively. Both canonical Phase 0 report hashes match `latest.json`. |
| Six pre-existing untracked run directories | All 12 files are still untracked and match the earlier raw SHA-256 and UTC timestamps. The run inventory also matched the two canonical files. |
| Split artifacts | The five raw SHA-256 values match the implementation report and the original review inventory. |
| Original independent reviews | Both match the implementer's pre- and post-remediation raw hashes. The plan review also matches the hash in the original implementation review. Both original verdicts remain **CONDITIONAL GO**. |
| Working tree during this review | Entry and exit raw SHA-256 inventories match for all 139 pre-existing tracked and visible untracked files. This report is the only added path. |

The approved phase and branching policies govern the review. Verification covered the four
remediation findings and their immediate dependencies. The split implementation, the frozen
Phase 0 baseline, closed-phase tests and extended metrics research were outside the review scope.

## 2. Independent assessment of the four findings

### Finding 1 · Historical BERTScore parity

**Qwen3-4B row acceptance is resolved.** `check_legacy` validates the ordered cohort, verifies
the 1,784 in-limit and 440 over-limit counts, and checks that the 440 over-limit IDs match the
non-empty stored zero triplets. The pass gate requires zero out-of-tolerance values across all
5,352 in-limit precision, recall and F1 comparisons. Signed means remain diagnostic.

On the historical rows with injected scores, equal and opposite 0.02 changes failed separately
for each metric while the corresponding signed mean stayed effectively zero. An independent
decimal oracle agreed with every diagnostic when all 5,352 values were moved outside tolerance.
The probe also moved all values to both exact 0.001 boundaries, each with a binary floating-point
step of noise, and both directions passed. Changes to the 440 prefix scores affected only their
separate summary. Each mismatch includes the record ID, metric, stored value, rounded and unrounded
new values, and absolute difference. The report includes per-metric counts, maximum differences
and the corresponding IDs.

Historical BERTScore uses Python `round(value, 3)` before comparison. The ROUGE helper still uses
NumPy rounding. The tie probe at 0.0875 returned 0.087 for BERTScore and 0.088 for ROUGE. All four
historical integration cases passed on both interpreters.

**Qwen2.5-1.5B has one boundary issue.** All nine baseline aggregate comparisons passed when
using the stored row scores, and the nominal aggregate tolerance remains 0.001. The aggregate
gate compares the raw binary floating-point difference with 0.001. Using the real summary targets
and 2,224 three-decimal input scores per prompt, the independent probe constructed exact rational
means at both boundaries. It observed 15 false rejections across the 18 cases. For example, the
standard-prompt precision target is 0.634. An exact rounded-row mean of 0.635 produced a reported
difference of 0.0010000000000000009 and failed. This subtraction already existed at review entry.
The gate should admit an exact 0.001 difference and still reject the next score on the rounded-row
aggregate grid. [BERTScore comparison code](../scisum/src/scisum/evaluation/bertscore_check.py)

### Finding 2 · Evaluation input validation

**Resolved.** Text scoring, corpus BLEU, BERTScore and report entry points rejected duplicate IDs.
Report and historical parity paths require supplied BERTScore rows to have the same ordered IDs
as the examples and finite values for all three metrics. I independently checked reordered, foreign,
missing, extra and duplicate supplied rows, and NaN and both infinities in each metric. The scorer
rejects non-finite batch results before returning any rows. Python entry points reject non-positive
sizes, booleans and non-integers. The CLI rejects malformed and non-positive sizes during parsing.

The probe confirmed that an empty report and an empty reference-length subset have zero papers
and unavailable scores, a valid short-reference subset gets the corresponding BERTScore rows,
and an empty prediction is counted. Empty BERTScore input with a valid scorer returns an empty list.
A direct corpus BLEU call with zero rows retains its explicit undefined-input error. Supplied scores
are matched by ordered ID and carry no prediction or reference text digest.
[Row validation](../scisum/src/scisum/evaluation/bertscore.py) · [Report builder](../scisum/src/scisum/evaluation/report.py)

### Finding 3 · Prediction batch validation

**Resolved.** The prediction runner checks the size at entry and validates the whole generated
batch before appending. Scalar strings, bytes, byte arrays, dictionaries, iterators and other
invalid containers, wrong counts, and non-string members were rejected. Focused tests also cover
text that cannot be serialized. A batch that is a sequence of the correct length containing only
strings is accepted.

An independent probe committed a first batch, rejected 13 invalid second-batch outputs, and verified
that the committed JSONL bytes and pending IDs were identical after each rejection. It appended
an unterminated scratch tail, reopened the run, and completed the two pending IDs. The original
committed bytes remained the exact prefix. The focused process test also verified that a second
writer was rejected on Windows and that killing the first writer released the lock while retaining
its flushed record. The remediation diff shows unchanged lock, newline commit, manifest identity
and recovery logic. [Prediction runner and store](../scisum/src/scisum/evaluation/predictions.py)

### Finding 4 · Colab preflight

**The commit ID, CUDA, failure handling and artifact safeguards passed model-free checks. The
clean-checkout gate is incomplete.** The notebook requires the 40-character owner-supplied commit,
checks clone and detached checkout, confirms `HEAD`, and passes `--expected-commit` and
`--device cuda` to both command invocations. The command checks the commit before loading the model,
requires available CUDA and rejects a scorer whose model is on CPU when CUDA was requested.
Simulated clone, checkout, install and GPU failures stopped the notebook. The install uses ordinary
pip resolution, which retains a compatible existing Torch. The cached BERTScore distribution
declares `torch>=1.0.0`. The notebook probes Torch version, CUDA version and GPU before and after
installation and stops on a change or an unavailable GPU.

The notebook cleared its earlier smoke pass after a failed repeat smoke check for the same commit.
Executing the comparison cell manually then raised before it started a subprocess. The command
independently gates historical scoring on its own smoke result. A failed smoke wrote an incomplete
diagnostic report when the smoke returned a failed check. The simulated notebook preserved its
logs and existing reports in the downloadable archive. A failed historical comparison retained a
complete report and all 8,896 scored rows. A forced exception inside comparison retained the row CSV
and emitted a diagnostic with exit status 2.

The command's `require_commit` uses `git status --porcelain --untracked-files=no`. A real local
scratch clone showed that the correct clean commit passed and a wrong commit or tracked edit was
rejected. With only `?? scisum/preflight-probe.txt`, ordinary Git status reported the checkout as
dirty and the command still accepted it. This leaves an unchecked worktree change possible between
clone, installation and scoring, including during a manual rerun. Require the exact commit and
empty ordinary porcelain status at both scoring invocations, including non-ignored untracked
paths. The Git ignore rules already cover the expected build products, and the notebook writes
its scoring artifacts outside the checkout.
[Notebook](../scisum/notebooks/phase2_bertscore.ipynb) · [Commit gate](../scisum/scripts/verify_bertscore.py#L71)

## 3. Verification commands and actual results

Git commands ran from the original repository with optional writes disabled and an invocation-local
ownership exception. The original workspace initially triggered Git's Windows ownership check.
The exception required no persistent Git configuration change.

```powershell
$g = @('-c','safe.directory=C:/Users/Administrator/Desktop/scisum/Summarization','--no-optional-locks')
git @g status --short --branch --untracked-files=normal
git @g rev-parse HEAD scisum origin/scisum
git @g reflog -4 --format='%h %gs'
git @g diff --cached --name-status
git @g diff --check
git @g diff --name-status 6f88710 -- . ':!.gitignore' ':!docs' ':!CLAUDE.md' ':!scisum' ':!.github'
git @g diff --name-status d38d700 -- scisum/reports/phase0 scisum/configs scisum/scripts scisum/requirements/local.lock scisum/requirements/build.lock scisum/requirements/build.in
git @g diff --name-status fad3e28 -- scisum/src scisum/tests/unit/test_package.py scisum/tests/unit/test_prompts.py scisum/tests/unit/test_schemas.py scisum/tests/unit/test_validation.py
git @g ls-files --others --exclude-standard scisum/reports
Get-FileHash scisum/splits/*
```

All scoped and staged diffs were empty. `git diff --check` passed with the checkout's
LF-to-CRLF notices. Raw hash checks used `Get-FileHash` and a Python inventory over
`git ls-files --cached --others --exclude-standard -z`. The earlier review inventory matched
119 of 136 entries. Its other 17 entries were the disclosed remediation edits. The implementer's
post-remediation inventory matched all 139 entries at review entry. Both independent reviews also
matched the pre-remediation inventory.

On Windows, I built separate scratch venvs with Python 3.11.1 and 3.13.18 and installed the working
package non-editably from scratch build copies. Pip used the earlier review's archives with
`PIP_NO_INDEX=1`, `PIP_FIND_LINKS` set to that wheelhouse and caching disabled. I cleared
`PYTHONPATH` and `PYTHONSTARTUP`, disabled bytecode and pytest cache writes to the original tree,
and set offline flags for Hugging Face and Transformers. The first PowerShell wrapper treated a
nonfatal venv path-alias warning as terminating. Both venvs were created, and the installs and
tests below ran in them.

Commands from `scisum/`, using the corresponding scratch executables and directories.

```powershell
& $py --version
& $py -m pip install --require-hashes -r requirements/build.lock
& $py -m pip install --require-hashes --no-build-isolation -r requirements/dev.lock
& $py -m pip install --no-deps --no-build-isolation $build
& $py -m pip check
& $ruff check --no-cache .
& $ruff format --check --no-cache .
$testargs = @('test_bertscore','test_historical','test_metrics','test_notebook',
              'test_predictions','test_report','test_verify_bertscore') |
             ForEach-Object { "tests/unit/$_.py" }
& $py -m pytest -q -p no:cacheprovider --basetemp $unit @testargs
& $py -m pytest -q -p no:cacheprovider --basetemp $historical tests/integration/test_historical_scores.py
```

| Check | Python 3.11.1 | Python 3.13.18 |
| --- | --- | --- |
| Hashed installs, local wheel and `pip check` | Passed | Passed |
| Site-packages import with Torch, NumPy, BERTScore and Transformers absent from imports | Passed | Passed |
| Ruff lint and format | Passed, 37 files formatted | Passed, 37 files formatted |
| Seven focused unit modules | 164 passed in 27.72 s | 164 passed in 26.86 s |
| Historical integration module | 4 passed in 19.40 s | 4 passed in 17.02 s |

From the repository root, `python -B` ran the scratch scripts `snapshot.py entry` and
`compare-inventories.py`. Scratch Python 3.11.1 ran `-B probe.py`, `-B notebook-retry.py` and
`-B checkout-check.py`. The scripts are in `%TEMP%\scisum-phase2-remediation-review-1798638431736`.
They produced the parity, evaluation, store and notebook results in section 2. The first shared
scratch clone emitted a Git object directory diagnostic. I repeated the checkout test with
`git clone --quiet --no-local --depth 1 --no-checkout <local-repo> <scratch-clone>`, then
`git sparse-checkout init --cone`, `git sparse-checkout set scisum` and
`git checkout --quiet --detach 87982e9106352e1bcb51c82e174f5bd57cd3be5b` in the clone. The
second clone reproduced the same checkout-gate result without Git errors.
`python -B snapshot.py exit` checked the final workspace inventory and index.

I read the implementer's saved test logs. They record 380 other unit tests, 17 split tests and
four historical integration tests passing on each interpreter. This review independently reran
the focused subset and the historical integration module. The 397-unit-test count per interpreter
is supported by those saved logs.

## 4. Material regressions or unresolved findings

Two bounded safeguards remain for the proposed commit.

1. Make the Qwen2.5 aggregate comparison inclusive at exactly 0.001 after historical row rounding,
   accounting for representation noise without widening the approved tolerance.
2. Enforce ordinary Git cleanliness, including non-ignored untracked entries, on the pinned checkout
   before smoke and historical scoring.

The Qwen2.5 exact-boundary issue predates remediation. The checkout issue is a gap in the new
preflight. The review found no other material regressions in the examined changes.

## 5. Remaining non-blocking limitations

- The Windows verification used archived distributions. Linux writer-lock behavior and the
  phase branch's GitHub Actions results remain pending.
- The notebook subprocess and download behavior were simulated, and commit status was tested with
  local Git. Real Colab dependency resolution, CUDA Torch compatibility, the pinned SciBERT smoke
  check and real-model historical parity remain pending separate owner authorization.
- The full unit suite and split regeneration were outside this focused rerun. The integrity checks
  establish preservation of the corresponding artifacts.
- Prediction storage on Drive and durability under power loss retain the previously documented
  limitations.

## 6. Final readiness verdict

**CONDITIONAL GO.** The row-error cancellation, evaluation input validation and prediction batch
defects are resolved. The two specific safeguards in section 4 are the remaining conditions for an
owner-approved local commit. Pending GitHub Actions and real-model Colab acceptance do not block
that commit. Phase 2 remains open.

