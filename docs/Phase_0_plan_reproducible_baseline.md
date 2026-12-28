# Phase 0 plan: reproducible baseline

**Gate:** nothing starts until you confirm both exposed Hugging Face tokens are revoked and you approve this plan. No commit, push or Phase 1.

## What read-only checks already show
- Branch `scisum` matches `origin/scisum`; only `CLAUDE.md` and `docs/` are untracked.
- All 16 result files have 2,224 rows whose URLs and references match `test_data.csv`.
- Means of the stored score columns match `result_summary.csv` within 0.001 for its 9 models, except word counts for three.
- Those three (Falcon3-1B, Falcon3-7B, Qwen2.5-7B) match if an empty output counts as 0 words; the stored column counts it as 1.
- This checks averaging only. ROUGE and BLEU have **not** yet been re-scored from text.

## 1. Python environment
- Use the installed Python 3.11.1 explicitly (`py -3.11 -m venv .venv`); the default is 3.15.
- No torch, transformers, spaCy or BERTScore locally in this phase, so no model is downloaded.

## 2. Dependencies
- `pyproject.toml` declares only `eval` (pandas, evaluate, rouge-score and what they need) and `dev` (pytest, uv).
- Lock to `requirements/local.lock` with `uv pip compile --universal`, so later Linux CI can share it.
- Alternative: `pip-tools`, more familiar but its lock is specific to one platform.
- Install from the lock only; the project is not packaged until Phase 1.
- Colab (from Phase 2): keep its CUDA torch, never install the local lock there, and record installed versions per run.

## 3. Files
- Create `pyproject.toml` and `requirements/local.lock`.
- Create `scripts/rescore_predictions.py` and `tests/test_rescore.py`, with tiny synthetic data.
- Create `reports/phase0/` (score CSV and JSON manifest) and `docs/PHASE0_BASELINE.md` (commands and findings).
- Edit `.gitignore` (add `.venv/`, `__pycache__/`, `.pytest_cache/`) and add a short baseline section to `README.md`.
- Leave research code, notebooks, `dataset/` and `results/` unchanged.

## 4. Re-scoring stored predictions
- Replicate `evaluation.py`: empty output scores 0, ROUGE rounded to 3 decimals per row, BLEU unrounded, then average.
- Do not import `evaluation.py`: it pulls in torch and spaCy. The cost is a few duplicated lines.
- Read text without pandas NaN conversion, and turn CRLF back into LF before scoring.
- Acceptance file: Qwen2.5-1.5B-Instruct (in the summary table, with many multi-line outputs).
- Then run all 16 files: 9 compared with the summary and stored rows, 7 with stored rows only (includes Qwen2.5-0.5B).
- BERTScore and sentence counts are not recomputed; BERTScore belongs to Phase 2 on Colab.
- The manifest records commit, input hashes (LF-normalized), package versions and metric-script revision.

## 5. Tests and acceptance
- A fresh 3.11 environment installs from the lock and `pip check` passes.
- Unit tests pass offline: empty text, literal "nan"/"NA", CRLF, rounding, row mismatch, tolerance failure.
- Nine values (ROUGE-1, ROUGE-L, BLEU × 3 prompts) for the acceptance file are within 0.001, or the difference is explained.
- Every other difference is reported; the tolerance is never loosened to pass.
- Two runs give identical scores, and `git status` shows no change to protected files.

## 6. Risks
- Original metric library versions were not recorded, so scores may differ.
- `evaluate` downloads metric code from the Hugging Face Hub on first use (not a model). I will pin its revision.
- `test.ipynb` records an `evaluate` version error (`use_auth_token`), so compatible versions must be confirmed at install.
- Git converts the CSVs to CRLF on this machine; unhandled, this can change hashes and scores.
- A root folder named `evaluation/` would shadow `evaluation.py`, so the script goes in `scripts/`.
- No code here builds `result_summary.csv`; the empty-output word rule is inferred.
- `CLAUDE.md` and `docs/` are untracked, so a fresh clone lacks them until you approve a commit.
