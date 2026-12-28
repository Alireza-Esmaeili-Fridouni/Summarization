# SciSum audit and MVP plan

Based on reading the code and analysing stored data. No project code or model was run.

## Urgent
- Git history, including `main`, holds **two Hugging Face token-shaped strings** in old notebooks (commits `ab4f1f9`, `d913ac7`). Revoke those tokens now. I did not print or test them.
- **OpenReview's API returned 403 `ChallengeRequiredError`** to anonymous requests from this machine (v1 and v2). arXiv's API responded.

## Current architecture and workflow
- Data: `data_collector/` → `dataset/` CSVs → `data-processing.ipynb` (24,478 raw → 11,120 clean → 8,896 train / 2,224 test).
- Inference: `main.py` → `SummarizationPipeline` → `SummarizerLLM` → `Loader`, over three prompts.
- Evaluation: `evaluation.py` adds BLEU, ROUGE, SciBERT BERTScore and counts, saved to `results/`.
- `summarization.ipynb` is earlier Colab work with a different evaluation; no code here builds `result_summary.csv`.

## 1. Reusable
- Three prompts (`config.py`) and message builders (`util.py`).
- Loading and single-item generation (`llm_loader.py`, `summarizer.py`), after fixes.
- Metric functions, dataset splits and 16 stored result files.
- Train and test share no URL, title or abstract.

## 2. Code and architecture issues
- Importing `config.py` needs two env vars, including an unused `OPENAI_KEY`.
- `Loader` builds code with `eval`; the `pipeline` mode returns no tokenizer and breaks the caller.
- The "qlora" path adds untrained LoRA layers: overhead, no training.
- Batched generation never sets left padding. Falcon 1B/7B outputs are about 75% empty, and the pattern fits right padding at batch size 4.
- Chat-templated text is tokenized again, which likely duplicates the BOS token on some models.
- No explicit sampling setting; `max_new_tokens=512` for a 30-word target.
- DeepSeek and Qwen3 outputs contain `<think>` reasoning, so their scores do not measure summaries. Llama 3.2 outputs include a stray `assistant` header.
- `evaluation.py` turns BERTScore errors into zeros, and counts words by single spaces only.
- `main.py` runs on import; there are no tests.
- The test split was used to compare prompts and models, and no validation split exists.

## 3. Dependencies and reproducibility
- Nothing is pinned, and there is no requirements file.
- Default Python is 3.15 with only pip; 3.11 has pandas but no torch or transformers.
- `test.ipynb` records an `evaluate` / `huggingface_hub` version error.
- Collector scripts expect filenames that are not committed; the step that merges the raw data is missing.
- Model revisions and generation settings were not saved with results.

## 4. Missing for the MVP
- URL router, arXiv and OpenReview providers, metadata schema.
- Output validation with a bounded retry.
- Single-paper engine, FastAPI, Streamlit, tests, pinned environment, updated README.
- A LICENSE decision.

## 5. Model and hardware risks
- This machine: i7-7500U (2 cores), 31.5 GB RAM, GTX 950M with **2 GB** VRAM.
- The GPU is too small for most benchmarked models and may not work with current CUDA or bitsandbytes builds. Plan for CPU.
- CPU latency is unmeasured. Stored scores came from 4-bit runs, so CPU quality may differ.
- Gemma and Llama are gated and have their own licence terms.
- arXiv supplies no author keywords, so production uses the standard prompt.

## 6. Plan (each phase ends for your review)

**Phase 0: Baseline**
- Python 3.11 virtual environment with pinned versions.
- Accept: a clean install works; re-scoring one stored result file matches `result_summary.csv` within 0.001.

**Phase 1: Core package (`src/scisum/`)**
- Move prompts and schema; add word and sentence validation. Keep the research scripts.
- Accept: unit tests pass with no model and no `.env`.

**Phase 2: arXiv ingestion**
- Host allowlist, ID parsing, timeouts, redirect control, rate limiting.
- Accept: mocked tests cover valid, invalid, not found, incomplete and rate-limited cases; one live fetch works.

**Phase 3: Model and engine**
- Compare `gemma-3-1b-it`, `Llama-3.2-1B-Instruct` and `Qwen2.5-1.5B-Instruct` on 50 papers held out from train.
- Accept: a report of latency, peak RAM, compliance and ROUGE; you choose the model.
- Accept: the engine loads once, never truncates, and reports validation status after at most 2 retries.

**Phase 4: FastAPI**
- `GET /health` and `POST /summarize`.
- Accept: tests with a fake model cover success and each error; one real arXiv URL works end to end.

**Phase 5: OpenReview**
- Try the official client with your account, credentials kept in `.env`. Do not bypass the challenge.
- Accept: access is confirmed within OpenReview's terms; mocked tests and one live fetch pass.
- Fallback: ship arXiv first. This would leave one MVP criterion unmet.

**Phase 6: Streamlit**
- Accept: URL in; summary, title, source, model, word count and latency out, labelled as based on title and abstract.

**Phase 7: Packaging**
- README, one local run command, CI, Dockerfile (Docker is not installed here, so CI would build it).
- Accept: a fresh clone runs from the README; CI is green.

## Decisions for you
- What latency is acceptable per summary? I suggest under 30 s on CPU.
- OpenReview: use your account, or ship arXiv first?
- Stay with Transformers (my suggestion, reuses code), or use llama.cpp for faster CPU inference if the target is missed?
- Keep working on the current `scisum` branch (my suggestion)?
