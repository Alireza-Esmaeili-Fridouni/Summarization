# Phase 1 implementation report: Core Package and CI

2026-12-28. Plan: [`PHASE_1_PLAN.md`](PHASE_1_PLAN.md), approved by the project owner the same day.

**Status: implemented and verified locally; awaiting owner review.** Nothing is staged, committed
or pushed. The GitHub Actions workflow has never run, so Phase 1 is not complete.

## What was built

- **`scisum.ingestion.schemas`:** `PaperMetadata`, a frozen pydantic model. Absent keywords are an
  empty tuple.
- **`scisum.summarization.prompts`:** the three research prompts, word for word, and
  `build_messages()`. The `dsp` prompt raises a `ValueError` for a paper without keywords.
- **`scisum.summarization.validation`:** `validate_summary()` reports `empty`, `too_many_words`,
  `multiple_sentences` and `multiple_lines`. It never shortens the text.
- **Packaging:** setuptools with a `src` layout, version `0.1.0.dev0`, and pydantic as the only
  runtime dependency. The new `dev.lock` leaves the Phase 0 locks untouched.
- **CI workflow:** lint and unit tests on Python 3.11 and 3.13, on Ubuntu 24.04.

One small addition to the plan: `authors` and `keywords` reject a single string with a clear message.

## Verified locally

All on the development machine (Windows 10). The two clean environments ran the workflow's commands
in fresh LF clones of `HEAD` with the new files copied in.

| Check | Python 3.11.1, clean | Python 3.13.18, clean | Project `.venv` (3.11.1) |
| --- | --- | --- | --- |
| Install from `build.lock` and `dev.lock` with hashes | Passed | Passed | Passed, on top of the Phase 0 packages |
| Package install, no build isolation | Non-editable, passed | Non-editable, passed | Editable, passed |
| `pip check` | Clean | Clean | Clean |
| Ruff lint and format | Passed | Passed | Passed |
| Unit tests | 198 passed | 198 passed | 198 passed |
| Phase 0 integration tests | Not run | Not run | 21 passed |

The 198 unit tests are the 149 from Phase 0 and 49 new ones.

- **Shadowing:** with the package uninstalled, the import tests fail, so they do detect the problem.
- **Lint rerun:** the first lint run in the clones failed on copied files in `build/`, because the
  updated `.gitignore` was missing there. With it, lint passes.
- **Workflow file:** it parses as YAML, and the `v7` tag exists for both actions.
- **Protected files:** Git shows no change to research code, `dataset/`, `results/`, or the Phase 0
  scripts, configuration, tests, reports and locks.

### Checks on the stored research data

- **Prompts:** over the 2,224 test rows, 2,207 `standard` and `cot` prompts and 2,202 `dsp` prompts
  are identical to the research code's. The rest differ only through the cleaning of titles and
  keywords described in the plan.
- **Sentence rule:** agreement with the stored spaCy counts for the standard prompt was at least 95%
  for 14 of 16 models. The others were Qwen2.5-0.5B (90%) and Qwen3-1.7B (83%).
- **Low validity of some stored outputs is expected.** For example, 0.7% of Llama-3.2-3B outputs and
  no Qwen3-1.7B outputs pass, mostly because of leaked `assistant` or `</think>` lines. These
  figures describe the old decoding, not the models.

## Not verified

- **GitHub Actions:** no run exists. It needs an approved commit and push.
- **Linux:** the package and tests have not run there. Only a dry run of the lock resolved.
- **Google Colab:** installation there has not been tried. Python 3.13 was tested on Windows only.
- **Python 3.12:** allowed by `requires-python`, but not tested.
- **Full Phase 0 baseline:** not rerun, because its code, inputs and lock did not change.

## Known limitations, deferred

| Limitation | Revisit when |
| --- | --- |
| A second sentence is missed if it starts in lower case or follows an exempt abbreviation or initial | Phase 3, on real model output |
| Labels such as `Summary:` are not flagged | Phase 3, if they appear |
| Actions are pinned to major versions, not commit hashes | Final hardening |

## Changed files

- **New:** `.github/workflows/ci.yml`; `scisum/src/scisum/` (6 files);
  `scisum/tests/unit/test_package.py`, `test_prompts.py`, `test_schemas.py` and
  `test_validation.py`; `scisum/requirements/dev.lock`; `docs/PHASE_1_PLAN.md`; this report.
- **Modified:** `scisum/pyproject.toml`, `scisum/README.md`, `.gitignore`, `docs/PROGRESS.md`.

`HEAD` is still `265419054aa567df3544cb5f5b2f0cd6e19e229e` on `scisum`. The six untracked Phase 0 run
directories were there before and are untouched.

## Remaining before closure

1. Owner review.
2. An approved commit, staging files by name, and an approved push.
3. A passing GitHub Actions run on both Python versions.
4. Formal closure by the owner.
