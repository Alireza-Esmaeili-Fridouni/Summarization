# SciSum progress

Last updated: 2026-12-31. Plan: [`SCISUM_MVP_PLAN_V2.md`](SCISUM_MVP_PLAN_V2.md).

## Current state

**Phase 0 (reproducible baseline): complete. Formally approved and closed by the project owner on
2026-12-28**, based on the fresh-clone verification and the earlier acceptance of technical debt.

**Phase 1 (Core Package and CI): complete. Formally approved and closed by the project owner on
2026-12-28**, after the independent GO verdict and a passing GitHub Actions run on both Python
versions.

**Phase 2 (Data Splits and Evaluation Harness): implemented, reviewed and verified, not closed.** The
implementation received an independent **GO** (2026-12-30), after two CONDITIONAL GO reviews whose findings are
corrected. It is commit `92757e6`, pushed to `origin/scisum-phase-2-data-evaluation`, and is the commit that CI and Colab
tested. On 2026-12-30 GitHub Actions passed for it on both Python versions, and the real-model BERTScore verification
passed on Colab. The independent review of that evidence is also **GO**
([`PHASE_2_FINAL_EVIDENCE_REVIEW.md`](PHASE_2_FINAL_EVIDENCE_REVIEW.md), 2026-12-30), with no material blockers. On
2026-12-31 the owner accepted that verdict and authorized a local commit of the evidence and documentation only. Still open,
each with its own approval: the push of that commit, the merge into `scisum`, and formal closure.

## Phase 2 record

- **Implementation commit:** `92757e6c71e4d71a2216dff140e426829160497f` on `scisum-phase-2-data-evaluation`.
- **GitHub Actions:** [run 52795161312](https://github.com/Alireza-Esmaeili-Fridouni/Summarization/actions/runs/52795161312)
  passed for that commit, in the Python 3.11 and the Python 3.13 job. Unit tests in each: 423 passed, 1 skipped,
  0 failed, as verified in the final evidence review.
- **Colab (Tesla T4):** passed and complete. 9 of 9 smoke checks; 8,896 rows scored; 9 of 9 means within 0.001, largest
  difference 0.000458; all 5,352 in-limit Qwen3-4B values exact. See
  [`PHASE_2_COLAB_VERIFICATION_REPORT.md`](PHASE_2_COLAB_VERIFICATION_REPORT.md).
- **Evidence:** [`20261230T201305Z-colab-92757e6`](../scisum/reports/phase2/20261230T201305Z-colab-92757e6/), with checksums.

Plan: [`PHASE_2_PLAN.md`](PHASE_2_PLAN.md), with its [review](PHASE_2_PLAN_REVIEW.md) (CONDITIONAL GO).
Evidence and limits: [`PHASE_2_IMPLEMENTATION_REPORT.md`](PHASE_2_IMPLEMENTATION_REPORT.md).
Independent review: [`PHASE_2_CODE_REVIEW.md`](PHASE_2_CODE_REVIEW.md) (CONDITIONAL GO, 2026-12-30).
Corrections: [`PHASE_2_REMEDIATION_REPORT.md`](PHASE_2_REMEDIATION_REPORT.md); section 11 has the two final safeguards.
Review of the corrections: [`PHASE_2_REMEDIATION_REVIEW.md`](PHASE_2_REMEDIATION_REVIEW.md) (CONDITIONAL GO, 2026-12-30).
Review of the two safeguards: [`PHASE_2_FINAL_SAFEGUARDS_REVIEW.md`](PHASE_2_FINAL_SAFEGUARDS_REVIEW.md) (**GO**, 2026-12-30).
Review of the CI and Colab evidence: [`PHASE_2_FINAL_EVIDENCE_REVIEW.md`](PHASE_2_FINAL_EVIDENCE_REVIEW.md) (**GO**, 2026-12-30).

| Review finding | State on 2026-12-30 |
| --- | --- |
| 1. Row errors could cancel in the Qwen3-4B check | Resolved, independently verified |
| 2. Repeated IDs, non-finite scores and bad batch sizes were accepted | Resolved, independently verified |
| 3. Invalid generator output could be stored | Resolved, independently verified |
| 4. The notebook continued after failures | Resolved, independently verified with simulated commands; later ran on Colab without a failure |
| Safeguard A: a Qwen2.5-1.5B mean exactly 0.001 from its target could fail | Resolved, independently verified |
| Safeguard B: the commit check accepted untracked files | Resolved, independently verified |

| Acceptance criterion | State on 2026-12-30 |
| --- | --- |
| Splits regenerate byte for byte on 3.11 and 3.13 | Passed locally (Windows) |
| No related papers across training, validation and test, under the lexical rule | Passed locally |
| 890 validation, 6,891 training, 2,224 test rows, as the review derived | Passed locally |
| ROUGE and BLEU match all stored rows of one result file | Passed locally: 6,672 evaluations |
| Metric failures raise; interrupted runs resume | Passed locally, with fakes for BERTScore |
| Unit tests and lint on 3.11 and 3.13 | Passed locally: 397 tests on each. After the two safeguards, the 7 affected test files: 191 on each |
| External test set design | Written: [`EXTERNAL_TEST_SET.md`](EXTERNAL_TEST_SET.md) |
| GitHub Actions on the phase branch | Passed on Ubuntu 24.04, 3.11 and 3.13: 423 passed, 1 skipped, 0 failed on each |
| Nine BERTScore means within 0.001, on Colab | Passed: largest difference 0.000458 |
| 1,784 Qwen3-4B rows: each P, R and F1 within 0.001 of its stored value, on Colab | Passed: all 5,352 values exact after rounding |

**Separate from these criteria:** the required study of further metrics,
[`EVALUATION_METRICS_EXTENSION_STUDY.md`](EVALUATION_METRICS_EXTENSION_STUDY.md), is written. It adopts nothing
and ran no model.

**Known error in the stored research results:** 1,846 non-empty predictions (1,169 papers, five models) have a stored
BERTScore of 0 for precision, recall and F1. The strongly supported explanation is that the old scorer failed on texts of
more than 512 tokens and its error handling stored zeros. This is inferred, not conclusively established for each row,
because the original exception logs are unavailable. The stored BERTScore means of Qwen2.5-0.5B,
Qwen3-0.6B, Qwen3-1.7B, Qwen3-4B and DeepSeek-R1-14B are therefore not valid scores. The files stay as they are, and
`result_summary.csv` does not contain these models. In the Colab run, the 440 over-limit Qwen3-4B rows of
the standard prompt were exactly the rows stored as zero, which supports the explanation. They received new, prefix-based
scores. These are not historical values, and like every BERTScore
they measure similarity, not factual accuracy. The other affected rows were not rescored.

## Phase 1 record

- **Implementation commit:** `fad3e282c6c43ef67556d62484abe9c5fa602c51` on `scisum`, 19 files, pushed
  to `origin/scisum` on 2026-12-28.
- **GitHub Actions:** [run 52352101013](https://github.com/Alireza-Esmaeili-Fridouni/Summarization/actions/runs/52352101013)
  passed for that commit. On Ubuntu 24.04, both the Python 3.11 and the Python 3.13 job passed every
  step: locked install, package install, `pip check`, Ruff lint and formatting, and unit tests.

Plan: [`PHASE_1_PLAN.md`](PHASE_1_PLAN.md). Evidence and limits:
[`PHASE_1_IMPLEMENTATION_REPORT.md`](PHASE_1_IMPLEMENTATION_REPORT.md).

**Independent verdict (Codex), 2026-12-28: GO, ready for owner-approved local commit**, with no
material findings. See [`PHASE_1_CODE_REVIEW.md`](PHASE_1_CODE_REVIEW.md).

| Acceptance criterion | State on 2026-12-28 |
| --- | --- |
| Locked, non-editable install with a clean `pip check` on 3.11 and 3.13 | Passed locally (Windows) |
| Unit tests with no model, network or `.env` | Passed locally: 198 on each version (149 old, 49 new) |
| Colab-independence and shadowing tests | Passed locally |
| Ruff on the new code | Passed locally |
| Phase 0 scripts, configuration, locks and reports unchanged | Confirmed with Git |
| GitHub Actions passes on 3.11 and 3.13 | Passed on Ubuntu 24.04 |

Independently verified by Codex, on Windows:

- **Install:** hash-checked, non-editable installs passed in new Python 3.11.1 and 3.13.18
  environments, with `pip check` clean.
- **Unit tests:** 198 passed in both, and in the existing 3.11.1 environment.
- **Phase 0 integration tests:** 21 passed in the existing 3.11.1 environment, with a temporary
  Hugging Face cache. A first attempt failed because the review sandbox could not write to the
  default cache.
- **Lint:** Ruff lint and formatting passed in all three environments.

The accepted, non-blocking debt is P1-1 and P1-2 below.

## Phase 0 record

- **Phase 0 commit:** `d38d70030cc893918c780e396d42c374f2fbd92b` on `scisum` (parent `6f88710`,
  29 files), pushed on 2026-12-28. A documentation-only commit, `2654190`, records this closure.
- **Fresh-clone verification, 2026-12-28:** passed, every expected result reproduced (details below).
- **Independent verdict (Codex): CHANGES REQUESTED**, because of R3. It stands as written in
  [`PHASE_0_FINAL_SIGNOFF_REVIEW.md`](PHASE_0_FINAL_SIGNOFF_REVIEW.md); the closure is the owner's
  decision and does not change it.
- **Owner decision, 2026-12-28 (separate from that verdict):** the remaining R3 limitation is
  accepted, and R3, R4 and the optional R5 enhancements are deferred as technical debt, under the
  phase completion policy in [`CLAUDE.md`](../CLAUDE.md). The conditions were that the working tree
  matches the reviewed state and that no new material blocker is seen.
- **Conditions checked before the commit, 2026-12-28 (read only):** met. The branch, `HEAD` `6f88710`, the canonical
  pointer and its two checksums, and the script, configuration and lock digests match the review.
  The review lists no test-file digests; those files were last modified before it. Only `CLAUDE.md`
  (the policy) and this file had changed after it.
- **Canonical run:** `runs/20261227T235554556361Z-8e37`, named by
  [`latest.json`](../scisum/reports/phase0/latest.json).

## Findings

| ID | Finding | State |
| --- | --- | --- |
| R1 | Duplicate summary model headers can pass acceptance | Resolved, independently verified |
| R2a | A run can publish and still report failure | Resolved, independently verified |
| R2b | Explicit default paths still count as canonical | Resolved, independently verified |
| R3 | A dependency initialization error exits 1 | Partially resolved; remainder accepted and deferred |
| R4 | A missing stored-only column silently drops a comparison | Open, deferred |
| R5 | Provenance, durability and environment verification limits | Open, optional enhancements deferred |

## Technical debt

| ID | What remains | Impact | Revisit when |
| --- | --- | --- | --- |
| R3 | If a dependency fails to initialize **and** stderr is a broken pipe, the scorer exits 1 (unbuffered) or 120 (buffered) instead of 2. With working stderr it exits 2 | A shell or CI job could read a startup failure as a failed comparison. No comparison runs and nothing is published | Before CI relies on the scorer's exit codes, or at final hardening |
| R4 | A result CSV without an expected stored-only column (such as sentence counts) gives one comparison fewer, with no error | The historical files have all these columns, so the baseline is unaffected | Before scoring new or external result files |
| R5 | The manifest lacks the build-lock digest and the upstream revision of the BLEU dependency (the loader does pin it). Power-loss durability is untested | Provenance detail only | At final hardening |
| P1-1 | The sentence rule misses a second sentence that starts in lower case or with an accented capital, or follows an exempt abbreviation or initial, and labels such as `Summary:` are not flagged | Some faulty summaries could pass validation | Phase 3, on real model output |
| P2-1 | The store's writer lock is tested on Windows and on Linux (CI), but not on Google Drive; flushed batches are not forced to disk | Two writers on a Drive folder might not be detected; a power loss can cost the last batches | Phase 3, before the first Colab run that writes to Drive |
| P2-2 | Related papers are found by shared wording only | A rewritten or translated resubmission can cross splits | If a suspicious pair appears, or with a new split version |
| P2-3 | Importer errors do not name wrong IDs; run settings `true` and `1` compare equal; `.[dev]` alone lacks `rouge-score`; the metrics study overstates that Longformer never compares a whole text | Diagnostics and wording only | When the file concerned is next changed |
| P1-2 | CI actions are pinned to major versions, not commit hashes | Supply-chain hardening only | At final hardening |

Fixing R3 or R4 changes the scorer, so the canonical run must then be regenerated through the CLI.

## Fresh-clone verification (2026-12-28)

Run by the implementing agent (Claude Code) on the development machine: Windows 10, Python 3.11.1.
The clone, at `../phase0-fresh-clone` next to this repository, keeps the logs in
`scisum/.cache/verification/`.

| Step | Result |
| --- | --- |
| Clone, commit `d38d700` on `scisum` | Working tree clean |
| Install `build.lock`, then `local.lock`, into a new environment | Both succeeded; `pip check` clean |
| Metric fetch into an empty cache | Exit 0, four files verified |
| Unit tests | 149 passed in 29 s |
| Integration tests | 21 passed in 176 s |
| Full baseline, default arguments, offline | Exit 0, 9/9, maximum difference 0.00044 (tolerance 0.001) |
| Per-row values (BLEU, ROUGE-1, ROUGE-L, word count) | 427,008 compared, 0 differ |
| Comparison records | 432: 318 `ok`, 9 `differs` (the known word-count differences), 105 `not_compared` |
| Connection attempts while scoring | 0 (Python socket calls blocked and counted) |
| `scores.csv` | SHA-256 `4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9`, as expected |
| New run `20261228T132934251285Z-556c` | Both pointer checksums match the raw files |
| New manifest | Commit `d38d700`, branch `scisum`, `dirty: false`. Only run ID, time and Git state differ from the committed manifest |

Commands, from `scisum/` in the clone. `PYTHONPATH` and `PYTHONSTARTUP`, set in the calling shell,
were cleared first. The suites and the baseline ran at the same time.

```text
git clone --no-local --branch scisum <repository> phase0-fresh-clone
python3.11 -m venv .venv
python -m pip install --no-cache-dir --require-hashes -r requirements/build.lock
python -m pip install --no-cache-dir --require-hashes --no-build-isolation -r requirements/local.lock
python -m pip check
python scripts/rescore_predictions.py --fetch-metrics
python -m pytest -p no:cacheprovider -ra --basetemp <dir> tests/unit
python -m pytest -p no:cacheprovider -ra --basetemp <dir> tests/integration
HF_EVALUATE_OFFLINE=1 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 python .cache/verification/guarded_baseline.py
```

`guarded_baseline.py` blocks and counts connections, then runs the scorer with no arguments.

**Checksums and line endings.** Git checked out the committed run with CRLF, so its raw files do not
match their recorded checksums in the clone. The Git blobs and the LF-normalized files do. The newly
generated run matches without normalization.

## Earlier verification (2026-12-28)

Independent (Codex signoff review):

- **Clean install:** a new Windows Python 3.11.1 environment installed from both hashed locks, with
  `pip check` clean. The metric fetch into an empty cache succeeded.
- **Tests:** 170 passed (149 unit, 21 integration) in both the existing and the new environment.
- **Baseline:** two full runs with sockets blocked gave 9/9, 427,008 values matched and 432 records.
  `scores.csv` was byte-identical to the historical file (SHA-256 `4ebfd02b…65bcd9`).
- **Research files:** 47 protected tracked files unchanged after line-ending normalization.

The author's earlier runs gave the same results; see
[`PHASE_0_FINAL_REMEDIATION_REPORT.md`](PHASE_0_FINAL_REMEDIATION_REPORT.md).

## Remaining limitations

- The fresh clone was verified on the development machine only, and not by an independent reviewer.
- On Google Colab, only the Phase 2 BERTScore notebook is verified: one run, on one GPU type, with package versions that
  are recorded but not locked. Python 3.12 is not verified.
- CI runs only the unit tests. It leaves out the Phase 0 integration tests, because they download metric code, and the
  slower Phase 2 ones.
- **Licensing is unresolved.** The repository is public and has no LICENSE, and the licences of the
  dataset and of the models behind the stored results are unchecked. Check them before publishing
  any model or further data.
- The committed canonical manifest describes a run from an uncommitted working tree on top of
  `6f88710`. The clean-tree run of `d38d700` exists only in the fresh clone.
- Report checksums use LF line endings. Git's `core.autocrlf` can check the files out as CRLF on
  Windows, so normalize line endings before comparing hashes in a clone.

## Decisions

| Date | Decision |
| --- | --- |
| 2026-12-25 | The application lives in `scisum/`; research files stay where they are, read only |
| 2026-12-25 | The existing test split is a historical benchmark; an external test set comes later |
| 2026-12-27 | Metric code is downloaded anonymously and verified before import |
| 2026-12-27 | Reports are immutable run directories with an atomic `latest.json` pointer |
| 2026-12-27 | Only the approved baseline configuration and inputs may move `latest.json` |
| 2026-12-28 | Replacing `latest.json` is the publication commit point |
| 2026-12-28 | Any explicit path option makes a run non-canonical |
| 2026-12-28 | Owner accepts the remaining R3 limitation and defers R3, R4 and optional R5 work |
| 2026-12-28 | Owner formally approves and closes Phase 0 |
| 2026-12-28 | Owner approves the Phase 1 plan and its local implementation |
| 2026-12-28 | Pydantic is the only runtime dependency of the core package |
| 2026-12-28 | `dev.lock` serves development and CI; the Phase 0 locks stay frozen |
| 2026-12-28 | The `dsp` prompt without keywords is an error, never a silent fallback |
| 2026-12-28 | Words are split on whitespace; sentences use a small punctuation rule, without spaCy |
| 2026-12-28 | CI covers Python 3.11 and 3.13 (Colab's version); Phase 0 files are excluded from lint |
| 2026-12-28 | Owner accepts the independent GO verdict, approves the Phase 1 implementation and authorizes a local commit |
| 2026-12-28 | Owner approves the push of `scisum`; `main` stays independent |
| 2026-12-28 | From Phase 2 on, each phase has its own branch, created from the latest approved `scisum` |
| 2026-12-28 | Owner formally approves and closes Phase 1 |
| 2026-12-28 | Owner approves the Phase 2 plan with the review's clarifications, and its local implementation |
| 2026-12-28 | Split counts are what the reviewed rule produces; they are never tuned to an expected number |
| 2026-12-28 | Stored BERTScore zeros of over-long outputs are failures, not targets; new clipped scores are prefix-based |
| 2026-12-28 | Owner adds a study of longer-context BERTScore and embedding similarity; SciBERT stays the baseline |
| 2026-12-29 | The `metrics` extra has no pandas: the standard library reads the CSV files identically |
| 2026-12-30 | Owner accepts the CONDITIONAL GO review and authorizes local corrections of its four findings |
| 2026-12-30 | Qwen3-4B parity is decided per value: 0.001 after Python rounding to three decimals, for P, R and F1 of each in-limit row |
| 2026-12-30 | Owner accepts the CONDITIONAL GO of the remediation review and authorizes only its two remaining safeguards |
| 2026-12-30 | The nine means are compared exactly: a difference of 0.001 passes, anything greater fails; the tolerance is unchanged |
| 2026-12-30 | The metric adoption thresholds in the study are provisional and need owner approval |
| 2026-12-30 | Owner accepts the final independent GO verdict, approves the reviewed Phase 2 implementation and authorizes a local commit only |
| 2026-12-30 | Owner accepts the Colab verification results and authorizes local documentation and evidence preservation only |
| 2026-12-31 | Owner accepts the final independent evidence GO verdict and authorizes a local commit of the Phase 2 evidence and documentation only |

The full list of approved decisions is in the V2 plan.

## Next tasks

Each step needs the owner's approval.

1. Push the phase branch with the evidence commit, and check GitHub Actions for it.
2. Merge into `scisum`.
3. Formal closure of Phase 2, with an update of "Current Priority" in `CLAUDE.md`. Then plan Phase 3.

## Before pushing

Six non-canonical run directories stay local and untracked, so stage files by name;
`git add scisum` would include them. `phase2-bertscore.zip` in the repository root also stays untracked: it is a
repackaged copy of the evidence.

The published documents mention the IDs of old commits that held the now-revoked tokens. They contain
no token values.
