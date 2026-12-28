# Project Instructions

## Project Goal
Transform this research-oriented scientific paper summarization repository into a production-oriented end-to-end AI portfolio project.

Read docs/SciSum_Project_Handoff.md and docs/SCISUM_MVP_PLAN_V2.md before starting work.
Where they differ, the V2 plan wins.

## Repository Layout
- `scisum/` is the root of the new end-to-end application. All new source code, scripts,
  tests, configs, dependency files, notebooks, reports and application components go inside it.
- The Python package lives at `scisum/src/scisum/`.
- `scisum/` has its own `pyproject.toml`, lock files and README.
- Research code, notebooks, `dataset/` and `results/` stay where they are. Do not move,
  overwrite or duplicate them; read data and predictions through configurable, read-only paths.
- New evaluation results go in `scisum/reports/`.
- `CLAUDE.md` and planning documents stay at the repository root and in `docs/`. Repository-level
  infrastructure (`.gitignore`, future GitHub Actions) may stay at the root.
- Create only the directories and files the current phase needs.
- Progress, decisions and the next task are tracked in `docs/PROGRESS.md`.

## Development Rules
- Preserve existing research code, datasets and evaluation results.
- Work incrementally on small, testable tasks.
- Explain the implementation plan before major changes.
- Reuse existing code whenever practical.
- Avoid unnecessary dependencies and overengineering.
- Use modular Python, type hints and clear naming.
- Write unit tests for new functionality.
- Never commit credentials or secrets.
- Do not claim tests passed unless they were executed.
- Do not commit or push without my approval.
- Explain technical decisions and alternatives.

## MVP Scope
- Accept a scientific paper URL.
- Retrieve paper metadata from arXiv first (v0.1); add OpenReview in a later phase.
- Generate a one-sentence summary of at most 30 words using an open-weight LLM.
- Validate the generated output.
- Expose the functionality through FastAPI and Streamlit.
- Fine-tune with QLoRA and compare against the base model.

## Execution Environments
- Local machine (VS Code): development, unit tests, lightweight CPU smoke tests.
- Google Colab GPU: benchmarking, SFT, evaluation, inference. Start on Colab Free.
- GitHub: version control and CI/CD. Hugging Face Hub: model artifacts.
- The core package must not depend on Colab; notebooks are entry points only.

## Decisions
- Benchmark candidates include Qwen2.5-0.5B-Instruct.
- A 30-second CPU latency is a preference, not a blocking criterion.
- Hugging Face model repositories stay private until licensing is verified.
- Cloud provider and deployment budget are decided in Phase 8.
- The existing test split is a historical benchmark; plan an independent external test set.
- Never rewrite Git history.

## Current Priority
Phase 0 (reproducible baseline) is complete and was approved by the project owner on 2026-12-28.
Phase 1 (Core Package and CI) is complete and was approved by the project owner on 2026-12-28.
Phase 2 (Data Splits and Evaluation Harness) is the next planned phase. Its planning and its
implementation each need separate approval. Do not start either without it.

## Development Philosophy and Phase Completion Policy

SciSum is a pragmatic, production-oriented AI engineering portfolio project, not a mission-critical enterprise system.

Prioritize delivering a complete, functional, testable, and reproducible end-to-end product over achieving perfection within each individual phase.

- A phase does not need to be defect-free before development proceeds.
- Evaluate issues according to their practical impact, likelihood, and relevance to the approved phase objectives.
- Block phase completion only for material issues involving security, data integrity, scientific correctness, essential functionality, or downstream development.
- Non-critical edge cases, optional optimizations, architectural improvements, and technical debt should normally be documented and deferred.
- Do not repeatedly reopen completed work without evidence of a material regression.
- Avoid excessive review-remediation-review cycles.
- Do not introduce unnecessary complexity solely to address unlikely failure scenarios.
- Maintain a documented technical-debt backlog.
- Revisit deferred issues when they become relevant or during final product hardening.
- Distinguish sufficient engineering quality from theoretical perfection.
- The project owner may explicitly accept documented limitations and authorize progression to the next phase.

The primary measure of success is meaningful progress toward a complete, demonstrable, and professionally credible AI engineering product.

## Git Branching and Phase Integration Policy

SciSum follows a phase-based Git branching strategy to keep development isolated, reviewable, and reproducible.

- The main branch preserves the original research project and must remain independent from SciSum development.
- The scisum branch is the primary integration branch for the SciSum application.
- Starting with Phase 2, each new development phase must have its own dedicated branch.
- Create each phase branch from the latest approved state of scisum.

### Branch Naming Convention

Use descriptive branch names following this pattern:

scisum-phase-<number>-<short-description>

Examples:

- scisum-phase-2-data-evaluation
- scisum-phase-3-gpu-baseline
- scisum-phase-4-arxiv-api

### Development and Integration Rules

- Perform implementation, testing, documentation, and independent code review within the dedicated phase branch.
- Keep commits focused on the objectives of the current phase.
- Push phase branches only with explicit owner approval.
- Verify the relevant CI checks on the phase branch.
- Merge a phase branch into scisum only after its acceptance criteria are sufficiently satisfied and the owner explicitly approves the merge.
- Create the next phase branch from the updated, approved scisum branch.
- Never merge scisum or any phase branch into main without separate, explicit owner approval.
- Do not merge main into scisum or its phase branches without explicit owner approval.
- Do not rewrite Git history, force-push, or delete branches without owner approval.

### Transition Policy

Phases 0 and 1 retain their existing commit history on scisum.

Do not retroactively create branches or reorganize completed work.

The separate phase-branch strategy becomes effective starting with Phase 2.

This branching policy must complement the existing Development Philosophy and Phase Completion Policy without introducing unnecessary review cycles, administrative overhead, or excessive complexity.
