# SciSum progress

Last updated: 2026-12-28. Plan: [`SCISUM_MVP_PLAN_V2.md`](SCISUM_MVP_PLAN_V2.md).

## Current state

**Phase 0 (reproducible baseline): conditionally accepted by the owner, not formally closed.**
Nothing is staged or committed. Phase 1 has not started.

- **Independent verdict (Codex): CHANGES REQUESTED**, because of R3. It stands as written in
  [`PHASE_0_FINAL_SIGNOFF_REVIEW.md`](PHASE_0_FINAL_SIGNOFF_REVIEW.md).
- **Owner decision, 2026-12-28 (separate from that verdict):** the remaining R3 limitation is
  accepted, and R3, R4 and the optional R5 enhancements are deferred as technical debt, under the
  phase completion policy in [`CLAUDE.md`](../CLAUDE.md). The conditions were that the working tree
  matches the reviewed state and that no new material blocker is seen.
- **Conditions checked, 2026-12-28 (read only):** met. The branch, `HEAD` `6f88710`, the canonical
  pointer and its two checksums, and the script, configuration and lock digests match the review.
  The review lists no test-file digests; those files were last modified before it. Only `CLAUDE.md`
  (the policy) and this file changed after it.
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

## Verification (2026-12-28)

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

- No real fresh clone has been verified. This is still required after the commit.
- Linux, Google Colab, Python 3.12 and Python 3.13 are not verified.
- The canonical manifest describes a run from an uncommitted working tree on top of `6f88710`.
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

The full list of approved decisions is in the V2 plan.

## Next tasks

1. Owner approves the Phase 0 commit (files below).
2. Verify a real fresh clone of that commit: install, `pip check`, metric fetch, all tests, and a
   full baseline run from a clean tree whose manifest names the new commit.
3. Owner formally closes Phase 0.
4. Start Phase 1 only after the owner's approval.

## Proposed Phase 0 commit (29 files, not staged)

Stage these paths by name. `git add scisum` would also add the six non-canonical runs, which stay
local.

```text
.gitignore
CLAUDE.md
docs/PHASE_0_CODE_REVIEW.md
docs/PHASE_0_FINAL_REMEDIATION_REPORT.md
docs/PHASE_0_FINAL_REVIEW.md
docs/PHASE_0_FINAL_SIGNOFF_REVIEW.md
docs/PHASE_0_IMPLEMENTATION_REPORT.md
docs/PHASE_0_REMEDIATION_REPORT.md
docs/PROGRESS.md
docs/Phase_0_plan_reproducible_baseline.md
docs/SCISUM_AUDIT_AND_MVP_PLAN.md
docs/SCISUM_MVP_PLAN_V2.md
docs/SciSum_Project_Handoff.md
scisum/README.md
scisum/configs/phase0.toml
scisum/pyproject.toml
scisum/reports/phase0/BASELINE.md
scisum/reports/phase0/latest.json
scisum/reports/phase0/runs/20261227T235554556361Z-8e37/manifest.json
scisum/reports/phase0/runs/20261227T235554556361Z-8e37/scores.csv
scisum/requirements/build.in
scisum/requirements/build.lock
scisum/requirements/local.lock
scisum/scripts/metric_code.py
scisum/scripts/rescore_predictions.py
scisum/tests/conftest.py
scisum/tests/integration/test_cli.py
scisum/tests/unit/test_metric_code.py
scisum/tests/unit/test_rescore.py
```

The documents mention the IDs of old commits that held the now-revoked tokens. Pushing them makes
those IDs easier to find.
