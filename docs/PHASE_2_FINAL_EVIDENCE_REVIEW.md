# SciSum Phase 2 final independent evidence review

2026-12-30

**GO. The evidence and documentation are ready for an owner-approved local commit.** No material blockers were found. Phase 2 remains open, and separate owner approval is required for a commit, push, merge, or formal closure.

## Evidence and provenance

- The [preserved bundle](../scisum/reports/phase2/20261230T201305Z-colab-92757e6/) contains all 11 original files plus `SHA256SUMS`. Both JSON reports, `rows.csv`, and all eight logs, including three empty logs from quiet commands, matched the manifest and the hashes in the [Colab verification report](PHASE_2_COLAB_VERIFICATION_REPORT.md) on raw bytes. The preserved files already use LF wherever they contain line endings. Every file also matched its counterpart inside the local ZIP byte for byte.
- The local `phase2-bertscore.zip` hashes to `71c212a777c339935525ca5d2b36f2e04a5cfac9dc6d0d6864785bc626f76e79`. Its Windows entry metadata and extra top-level folder support the repackaging explanation. Using the preserved bytes, entry timestamps, documented entry order, and Linux ZIP metadata, I rebuilt the archive in memory. It reproduced the expected original SHA-256 `35ea2f65e958cfe19e5549de64c1ff088d793365d5c4084f277fa1038629c18c` exactly.
- Both reports and `commit.log` identify implementation commit `92757e6c71e4d71a2216dff140e426829160497f`. The reports record that commit as expected and the checkout as clean. Both reports and both model-load logs identify `allenai/scibert_scivocab_uncased` at `24f92d32b1bfb0bcaf9ab193ff3ad01e87732fc1`, matching the implementation pin. The reports agree on the Tesla T4, eight layers, batch size 64, float32, SDPA, and the 512-token tokenizer limit. The GPU and package logs corroborate the environment.
- The four input hashes agree across both reports and match the raw committed Git blobs for `dataset/test_data.csv`, `results/result_summary.csv`, and the two model evaluation CSVs. The current Windows copies match after CRLF-to-LF normalization. Their raw working-tree hashes differ from the recorded Colab hashes.

## Acceptance results

| Criterion | Independently confirmed result |
| --- | --- |
| GitHub Actions | Both Ubuntu 24.04 jobs checked out the pinned commit on the phase branch. Python 3.11.18 and 3.13.18 passed locked dependency installation, package installation, `pip check`, Ruff lint and format checks, and unit tests. Each unit job reported 423 passed and one skipped. [Run 52795161312](https://github.com/Alireza-Esmaeili-Fridouni/Summarization/actions/runs/52795161312) |
| Colab smoke | All nine checks passed in both the standalone smoke run and the comparison run, with identical recorded smoke scores. |
| Row coverage | All 8,896 rows were marked scored and had finite values. Each of the four model and prompt slices contained all 2,224 test IDs once, in test-set order. Stored row values matched the historical CSVs by ID. |
| Qwen2.5-1.5B aggregates | All nine means of the three-decimal row scores were within 0.001 of `result_summary.csv`. The largest absolute difference was **0.000457733813**, for DSP F1. |
| Qwen2.5-1.5B row values | **20,015 of 20,016** matched exactly after rounding. Standard-prompt F1 for `openreview:BklMjsRqY7` was 0.6375000476837158, which rounds to 0.638 against stored 0.637, a difference of **0.001**. |
| Qwen3-4B in-limit parity | All **5,352** rounded values matched exactly across the 1,784 eligible standard-prompt rows. |
| Qwen3-4B over-limit rows | The **440** non-empty standard-prompt predictions recorded at 513–559 tokens were exactly the historical all-zero triplets. They were excluded from parity. Their separate prefix-based mean precision, recall and F1 were **0.369811, 0.615926, and 0.461477**. |
| Overall comparison | The JSON report records `passed: true` and `complete: true`, the comparison log agrees, and the row recalculation supports that result. The standalone smoke report's `complete: false` is consistent with smoke-only mode. |

The [Colab report](PHASE_2_COLAB_VERIFICATION_REPORT.md#5-what-the-results-mean) distinguishes historical parity on valid stored scores, similarity on the right-truncated prefix (512 tokens including special tokens), and factual accuracy, which was unmeasured. I recomputed the counts, exact decimal aggregate differences, rounding comparisons, and prefix means from the files with standard-library code. The run's token counts were checked against its clipping flags.

## Repository preservation and scope

- `HEAD` and the local upstream ref agree at `92757e6c71e4d71a2216dff140e426829160497f`. The staged diff is empty. `docs/PROGRESS.md` is the only tracked modification. The implementation, dependencies, datasets, historical results, and prior reviews match the implementation commit. Of the 140 files in the prior safeguards inventory, only `PROGRESS.md` has a different raw hash. The 21 dataset and historical result files and 14 Phase 0 run files also match the earlier raw hashes and modification timestamps.
- The intended commit scope is the `PROGRESS.md` update, the Colab verification report, the 12-file bundle, and this review. The six pre-existing local Phase 0 run directories still contain their 12 original untracked files. They and the repackaged ZIP are outside the documented commit scope. Git reports them as untracked and unignored, so their exclusion depends on staging the intended paths by name.
- Inspection of the reports, logs and CSV schema and a targeted scan of the proposed evidence and documents found no credentials, personal paths, or private text. The row CSV contains public OpenReview IDs, scores, token counts, and status flags. The paths in the logs identify Colab runtime locations and package sources.
- **Linux writer lock.** Both CI logs directly show a passing `tests/unit/test_predictions.py` on Ubuntu. The pinned test starts a separate writer, checks that a second writer is rejected, kills the first process, and verifies that the run reopens with its flushed record. The test has no platform skip, and the Linux implementation uses `fcntl.flock`. The conclusion that Linux exercised the writer lock follows from those test and CI records. The logs report by file and do not name the individual test. [Writer-lock test](../scisum/tests/unit/test_predictions.py#L240) · [CI run](https://github.com/Alireza-Esmaeili-Fridouni/Summarization/actions/runs/52795161312)

## Remaining limitations and minor corrections

- The wording that the historical zeros came from a particular hidden scorer failure is too categorical. The stored CSVs independently confirm **1,846** non-empty all-zero triplets across **1,169** papers and five models. The prior tokenizer audit, the legacy evaluator's exception-to-zero fallback, and the exact 440-row correspondence in Colab strongly support over-length failure as the explanation. The original exception logs are unavailable, so the exact historical exception and cause for each row remain inferred. Real-model rescoring of the affected cohort covered only Qwen3-4B standard. [Prior audit](PHASE_2_CODE_REVIEW.md#7-bertscore-implementation-and-colab-readiness) · [Legacy evaluator](../evaluation.py#L32)
- The approved plan still shows its post-push checkboxes open, and the safeguards review records CI and Colab as pending at the time it was written. `PROGRESS.md` and the Colab report carry the current results. `CLAUDE.md` still describes Phase 2 as planned. These status wording differences do not require another review cycle.
- Colab evidence is from one owner-executed run on one GPU type with recorded package versions. The archive contains reports and logs, with no separate notebook exit-status record. This review used the recorded token counts and did not rerun scoring. CI covered unit tests. Colab disconnect recovery remains unverified. Google Drive verification remains deferred to Phase 3. The existing licensing item remains open in [PROGRESS.md](PROGRESS.md#remaining-limitations).
