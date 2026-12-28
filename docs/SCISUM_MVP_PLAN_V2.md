# SciSum MVP plan v2 (approved with revisions, 2026-12-25)

Revises `docs/SCISUM_AUDIT_AND_MVP_PLAN.md` and supersedes it, and the handoff, where they differ. No project code or model has been run.

Structural revision (2026-12-25, approved with the Phase 0 plan): the new application lives in `scisum/`. Progress is tracked in `docs/PROGRESS.md`.

## Repository layout
- `scisum/` is the root of the new application, with its own `pyproject.toml`, lock files and README.
- All new source, scripts, tests, configs, notebooks, reports and application components go inside it.
- Research code, notebooks, `dataset/` and `results/` stay in place, unmoved and uncopied. The application reads them through configurable, read-only paths.
- New evaluation results go in `scisum/reports/`.
- `CLAUDE.md` and planning documents stay at the root and in `docs/`; `.gitignore` and GitHub Actions stay at the root.
- Directories are created when a phase needs them, not before.

## What changes from v1
- Model work moves from local CPU to Colab GPU; the laptop is for code, tests and light debugging.
- Real QLoRA fine-tuning is now in the roadmap, with a baseline comparison.
- A validation split is added; the existing test split is frozen as a historical benchmark.
- arXiv ships first (v0.1); OpenReview follows and completes the scope in `CLAUDE.md`.
- CI starts in Phase 1; Hugging Face Hub holds model artifacts.

## Before Phase 0
- Revoke the two Hugging Face token-shaped strings in Git history (commits `ab4f1f9`, `d913ac7`). History will not be rewritten, so revoking is the fix.

## Known facts that shape the plan
- Data: 8,896 train and 2,224 test rows.
- 1,210 train references (13.6%) and 267 test references (12.0%) exceed 30 words.
- The test split was already used to compare prompts and models.
- arXiv gives no author keywords, so production input is title and abstract only.
- OpenReview's API returned 403 `ChallengeRequiredError` from this machine.
- The local GPU has 2 GB VRAM.

## Where each job runs
- **Local (VS Code):** package, unit tests, API, UI, small CPU smoke tests.
- **Colab GPU:** benchmarking, SFT, evaluation, batch inference. Start on Colab Free; consider a paid tier only if a run cannot finish with checkpoint and resume, or no GPU is available.
- **GitHub:** source, CI, image builds.
- **Hugging Face Hub:** adapters, merged model, model card.
- **Cloud:** the permanent FastAPI and Streamlit service.

## Architecture
Paths in this section are relative to `scisum/`.

- `src/scisum/ingestion/`: URL router, arXiv provider, metadata schema (OpenReview later).
- `src/scisum/summarization/`: prompts, model loader, engine, output validation.
- `src/scisum/data/` and `evaluation/`: split manifests, metrics, comparison reports.
- `src/scisum/training/`: SFT formatting, QLoRA training, resume, adapter merge.
- `src/scisum/api/`: FastAPI. `app/streamlit_app.py`: UI that calls the API over HTTP.
- `notebooks/`, `configs/`, `tests/`: entry points, run settings, tests.
- Existing scripts, notebooks, `dataset/` and `results/` stay where they are, unchanged.

Serving flow: URL → router → arXiv metadata → prompt → engine → validation → API → UI.

Offline flow: split manifests → training or inference → metrics → report → Hub.

### Boundaries
- `src/` never imports `google.colab` or uses `/content` paths; a test enforces this.
- Notebooks only install a pinned commit, mount Drive, load secrets and call package commands.
- The package reads credentials from environment variables; Colab Secrets supplies them in notebooks.
- One engine serves evaluation and the API, so measured behaviour matches the product.

## Technical decisions
- **Model size:** 0.5–2B instruct models, so the fine-tuned model can plausibly serve on CPU. Candidates: `Qwen2.5-0.5B-Instruct`, `Qwen2.5-1.5B-Instruct` (both Apache 2.0), `gemma-3-1b-it`, `Llama-3.2-1B-Instruct` (both gated). Recheck the list at Phase 3. Larger models would score better perhaps, but cost more to serve.
- **Fine-tuning:** QLoRA with Transformers, PEFT, bitsandbytes and TRL's `SFTTrainer`. Alternatives: plain `Trainer` (more custom code), full fine-tuning (more memory), Unsloth (extra dependency).
- **Training input:** standard prompt, title and abstract, the model's own chat template, loss on the summary only. No keyword prompt, because arXiv has none.
- **Splits:** hold out 10% of train (seed 42) as validation. Store ID lists and hashes in `scisum/splits/`; original CSVs stay untouched.
- **Test sets:** the existing 2,224-row split is a historical benchmark, not an unbiased held-out set. An independent external set is planned for future evaluation, never used for any selection. Preferred source: ICLR papers newer than 2024 with author TL;DRs, if OpenReview access allows. Fallback: a small hand-referenced set of recent arXiv papers across fields.
- **Latency:** under 30 s per summary on CPU is a preference, not a gate. It is measured and reported.
- **Hub visibility:** model repos stay private until licensing is verified.
- **Long references:** remove targets over 30 words from training only. Validation and test stay whole, with a ≤30-word subset also reported.
- **GPU precision:** 4-bit NF4; use fp16 compute on a T4, which lacks native bfloat16.
- **Checkpoints:** periodic saves to Google Drive, keeping the last few; finished adapters go to a private Hub repo. Each run records a config hash and resumes only on a match.
- **Served model:** merge the adapter and evaluate that exact artifact at serving precision. 4-bit GPU scores do not describe CPU serving.
- **Generation:** greedy, a short token cap, left padding for batches; at most 2 retries; never truncate.
- **Dependencies:** `scisum/pyproject.toml` with extras `inference`, `train`, `eval`, `api`, `ui`, `dev`. Lock local versions; on Colab keep its CUDA torch and record installed versions.
- **Tracking:** JSON run manifests and CSV reports. MLflow and DVC are deferred until these prove insufficient.

## Phases and acceptance criteria
Each phase ends with your review. Pushes need your approval, and Colab runs only pushed commits.

### Phase 0: Reproducible baseline
- You confirm the tokens are revoked.
- A clean Python 3.11 environment installs from a lock file (`scisum/requirements/local.lock`).
- ROUGE and BLEU re-scored from one stored result file match `result_summary.csv` within 0.001, or the difference is explained.

### Phase 1: Core package and CI
- Tests pass with no model, network or `.env`.
- The Colab-independence test passes.
- CI runs lint and tests on 3.11 and on Colab's current Python version.

### Phase 2: Data splits and evaluation harness
- Split files regenerate identically and share no URL, title or abstract.
- Metric errors raise instead of becoming zeros.
- Prediction runs save incrementally and skip finished IDs after a restart.
- BERTScore matches the stored value within 0.001 on Colab, or the difference is explained.
- The external test set is designed in writing: source, size, reference authorship, overlap checks and freeze rule.

### Phase 3: GPU baseline on Colab
- Candidates run on validation only, with standard and CoT prompts.
- Each run records commit, model revision, data hash, settings, GPU and package versions.
- The report gives ROUGE, BLEU, BERTScore, first-attempt compliance, latency and peak memory.
- Finalists also have measured CPU latency and RAM, with a lightweight CPU smoke test. Missing the 30 s preference does not fail the phase. You choose the model.

### Phase 4: arXiv ingestion and FastAPI
- Mocked tests cover valid, invalid, not found, incomplete and rate-limited cases.
- Host allowlist, timeouts, redirect control and arXiv rate limits are in place.
- - `GET /health` and `POST /summarize` pass with a fake model; one real URL works end to end on either CPU or GPU. Lightweight CPU smoke tests remain required.

### Phase 5: Streamlit (MVP v0.1, base model)
- URL in; summary, title, source link, model, word count, validation status and latency out.
- The summary is labelled as based on title and abstract.
- Errors read clearly, and one documented local command starts both services.

### Phase 6: Fine-tuning on Colab (needs Phases 2–3 only)
- A small smoke run completes before the full run.
- A deliberately interrupted run resumes from its checkpoint at the right step.
- Settings are chosen on validation only.
- Adapter, tokenizer, config, loss history and manifest are in the private Hub repo.

### Phase 7: Comparison and model release
- Base and fine-tuned versions of the same model use identical test rows, prompt and generation settings.
- The historical benchmark is run only after both configurations are frozen, and is labelled as such.
- The external set, once frozen, is reported separately; no generalization claim is made without it.
- The report gives metric differences with paired bootstrap 95% intervals, compliance and latency.
- You blind-rate factual errors on 50 test papers.
- A negative result is reported as it is.
- The app switches only if quality and compliance do not drop and factual errors do not rise.
- A model card states base revision, data, results, licence and limits.

### Phase 8: Permanent deployment
- You choose the cloud provider and budget at the start of this phase.
- CI builds the Docker image; releasing it needs your approval.
- A public URL passes a health check and a real summary request.
- The model revision is pinned, secrets stay in the platform's store, and requests are rate limited.
- Restart, rollback and running cost are documented.

### Phase 9: OpenReview
- Access works through an official route within OpenReview's terms, without bypassing the challenge.
- Mocked tests and one live fetch pass. If access stays blocked, the gap is documented.

## Risks and limits
- Colab GPU type, session length and availability vary, especially on the free tier.
- Training data is ICLR machine-learning papers; quality on other arXiv fields is unknown. Add a small non-ML sanity check.
- Base models may have seen these papers in pretraining.
- Dataset and base-model licences must be checked before anything is made public; the repo has no LICENSE.
- CPU serving may miss the latency target; llama.cpp or a smaller model are fallbacks.

## Approved decisions (2026-12-25)
- Start on Colab Free.
- Benchmark `Qwen2.5-0.5B-Instruct` with the other candidates.
- The 30 s CPU latency target is a preference; keep lightweight CPU smoke tests.
- Hugging Face model repos stay private until licensing is verified.
- Cloud provider and deployment budget are decided in Phase 8.
- The existing test split is a historical benchmark; an independent external set is planned.
- Phase 0 starts only after the exposed tokens are confirmed revoked.
