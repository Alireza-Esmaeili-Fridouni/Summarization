# SciSum Phase 2 independent plan review

**2026-12-28 · CONDITIONAL GO**

## 1. Executive summary

The plan is suitable for owner-approved local implementation with three clarifications. Freeze the exact split algorithm and accept the counts it produces. Make historical BERTScore parity a check on valid historical rows, and give truncated outputs a separate, correctly computed score. Define when a JSONL prediction is committed so an interrupted run can resume safely.

The review reproduced the 13 similar train/test pairs, the single shared normalized title, and the seven duplicated normalized training titles. The 13 pairs involve **13 distinct training rows**. With the plan's prefixed record IDs in the hash, the reconstruction yields **890 validation rows, 784 short validation references, 1,102 long training exclusions and 6,891 final training rows**. These differences affect which papers downstream phases will use, even though the dataset sizes change only slightly.

The historical audit confirmed **1,846 non-empty all-zero BERTScore evaluations across 1,169 distinct papers**. Every one exceeded SciBERT's 512-position limit with the audited tokenizer, and every over-limit prediction had an all-zero triplet. A tokenizer-only test independently reproduced both reported compatibility failures. Full-model loading, scoring and historical parity remain pending an approved Colab run.

## 2. Repository state and scope

**Independently verified.** The current branch is `scisum-phase-2-data-evaluation`. `HEAD`, local `scisum` and the local tracking ref `origin/scisum` all resolve to `87982e9106352e1bcb51c82e174f5bd57cd3be5b`. At entry the index and tracked worktree had no changes. The only visible untracked paths were `docs/PHASE_2_PLAN.md` and the two files in each of the six pre-existing Phase 0 run directories. The plan was present and Phase 2 implementation was absent.

The 47 protected historical paths match the research base `6f88710` under Git's line-ending rules. The committed Phase 0 scripts, config, build/runtime locks and reports match `d38d700`. Only `CLAUDE.md` and `docs/PROGRESS.md` differ between the Phase 1 implementation commit `fad3e28` and `HEAD`. Both canonical run files match the raw SHA-256 values recorded in `latest.json`. Raw hashes and modification timestamps for the 12 files in the six untracked run directories, and all 21 files in `dataset/` and `results/`, matched at entry and exit. Git has no earlier version of the untracked run files, so the check establishes preservation during this review. Their directory names match the Phase 1 inventory. [Phase 1 review](PHASE_1_CODE_REVIEW.md)

I used `CLAUDE.md`, the handoff, the approved V2 plan, progress, the Phase 2 proposal and the Phase 1 review, with the relevant Phase 0 plan, remediation and signoff records. The review applied the dedicated-branch policy and the project's materiality threshold for blockers. Closed phases were checked for preservation only. [Project instructions](../CLAUDE.md) · [Approved V2 plan](SCISUM_MVP_PLAN_V2.md) · [Progress and technical debt](PROGRESS.md) · [Phase 2 proposal](PHASE_2_PLAN.md) · [Phase 0 signoff](PHASE_0_FINAL_SIGNOFF_REVIEW.md)

## 3. Independent verification commands and results

Git ran read-only with a command-scoped safe directory because the checkout owner and sandbox account differ. Scratch scripts and lightweight tokenizer files lived under `%TEMP%\scisum-phase2-independent`. The experiments ran with the existing Python 3.11.1 interpreter and `-B` to avoid writing bytecode into the checkout.

```powershell
$env:GIT_OPTIONAL_LOCKS = '0'
$root = (Get-Location).Path.Replace('\', '/')
git -c "safe.directory=$root" status --short --branch --untracked-files=all
git -c "safe.directory=$root" rev-parse HEAD scisum origin/scisum
git -c "safe.directory=$root" diff --exit-code HEAD
git -c "safe.directory=$root" diff --cached --exit-code
git -c "safe.directory=$root" diff --check HEAD
git -c "safe.directory=$root" diff --name-status 6f88710 HEAD -- . ':!.gitignore' ':!docs' ':!CLAUDE.md' ':!scisum' ':!.github'
git -c "safe.directory=$root" diff --name-status d38d700 HEAD -- scisum/reports/phase0 scisum/configs scisum/scripts scisum/requirements/local.lock scisum/requirements/build.lock scisum/requirements/build.in
git -c "safe.directory=$root" diff --name-status fad3e28 HEAD

$scratch = Join-Path $env:TEMP 'scisum-phase2-independent'
$python = 'scisum/.venv/Scripts/python.exe'
& $python -B (Join-Path $scratch 'splits.py')
& $python -B (Join-Path $scratch 'variants.py')
& $python -B (Join-Path $scratch 'history.py')
& $python -B (Join-Path $scratch 'bleu_oracle.py')
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HOME = Join-Path $scratch 'hf'
& $python -B (Join-Path $scratch 'token_probe.py')
```

| Check | Method and observed result |
| --- | --- |
| Git and preservation | Protected diffs empty and index unchanged. `Get-FileHash -Algorithm SHA256` and UTC timestamps matched the entry snapshots. The canonical pointer resolves to `20261227T235554556361Z-8e37` and both raw digests match. |
| `splits.py`, `variants.py` | Parsed both original CSVs, indexed unique abstract 5-grams, found exact candidate intersections, built connected components and ranked them. A shuffled input scan gave identical ordered output. Normalization and hash variants explain the sensitivity described below. |
| `history.py` | Audited stored scores and keyed all 16 result files to the historical test URLs and references. In a separate fixture, executed the two original BERTScore methods extracted by AST with a fake scorer. One injected exception yielded one zero triplet and later rows still scored. |
| `bleu_oracle.py` | Used `rouge-score` 0.1.2 and a scratch clipped-count BLEU implementation with the Phase 0 cached 13a tokenizer. All 6,672 prompt-specific Qwen2.5-1.5B evaluations matched stored rounded ROUGE-1/L and stored BLEU within `1e-14`. Corpus BLEU matched the cached NMT BLEU implementation. |
| `token_probe.py` | Retrieved only SciBERT config and vocabulary and small library wheels. With Transformers 5.24.1 and Tokenizers 0.23.3, executed the released `bert-score` 0.3.13 `sent_encode` function extracted by AST, and audited 106,752 prediction lengths without truncation. An independent `BertWordPieceTokenizer` from the same vocab agreed on every prediction's token IDs. |

LF-normalized source SHA-256 values were `de0f34239f5b212eeaaacbdcb12b3d38231dc23dc171711238a6adf069e57657` for training and `299ed5723f6f7c81ccbdb971feece8eedb0ecee9695f25ffdf93c18e08aed072` for test. No phase implementation, model weights, GPU execution, notebook execution, external paper collection or Git history changes were part of the review.

## 4. Data leakage findings

**Independently verified.** The original splits contain 8,896 and 2,224 rows. All fields are nonblank. All URLs are HTTPS OpenReview `/forum` URLs with a single case-sensitive ID, unique across the full dataset. Exact train/test intersections for URL, title and abstract are each zero. The normalized intersections are respectively **0, 1 and 0**, using the parsed forum ID for URLs. The shared title is `optimization variance exploring generalization properties of dnns` (`sZttLyMsfzb` in train and `ZAfeFYKUek5` in test). Their abstract Jaccard is 0.45455. This is strong evidence of related work, with the resubmission history inferred from the text and IDs.

The seven normalized training titles that occur twice are *Advantage Weighted Regression: Simple and Scalable Off-Policy Reinforcement Learning*, *A Probabilistic Framework for Modular Continual Learning*, *Knowledge Driven Active Learning*, *Optimal Transport Maps for Distribution Preserving Operations on Latent Spaces of Generative Models*, *How to Fine-Tune Vision Models with SGD*, *Efficient Exploration through Bayesian Deep Q-Networks*, and *When Does Bias Transfer in Transfer Learning?*

I used NFKC, Unicode lowercasing, `re.sub(r'[^\w\s]+', ' ', text)` and whitespace splitting. Under that interpretation, there are **26 train/train, 13 train/test and 1 test/test** abstract pairs at Jaccard ≥0.20. Four train/test pairs exceed 0.50. The 13 cross-split pairs range from 0.21525 to 0.94924 and have distinct training IDs. The shared title is already among the 13. The union of title and abstract edges creates 44 two-record components, with no component larger than two and zero extra exclusions by transitivity. The test/test pair at 0.30047 stays in the historical benchmark.

For prototype reconciliation, these are the matched forum IDs from the reconstructed rule. The first column gives the training rows to exclude.

| Training forum ID | Historical test forum ID | Abstract Jaccard |
| --- | --- | ---: |
| `0Su7gvitc1H` | `aJORhCrlYqu` | 0.94924 |
| `zoTUH3Fjup` | `YH3tFtwuzb` | 0.87234 |
| `PwoplYNsBI` | `OmGZ7ymnSno` | 0.67811 |
| `Y2ShteTrnX2` | `0y0yOpI4wx` | 0.64906 |
| `sZttLyMsfzb` | `ZAfeFYKUek5` | 0.45455 |
| `H1lDSCEYPH` | `rygZJ2RcF7` | 0.40571 |
| `p14iRzavpt` | `FILleBqk31S` | 0.35034 |
| `dmCL033_YwO` | `qOcf6HgSmRH` | 0.33824 |
| `dlQIh4mUtQ8` | `gULyf2IVll0` | 0.31418 |
| `j97zf-nLhC` | `nYOlSqq9nv2` | 0.28700 |
| `flg9EB6ikY` | `oWbTcqr8g7` | 0.25182 |
| `78SlGFxtlM` | `tk1eA4lvVRC` | 0.22714 |
| `DiG14qg4ok` | `jU_Q6UWBa2` | 0.21525 |

**Assessment.** Exact and lexical matching is defensible for a dataset of this scale. It captures reused passages and several clearly related papers under changed titles. A 20% match is evidence for grouping, with a possible false positive when related papers share descriptions or boilerplate. The cost here is small, and a short review of borderline groups is enough. False negatives are plausible and observable. The titles of `PVB_t0HCMVC` and `Utc4Yd1RD_s` suggest related adversarial-perturbation work at 0.19253, below the cutoff. At 0.18 the number of train/test matches increases to 15 and at 0.25 it drops to 11. Paraphrased abstracts, translations, and major revisions can escape any such rule. Keep 0.20, use the inclusive comparison `5 × intersection >= union` for nonempty shingle unions, and document the limitation. Embeddings and a broader near-duplicate project can be deferred.

Form connected components on all source rows before assignment and before target-length filtering. This keeps indirect copies together even where the endpoints share little text. With the reconstructed rule there are zero ID, title, abstract or qualifying similarity edges between any two of the final train, validation and test splits. With a future dataset, unusually large components can merit a quick review because chaining may connect distinct work. The one within-test pair is a mild dependence limitation rather than cross-split leakage.

## 5. Split design and counts

| Quantity | Proposed prototype | Prefixed IDs as written | Bare forum ID sensitivity check |
| --- | ---: | ---: | ---: |
| Original training rows | 8,896 | 8,896 | 8,896 |
| Historical test rows retained | 2,224 | 2,224 | 2,224 |
| Overlapping training rows excluded | 12 | **13** | **13** |
| Validation rows | 890 | 890 | 890 |
| Validation references ≤30 words | 778 | **784** | 778 |
| Long training references excluded after splitting | 1,096 | **1,102** | 1,096 |
| Final training rows | 6,898 | **6,891** | 6,897 |

**Independently verified reconstruction.** I sorted groups by SHA-256 of UTF-8 `42:<lexicographically smallest full record ID>`, using ascending IDs inside each selected group. Whole groups filled the 890-row target. Bare forum IDs reproduce two reported post-split counts exactly, suggesting a possible difference in the prototype's hash input. The original prototype is unavailable, so its exact choices remain unverified. Substituting Unicode alphanumeric, ASCII-alphanumeric, or punctuation-deletion normalization in the reconstruction still excluded 13. Another variant that replaced Unicode punctuation while retaining other symbols excluded 14. The evidence supports stating the rule explicitly and freezing its output. It does not support tuning it to reach 12.

Case-sensitive IDs, seed 42, grouping, sorted traversal and an LF-normalized manifest are proportionate. Define the URL parser, normalization, ID and digest ordering, the byte sequence fed to SHA-256, canonical serialization and the behavior if whole groups cannot reach 890. Include a rule or schema version, all source and generated artifact digests, including `excluded.csv`, and a reason and evidence link for overlap exclusions. Validate expected ID membership, source partition, disjointness and coverage before training or evaluation. Keep a shuffled-input test and a byte-for-byte regeneration check on 3.11 and 3.13. Source CSV hashes may change when their rows are reordered even though split membership and ordered ID lists stay the same.

**Independently verified length distribution.** References span 15–40 whitespace-delimited words. There are 1,210 long training-source references, of which two were removed with the overlap groups. The reconstructed validation set retains 106 long references. Test retains all 267 long references and has 1,957 references of at most 30 words. The source files stayed unchanged. Phase 1's `count_words` already uses whitespace splitting. Filtering training targets after splitting supports the product limit while preserving evaluation coverage. Report full-set scores and the reference-length subset on the same IDs for every model. Longer references can penalize concise outputs. The subset is a complementary view and full-output format compliance remains a separate product measure. Keep factual consistency pending the planned human rating. [Phase 1 validator](../scisum/src/scisum/summarization/validation.py)

## 6. Historical BERTScore behavior

**Independently verified.** `Evaluator.bert_score` returns a zero triplet on a falsy prediction or any exception within the per-prediction `try`, including the scorer call and `.item()`/rounding. It calls `score` with singleton candidate and reference lists. `bert_score_eval` applies it to each DataFrame row for one prompt column. Generation batching in `main.py` is outside this handler. Scorer initialization is outside it as well. In the injected-failure probe, the surrounding two valid rows each kept `(0.612, 0.712, 0.652)` and both the failed row and the empty row returned `(0, 0, 0)`. [Historical evaluator](../evaluation.py#L31) · [Historical entry point](../main.py#L14)

| Result file model | Standard | CoT | DSP | Non-empty zero triplets | Distinct affected papers within model |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-0.5B-Instruct | 86 | 44 | 97 | 227 | 214 |
| Qwen3-0.6B | 18 | 39 | 13 | 70 | 70 |
| Qwen3-1.7B | 5 | 1 | 1 | 7 | 7 |
| Qwen3-4B | 440 | 254 | 618 | 1,312 | 965 |
| DeepSeek-R1-Distill-Qwen-14B | 57 | 104 | 69 | 230 | 211 |
| **Total** | **606** | **442** | **798** | **1,846** | **1,169 across files** |

The unit is one **model × paper × prompt** evaluation with nonblank generated text and P/R/F1 all zero. There are 1,467 affected model–paper rows before deduplicating papers across files. The largest affected prompt slice is Qwen3-4B DSP, 618 of 2,224 (27.8%). None of the five models appears in `result_summary.csv`. All nine models in that table had zero non-empty all-zero triplets and zero over-limit predictions. Some have many blank predictions with zero scores. Qwen2.5-1.5B-Instruct has zero blanks, zero over-limit outputs and a maximum candidate length of 130 tokens. The maximum historical reference length was 60 tokens. All 75 candidates with exactly 512 tokens had a stored score. [Historical aggregate](../results/result_summary.csv)

**Inferred historical explanation.** The exact >512 boundary across all 16 files, the model's positional limit and the exception handler give strong evidence that the affected cells reflect a length-related scoring failure. The original environment, revision, errors and logs are unavailable. The observed Transformers 5 overflow on ordinary input is a separate compatibility symptom and does not identify the historical exception. The historical zero fallback plausibly depressed the affected means by amounts that vary with the model and prompt. The magnitude cannot be recovered from stored zeros. Excluding those rows would also favor the outputs that fit, with different denominators. Compare newly scored models with one fixed harness on the same paper IDs, and label the old affected means accordingly. Preserve all original results.

## 7. BERTScore solution and Colab compatibility

**Source-based configuration.** The research code names `allenai/scibert_scivocab_uncased` and leaves scorer defaults implicit. The released `bert-score` 0.3.13 maps that model to `num_layers=8` and defaults to `idf=False`, `rescale_with_baseline=False`, `all_layers=False` and `use_fast_tokenizer=False`. Layer 8 and those settings are a defensible reconstruction. The specific historical package, tokenizer backend and model revision remain unverified. Hub metadata resolved `24f92d32` to `24f92d32b1bfb0bcaf9ab193ff3ad01e87732fc1` and the config declares 512 positions. `BERTScorer` 0.3.13 has no `revision` parameter or general loader kwargs. A supported approach is to resolve the pinned snapshot first, then pass its local path as `model_type` with explicit `num_layers=8` because the default layer lookup uses the model name. Pin both model and tokenizer through the same snapshot. [BERTScore release](https://pypi.org/project/bert-score/0.3.13/) · [SciBERT repository](https://huggingface.co/allenai/scibert_scivocab_uncased) · [Transformers model loading](https://huggingface.co/docs/transformers/main/en/main_classes/model)

**Independently reproduced tokenizer behavior.** With only the pinned `config.json` and `vocab.txt`, `AutoTokenizer.from_pretrained(..., use_fast=False, local_files_only=True)` on Transformers 5.24.1 returned a Rust-backed `BertTokenizer` with `is_fast=True` and `model_max_length=1000000000000000019884624838656`. The repository has no `tokenizer_config.json` at this revision. The released `sent_encode` passed the sentinel as an explicit truncation length and ordinary text raised `OverflowError: int too big to convert`. Empty text raised `AttributeError` because this tokenizer has no `build_inputs_with_special_tokens` method. After `model_max_length=512`, ordinary text encoded successfully and 509/510/511/600 single-token words encoded to 511/512/512/512 total tokens. Empty input still raised the separate error. This supports correcting the limit on the actual scorer tokenizer and bypassing blank candidates before the call. [Transformers truncation documentation](https://huggingface.co/docs/transformers/main/en/pad_truncation)

**Recommended scoring contract.** Use right truncation for BERTScore only on both input sides, with **512 total tokens per sequence**, including `[CLS]` and `[SEP]`, leaving up to 510 content tokens. Count each side using the same actual tokenizer with special tokens and truncation disabled. Record which rows were clipped, original token lengths, and clipped candidate/reference counts. Keep the original text for compliance, review, ROUGE and BLEU. Label a clipped result as a prefix score. A prefix can hide later errors or discard substantive text after long reasoning, so compare identical policies and report the clipping and compliance rates alongside quality. Avoid selecting metrics only on compliant outputs because that changes the comparison population by model.

Use a documented zero convention for empty or whitespace-only predictions, retain them in denominators, and reject blank references and missing predictions. Treat punctuation-only output as a format question distinct from scorer emptiness. Cover a nonblank string that tokenizes to no content, and specify whether it is reported as an empty-token case or rejected with a record ID. Reject non-finite returned scores with identifiers and preserve the original error. If a batch fails and the exact bad row is unknown, name the batch IDs or isolate the row with a bounded diagnostic retry. The run must fail when an unexpected error persists.

**Historical check.** For Qwen2.5-1.5B-Instruct the nine means of the stored per-row values already agree with `result_summary.csv` within 0.000443. The proposed absolute tolerance of 0.001 is reasonable for an aggregate compatibility check. Compare the means of re-scored per-row values rounded to three decimals, as in the historical evaluator, and report unrounded new scores and per-row differences separately. Report the nine individual deltas and a compact per-row error summary to reveal cancellation. For the Qwen3-4B standard fixture, compare 1,784 in-limit rows with their stored values. Verify that the remaining 440 rows were historically zero, then compute and report finite scores on their clipped inputs separately. Their stored zeros are evidence about the historical run. They are outside the metric parity acceptance set. New means that include the clipped rows answer a different question from the stored affected means.

**Full-model verification pending.** Colab's published GPU package list includes Transformers 5.24.1 and Tokenizers 0.23.3, the same versions used in the lightweight probe. The separately published 2026.10 snapshot uses Transformers 5.20.2 and Python 3.13.18. Check the actual live versions before the later run. The pinned SciBERT snapshot has `pytorch_model.bin` and no safetensors weights. Transformers 5.24.1 source requires Torch ≥2.6 for this loader path. Keep Colab's compatible CUDA Torch, and verify the actual model load, eight-layer path, 512-position boundary and finite ordinary scores in a small smoke check before the full historical run. Record Torch, Transformers, Tokenizers, BERTScore, Python, the effective tokenizer backend, dtype, device and model revision. One fallback to an exact compatible Transformers 4 release with the same model revision is reasonable. A persistent unexplained parity gap or failed scorer load leaves BERTScore acceptance open. No full model was loaded or run in this review. [Colab runtime FAQ](https://research.google.com/colaboratory/runtime-version-faq.html) · [Published GPU package list](https://raw.githubusercontent.com/googlecolab/backend-info/main/pip-freeze.gpu.txt) · [2026.10 GPU package list](https://raw.githubusercontent.com/googlecolab/backend-info/aaf59a1929a8b637ef5d41272647c8bee3f8fe7c/pip-freeze.gpu.txt)

## 8. Independent external test set

- **Independence and target population.** A frozen set evaluated only after prompts, model revisions, generation parameters and model selection are fixed is suitable. The ICLR choice measures a temporal holdout in a similar domain, while arXiv across several fields measures a different population and uses a different reference protocol. Keep results separate. Forum IDs, normalized titles and 5-gram overlaps against all 11,120 original papers are a practical first screen. Apply deduplication within the new pool before sampling, use version-independent work IDs where available, and check obvious arXiv/OpenReview versions by title/abstract or known links. Public papers and TL;DRs may already be in pretraining. Conference year alone cannot establish novelty because submissions and preprints can be public earlier. Record first-public dates and known cutoff evidence where available, and scope claims to independence from SciSum training and selection.
- **Reference provenance and workload.** Use the verbatim author-submitted TL;DR from the agreed submission revision, rather than a third-party generated summary. Author submission establishes provenance even where writing assistance is unknown. Reference length and consistency will vary. Report the ≤30-word subset with coverage. For the fallback, the owner writes references from title and abstract before seeing predictions, using a short rubric for one factual sentence within 30 words. Pilot a small batch to calibrate the rubric and estimate the time for 100 annotations. Single-annotator preference and unfamiliar disciplines limit interpretation. Keep the fallback separate from any blinded Phase 7 factuality rating.
- **Sample sizes, independently checked.** With standard-prompt per-paper ROUGE-L differences between stored Qwen2.5-7B and Qwen2.5-1.5B, the sample SD is 0.10268. The illustrative normal 95% half-width `1.96 × SD / sqrt(n)` is 0.0090 at 500 and 0.0201 at 100. These numbers describe precision under a transferable variance and roughly independent paper groups. The plan's word “detects” overstates them. For illustration, 80% power at two-sided 5% significance would require effects of about 0.0129 and 0.0288 at these sample sizes under the same normal approximation and variance. Real precision depends on the paired differences in the chosen population. Treat 500/100 as practical budgets and use the V2 paired bootstrap in Phase 7.
- **Official access and licensing, source-based.** OpenReview documents API v2 venue-filtered notes and note revisions. ICLR's published conference totals make 500 plausible, but say nothing about how many eligible author TL;DRs will be accessible. The plan's reported API 403 and eligible count were not independently tested. OpenReview's terms were readable during this review. They distinguish Article licenses, metadata and access permissions. Check the venue and applicable rights for the exact TL;DR content before collecting or redistributing it. For arXiv, the official API terms include titles and abstracts in CC0 descriptive metadata and limit the legacy API to one request every three seconds with a single connection. The e-print itself has separate rights. Use official access only. [OpenReview API documentation](https://docs.openreview.net/how-to-guides/data-retrieval-and-modification/how-to-get-all-notes-for-submissions-reviews-rebuttals-etc) · [OpenReview terms](https://openreview.net/legal/terms) · [ICLR fact sheet](https://media.iclr.cc/Conferences/ICLR2026/ICLR2026_Fact_Sheet.pdf) · [arXiv API terms](https://info.arxiv.org/help/api/tou.html)
- **Freeze rule and timing.** Phase 2 should document eligibility, author provenance, fixed inclusion/exclusion and overlap rules, model-selection separation, the precision rationale and the fallback trigger. At collection, choose a fixed date window and eligibility frame, including venue status and arXiv fields, version it, apply the deterministic sample after exclusions, and retain the eligible-pool hash and selected IDs. Freeze the exact input and reference versions or a permitted private snapshot, with hashes, rights, source revisions, acquisition dates and sampling rules. IDs and hashes alone can detect drift in a mutable record but cannot recover the earlier text. Confirm access, license, sizes and annotation capacity at Phase 7. If neither source can supply a viable frozen set, historical results still stand with the V2 limitation on external generalization claims.

## 9. Assessment of the seven proposed decisions

| Decision | Assessment |
| --- | --- |
| 1. Exclude overlapping training rows using 20% similarity | **Support the rule, correct the expected count.** The observed result is 13 with the documented reconstruction. Keep group links and an auditable exclusion reason. |
| 2. Hash selection with seed 42 and 890 validation rows | **Support with byte-level specification.** The full ID is the natural input given the plan. Freeze the generated membership and exact serialization once, including long validation references. |
| 3. Truncate BERTScore inputs at 512, report prevalence | **Support with a separate historical check.** The limit includes special tokens. Prefix scores, stored legacy zeros and format compliance have different meanings. Pin loader artifacts and clear the approved full-model gate before closure. |
| 4. Historical sentence BLEU plus corpus BLEU | **Support.** Across Qwen2.5-1.5B standard/CoT/DSP, 1,872/1,880/1,851 rows have zero sentence BLEU. Means are 0.018411/0.019368/0.019440, while pooled corpus BLEU is 0.039423/0.041131/0.039498. Define corpus BLEU as pooled clipped counts and corpus brevity penalty, with case-sensitive 13a, fixed order 4, no smoothing and 0–1 scale if reusing the historical formula. A nonempty cohort with all empty predictions should return 0, which the cached NMT helper does not handle on its own. An empty subset should have count zero and unavailable metrics. Preserve historical rounding in the comparison path and full precision for new ROUGE-1/ROUGE-L F1, with no stemming and a macro mean across papers. [Historical BLEU definition](https://github.com/huggingface/evaluate/blob/main/metrics/bleu/README.md) |
| 5. Preserve Phase 0 scorer and defer R4 | **Support.** R4 affects a missing stored-only column on the old loader. Phase 0 remains a frozen historical path. The Phase 2 historical importer should check required columns, duplicate headers, IDs, non-finite stored metrics and URL/reference alignment before comparing. New runs and external predictions should stay on the new harness. [R4 record](PROGRESS.md#technical-debt) |
| 6. Design for 500 ICLR papers or 100 owner-annotated arXiv papers | **Support as a design.** Use the precision language above, freeze eligibility before sampling, and confirm official access and owner effort at collection. |
| 7. Metrics extras, dev lock and phase branch CI | **Support.** Keep imports lazy and Torch outside normal local/CI installs. Constrain shared pins to `local.lock` and align the `dev` extra with what `dev.lock` actually installs for unit tests. Install hashed build prerequisites before the new sdist-enabled dev lock, verify `pip check` and non-editable imports on both interpreters, and narrow the Ruff script exclusions by filename. The current workflow covers pushes to `main` and `scisum` only. `scisum-phase-*` is suitable for the approved flat branch names. Local checks and the integration comparison are useful before push. Confirm both real CI jobs on the approved phase-branch push. [Current CI workflow](../.github/workflows/ci.yml) · [GitHub branch-filter syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushbranches-tags-branches-ignoretags-ignore) |

## 10. Material findings and proportionate safeguards

1. **Split specification and expected artifact disagree — independently verified.** The 13 direct training matches contradict the expected exclusion of 12. The two hash inputs also select different validation membership. Hard-coding the estimates could allow leakage, omit an eligible row arbitrarily or fail acceptance for correct behavior. Agree on the precise rule, generate and audit its manifest, and use the derived counts as the acceptance baseline.
2. **Historical BERTScore acceptance conflates two outcomes — independently verified evidence, source-based implementation assessment.** Section C asks the 440 over-limit Qwen3-4B standard rows to equal the historical zeros, while section B calls for real truncated scores. Accept parity on eligible rows only, check legacy zeros as stored observations and test finite truncated scoring separately. Specify snapshot-based revision loading and make a real smoke check followed by the historical comparison an approved Colab gate.
3. **Restart boundary needs an explicit contract — source-based plan review.** Reserving recovery for an incomplete final append is sound. Define a committed JSONL record as a validated, newline-terminated object. Use one writer per run, atomically publish initial settings, and validate settings, expected IDs, row schemas and duplicate IDs before skipping any completed IDs. Repair only the unterminated tail, fail on a malformed terminated record, and flush each committed batch. A physically durable checkpoint requires `fsync` if that guarantee is claimed. On restart, redoing uncommitted predictions is expected. Test interruption inside a multibyte record, restart after a completed batch and a mismatched run manifest. A database is unnecessary at this scale.

## 11. Non-blocking limits and deferred work

The independent split reconstruction ran on 3.11.1, with cross-version byte regeneration and the future locked install left to implementation acceptance. The historical scorer's exact package environment and exception logs are unavailable. Full-model Colab and remote CI results remain pending approval and execution. Near-duplicate recall is bounded, the historical benchmark was already exposed to model/prompt comparisons, and external pretraining exposure will remain uncertain. The existing sentence-boundary limitation stays with P1-1 in Phase 3. R3, R5 and P1-2 retain their existing disposition.

## 12. Clarifications for the implementation authorization

- Approve one precise split recipe and the 890-row objective. Authorize the counts that the verified manifests produce, including the 13 observed overlap exclusions under the reviewed rule. Keep the original CSVs, reports and historical test membership intact.
- Approve the BERTScore loader, clipping and validation contracts, with separate expected outcomes for valid historical rows and legacy over-limit rows. Keep `0.001` for the nine aggregate comparisons or require a documented, evidenced discrepancy as allowed by V2. Make a successful full-model smoke check and a recorded comparison prerequisites to accepting the BERTScore deliverable.
- Include single-writer restart semantics, strict historical file validation, and separate full-cohort, short-reference and format reporting in local acceptance. Keep the external set at written design scope, with the source, workload and legal access decision at collection.
- Limit the initial approval to local Phase 2 implementation on the dedicated branch. Preserve the separate owner approvals for commit, push, Colab and merge. Remote CI verification follows an approved push on this branch.

## 13. Verdict

**CONDITIONAL GO.** The split and evaluation approach is scientifically defensible for SciSum. The owner can approve local implementation with the split, BERTScore and restart clarifications above. Phase 2 closure remains subject to its implementation acceptance checks and separate owner decisions. This document records the independent plan review only.
