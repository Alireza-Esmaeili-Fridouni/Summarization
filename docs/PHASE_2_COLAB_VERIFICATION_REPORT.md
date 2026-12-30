# SciSum Phase 2: CI and Colab verification report

2026-12-30. Evidence preservation and documentation only.

**Result: passed and complete.** GitHub Actions passed on both Python versions, and the real SciBERT model reproduced
the stored research values on a Colab GPU within the approved tolerances. The project owner ran the Colab notebook and
accepted its results. Phase 2 is not formally closed by this report.

All figures below were recomputed locally from the preserved `rows.csv` and the research files at the tested commit,
with a separate standard-library script that does not import `scisum`. The model was not run again.

## 1. GitHub Actions

[Run 52795161312](https://github.com/Alireza-Esmaeili-Fridouni/Summarization/actions/runs/52795161312), read through
GitHub's public API: workflow `CI`, a push to `scisum-phase-2-data-evaluation`, first attempt, conclusion `success`,
commit `92757e6c71e4d71a2216dff140e426829160497f`.

| Job (Ubuntu 24.04) | Result | Steps passed |
| --- | --- | --- |
| Python 3.11 | Success | Locked install, package install, `pip check`, Ruff lint and format, unit tests |
| Python 3.13 | Success | The same |

CI does not run the integration tests or the real model.

## 2. Archive integrity

| Archive | SHA-256 |
| --- | --- |
| Expected (the original Colab download) | `35ea2f65e958cfe19e5549de64c1ff088d793365d5c4084f277fa1038629c18c` |
| `phase2-bertscore.zip` as found in the repository root | `71c212a777c339935525ca5d2b36f2e04a5cfac9dc6d0d6864785bc626f76e79` |

**The local file is not the original archive, but its contents are.** It had been unpacked and zipped again on Windows:
its entries sit in an extra `phase2-bertscore/` folder and are marked as created on Windows, which the notebook's
`shutil.make_archive` on Linux does not do.

To test this, the archive was rebuilt from the 11 files, their stored timestamps and the format that `make_archive`
writes on Linux. The only unknown was the order of the files. One order gave **exactly the expected SHA-256**, so the
names, contents and timestamps of all 11 files are those of the original. The matching order is:

```text
comparison-20261230T201305/, smoke-20261230T201211/, install.log, gpu.log, packages.log, comparison.log,
checkout.log, clone.log, commit.log, smoke.log, comparison-20261230T201305/report.json,
comparison-20261230T201305/rows.csv, smoke-20261230T201211/report.json
```

The rebuilt archive is not kept in the repository. The local zip was not changed.

## 3. Environment

Both reports record the same environment.

| Item | Value |
| --- | --- |
| Commit | `92757e6c71e4d71a2216dff140e426829160497f`, clean checkout, equal to the expected commit |
| Python, platform | 3.13.18, Linux 6.6.159+ x86_64, glibc 2.39 |
| GPU | Tesla T4, `cuda:0`, CUDA 13.0 |
| torch | 2.14.1+cu130, the same before and after the installation |
| transformers, tokenizers | 5.24.1, 0.23.3 |
| bert-score, huggingface_hub, numpy | 0.3.13, 1.33.0, 2.4.6 |
| Model | `allenai/scibert_scivocab_uncased`, revision `24f92d32b1bfb0bcaf9ab193ff3ad01e87732fc1` |
| Scoring | 8 layers, batch size 64, `float32`, `sdpa` attention, no IDF, no baseline rescaling |
| Tokenizer | `BertTokenizer` (fast), 512 tokens including the two special tokens, cut on the right |
| Time | Smoke check 28.1 s, comparison run 101.2 s (including its own smoke check) |

`packages.log` lists all 708 installed packages. IDF and rescaling come from the code at the tested commit; the
reports do not record them.

**Inputs.** These SHA-256 values, with LF line endings, are in both reports and match the files at the tested commit.

| File | SHA-256 |
| --- | --- |
| `dataset/test_data.csv` | `299ed5723f6f7c81ccbdb971feece8eedb0ecee9695f25ffdf93c18e08aed072` |
| `results/result_summary.csv` | `eff95f8bab0685b4d0012ae492d8fe58d8ad64f78569223f54744a18e6207dde` |
| `results/Qwen2.5-1.5B-Instruct-evaluation.csv` | `378993f72532b51a2d821a36ffc90e0b7a0984017453e7c1fe6f89a4c2928d06` |
| `results/Qwen3-4B-evaluation.csv` | `94431c7f1e90e26a8255039f1e544a71bfa27f01baab0dd22f1e78de31dddca5` |

## 4. Results

**Smoke check: 9 of 9 passed,** in both runs with identical scores: layer count, identical text, related above
unrelated text, token counts, clipping at 512, clipped text equal to its prefix, empty text, repeatability, and
independence from batching.

**Rows: 8,896 of 8,896 scored,** four slices of 2,224. The IDs are unique and in the order of the test data, and the
stored values copied into `rows.csv` equal the research files.

### Historical parity: Qwen2.5-1.5B-Instruct

The mean of the rounded row scores against `result_summary.csv`, tolerance 0.001. **9 of 9 passed.**

| Prompt | Metric | Rescored mean | Stored summary | Difference |
| --- | --- | ---: | ---: | ---: |
| Standard | Precision | 0.633817 | 0.634 | -0.000183 |
| Standard | Recall | 0.691752 | 0.692 | -0.000248 |
| Standard | F1 | 0.660607 | 0.661 | -0.000393 |
| Chain of thought | Precision | 0.638992 | 0.639 | -0.000008 |
| Chain of thought | Recall | 0.691312 | 0.691 | +0.000312 |
| Chain of thought | F1 | 0.663286 | 0.663 | +0.000286 |
| DSP | Precision | 0.632991 | 0.633 | -0.000009 |
| DSP | Recall | 0.692336 | 0.692 | +0.000336 |
| DSP | F1 | 0.660458 | 0.660 | **+0.000458** |

- The largest difference is 0.000457733813. The summary has only three decimals, so differences of up to 0.0005 are
  expected from its rounding alone.
- **Per value, 20,015 of 20,016 match exactly** after rounding to three decimals. The exception is the F1 of
  `openreview:BklMjsRqY7` with the standard prompt: new 0.63750005, which rounds to 0.638, stored 0.637. The new value
  lies on a rounding boundary, so a tiny numerical difference is enough to change the last digit.
- No text in these three slices exceeds 512 tokens.

### Historical parity: Qwen3-4B, standard prompt, within the token limit

**All 5,352 values match exactly** after rounding: precision, recall and F1 of 1,784 rows. The tolerance of 0.001 per
value was not needed.

### Prefix-based similarity: Qwen3-4B, over the token limit

- **440 predictions have more than 512 tokens** (513 to 559). They are exactly the 440 rows stored with P = R = F1 = 0.
  All are non-empty. This exact match strongly supports the explanation that the old scorer failed on over-length text
  and its error handling stored zeros in place of scores. The original exception logs are unavailable, so the cause is
  inferred, not conclusively established for each row.
- They were rescored on their first 512 tokens. New means: **precision 0.369811, recall 0.615926, F1 0.461477**.
- These are new values with no valid historical counterpart. They are not part of the parity result.

## 5. What the results mean

| Kind of result | What it shows | What it does not show |
| --- | --- | --- |
| Historical parity | This setup reproduces the valid stored BERTScores | That the summaries are good |
| Prefix-based similarity | How similar the first 512 tokens are to the reference | A score for the whole text, or a corrected historical result |
| Factual accuracy | **Not measured** | BERTScore measures similarity of wording and meaning. A wrong statement can score high |

No tolerance was widened, and no stored historical result was changed.

## 6. Preserved evidence

Directory: [`scisum/reports/phase2/20261230T201305Z-colab-92757e6/`](../scisum/reports/phase2/20261230T201305Z-colab-92757e6/)

| File | SHA-256 |
| --- | --- |
| `comparison-20261230T201305/report.json` | `3188e211e7e477f26f812c8f3f6c5a3f6e535ae98f8e9f17ace6b8fe56f476f7` |
| `comparison-20261230T201305/rows.csv` | `bbe1bade0fc07f3d55e3eb45c24987e3994d8fcc4c3f9aac49a7c8ecb6ec1393` |
| `smoke-20261230T201211/report.json` | `71d44053ca427107bd00ff4f2f4b1a7751c6736010e438e381dd3aa08a829bd0` |
| `comparison.log` | `2c33073e5387f1fb4ffe6b2d04f8b1b1ca13e113b6119080d1929ab74d1ff4e6` |
| `smoke.log` | `3b9370371829aa2bd66eb3d822db9d439770809468688d27cba3294ed60f0e92` |
| `packages.log` | `e202f8db0d70a7aa7bdfeda3701531dbe401bbdaf04282687a3e2fe2bd412341` |
| `gpu.log` | `c85bf89e6be6acbe16893daf17c3d97fddf9bd07c3112444b0308a9e49d4a366` |
| `commit.log` | `3887e121df50f68e7ccd0f064a20bb35f90acf6b228cf717d7628bcc5a42a0ec` |
| `checkout.log`, `clone.log`, `install.log` (all empty) | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

- All 11 original files are kept, byte for byte. The three empty logs belong to commands that ran with `--quiet`.
- `SHA256SUMS` is the only added file. Check with `sha256sum -c SHA256SUMS` in that directory.
- **Line endings:** the files use LF. Git's `core.autocrlf` can check them out as CRLF on Windows, and the checksums then
  fail until the line endings are normalized.

**Sensitive information:** a pattern search for tokens, keys, passwords, e-mail addresses and personal paths, and a
reading of the reports and short logs, found none. `rows.csv` has public OpenReview IDs, scores and token counts, but no
paper or summary text. Paths in the logs are Colab's own (`/content`, `/root`).

## 7. Remaining limitations

- **One run on one GPU type.** Other GPUs, CPUs or library versions may differ slightly.
- **Colab's packages are recorded, not locked.** A later run may get other versions.
- **Two models were checked.** The other results with stored zeros attributed to scorer failures were not rescored: Qwen3-4B with the
  chain-of-thought and DSP prompts, Qwen2.5-0.5B, Qwen3-0.6B, Qwen3-1.7B and DeepSeek-R1-14B. Their stored BERTScore
  means remain invalid.
- **Token counts were checked for consistency only:** every clipped flag agrees with its count. They were not recomputed
  with a tokenizer.
- **The notebook's exit statuses are not in the archive.** The reports and logs record `passed`.
- **Not tested on Colab:** resuming after a disconnect, and the prediction store on Google Drive (P2-1).
- **Licensing is still unresolved,** as recorded in [`PROGRESS.md`](PROGRESS.md).

Earlier reports and reviews are unchanged. Where they call CI or Colab pending, they describe the state at their time.

## 8. Remaining steps to close Phase 2

Each needs the owner's approval.

1. Commit this report, `PROGRESS.md` and the evidence directory, staged by name. The local `phase2-bertscore.zip` and the
   six old Phase 0 run directories stay out.
2. Push the phase branch, and check CI for the new commit.
3. Merge into `scisum`.
4. Formally close Phase 2. The "Current Priority" section of `CLAUDE.md` still calls Phase 2 the next planned phase and
   should be updated then.
