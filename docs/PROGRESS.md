# SciSum progress

Last updated: 2026-12-28. Plan: [`SCISUM_MVP_PLAN_V2.md`](SCISUM_MVP_PLAN_V2.md).

## Current state

**Phase 0 (reproducible baseline): complete. Formally approved and closed by the project owner on
2026-12-28**, based on the fresh-clone verification and the earlier acceptance of technical debt.
Phase 1 (Core Package and CI) is the next planned phase. It has not started and needs separate
approval.

- **Phase 0 commit:** `d38d70030cc893918c780e396d42c374f2fbd92b` on `scisum` (parent `6f88710`,
  29 files), not pushed. A documentation-only commit records this closure.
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
- Linux, Google Colab, Python 3.12 and Python 3.13 are not verified.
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

The full list of approved decisions is in the V2 plan.

## Next tasks

1. Plan Phase 1 (Core Package and CI); implementation starts only after the owner's approval.
2. Owner decides whether to push.

## Before pushing

Six non-canonical run directories stay local and untracked, so stage files by name;
`git add scisum` would include them.

The documents mention the IDs of old commits that held the now-revoked tokens. Pushing them makes
those IDs easier to find.
