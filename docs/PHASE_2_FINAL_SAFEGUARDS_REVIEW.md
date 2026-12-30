# SciSum Phase 2 final safeguards review

2026-12-30

**GO — Ready for an owner-approved local commit.**

## Scope and repository state

This independent review covers the two safeguards in section 4 of the focused remediation review and section 11 of the remediation report. Verification used the current Windows working tree and a separate local Git checkout. The broader Phase 2 review, split reconstruction, Phase 0 baseline and metrics research were outside scope. [Remediation review](PHASE_2_REMEDIATION_REVIEW.md#4-material-regressions-or-unresolved-findings) · [Final safeguards in the remediation report](PHASE_2_REMEDIATION_REPORT.md#11-final-safeguards-2026-12-30)

The branch is `scisum-phase-2-data-evaluation`. `HEAD`, local `scisum` and the local tracking ref `origin/scisum` all resolve to `87982e9106352e1bcb51c82e174f5bd57cd3be5b`. The branch reflog contains only its creation at that commit. The staged diff is empty. The Phase 2 implementation remains in the working tree.

## Safeguard A · Exact aggregate tolerance

**Verified.** I read the nine Qwen2.5-1.5B targets directly from `result_summary.csv` and used the 2,224 historical row IDs per prompt. For each target I varied only its own score column and derived the expected decision from integer thousandths. Both exact differences of `0.001` passed. Moving one row another `0.001` farther from the target increased the aggregate difference by exactly `1/2,224,000` and failed on both sides. All 18 boundary passes and all 18 adjacent failures matched on both Python versions, including the overall report decision. [Historical summary](../results/result_summary.csv) · [Comparison](../scisum/src/scisum/evaluation/bertscore_check.py)

| Prompt | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Standard | 0.634 | 0.692 | 0.661 |
| Chain of thought | 0.639 | 0.691 | 0.663 |
| DSP | 0.633 | 0.692 | 0.660 |

The report matched each score to its prompt and metric in the table. The acceptance decision compares the exact mean of the three-decimal row values to the decimal target using the inclusive `0.001` tolerance. There is no further rounding in that comparison. Float means and differences remain diagnostic. The independent inputs included sub-thousandth offsets to exercise per-row rounding. The frozen research evaluator and current helper both use Python `round(value, 3)`, and the `0.0875` probe returned `0.087`. The Qwen3-4B row acceptance functions and constants match the previously reviewed source, and the focused row-boundary tests passed. [Frozen evaluator](../evaluation.py) · [Historical rounding](../scisum/src/scisum/evaluation/historical.py)

## Safeguard B · Git checkout cleanliness

**Verified.** In a scratch checkout pinned to the exact expected HEAD, the gate accepted the clean tree and then accepted it with Git-ignored `build/`, `.egg-info` and `__pycache__` artifacts. An incorrect commit, a tracked edit and a non-ignored untracked file each caused exit status `2` in both smoke and historical modes. With local `status.showUntrackedFiles=no`, ordinary porcelain output hid the untracked file and the gate still rejected it in both modes. The explicit `--untracked-files=normal` overrides that setting. Each rejected invocation left the CUDA and model-loader sentinels untouched and created no output directory. [Commit gate](../scisum/scripts/verify_bertscore.py)

The notebook passes the same `--expected-commit` to both invocations. Its logs, smoke report, historical results and download archive are written under `/content/phase2-bertscore` or beside that directory. The checkout is `/content/repository`. The CLI's default report directory is inside the checkout and unignored, so writing there makes a subsequent pinned invocation reject the tree as dirty. The notebook supplies external output paths for both calls. [Colab notebook](../scisum/notebooks/phase2_bertscore.ipynb)

## Commands and results

With Git 2.38.1 for Windows, the read-only workspace checks used an invocation-local ownership exception and disabled optional index writes. The independent scripts and clone are in `%TEMP%\scisum-phase2-final-safeguards-audit`. The probes reused the prior review's Python environments, with `PYTHONPATH` pointing at this checkout's `scisum/src` and `scisum/scripts`. Bytecode and pytest cache writes were disabled.

```powershell
$g = @('-c','safe.directory=C:/Users/Administrator/Desktop/scisum/Summarization','--no-optional-locks')
git @g status --short --branch --untracked-files=normal
git @g rev-parse HEAD scisum origin/scisum
git @g reflog -4 scisum-phase-2-data-evaluation --format='%H %gs'
git @g diff --cached --name-status
git @g diff --name-status 6f88710 -- . ':!.gitignore' ':!docs' ':!CLAUDE.md' ':!scisum' ':!.github'
git @g ls-files --others --exclude-standard scisum/reports/phase0
python -B "$work/integrity.py" entry

# The clone inherited the same invocation-local ownership exception via GIT_CONFIG_COUNT.
git clone --quiet --no-local --depth 1 --no-checkout --branch scisum-phase-2-data-evaluation . $clone
git -C $clone sparse-checkout init --cone
git -C $clone sparse-checkout set scisum
git -C $clone checkout --quiet --detach 87982e9106352e1bcb51c82e174f5bd57cd3be5b
git -C $clone config --local core.autocrlf true
& $py -B "$work/boundary.py"
& $py -B "$work/gate.py"

# From scisum/ for each interpreter, using a distinct scratch pytest directory.
$selection = 'test_mean_tolerance_is_exact or test_float_noise_does_not_reject_the_reviewed_case or test_comparison_uses_python_rounding or test_row_tolerance_boundary or test_command_needs_the_expected_clean_commit or test_the_approved_path'
& $py -B -m pytest -q -p no:cacheprovider --basetemp $pytestTemp tests/unit/test_verify_bertscore.py tests/unit/test_notebook.py -k $selection

# From the repository root, after writing this report.
python -B "$work/integrity.py" exit
```

The first scratch gate attempt exposed a line-ending mismatch when system Git configuration was disabled after checkout. Setting clone-local `core.autocrlf=true` matched the checkout's original Windows configuration and produced the clean baseline used for both runs.

| Check | Python 3.11.1 | Python 3.13.18 |
| --- | --- | --- |
| Focused pytest selection | 31 passed, 51 deselected in 12.82 s | 31 passed, 51 deselected in 11.67 s |
| Independent aggregate probe | 18 exact boundaries passed, 18 adjacent values rejected | Same result |
| Independent Git probe | Clean and ignored-artifact cases passed. Eight invalid invocations exited `2` before CUDA or model load. | Same result |

## Protected-file integrity

- The protected research Git diff against `6f88710` and the Phase 0 report diff against `d38d700` were empty. All 21 dataset and historical result files matched the earlier raw SHA-256 digests and UTC modification timestamps.
- All five split artifact digests matched the implementation report. The six pre-existing Phase 0 run directories contained the same 12 untracked files. Those 12 and the two canonical run files matched the earlier raw digests and timestamps.
- All prior independent review documents matched the saved pre- and post-safeguard inventories byte for byte, preserving their recorded verdicts. The entry and exit SHA-256 inventories matched on all 140 pre-existing tracked and visible untracked paths. This report was the only added path. The branch and empty staged diff were verified again at exit.

## Remaining limitations

No material regression or unresolved safeguard blocks the local commit. The documented CLI output-directory limitation is acceptable because the notebook supplies external paths. GitHub Actions and real-model Colab acceptance remain pending and do not block the local commit. Phase 2 remains open.
