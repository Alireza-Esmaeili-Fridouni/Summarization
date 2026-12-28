# Phase 1 plan: Core Package and CI

Prepared 2026-12-28. **Status: approved by the project owner on 2026-12-28.**
Result: [`PHASE_1_IMPLEMENTATION_REPORT.md`](PHASE_1_IMPLEMENTATION_REPORT.md).
Parent plan: [`SCISUM_MVP_PLAN_V2.md`](SCISUM_MVP_PLAN_V2.md). Progress: [`PROGRESS.md`](PROGRESS.md).

## Goal

An installable `scisum` package with three small, tested parts that later phases share: a paper
metadata schema, a prompt builder and a summary validator. A GitHub Actions workflow lints and
tests it.

**Not in this phase:** model loading, inference, training, data splits, arXiv/OpenReview
ingestion, FastAPI, Streamlit. Phase 0 stays closed: R3, R4 and R5 do not block this work.

## What the inspection found

Checks ran read-only or in a scratch directory, against the stored data.

| Finding | Effect on the plan |
| --- | --- |
| `config.py` holds the three prompts but needs `.env` tokens on import. `util.py` fills them | Copy the prompt text into the package; do not import the research modules |
| `scisum/` at the repository root is importable as an empty namespace package when nothing is installed. An installed package wins over it, even from the repository root | Always install the package; add a shadowing test |
| The Phase 0 scorer records the digest of `local.lock` in its manifest | Leave `local.lock` byte-identical; add a separate lock |
| The 149 Phase 0 unit tests pass with only pandas, pytest and pydantic installed, on Windows with Python 3.11 and 3.13 and LF line endings | CI can run them without the full evaluation stack |
| Ruff would report 28 issues in Phase 0 files and reformat 4 of them | Exclude Phase 0 files from lint; changing the scorer would require a new canonical run |
| Stored Llama 3.2 outputs often start with a leaked `assistant` line, and Qwen3 outputs with `</think>` | The validator rejects internal line breaks; clean decoding belongs to the Phase 3 engine |

## 1. Package structure

```text
scisum/src/scisum/
  __init__.py
  ingestion/
    __init__.py
    schemas.py        PaperMetadata
  summarization/
    __init__.py
    prompts.py        templates and build_messages()
    validation.py     validate_summary()
```

This follows the V2 layout. No base classes, registries, settings module or CLI: nothing needs
them yet.

## 2. Packaging and installation

- **Build backend:** setuptools with an explicit `src` layout. `build.lock` already pins it.
  Hatchling is equally good but adds a tool.
- **Runtime dependency:** `pydantic>=2.10,<3`, and nothing else.
- **`dev` extra:** add `pandas` (needed by the Phase 0 tests) and `ruff` to `pytest` and `uv`.
  The `eval` extra does not change.
- **Version:** `0.1.0.dev0`, leading to MVP v0.1 in Phase 5.
- **Locks:** `local.lock` and `build.lock` stay untouched. A new `requirements/dev.lock` is compiled
  with `local.lock` as a constraint. A trial added only `pydantic`, `pydantic-core`,
  `annotated-types`, `typing-inspection` and `ruff`, and changed no Phase 0 version. It can
  therefore be installed into the existing `.venv`.

Local setup, from `scisum/`:

```text
python -m pip install --require-hashes -r requirements/build.lock
python -m pip install --require-hashes -r requirements/dev.lock
python -m pip install --no-deps --no-build-isolation -e .
```

On Colab (later phases), notebooks install a pinned commit with pip and keep Colab's own packages.
No lock file is used there.

## 3. Paper metadata schema

`PaperMetadata` is a frozen pydantic model that rejects unknown fields.

| Field | Type | Rule |
| --- | --- | --- |
| `title`, `abstract` | `str` | Required; stripped; not blank |
| `source` | `"arxiv"` or `"openreview"` | Required |
| `url` | `HttpUrl` | Required |
| `authors`, `keywords` | `tuple[str, ...]` | Default empty; items stripped, blank items dropped |
| `year` | `int` or `None` | Optional; 1900 or later |

- **Absent keywords are an empty tuple.** They are never invented.
- **Inner whitespace is kept.** Collapsing it would change 667 of the 2,224 test abstracts, and so
  the historical prompts. Unwrapping arXiv's line breaks is the arXiv provider's job in Phase 4.
- **No host allowlist here.** URL routing and request safety belong to Phase 4.
- **Why pydantic:** FastAPI needs it in Phase 4, and Colab ships it. A standard-library dataclass
  would avoid the dependency now, but means hand-written validation that is replaced later.

## 4. Prompt building

`build_messages(paper, strategy)` returns the system and user messages as plain dictionaries,
ready for a tokenizer's chat template. Applying the template is Phase 3 work.

- Strategies are `standard` (default), `cot` and `dsp`, as a `StrEnum`.
- The wording is copied exactly from `config.py`, including its odd line break, to stay comparable
  with the stored results. A test reads `config.py` as text with `ast`, never importing it, and
  fails if the wording differs.
- **`dsp` without keywords raises a `ValueError`.** The caller must choose `standard` explicitly.
  A silent fallback would label standard results as `dsp` in a benchmark. The product uses
  `standard`, because arXiv has no author keywords.
- Keywords are joined with `"; "`, as in the dataset. Cleaning changes separators in 5 test rows
  and strips the title in 17, so those prompts differ trivially from the historical ones.

## 5. Summary validation

`validate_summary(text)` returns a frozen result: the stripped text, word count, sentence count and
a tuple of issues. It is valid when there are no issues. It never shortens or rewrites the text;
retrying is the engine's decision in Phase 3.

| Issue | Rule |
| --- | --- |
| `empty` | No letter or digit |
| `too_many_words` | More than 30 words |
| `multiple_sentences` | At least one sentence boundary inside the text |
| `multiple_lines` | A line break inside the stripped text |

**Words** are whitespace-separated tokens, so `state-of-the-art` counts as one. This matches the
V2 figures (1,210 train and 267 test references over 30 words). The historical `split(" ")` count
differs slightly on repeated spaces and line breaks, and remains in the Phase 0 scorer only.

**A sentence boundary** is `.`, `!` or `?`, optional closing quotes or brackets, whitespace, then a
capital letter or digit. Common abbreviations (`e.g.`, `i.e.`, `et al.`, `vs.`, `Fig.`) and single
initials are exempt. Decimals such as `3.5` are safe because no space follows the point. Missing
final punctuation is allowed: 271 test references have none.

**Evidence:** a prototype was compared with the stored spaCy sentence counts for the standard
prompt. Over 16 model files, agreement was at least 95% in 14; the others were Qwen2.5-0.5B (90%)
and Qwen3-1.7B (83%). Some differences come from line breaks, which have their own rule. In
Qwen2.5-1.5B, the four spaCy-only cases viewed looked like single sentences.

**Known limits:** a second sentence starting in lower case, or directly after an exempt
abbreviation, is missed. Labels such as `Summary:` are not flagged; revisit in Phase 3 if they appear.

**Alternatives:** spaCy or NLTK would add a model or data download to the serving path for little
gain here.

## 6. Tests

All tests run offline. The existing `tests/conftest.py` already blocks network connections.

- **`test_schemas.py`:** valid paper, blank title or abstract, bad URL, unknown source, absent keywords.
- **`test_prompts.py`:** wording matches `config.py`; all strategies; `dsp` without keywords fails;
  braces in an abstract are kept as they are.
- **`test_validation.py`:** exactly 30 and 31 words, abbreviations, decimals, two sentences, line
  breaks, empty text, and text returned unshortened.
- **`test_package.py`:**
  - *Independence:* no source file imports `google.colab` or mentions `/content`. A fresh process
    without the token variables imports every module and does not load torch, transformers or dotenv.
  - *Shadowing:* a fresh process started at the repository root, with `PYTHONPATH` cleared, imports
    `scisum.summarization.prompts` from the installed package.

`src` is deliberately not added to pytest's path, so a broken installation fails the tests.

## 7. Continuous integration

**Colab's Python version is 3.13**, checked on 2026-12-28 in two official sources:

- Google's [runtime version FAQ](https://research.google.com/colaboratory/runtime-version-faq.html)
  lists 2026.10, the newest pinnable runtime, with Python 3.13.18 on Ubuntu 24.04.
- Google's [backend-info repository](https://github.com/googlecolab/backend-info), last updated on
  2026-12-24, also reports 3.13.18.

Python 3.12 is left out: V2 asks for 3.11 and Colab's current version only.

`.github/workflows/ci.yml`:

- **Triggers:** push to `scisum` or `main`, pull requests, and manual runs.
- **Matrix:** Python 3.11 and 3.13 on `ubuntu-24.04`, matching Colab's system.
- **Steps:** check out, install the two locks, install the package (not editable, to test real
  packaging), `pip check`, `ruff check`, `ruff format --check`, then the unit tests.
- **Actions:** `actions/checkout@v7` and `actions/setup-python@v7`, the current major versions.
- **Permissions:** read-only repository access; no secrets.
- **Not run in CI:** the Phase 0 integration tests and full baseline, because they download metric
  code. CI therefore does not use the scorer's exit codes, and R3 stays deferred.

**Prepared is not executed.** The implementation can write the workflow and run the same commands
locally on Windows. Only a push, which needs your approval, runs it on GitHub. Until then, Linux
results are unverified and will be reported that way.

## 8. File changes

| File | Change |
| --- | --- |
| `scisum/src/scisum/` (6 files above) | New |
| `scisum/tests/unit/` (4 files above) | New |
| `scisum/requirements/dev.lock` | New |
| `.github/workflows/ci.yml` | New |
| `scisum/pyproject.toml` | Build system, dependency, `dev` extra, version, ruff settings |
| `scisum/README.md` | Setup, tests, lint; mark `local.lock` as the frozen Phase 0 environment |
| `.gitignore` | Ignore `scisum/build/`, `*.egg-info` and the ruff cache |
| `docs/PROGRESS.md` | Status, decisions and evidence |

Unchanged: research code, `dataset/`, `results/`, Phase 0 scripts, tests, configuration, reports and
both existing locks.

## 9. Implementation sequence

1. Packaging, `dev.lock`, empty package and `test_package.py`. Confirm the Phase 0 tests still pass.
2. Metadata schema with tests.
3. Prompt builder with tests.
4. Summary validator with tests.
5. Workflow file, README and `.gitignore`. Run the CI commands locally on 3.11 and 3.13.
6. Update `PROGRESS.md` and present the result for review.
7. After your approval: commit, push, and check the first CI run.

## 10. Key risks

| Risk | Response |
| --- | --- |
| Something passes on Windows but fails on Linux | A dry run resolved `dev.lock` for Linux on both versions; the first CI run settles the rest |
| The sentence rule misjudges unusual text | Documented limits; the rule is one function and easy to replace |
| Colab moves to a new Python version | Update the matrix when Colab changes; recheck at Phase 3 |
| A push includes the six untracked Phase 0 run directories | Stage files by name, as `PROGRESS.md` already requires |

## 11. Acceptance criteria

Before the push:

- [ ] The package installs from the locks, and `pip check` is clean, on 3.11 and 3.13.
- [ ] All unit tests, old and new, pass with no model, network or `.env`.
- [ ] The independence and shadowing tests pass.
- [ ] Ruff passes on the new code.
- [ ] Phase 0 scripts, configuration, locks and reports are unchanged in Git.

After an approved push:

- [ ] The GitHub Actions run passes on 3.11 and 3.13.

The phase closes when both groups are met and you approve it. Minor edge cases go to the
technical-debt list instead of holding it open.

## Decisions for approval

1. Pydantic as the only runtime dependency.
2. A separate `dev.lock`, with Phase 0's locks frozen.
3. `dsp` without keywords is an error, not a silent fallback.
4. The word and sentence rules in section 5.
5. CI on Python 3.11 and 3.13, with Phase 0 files excluded from lint.
