# Phase 2 implementation report: Data Splits and Evaluation Harness

2026-12-29. Plan: [`PHASE_2_PLAN.md`](PHASE_2_PLAN.md). Review: [`PHASE_2_PLAN_REVIEW.md`](PHASE_2_PLAN_REVIEW.md).

**Status: implemented and verified locally; awaiting independent review.** Nothing is staged, committed or pushed.
**BERTScore has not been run with the real model**, and the CI workflow has not run on this branch. Phase 2 is not closed.

## 1. Summary

- **Data splits:** 6,891 training, 890 validation and 2,224 test papers, fixed in `scisum/splits/`.
- **Evaluation:** ROUGE, sentence and corpus BLEU, BERTScore wrapper, format compliance, subset reports. Errors stop
  the run.
- **Prediction store:** resumes after an interruption without losing or repeating committed predictions.
- **BERTScore check:** one command and a thin Colab notebook, ready for an approved run.
- **Documents:** the external test set design and the required study of further metrics.

## 2. Review clarifications and where they are implemented

| Clarification | Implementation |
| --- | --- |
| Exact split rule; counts are derived | `data/splits.py`. The expected counts appear only in a test |
| Behaviour if 890 cannot be reached | Validation stays smaller, `validation_shortfall` in the manifest; groups are never divided |
| Audit trail | `excluded.csv` gives reason, test ID and similarity; the manifest lists all 44 links (40 by similarity, 4 by title only) |
| Pinned model and tokenizer | `load_scorer` resolves the snapshot, then passes its path with layer 8 |
| 512 tokens including special tokens, right side | Set on the scorer's own tokenizer; `score_bert` refuses to run otherwise |
| Clipping is visible | Original lengths per row; clipped counts; label `prefix-based` |
| Prediction without any token | Own status `no_content_tokens`, scores 0, counted apart from empty predictions |
| Failed batch | Each row is tried once alone to name the bad IDs; the run stops in every case |
| Valid scores and legacy failures are separate | `check_means` and `check_legacy` in `bertscore_check.py` |
| Strict historical import (R4 stays deferred) | `historical.py`: all columns, headers, IDs, references, finite values |
| Commit rule for predictions | A complete line with its newline; settings and data hashes checked before resuming |
| Smoke check first | The comparison does not start if it fails |

**Two small deviations.** The `metrics` extra lists `numpy` instead of `pandas`, because the standard library parses all
18 data files identically. The BERTScore comparison logic is in the package (`bertscore_check.py`), so that it can be tested.

## 3. Splits

| | Rows |
| --- | ---: |
| Original training / historical test | 8,896 / 2,224 |
| Excluded: related to a test paper | 13 |
| Validation (target 890, shortfall 0) | 890 |
| Validation references of at most 30 words | 784 |
| Excluded: reference over 30 words, training only | 1,102 |
| **Final training** | **6,891** |
| **Test, unchanged** (1,957 with at most 30 words) | **2,224** |

All counts equal the review's independent reconstruction on the first run. The 13 excluded papers, their test partners and
similarities match the review's table. Sources match the hashes recorded there.

| File in `scisum/splits/` | SHA-256 |
| --- | --- |
| `train.txt` | `ed86401eb7b292292ba24a5209e2df868c96129cd10c039cb07af913e45dc5c4` |
| `validation.txt` | `fa55a394ddba49c9b2d3c299ba21481d8713300bcc0d323f8c57fd956cd43368` |
| `test.txt` | `10090278a208bab1358cceedda7c0bf64e88546fb6788c37ab48df1ce12b29ae` |
| `excluded.csv` | `611e593a3d71f835def467cd3fb0a7cdfcd368ac6c867ef93abca8500b48c31e` |
| `manifest.json` | `ab056e74ad74cd9451e4ab5a419da32076d6abc43c524742780a0bde4ce5a187` |

Hashes are of LF content. Git may check the files out with CRLF; the loader and `--verify` handle that.

## 4. Evaluation and restart behaviour

- **Zero only by rule:** an empty prediction, or for BERTScore one without tokens. Missing predictions, blank references,
  unknown or repeated IDs, library errors and non-finite scores raise an error with the record IDs.
- **Empty subset:** 0 papers and no scores, never a score of 0.
- **Reports:** all papers and papers with references of at most 30 words, at full precision. Format compliance is separate.
  Factual consistency is "not assessed". There is no combined score.
- **Restart:** an unterminated last line is removed and redone. A damaged complete line, an unknown or repeated ID, or different
  settings stop with an error and leave the file unchanged.
- **One writer:** an operating-system lock, released when the process dies.
- **Not claimed:** protection against power loss. Batches are flushed, not forced to disk.

## 5. Legacy BERTScore zeros

Confirmed across all 16 result files: 1,846 non-empty evaluations with precision, recall and F1 of 0, on 1,169 distinct papers.

| Model | Standard | CoT | DSP |
| --- | ---: | ---: | ---: |
| Qwen2.5-0.5B-Instruct | 86 | 44 | 97 |
| Qwen3-0.6B | 18 | 39 | 13 |
| Qwen3-1.7B | 5 | 1 | 1 |
| Qwen3-4B | 440 | 254 | 618 |
| DeepSeek-R1-Distill-Qwen-14B | 57 | 104 | 69 |

With the real SciBERT tokenizer, exactly the 440 Qwen3-4B standard rows over 512 tokens have these zeros, and 1,784 rows are
within the limit. None of the 1,846 outputs passes the format check. The stored files are unchanged.

## 6. Verification

Windows 10. The two clean environments were built from the hashed locks. They tested LF clones of `HEAD` with the new files copied in
and the package installed non-editable.

| Check | Python 3.11.1 | Python 3.13.18 |
| --- | --- | --- |
| Hashed install, `pip check` | Passed | Passed |
| Import comes from `site-packages` | Yes | Yes |
| Ruff lint and format | Passed | Passed |
| Unit tests | 311 passed (17 + 294) | 311 passed (17 + 294) |
| `make_splits.py --verify` | Identical | Identical |
| `test_historical_scores.py` | 4 passed | 4 passed |

The unit tests include split regeneration from the real CSV files, shuffled source rows, a file cut at every byte of its last
record, and a killed writer process.

- **ROUGE and BLEU:** all 6,672 Qwen2.5-1.5B evaluations. ROUGE equals the stored values exactly after historical rounding; BLEU
  agrees within 1e-12. Corpus BLEU equals the review's figures: 0.039423, 0.041131 and 0.039498.
- **Real tokenizer, no model** (Transformers 5.24.1, throwaway environment): the original overflow was reproduced; 509, 510,
  511 and 600 words gave 511, 512, 513 and 602 tokens; `bert-score`'s own encoding function kept at most 512 from the left.
- **Protected files:** SHA-256 of the research code, `dataset/`, `results/`, Phase 0 scripts, configuration, locks and reports
  (with the six older run directories) and the review document are the same before and after. Phase 1 source files are unchanged.

Commands, from `scisum/`, with `PYTHONPATH` and `PYTHONSTARTUP` cleared:

```text
python -m pip install --require-hashes -r requirements/build.lock
python -m pip install --require-hashes --no-build-isolation -r requirements/dev.lock
python -m pip install --no-deps --no-build-isolation .
python -m pip check
ruff check .
ruff format --check .
python scripts/make_splits.py --verify
python -m pytest -q -p no:cacheprovider tests/unit/test_splits.py
python -m pytest -q -p no:cacheprovider tests/unit --ignore tests/unit/test_splits.py
python -m pytest -q -p no:cacheprovider tests/integration/test_historical_scores.py
```

**Not run:** the Phase 0 integration tests and full baseline, because their code, inputs and locks did not change.

## 7. Extended metrics study

[`EVALUATION_METRICS_EXTENSION_STUDY.md`](EVALUATION_METRICS_EXTENSION_STUDY.md) is a required document of this phase, separate from the
harness criteria. It is based on configurations, source code and real tokenizers. No weights were downloaded.

- Only 1.9% of the stored non-empty predictions exceed 512 tokens, and none of those meets the output format. A longer
  context would change little for this product.
- Longformer-base and ModernBERT-base look compatible with `bert-score`; only Longformer has a published layer choice.
- Similarity to the source abstract is the most useful addition to test, but it cannot detect factual errors reliably.
- Adoption needs human ratings on Phase 3 validation outputs. The criteria are fixed in the study.

## 8. Limitations and technical debt

- **BERTScore wrapper:** tested with a fake scorer and the real tokenizer. The real model may still show problems.
- **Related papers** are found by shared wording. A rewritten or translated resubmission can cross splits (P2-2). The review names one
  plausible pair just below the threshold.
- **Prediction store:** the lock's Linux branch is untested until CI runs, and Google Drive is not verified (P2-1).
- **Restart test on Colab:** interruption was simulated locally, not by a real Colab disconnect.
- **R4** stays deferred; the new importer has its own check. R3, R5, P1-1 and P1-2 are unchanged.
- `CLAUDE.md` still describes Phase 2 as the next planned phase. It was outside this authorization.

## 9. Pending acceptance checks

1. **GitHub Actions** on Python 3.11 and 3.13 (Linux), after an approved push. The trigger now includes `scisum-phase-*`.
2. **Colab,** with the approved commit: smoke check; nine Qwen2.5-1.5B means within 0.001; 1,784 in-limit Qwen3-4B rows compared, 440
   stored zeros confirmed, new clipped scores reported. The report records versions, device, dtype, revision, hashes and commit.

If a mean misses the tolerance, follow section C of the plan. The tolerance is not widened.

## 10. Changed files and Git status

- **Modified:** `.github/workflows/ci.yml`, `docs/PROGRESS.md`, `scisum/README.md`, `scisum/pyproject.toml`,
  `scisum/requirements/dev.lock` (adds `rouge-score` and its dependencies; no shared version changed).
- **New in `scisum/src/scisum/`:** `data/` (`__init__`, `records`, `splits`) and `evaluation/` (`__init__`, `metrics`, `bertscore`,
  `bertscore_check`, `historical`, `predictions`, `report`).
- **New elsewhere in `scisum/`:** `scripts/make_splits.py`, `scripts/verify_bertscore.py`, `notebooks/phase2_bertscore.ipynb`,
  `splits/` (5 files), `tests/integration/test_historical_scores.py`, and in `tests/unit/` `fakes.py` and 8 test files.
- **New in `docs/`:** this report, `EXTERNAL_TEST_SET.md`, `EVALUATION_METRICS_EXTENSION_STUDY.md`. `PHASE_2_PLAN.md` was untracked before
  and is updated. `PHASE_2_PLAN_REVIEW.md` is untracked and unchanged.

Branch `scisum-phase-2-data-evaluation`, `HEAD` still `87982e9106352e1bcb51c82e174f5bd57cd3be5b`, index empty. The six older Phase 0 run
directories remain untracked: stage files by name.
