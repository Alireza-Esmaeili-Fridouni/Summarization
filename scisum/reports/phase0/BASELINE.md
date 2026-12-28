# Phase 0 baseline: re-scoring the stored predictions

First run on 2026-12-25 and re-run on 2026-12-27 after the review fixes, on Windows 10 with
Python 3.11.1, evaluate 0.4.6, rouge-score 0.1.2, nltk 3.10.4, numpy 2.4.6 and pandas 3.1.2
(all pinned in [`requirements/local.lock`](../../requirements/local.lock)). The scores did not change.

[`latest.json`](latest.json) names the canonical run directory under `runs/`. Full numbers are
in its `scores.csv`; provenance is in its `manifest.json`.

**What this shows:** the stored metrics follow from the stored predictions, and can be
recomputed today. It does **not** reproduce generation: no model was run, and the model
revisions and generation settings behind the predictions were never recorded.

## Result

- Acceptance **passes**: all 9 values for Qwen2.5-1.5B-Instruct are within 0.001 of `result_summary.csv`.
- Across all 16 files, 3 prompts and 2,224 rows, every recomputed BLEU, ROUGE-1, ROUGE-L
  and word count equals the stored per-row value (427,008 values).
- Repeated runs wrote byte-identical `scores.csv` files, including offline runs with sockets blocked.
- Apart from the word counts below, every mean is within 0.0005 of `result_summary.csv`,
  which is rounded to 3 decimals.

## Acceptance values (Qwen2.5-1.5B-Instruct)

| Prompt | Metric | Re-scored | `result_summary.csv` | Difference |
| --- | --- | ---: | ---: | ---: |
| standard | ROUGE-1 | 0.280368 | 0.280 | 0.000368 |
| standard | ROUGE-L | 0.207955 | 0.208 | 0.000045 |
| standard | BLEU | 0.018411 | 0.018 | 0.000411 |
| CoT | ROUGE-1 | 0.281937 | 0.282 | 0.000063 |
| CoT | ROUGE-L | 0.210308 | 0.210 | 0.000308 |
| CoT | BLEU | 0.019368 | 0.019 | 0.000368 |
| DSP | ROUGE-1 | 0.280344 | 0.280 | 0.000344 |
| DSP | ROUGE-L | 0.207347 | 0.207 | 0.000347 |
| DSP | BLEU | 0.019440 | 0.019 | 0.000440 |

## All re-scored files

| Result file | ROUGE-1 std / CoT / DSP | ROUGE-L std / CoT / DSP | BLEU std / CoT / DSP | In summary | Empty outputs (std / CoT / DSP) |
| --- | --- | --- | --- | --- | --- |
| DeepSeek-R1-Distill-Qwen-14B | 0.119 / 0.113 / 0.116 | 0.092 / 0.087 / 0.090 | 0.008 / 0.009 / 0.008 | no | 0 / 0 / 0 |
| Falcon3-1B-Instruct | 0.083 / 0.084 / 0.085 | 0.065 / 0.065 / 0.067 | 0.008 / 0.008 / 0.008 | yes | 1663 / 1663 / 1665 |
| Falcon3-7B-Instruct | 0.083 / 0.083 / 0.084 | 0.062 / 0.062 / 0.062 | 0.007 / 0.008 / 0.008 | yes | 1662 / 1662 / 1665 |
| Falcon3-Mamba-7B-Instruct | 0.326 / 0.326 / 0.331 | 0.252 / 0.250 / 0.257 | 0.034 / 0.034 / 0.035 | yes | 0 / 0 / 0 |
| gemma-3-1b-it | 0.312 / 0.310 / 0.311 | 0.239 / 0.231 / 0.234 | 0.026 / 0.024 / 0.024 | no | 0 / 0 / 0 |
| Llama-3.1-8B-Instruct | 0.356 / 0.355 / 0.360 | 0.274 / 0.275 / 0.279 | 0.048 / 0.049 / 0.051 | yes | 0 / 0 / 0 |
| Llama-3.2-1B-Instruct | 0.339 / 0.340 / 0.338 | 0.258 / 0.257 / 0.253 | 0.043 / 0.041 / 0.038 | yes | 0 / 0 / 0 |
| Llama-3.2-3B-Instruct | 0.350 / 0.349 / 0.350 | 0.273 / 0.270 / 0.269 | 0.048 / 0.047 / 0.048 | no | 0 / 0 / 0 |
| Mistral-7B-Instruct-v0.3 | 0.330 / 0.332 / 0.332 | 0.246 / 0.250 / 0.247 | 0.040 / 0.041 / 0.039 | yes | 0 / 0 / 0 |
| Phi-3.5-mini-instruct | 0.304 / 0.307 / 0.314 | 0.229 / 0.230 / 0.236 | 0.020 / 0.022 / 0.023 | yes | 0 / 0 / 0 |
| Qwen2.5-0.5B-Instruct | 0.229 / 0.204 / 0.242 | 0.176 / 0.157 / 0.187 | 0.017 / 0.015 / 0.021 | no | 0 / 0 / 5 |
| Qwen2.5-1.5B-Instruct | 0.280 / 0.282 / 0.280 | 0.208 / 0.210 / 0.207 | 0.018 / 0.019 / 0.019 | yes | 0 / 0 / 0 |
| Qwen2.5-7B-Instruct | 0.306 / 0.316 / 0.312 | 0.237 / 0.245 / 0.239 | 0.025 / 0.029 / 0.025 | yes | 5 / 12 / 2 |
| Qwen3-0.6B | 0.116 / 0.118 / 0.115 | 0.091 / 0.091 / 0.090 | 0.008 / 0.009 / 0.007 | no | 0 / 0 / 0 |
| Qwen3-1.7B | 0.312 / 0.319 / 0.319 | 0.233 / 0.236 / 0.236 | 0.028 / 0.029 / 0.029 | no | 0 / 0 / 0 |
| Qwen3-4B | 0.088 / 0.096 / 0.084 | 0.072 / 0.078 / 0.070 | 0.006 / 0.007 / 0.006 | no | 0 / 0 / 0 |

## Discrepancies

### Word counts for three models (9 values, unresolved in the source)

| Model | Prompt | Stored mean | Empty counted as 0 | `result_summary.csv` |
| --- | --- | ---: | ---: | ---: |
| Falcon3-1B-Instruct | standard | 5.8970 | 5.1493 | 5.149 |
| Falcon3-1B-Instruct | CoT | 6.5184 | 5.7707 | 5.771 |
| Falcon3-1B-Instruct | DSP | 6.6326 | 5.8840 | 5.884 |
| Falcon3-7B-Instruct | standard | 8.2936 | 7.5463 | 7.546 |
| Falcon3-7B-Instruct | CoT | 8.5283 | 7.7810 | 7.781 |
| Falcon3-7B-Instruct | DSP | 8.3170 | 7.5683 | 7.568 |
| Qwen2.5-7B-Instruct | standard | 20.2986 | 20.2963 | 20.296 |
| Qwen2.5-7B-Instruct | CoT | 21.2199 | 21.2145 | 21.214 |
| Qwen2.5-7B-Instruct | DSP | 19.8381 | 19.8372 | 19.837 |

`evaluation.py` counts an empty output as 1 word (`"".split(" ")` has one item). The
summary table matches, within 0.0005, if an empty output counts as 0. This rule is
**inferred**: the code that built `result_summary.csv` is not in the repository. Neither
the table nor the stored results were changed.

### ROUGE rounding on ties (found and fixed in the new script)

The first version of the script differed from the stored ROUGE by 0.001 in 18 rows, all
exactly on a tie such as 0.0875. `evaluate` returns a NumPy float, and NumPy rounds it to
0.088 where Python's `round` on a plain float gives 0.087. The script now rounds as NumPy
does, and a unit test covers it. A 434-row spot check against `compute()` had not caught
this; the comparison of every row did.

## How the scoring differs from `evaluation.py`

- It calls the metrics' `_compute` method instead of `compute()`, and turns off ROUGE's
  bootstrap aggregator. `compute()` took about 0.3 s per ROUGE row on this machine.
  Besides the all-row comparison, each run checks sampled rows against `compute()`.
- A whitespace-only prediction scores 0, like an empty one. The stored files contain none.
- CRLF is turned back into LF before scoring, because Git rewrites line endings here.
- Cells are read as text, so an empty output is not turned into the string `nan`.

## Not covered

- Sentence counts and BERTScore were **not** recomputed. Only the means of their stored
  columns were compared with the summary (all within 0.0005). BERTScore is Phase 2, on Colab.
- Seven files are not in `result_summary.csv`, including Qwen2.5-0.5B-Instruct, a
  benchmark candidate. They were checked against their stored per-row values only.

## Matching numbers are not quality

- Falcon3 1B and 7B returned nothing for about 75% of papers.
- The DeepSeek and Qwen3 outputs include reasoning text, so their scores do not measure
  the summary. The earlier audit also found a stray `assistant` header in Llama 3.2 outputs.
- The test split was already used to compare prompts and models, so these are historical
  benchmark figures, not unbiased estimates.
