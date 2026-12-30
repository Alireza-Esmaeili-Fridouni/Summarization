# Phase 2 plan: Data Splits and Evaluation Harness

Prepared 2026-12-28. **Status: approved by the project owner on 2026-12-28 for local implementation**,
with the clarifications of [`PHASE_2_PLAN_REVIEW.md`](PHASE_2_PLAN_REVIEW.md) (CONDITIONAL GO), which
are worked into this text and listed next. Results: [`PHASE_2_IMPLEMENTATION_REPORT.md`](PHASE_2_IMPLEMENTATION_REPORT.md).
Branch: `scisum-phase-2-data-evaluation`, from `scisum` at `87982e9`.
Parent plan: `docs/SCISUM_MVP_PLAN_V2.md`. Paths are relative to `scisum/` unless they start with `docs/` or `.github/`.

## Approved clarifications

1. **Split counts are results, not targets.** The exact rule gives 13 overlap exclusions, 784 short
   validation references, 1,102 long references removed and 6,891 training rows. The first version of
   this plan said 12, 778, 1,096 and 6,898, from a prototype that is no longer available.
2. **BERTScore parity covers valid historical rows only.** The 440 over-long Qwen3-4B rows are
   checked as stored zeros. Their new, clipped scores are reported separately as prefix-based.
3. **The model snapshot is resolved first**, because `BERTScorer` 0.3.13 has no revision argument.
   512 tokens includes the two special tokens.
4. **A prediction is committed once its JSON line, newline included, is in the file.** One writer per run.
5. **Historical files are imported strictly:** columns, headers, IDs, references and finite values.
6. **External set:** 500 and 100 papers describe precision, not statistical power.
7. **Added scope:** a study of longer-context BERTScore and embedding similarity (section G). It is a
   required document, separate from the acceptance criteria of the harness.

## Scope and objectives

Give Phases 3, 6 and 7 fixed data splits and one trusted way to score predictions:

1. Deterministic training and validation splits, with the historical test set intact.
2. Reusable ROUGE, BLEU and BERTScore code that fails loudly.
3. A prediction store that survives restarts.
4. BERTScore checked against the historical values on Colab.
5. A written design for an independent external test set.

Not in this phase: model loading, inference, training, collecting external data, or changes to `dataset/`, `results/` or the Phase 0 scorer.

## Findings from the inspection

These come from read-only checks and throwaway prototypes outside the repository.

**Data**

- Train has 8,896 rows and test has 2,224. All URLs are OpenReview forum links with unique IDs, and no field is blank.
- Exact comparison finds no shared URL, title or abstract between train and test. **Normalized comparison finds one shared title** (a resubmitted paper).
- **Some papers were resubmitted with edited text.** 13 train/test pairs share at least 20% of their abstract 5-word sequences (Jaccard similarity), and their titles suggest the same or closely related work. Four of them share over 50%.
- Seven normalized titles occur twice inside train, so a plain random split could put one paper on both sides.
- 1,210 train and 267 test references exceed 30 words, as recorded in V2. References run from 15 to 40 words.

**Metrics**

- `evaluation.py` hides BERTScore errors behind a bare `except` that returns zeros. **1,846 non-empty predictions in five result files have a stored BERTScore of 0.** In every case the text exceeds SciBERT's 512-token limit, and no longer text escaped a zero.
- Those files are Qwen2.5-0.5B, Qwen3-0.6B, Qwen3-1.7B, Qwen3-4B and DeepSeek-R1-14B. Qwen3-4B is worst: 618 of 2,224 DSP rows. Their stored BERTScore means are too low. None is in `result_summary.csv`.
- **`bert-score` 0.3.13, the latest release, does not work unchanged on Colab.** With Colab's Transformers 5.24.1, SciBERT's tokenizer raises `OverflowError` on ordinary text because it declares no length limit. Empty text also raises.
- ROUGE from `rouge-score` directly, and a 15-line BLEU, matched all 4,448 stored rows tried (Qwen2.5-1.5B, standard and CoT). The `evaluate` wrapper is not needed.
- Sentence BLEU is exactly 0 for 84% of those rows, so its mean says little.

**Access:** OpenReview's API still returned 403 `ChallengeRequiredError` on 2026-12-28.

## A. Reproducible data splits

- **Record ID:** `openreview:<forum id>`, case-sensitive, taken from the URL. Row numbers are never used as IDs.
- **Related papers:** rows are grouped when normalized titles match, or when abstracts share at least 20% of their 5-word sequences. Normalization is Unicode NFKC, lower case, `[^\w\s]+` replaced by a space, and spaces collapsed. It is used for comparison only; the text is never changed. The threshold is inclusive, and sequences are compared as sets. Groups are connected components over all source rows, built before any split or length filter.
- **Order of steps:**
  1. Set aside train rows grouped with a test row. They go to neither training nor validation. The test set is not touched.
  2. Order the remaining groups by SHA-256 of the UTF-8 bytes of `42:<smallest full record ID in the group>`, then by that ID.
  3. Take whole groups until validation has 890 rows (10% of 8,896, rounded up), skipping any group that would overshoot. If 890 cannot be reached, validation stays smaller and the manifest records the shortfall. A group is never divided.
  4. The rest is training, minus references over 30 words.
- **Expected result, from the review:** 13 rows set aside, 890 validation (784 with references of at most 30 words), 1,102 long references removed, 6,891 training, 2,224 test. The generator does not contain these numbers.
- **Why hashing instead of scikit-learn:** the result does not depend on a library version or row order, and needs no new dependency. Seed 42 is part of the hash.
- **Files in `splits/`:** `train.txt`, `validation.txt`, `test.txt` (one ID per line, ascending), `excluded.csv` (ID, reason, matching test ID, evidence) and `manifest.json`.
- **Manifest:** schema and split version, seed, rules, threshold, counts, every link between related papers, and SHA-256 of each source CSV and generated file. Hashes use LF line endings, because Git checks files out as CRLF here.
- **Checks when loading:** a wrong hash, missing ID or duplicate ID raises an error. A verify command regenerates the split and compares it byte for byte.
- **Limit:** a heavily rewritten resubmission can still slip through. The 20% threshold is a judgement, and the manifest records it.

## B. Evaluation harness

**Metrics**

- **ROUGE-1 and ROUGE-L:** F1 from `rouge-score`, no stemming, averaged over papers.
- **BLEU:** the historical definition (13a tokenizer, up to 4-grams, no smoothing), kept as a per-paper mean for comparison. Corpus BLEU is added as the more meaningful figure.
- **BERTScore P, R, F1:** `allenai/scibert_scivocab_uncased` at revision `24f92d32`, layer 8, no IDF weighting, no baseline rescaling, as in the research code.
- Scores are stored at full precision. Rounding to 3 decimals happens only when comparing with historical values.

**Errors and edge cases**

- An empty prediction scores 0 by definition and is counted in the report. For BERTScore, so does a nonblank prediction without any token (for example only control characters), counted separately. There is no other automatic zero.
- An empty subset reports 0 papers and no scores, not a score of 0.
- Any metric exception, non-finite value, missing prediction, or unknown or duplicate ID stops the run and names the record.
- For BERTScore only, both texts are cut on the right at 512 tokens, special tokens included. Original lengths and clipped counts are recorded, and clipped results are labelled prefix-based.
- If a batch fails, its rows are scored once one by one, only to name the bad records. The run still stops.

**Reports**

- Every metric is given for all rows and for rows whose reference has at most 30 words, with row counts.
- Format compliance uses the existing `validate_summary` and sits in its own section.
- **Factual consistency is not inferred from similarity.** The report marks it "not assessed" until the Phase 7 human rating. No combined score is produced.

**Prediction store**

- One JSONL file per run, one line per record ID, flushed to disk after each batch, beside a `run.json` with the settings and data hashes.
- A restart skips finished IDs. It refuses to continue if the settings or data hashes differ.
- `run.json` is published atomically before the first prediction. An operating-system lock allows one writer.
- An unterminated last line, as left by a crash, is dropped and redone. Damage anywhere else is an error, and the file is left as it is.
- Batches are flushed, not forced to disk, so protection against power loss is not claimed.
- The store accepts any function that produces text. Tests use a fake one, so no model code is added.

## C. BERTScore verification

- **Main check:** Qwen2.5-1.5B-Instruct, three prompts, P, R and F1. All nine means, with the historical rounding per row, must be within 0.001 of `result_summary.csv`. Unrounded means are reported separately. This file has no empty or over-long outputs. Per-row differences are reported too.
- **Second check:** Qwen3-4B, standard prompt. The 1,784 rows within the limit must match their stored values. The 440 over-long rows must be exactly the stored zeros; their new clipped scores are reported apart and are not compared with the zeros.
- **First:** a smoke check with the real model (layer, 512-token boundary, empty text, repeatability). The comparison does not start if it fails.
- **Fix for Colab:** set the tokenizer limit to 512 after loading, and never send it empty text. The tokenizer failure was reproduced locally; the full fix with the model has not been run.
- **If a mean misses 0.001:** compare per-row differences, then rerun once in a separate Colab environment with a Transformers 4 release. Record the cause; do not widen the tolerance.
- **Local (no push needed):** all logic with a fake scorer, tokenizer limit handling, comparison and report code.
- **Colab (needs a separately approved pushed commit):** the real SciBERT run. A thin notebook installs that commit, runs one package command and offers the report for download. The repository already holds the data, so no Drive, token or secret is needed.
- **Recorded:** commit, model revision, package versions, GPU, data hashes, per-row scores and summary.

## D. Independent external test set (design only)

- **Preferred source:** ICLR papers from 2025 onwards with a TL;DR, through official OpenReview access.
- **Size:** 500 papers, sampled by the same seeded hash. Using the spread between two stored models, the 95% interval of a ROUGE-L difference would be about ±0.009 wide; 100 papers gives about ±0.020. This is precision, not power.
- **Reference authorship:** the TL;DR as submitted by the authors, unedited. Machine-generated TL;DRs, such as Semantic Scholar's, are not accepted.
- **Overlap checks:** ID, normalized title and abstract similarity against all 11,120 existing papers, with matches removed. Possible exposure during model pretraining cannot be ruled out and is stated.
- **Licensing:** I could not read OpenReview's terms (the page needs JavaScript), so they must be checked before collection. Until then, keep the text private and commit only IDs and hashes.
- **Freezing:** a versioned manifest with IDs, hashes, source, date and rules. Any change creates a new version; old ones stay.
- **Usage rule:** never used to choose a model, prompt or hyperparameter. It is scored only after the Phase 7 configurations are frozen, and each use is logged.
- **Fallback if access stays blocked:** 100 recent arXiv papers across several fields. arXiv's API terms place titles and abstracts under CC0 and allow one request every three seconds.
- **Fallback references:** written by you from title and abstract, at most 30 words, before seeing any model output. Results are reported as a small, single-annotator set and never pooled with the TL;DR set.
- The challenge page will not be bypassed. **Decision point:** the start of Phase 7.

## E. Dependencies, tests and CI

- **Frozen:** `local.lock`, `build.lock`, the `eval` extra and all Phase 0 reports.
- **New extras:** `metrics` (`numpy`, `rouge-score`; pandas proved unnecessary) and `bertscore` (`bert-score==0.3.13`). The core package still needs only pydantic; metric libraries load when used.
- **`dev.lock`:** regenerated with `rouge-score`, constrained by `local.lock` so shared versions stay the same. CI's install step gains `--no-build-isolation`, because `rouge-score` is built from source.
- **Torch stays out of local and CI installs.** Colab keeps its own torch and Transformers, and the run records their versions.
- **Offline unit tests:** ID parsing, normalization, grouping, split determinism under shuffled rows, overlap checks, committed manifests against the real CSVs, metric values, error paths, subset reporting, and store restart, mismatch and damaged-line cases.
- **Integration test (local):** the new ROUGE and BLEU against all 2,224 stored rows of one file.
- **CI trigger:** add `scisum-phase-*` to the push branches. Python 3.11 and 3.13 stay; Colab's Python version is rechecked before the Colab run.
- **Ready is not executed:** the workflow can be checked locally, but counts as passing only after an approved push and a green run on GitHub.

## F. Technical debt

- **R4 (a missing stored column silently drops a comparison):** stays deferred. New files will not go through the Phase 0 scorer, and the new harness requires every expected column and ID. A test covers this.
- **The Phase 0 scorer needs no change,** so its canonical run and hashes stay valid. Changing it would require a new canonical run and new approved hashes, for no gain here.
- **P1-1 (sentence rule):** still Phase 3. R3, R5 and P1-2 are unaffected.
- **New entry:** the 1,846 false BERTScore zeros go in the Phase 2 report and `docs/PROGRESS.md`. The stored files are not corrected.

## G. Extended metrics study (added scope)

- **Document:** [`EVALUATION_METRICS_EXTENSION_STUDY.md`](EVALUATION_METRICS_EXTENSION_STUDY.md). It covers
  BERTScore encoders with at least 1,024 tokens, embedding similarity, an experiment design and a human rating protocol.
- **Limits:** no model weights, no full-model runs, no new metric adopted. SciBERT stays the baseline.
- **Acceptance:** the document exists. Showing that a new metric is better is not a Phase 2 criterion.

## Architecture and file changes

- `src/scisum/data/`: `records.py` (IDs, loading, hashes), `splits.py` (grouping, generation, checks).
- `src/scisum/evaluation/`: `metrics.py` (ROUGE, BLEU), `bertscore.py`, `historical.py` (strict import), `predictions.py` (store), `report.py` (subsets, format), `bertscore_check.py` (comparison with stored values).
- `scripts/make_splits.py` (generate or verify) and `scripts/verify_bertscore.py`: thin commands. New scripts are linted; the Phase 0 ones stay excluded by name.
- `notebooks/phase2_bertscore.ipynb`: the Colab entry point.
- `splits/` and `reports/phase2/`: generated files.
- `docs/EXTERNAL_TEST_SET.md`: section D as a standalone design.
- Edited: `pyproject.toml`, `requirements/dev.lock`, `README.md`, `.github/workflows/ci.yml`, `docs/PROGRESS.md`.

## Implementation sequence

1. Records and splits, with tests; generate and verify `splits/`.
2. ROUGE and BLEU, checked against stored values.
3. Prediction store and reports.
4. BERTScore wrapper, verification command and notebook, tested with a fake scorer.
5. Extras, `dev.lock`, CI trigger, README and the external-set document. Run the CI commands locally on 3.11 and 3.13.
6. **Stop for your review**, then an approved commit and push of the phase branch; check CI.
7. Colab run; add its report; one independent review; your decision on merging into `scisum`.

## Alternatives considered

- **Plain random split:** simpler, but can separate copies of the same paper.
- **Removing overlapping rows from test:** would break comparison with the historical results.
- **Reusing the Phase 0 metric loader:** would tie the package to downloaded code and a frozen script.
- **Writing our own BERTScore:** avoids the compatibility fix, but is harder to trust than the standard package.

## Material risks

- **BERTScore may differ slightly** with newer torch, Transformers or GPU. Section C sets out the diagnosis.
- **Colab versions may change before the run.** Versions are recorded, and the tokenizer limit is set explicitly.
- **Over-long outputs now get a real score,** so new BERTScore means are not comparable with the five affected historical files. Reports say so.
- **OpenReview may stay blocked.** The arXiv fallback is smaller and less precise.

## Acceptance criteria

Before the push:

- [x] Splits regenerate byte for byte, on 3.11 and 3.13.
- [x] No shared ID, normalized title or normalized abstract across training, validation and test, and no pair above the similarity threshold.
- [x] Test has all 2,224 rows; validation keeps its long references; training has none over 30 words.
- [x] ROUGE and BLEU match the stored values for one full result file.
- [x] Metric failures raise, and an interrupted run resumes without repeating or losing records.
- [x] Unit tests and lint pass locally; research files and Phase 0 artifacts are unchanged.
- [x] The external test set design is written.
- [x] The extended metrics study is written (required document, not a harness criterion).

After an approved push:

- [ ] CI passes on 3.11 and 3.13 for the phase branch.
- [ ] The nine BERTScore means match within 0.001 on Colab, or the difference is explained.

Minor issues go to the technical-debt list instead of holding the phase open.

## Approved decisions

1. Set aside the train rows that overlap with test (13 under the reviewed rule), using the 20% similarity rule.
2. Hash-based selection with seed 42 and 890 validation rows.
3. Truncate BERTScore input at 512 tokens and report the count, instead of scoring 0.
4. Keep historical sentence BLEU and add corpus BLEU.
5. Leave the Phase 0 scorer unchanged and R4 deferred.
6. External set: 500 ICLR papers from 2025 onwards, or 100 arXiv papers with references written by you.
7. The `metrics` and `bertscore` extras, the `dev.lock` update and the CI trigger.

Approving this plan covers local implementation only. Commit, push, the Colab run and the merge each need your approval.
