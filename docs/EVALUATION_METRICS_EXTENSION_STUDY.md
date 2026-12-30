# Extended evaluation metrics: study and experiment design

2026-12-29. **A study, not a result.** No model weights were downloaded, no scores were computed with any
candidate, and no metric is adopted. SciBERT BERTScore stays the mandatory baseline. Any run of a full
model needs separate owner approval.

Labels used here: **[M]** measured for this study on the stored data; **[S]** read in library source,
a model's configuration or its card; **[L]** published literature; **[E]** estimate or assumption.

## 1. Summary

1. **A longer context would hardly change SciSum's scores.** No reference exceeds 60 SciBERT tokens, and only
   1,846 of 96,748 non-empty stored predictions (1.9%) exceed 512. **None of those 1,846 passes the
   output format check.** A product output of at most 30 words is far below the limit. [M]
2. **Two encoders are worth a small pilot:** Longformer-base (published layer choice) and ModernBERT-base
   (newer, but no published layer). Both look compatible with `bert-score` 0.3.13 from the source.
   Neither has been run. [S]
3. **Embedding similarity to the source abstract is the more useful addition to test.** It uses information
   that no current metric uses. It still cannot show that a summary is correct.
4. **Nothing can be adopted yet.** That needs human ratings on validation predictions, which do not exist
   before Phase 3.

**Recommendation:** keep the current metrics. Collect human ratings on Phase 3 validation outputs, then
run one small comparison. Skip the long-context pilot if new outputs rarely exceed 512 tokens.

## 2. Questions and hypotheses

| | Question | Hypothesis, to be tested |
| --- | --- | --- |
| Q1 | Does a longer-context encoder reduce clipping? | Yes, but only for outputs that already fail the format check |
| Q2 | Does it agree better with human ratings than SciBERT? | No clear difference on outputs within 512 tokens |
| Q3 | Does reference similarity add information beyond ROUGE and BERTScore? | Little: a high rank correlation with BERTScore |
| Q4 | Does source similarity add information? | Some, for topic coverage; little for factual errors |
| Q5 | Do any of them detect wrong numbers or reversed effects? | Poorly |

"Better" means closer agreement with human ratings of contribution coverage, important details and
factual correctness. Clipping, coverage, cost and human agreement are separate results. A longer context, a
higher score or fewer clipped rows is not evidence of better evaluation.

## 3. Limits of the current evaluation

- **Clipping:** a clipped BERTScore describes only the start of an output. Later errors are invisible.
- **Legacy zeros:** 1,846 non-empty evaluations of 1,169 papers are stored as zero because of a hidden
  scorer error. They are not scores. Legitimate zeros of empty predictions, valid stored scores and newly
  computed scores must stay separate.
- **One reference:** a good summary that stresses another point scores low.
- **Overlap is not correctness:** published work finds that ROUGE and BERTScore mostly show whether two
  summaries discuss the same topics, not how much information they share [[9]](#references), and that
  metrics can even rank systems opposite to human raters [[7]](#references). [L]
- **SciBERT itself:** it knows scientific text, but its layer was tuned on WMT16 news translation, where it
  reached a correlation of 0.659, against 0.709 for Longformer-base. [S] That is not evidence about
  scientific summaries.

### Token lengths of the stored data [M]

All 16 result files, three prompts, non-empty predictions. Counts include special tokens.

| Tokenizer | Predictions: median / 99% / max | Over 512 | Over 1,024 | Abstracts over 256 / 384 / 512 | Longest reference |
| --- | --- | ---: | ---: | --- | ---: |
| SciBERT | 42 / 522 / 1,033 | 1,846 | 30 | 679 / 20 / 1 | 60 |
| Longformer-base | 46 / 540 / 1,153 | 3,308 | 1 | 812 / 30 / 1 | 61 |
| ModernBERT-base | 44 / 530 / 768 | 2,636 | 0 | 722 / 21 / 0 | 60 |

- Token counts are not comparable across tokenizers: the same text is longer for Longformer.
- All 30 predictions over 1,024 SciBERT tokens come from Qwen2.5-0.5B.
- 1,498 of the 1,846 long outputs contain a `<think>` or `</think>` tag. These are leaked reasoning, which is
  better fixed by decoding and the format check than by a metric.

## 4. Long-context BERTScore candidates

| | SciBERT (baseline) | Longformer-base | ModernBERT-base |
| --- | --- | --- | --- |
| Model | `allenai/scibert_scivocab_uncased` | `allenai/longformer-base-4096` | `answerdotai/ModernBERT-base` |
| Revision | `24f92d32b1bf…` | `301e6a42cb0d9976a6d6a26a079fef81c18aa895` | `8949b909ec900327062f0ebf497f51aef5e6f0c8` |
| Architecture | BERT, 12 layers | RoBERTa with a 512-token attention window, 12 layers | Rotary positions, 22 layers |
| Training text | Scientific papers | Long general documents | English and code, 2 trillion tokens |
| Documented length | 512 | 4,096 | 8,192 (pretrained at 1,024, then extended) |
| Position capacity | 512 | 4,098, of which 4,096 usable | 8,192, not a fixed table |
| Tokenizer's own limit | Not declared | Not declared | 8,192 |
| **Effective limit in `bert-score`** | 512 after the fix | **4,096 after the same fix** | **8,192** |
| Layer | 8 (package default) | 7 (package default, WMT16 0.709) | **None published; needs calibration** |
| Weights | 442 MB | 597 MB | 599 MB |
| Declared licence | None on the model page | Apache 2.0 | Apache 2.0 |

All rows are [S].

**Considered and rejected:**

- **BigBird-base** (`google/bigbird-roberta-base`): on any batch of at most 704 tokens, Transformers
  switches the model permanently from sparse to full attention. Scores of long texts would depend on
  what was scored before. [S]
- **LED-base-16384:** `bert-score` lists layer 6, but only the encoder of a large encoder-decoder is used. It offers
  nothing here that Longformer does not.
- **Longformer-large, ModernBERT-large:** about three times the weights, for very few long texts. Consider them only
  if a base model shows a clear gain.

## 5. Embedding similarity candidates

| | all-mpnet-base-v2 | gte-modernbert-base | SciNCL |
| --- | --- | --- | --- |
| Model | `sentence-transformers/all-mpnet-base-v2` | `Alibaba-NLP/gte-modernbert-base` | `malteos/scincl` |
| Revision | `e8c3b32edf5434bc2275fc9bab85f82640a19130` | `e7f32e3c00f91d699e8c43b53106206bcc72bb22` | `ebc5348d184ba2fc9beee69b4e394263fce57b2e` |
| Domain | General sentences | General retrieval | Scientific papers (citations) |
| Effective limit | 384 (the wrapper's setting; the tokenizer allows 512) | 8,192; the tokenizer declares none | 512 |
| Dimensions | 768 | 768 | 768 |
| Pooling | Mean over tokens | First token | First token |
| Vector normalization | Part of the model | Optional in the card; apply it | Not included; cosine normalizes |
| Input form | Plain text | Plain text, no prefix | `title [SEP] abstract` |
| Abstracts clipped in the test set [M] | 0.9% to 1.4% over 384 tokens | None | 1 of 2,224 (with title: 1) |
| Weights | 438 MB | 298 MB, stored as float16 | 440 MB |
| Declared licence | Apache 2.0 | Apache 2.0 | MIT |
| Proposed use | Reference similarity | Both | Source relevance |

Rows without a label are [S]. The all-mpnet range uses the three tokenizers above, not its own.

**Considered and rejected:** SPECTER2 needs the separate `adapters` package, which adds a dependency
tied to Transformers versions. SciNCL is a similar scientific model without it. all-MiniLM-L6-v2 cuts at 256
tokens, which would clip about a third of the abstracts. `nomic-ai/modernbert-embed-base` requires query and document
prefixes that do not fit a symmetric comparison. bge-base-en-v1.5 (512 tokens) adds nothing over the three above.

**Three different questions:**

| Metric | Compares | Can show | Cannot show |
| --- | --- | --- | --- |
| Reference similarity | Summary and author TL;DR | Similar meaning in other words | Correctness; other valid summaries |
| Source relevance | Summary and abstract | On topic, broad coverage | Which finding matters; correctness |
| Factual consistency | Each claim and the abstract | Supported or contradicted | Needs human rating (section 9) |

"Improves accuracy by 5%" and "reduces accuracy by 5%" have almost the same embedding. **A high cosine
similarity is not evidence of correctness.** SciNCL is trained on whole papers, so a single sentence is outside its
intended input. [E]

One study reports that comparing single sentences with sentence embeddings detects unsupported content better than
BERTScore and matches some dedicated methods [[10]](#references). [L] It is a reason to test source similarity, not to
assume it works on scientific abstracts.

## 6. Compatibility findings

Checked with `bert-score` 0.3.13, Transformers 5.24.1 source and the real tokenizers, without weights.

| Check | Longformer-base | ModernBERT-base |
| --- | --- | --- |
| Ordinary text, tokenizer unchanged | `OverflowError`, as with SciBERT | Works |
| Empty text | `AttributeError`; skip it before the call | Same |
| 509 / 510 / 511 words | 511 / 512 / 513 tokens, nothing cut | Same |
| 1,022 / 1,023 words | 1,024 / 1,025 tokens, nothing cut | Same |
| Above the limit | Cut to 4,096 | Cut to 8,192 |
| Dropping unused layers | Through `encoder.layer` | Through `layers` |

Consequences:

- **The existing wrapper handles both** with another `BertScoreConfig`: the snapshot, explicit layer, tokenizer limit
  and empty-text rules are the same. The download patterns must include `vocab.json`, `merges.txt` and
  `*.safetensors`.
- **Longformer, attention:** `bert-score` passes no global attention, so each token sees a 512-token window. A long
  text is accepted whole but never compared as a whole.
- **Longformer, spacing:** `bert-score` asks for a leading space, and Transformers 5 ignores that option. The first
  word gets another token than in the setup behind the published layer choice. The effect is probably small. [E]
- **ModernBERT, normalization:** after unused layers are dropped, the final normalization is applied to the chosen
  middle layer. It was trained for the last layer only. This is another reason why its layer needs calibration.
- **Memory:** `bert-score` holds one similarity matrix per pair. Two 4,096-token texts need about 16 times the memory
  of two 1,024-token texts. References stay short here, so this is not a practical limit.

**Three separate conclusions:** technically compatible (likely for both, unproven until a smoke test);
reduces clipping (yes, by the token counts); evaluates better (unknown).

## 7. Cost and licences

- **Compute [E]:** all candidates are base-sized. Weights and activations should fit easily on a 16 GB Colab T4 in
  float32. Time and peak memory must be measured in the pilot.
- **Licences:** the table shows what the model pages declare. SciBERT's page declares none, so its terms
  need checking, as already planned for other artifacts. Scoring internally does not redistribute weights.
- **Reproducibility:** pin the revision, layer, limit, pooling, dtype and package versions. Load gte-modernbert-base in
  float32 explicitly, because its weights are stored as float16.
- **No remote code:** none of the proposed models needs `trust_remote_code`.

## 8. Controlled comparison

**Materials.** The same record IDs, stored outputs, references and abstracts for every metric. Outputs are never
edited. The metrics are corrected SciBERT BERTScore, at most two long-context encoders, at most two reference
similarities, optional source similarity, ROUGE-1, ROUGE-L and BLEU.

**Two stages:**

1. **Technical pilot,** on historical test outputs. It describes behaviour only. That test set has been used for
   research comparisons, so it selects nothing and is never called untouched.
2. **Agreement with humans,** on Phase 3 validation outputs and ratings (section 9). Selection happens only here.

**Pilot sample [E], about 600 predictions:** every stored output over 1,024 SciBERT tokens (30); 150 between 513 and
1,024; 100 between 384 and 512; 300 shorter ones; 20 empty ones. Draw each group by the seeded hash, across models and
prompts. Report the groups separately, because the sample is not representative as a whole.

**Cohorts:**

| Cohort | Rule | Use |
| --- | --- | --- |
| A. Short | Not clipped by any encoder | Main paired comparison |
| B. Long for SciBERT | Clipped by SciBERT, not by the candidate | Effect of the longer context |
| C. Long for both | Clipped by both | Described only; empty in the stored data for these candidates |
| D. Empty | Blank prediction | Counted, zero by convention |
| E. Format | Passes or fails `validate_summary` | Splits A and B |

Paired comparisons use rows that every compared metric scored, with that number shown. Results over all eligible rows
stand next to them, so that hard or failed rows cannot disappear.

**Report for every metric:** eligible, scored, legitimately zero and failed rows; clipped predictions, references and
sources, as count and rate; original and kept token lengths (median, 95%, 99%, maximum); time, batch size and device; peak
memory; and agreement with human ratings once they exist.

**Never compare score sizes across metrics or encoders.** A mean of 0.80 from one encoder is not better than 0.66 from
another. Compare rankings and agreement with humans only.

## 9. Human evaluation

**Rate each dimension separately, from title and abstract only.** The result is "supported by the abstract", never
"checked against the full paper".

| Level | Main contribution | Important details | Factual correctness |
| --- | --- | --- | --- |
| 3 | States the central contribution or finding | Keeps the details that define it | Every claim is supported |
| 2 | States it incompletely or vaguely | One important detail is missing or blurred | A minor imprecision that does not mislead |
| 1 | Mentions the topic, not the contribution | Most important details are missing | One claim is wrong or unsupported |
| 0 | Missing or about something else | None | The main claim is wrong, or several are |

**Error flags, yes or no:** wrong number; wrong direction of an effect; unsupported claim; distorted conclusion; missing
central finding. A wrong number, wrong direction or distorted conclusion limits factual correctness to 1.

**Procedure:**

- Sample papers from validation by the seeded hash, then take the outputs of three fixed configurations: about 60 papers
  and 180 ratings. Pilot 10 papers first to test the rubric and measure the time.
- Hide the model, prompt and all metric scores. Shuffle the order, and do not show outputs of the same paper together.
- Show title, abstract and summary. Do not show the reference during the factual rating.
- Rate 20 outputs again after at least a week, to measure the rater's own consistency.
- **One rater:** report that consistency only. No claim about agreement between raters is possible.
- **Two or more raters:** at least 50 shared outputs, rated independently. Report weighted kappa for two, or Krippendorff's
  alpha (ordinal) for more, before resolving differences.
- Another LLM's judgement is never recorded as a human rating.

**Statistics:**

- Spearman and Kendall tau-b between metric and rating, per dimension. Ratings have many ties, so tau-b is the main figure.
- For each error flag: how often the metric scores the correct output above the faulty one.
- **Resample papers, not rows** (2,000 or more bootstrap samples), because outputs of one paper are related. Report the
  interval of the *difference* between two metrics on the same rows. Published work finds such intervals wide
  [[4]](#references). [L]
- With 180 independent ratings, one correlation near zero has a 95% interval of about ±0.15; with 60 it is about ±0.25.
  Several outputs per paper make it wider. Small differences between metrics will not be resolved. [E]
- Also compute correlation within each paper, which removes differences in difficulty between papers.
- Read the 20 outputs where metric and rating disagree most.
- Few planned comparisons: each candidate against SciBERT BERTScore, on contribution and factual correctness.
  Everything else is exploratory.

## 10. Leakage and selection safeguards

- Encoder, layer, pooling and input form are chosen on validation ratings only, then frozen with a hash of the settings.
- **Selection and confirmation use different papers.** Split the rated validation papers by the seeded hash, for example
  40 to select and 20 to confirm. These numbers are small, so a confirmation may be inconclusive.
- ModernBERT's layer should be calibrated on public human ratings, not on SciSum's few. If that is too
  much work, drop ModernBERT.
- The historical test set is descriptive only. The external test set is never used for any of this.
- Validation papers used to choose a metric were also used to choose a model. Say so in the report.
- If ratings are missing, the agreement experiment waits.

## 11. Smoke test and Colab pilot (needs separate approval)

**Smoke test,** per encoder, extending `smoke_check` in `bertscore_check.py`:

| Input | Expected |
| --- | --- |
| Three ordinary scientific sentences | Finite scores; identical text about 1; related above unrelated |
| 509, 510, 511 words | 511, 512, 513 tokens; not clipped by the candidate |
| 1,022, 1,023 words | 1,024, 1,025 tokens; not clipped |
| Limit plus 500 | Cut to the limit; equal to the score of the prefix |
| Empty, whitespace | Zero, never sent to the model |
| Everything twice, and one by one | Same precision, recall and F1 within 1e-6 and 1e-3 |
| A change after token 512 | Changes the candidate's score, not SciBERT's |

**Pilot:** approve the candidates, sample and scope; push the commit; run the smoke test; score the pilot sample; record
time, peak memory and versions; download the report. Stop at the first failed smoke test.

**Proposed request, not yet approved:** Longformer-base and gte-modernbert-base, on the pilot sample, one Colab session.

## 12. When to adopt or reject

**Provisional design choices, not approved.** The numbers below (5%, -0.05 and 0.9) are judgements. The owner must
approve them, or others, before any candidate result is seen; they are then frozen.

**A longer-context encoder** replaces nothing by default. It becomes an additional metric only if all hold:

1. The smoke test passes, and results repeat within the tolerances above.
2. In new validation outputs, more than 5% exceed 512 SciBERT tokens. Otherwise there is no problem to solve.
3. On cohort A its agreement with human ratings is not worse than SciBERT's: the 95% interval of the tau-b difference
   lies above -0.05.
4. On cohort B its agreement is better: the interval of the difference lies above 0.

**An embedding metric** is added only if all hold:

1. It adds information: its rank correlation with each current metric is below 0.9 on cohort A.
2. It agrees with at least one rated dimension: the 95% interval lies above 0.
3. In a regression of that rating on ROUGE-L and SciBERT BERTScore, adding it improves prediction on held-out papers.
4. It runs with the existing Colab setup, or one small extra package.

**Reject** on a failed smoke test, a need for remote code, results that depend on batch order, or no gain in the criteria
above. **An inconclusive result means: keep the current metrics.** The thresholds 5%, 0.05 and 0.9 are judgements. [E]

No metric is used as a factual check unless it separates flagged from unflagged outputs in the confirmation papers. No
combined score is proposed. Every adoption needs owner approval.

**Fit with the product:** SciSum outputs one sentence of at most 30 words. For compliant outputs no encoder here clips
anything, so only better agreement with humans could justify a change.

## 13. Changes an adoption would need

| Area | Change | Now |
| --- | --- | --- |
| `evaluation/bertscore.py` | Another `BertScoreConfig`; download patterns as a setting | Supports other limits and layers already |
| `evaluation/embeddings.py` | New: load a pinned model, pool, normalize, cosine, token counts | Not created |
| `evaluation/report.py` | Accept several named score sets | One BERTScore set |
| Prediction store | None: metrics read finished runs | Ready |
| `pyproject.toml` | None if `transformers` pools directly; otherwise an `embeddings` extra | Unchanged |
| `scripts/`, `notebooks/` | One pilot command and one thin notebook | Not created |
| Tests | Pooling and limits with fakes, as for BERTScore | Pattern exists |
| Run report | Revision, layer, pooling, limit and dtype per metric | Done for SciBERT |

No plug-in system is needed. Torch and model packages stay out of the core package, local installs and CI.

## 14. Next steps

1. **Phase 2:** run the approved SciBERT verification on Colab. Nothing in this study blocks it.
2. **Phase 3:** report how many validation outputs exceed 512 tokens. This settles criterion 2 for long context.
3. **Phase 3, after model selection:** the 10-paper rating pilot, then about 60 papers if the time is acceptable.
4. **Then decide** whether to approve a pilot, starting with source similarity.
5. **Phase 7:** use only metrics frozen before it.

## 15. Findings, assumptions and open questions

**Confirmed**

- Token lengths in section 3, the format check of the 1,846 long outputs, and the boundary behaviour in section 6.
- Model revisions, sizes, limits and pooling, read from the model repositories on 2026-12-29.
- Layer numbers in `bert-score` 0.3.13; none exists for ModernBERT.
- Attention, layer and normalization behaviour, read in Transformers 5.24.1 source.

**Assumed**

- Colab T4 capacity, the sample sizes, and the adoption thresholds.
- Loading through `BERTScorer` works for both encoders. The source suggests it; no run has shown it.
- Published findings, mostly on news and medical text, carry over to one-sentence scientific summaries.

**Open**

- How long will new outputs be, once decoding and prompts are fixed?
- How much time can the owner give to ratings, and is a second rater available?
- Which public human ratings suit a layer calibration for ModernBERT?
- What are the exact terms of the SciBERT weights?

## References

Papers [4], [7], [9] and [10] were consulted as abstracts, through a literature search.

- [4] [A Statistical Analysis of Summarization Evaluation Metrics Using Resampling Methods](https://consensus.app/papers/details/w:2f383697-9451-475b-a688-e06ad7c1ab8c/?utm_source=claude_desktop) (Deutsch et al., 2021, TACL)
- [7] [Automated Metrics for Medical Multi-Document Summarization Disagree with Human Evaluations](https://consensus.app/papers/details/w:dad4b9c1-b9e1-4867-8831-89f433d03a1d/?utm_source=claude_desktop) (Wang et al., 2023, ACL)
- [9] [Understanding the Extent to which Content Quality Metrics Measure the Information Quality of Summaries](https://consensus.app/papers/details/w:a3a52f26-6eb7-4981-9625-dba920bc3b4d/?utm_source=claude_desktop) (Deutsch et al., 2021, CoNLL)
- [10] [Using Similarity to Evaluate Factual Consistency in Summaries](https://consensus.app/papers/details/w:e2088bed-526c-462e-b0ca-60fd78ec8216/?utm_source=claude_desktop) (Ye et al., 2024, arXiv)
- `bert-score` 0.3.13: [release](https://pypi.org/project/bert-score/0.3.13/), files `scorer.py` and `utils.py`; [BERTScore paper](https://arxiv.org/abs/1904.09675)
- Transformers 5.24.1 [model source](https://github.com/huggingface/transformers/tree/v5.24.1/src/transformers/models): `longformer`, `modernbert`, `big_bird`
- Model pages: [SciBERT](https://huggingface.co/allenai/scibert_scivocab_uncased), [Longformer](https://huggingface.co/allenai/longformer-base-4096), [ModernBERT](https://huggingface.co/answerdotai/ModernBERT-base), [BigBird](https://huggingface.co/google/bigbird-roberta-base), [LED](https://huggingface.co/allenai/led-base-16384), [all-mpnet-base-v2](https://huggingface.co/sentence-transformers/all-mpnet-base-v2), [gte-modernbert-base](https://huggingface.co/Alibaba-NLP/gte-modernbert-base), [SciNCL](https://huggingface.co/malteos/scincl), [SPECTER2](https://huggingface.co/allenai/specter2_base)
