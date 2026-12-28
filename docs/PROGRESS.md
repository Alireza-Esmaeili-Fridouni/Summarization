# SciSum progress

Last updated: 2026-12-28. Plan: [`SCISUM_MVP_PLAN_V2.md`](SCISUM_MVP_PLAN_V2.md).

## Current state

**Phase 0 (reproducible baseline): complete. Formally approved and closed by the project owner on
2026-12-28**, based on the fresh-clone verification and the earlier acceptance of technical debt.

**Phase 1 (Core Package and CI): complete. Formally approved and closed by the project owner on
2026-12-28**, after the independent GO verdict and a passing GitHub Actions run on both Python
versions.

**Phase 2 (Data Splits and Evaluation Harness) is the next planned phase.** It has not started. Its
plan and its implementation each need separate approval.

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
- Google Colab and Python 3.12 are not verified. On Linux and on Python 3.13, only the unit tests have
  run. CI leaves out the Phase 0 integration tests, because they download metric code.
- **Licensing is unresolved.** The repository is public and has no LICENSE, and the licences of the
  dataset and of the models behind the stored results are unchecked. Check them before publishing
  any model or further data.
- Until the workflow's triggers change, pushing a phase branch does not start CI: it runs only on
  pushes to `main` and `scisum`, pull requests and manual starts.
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

The full list of approved decisions is in the V2 plan.

## Next tasks

1. Plan Phase 2 (Data Splits and Evaluation Harness), after the owner's go-ahead.
2. After the plan is approved: create the Phase 2 branch from the latest approved `scisum`, and add
   phase branches to the CI triggers.

## Before pushing

Six non-canonical run directories stay local and untracked, so stage files by name;
`git add scisum` would include them.

The published documents mention the IDs of old commits that held the now-revoked tokens. They contain
no token values.
