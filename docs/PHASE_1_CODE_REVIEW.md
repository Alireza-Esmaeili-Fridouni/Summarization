# SciSum Phase 1 independent code review

**2026-12-28 · GO: Ready for owner-approved local commit.**

Phase 1 meets the local acceptance criteria in the [approved plan](PHASE_1_PLAN.md). No material blockers were found. Fresh locked, non-editable installs on Windows passed all 198 unit tests on both Python 3.11 and 3.13, with clean `pip check`, Ruff lint and Ruff formatting. The 21 Phase 0 integration tests passed in the existing Python 3.11 environment with a temporary Hugging Face cache. GitHub Actions has yet to run for SciSum, and Phase 1 remains open.

## Git state and scope

- Branch `scisum`, `HEAD` `265419054aa567df3544cb5f5b2f0cd6e19e229e`, two commits ahead of the local tracking ref `origin/scisum` (`6f88710`). The index contains no staged changes. `HEAD` documents Phase 0 closure and follows the baseline commit `d38d70030cc893918c780e396d42c374f2fbd92b`.
- The four modified tracked files are `.gitignore`, `docs/PROGRESS.md`, `scisum/README.md` and `scisum/pyproject.toml`. The Phase 1 additions under review are the CI workflow, two Phase 1 planning and implementation documents, six package files, four unit test files and `scisum/requirements/dev.lock`.
- The protected research code, notebooks, datasets, historical results and existing Phase 0 scripts, configuration, reports, tests and locks have no Git changes against the closed baseline. Raw Git blob comparisons also confirmed `build.in`, both frozen locks, and the canonical pointer, manifest and scores are byte-identical to `d38d700`. The two canonical report files match the checksums in `latest.json`.
- The six pre-existing untracked Phase 0 runs under `scisum/reports/phase0/runs/` are `20261225T000000000000Z-pre-remediation`, `20261227T194448055932Z-7f67`, `20261227T195001674944Z-562f`, `20261227T201145307099Z-9bf3`, `20261227T234628758092Z-facb` and `20261227T235119139215Z-0c8f`. They are outside the Phase 1 change set. Git has no earlier blob for those files. Their hashes and timestamps matched at the start and end of the review.

## Assessment against the plan

| Area | Independent assessment |
| --- | --- |
| Package and imports | Setuptools discovers the regular package under `src/`. Pydantic is the only direct runtime dependency. From the repository root, an interpreter with site loading disabled finds the outer `scisum/` namespace, while both non-editable installs resolve to their own `site-packages`. Pytest leaves `src` off its configured import path, so the import tests exercise package installation. |
| Metadata | `PaperMetadata` is frozen and forbids extra fields. It validates required nonblank title and abstract, the source enum, HTTP(S) URL and optional year at or above 1900. It strips text at the edges and preserves internal whitespace. Omitted authors and keywords become empty tuples, and blank items are discarded. URL routing and host allowlisting are deferred to Phase 4. |
| Prompts | The system instruction and three templates match the research literals, including the intentional whitespace, as verified by AST comparison without importing the research configuration. A read-only check over all 2,224 historical rows reproduced 2,207 exact matches each for standard and CoT, and 2,202 for DSP. The remaining differences are explained by the approved input cleaning. DSP raises `ValueError` for empty keywords, preserving strategy labels in downstream comparisons. |
| Summary validation | The frozen result reports counts and issues. `split()` implements the approved whitespace word count and the limit is inclusive at 30. The punctuation rule handles the approved abbreviation, initial and decimal cases, and missing final punctuation is accepted. Internal line breaks and text without alphanumeric content are flagged. The returned text is edge-trimmed and otherwise preserved, including overlong or invalid output. |
| Lock compatibility | For Python 3.11 and 3.13, evaluating the lock markers for Windows and Linux found zero conflicting shared pins across `dev.lock` and the frozen locks. In the existing 3.11 environment, all 3 applicable build pins, 17 dev pins and 51 Phase 0 runtime pins matched installed versions simultaneously. The `eval` extra, original locks and baseline manifest are preserved. |
| Offline unit tests | The 149 existing and 49 new tests ran on each interpreter. Coverage includes metadata, exact prompt text, DSP failure, validation, package shadowing and imports without Colab or the model stack. Both project `.env` locations were absent. Unit runs cleared token and Python path overrides and used the repository's existing socket guard. |

## Verification commands and results

Git was read with `--no-optional-locks` and a command-scoped `-c safe.directory=<repo>` because the sandbox account differs from the checkout owner. The review ran `git status --short --branch`, `git rev-parse HEAD`, `git log -5 --oneline --decorate`, `git diff HEAD --name-status`, `git diff --cached --name-status`, `git diff --name-status d38d700`, `git ls-files --others --exclude-standard`, and `git diff --check HEAD`. A protected-path `git diff --exit-code d38d700 -- <paths>` returned 0. `git hash-object --no-filters` matched the baseline blob IDs for frozen lock files and canonical report files, and `Get-FileHash` checked the canonical pointer's targets and the untracked run files. The tracked diff check passed with Git's existing LF-to-CRLF notices.

For each interpreter, `$basePython` was the installed Python executable and `$python` was the executable in a new temporary venv. `$packageCopy` contained the current `src/`, `pyproject.toml` and `README.md`. Building from these copies kept generated build files outside the checkout. The direct sandboxed PyPI attempt was denied socket access. The hash-checked download succeeded with network permission, then installation used the local wheel directory with the index disabled.

```powershell
# From the repository root, once per interpreter
& $basePython -m venv $venv
& $python -m pip --no-cache-dir download --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r scisum/requirements/build.lock -r scisum/requirements/dev.lock -d $wheelhouse
& $python -m pip install --no-index --find-links $wheelhouse --require-hashes -r scisum/requirements/build.lock
& $python -m pip install --no-index --find-links $wheelhouse --require-hashes -r scisum/requirements/dev.lock
& $python -m pip install --no-index --no-deps --no-build-isolation $packageCopy
& $python -m pip check

# From scisum/, with Ruff's cache disabled and separate pytest scratch directories
& $ruff check .
& $ruff format --check .
& $python -m pytest -p no:cacheprovider -ra --basetemp $unitScratch tests/unit

# From scisum/, using the existing Python 3.11 environment and pinned metric sources
$env:HF_HOME = $temporaryHfCache
$env:HF_EVALUATE_OFFLINE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:HF_DATASETS_OFFLINE = '1'
./.venv/Scripts/python.exe -m pytest -p no:cacheprovider -x -ra --basetemp $integrationScratch tests/integration
```

| Check | Fresh 3.11.1 | Fresh 3.13.18 | Existing 3.11.1 |
| --- | --- | --- | --- |
| Hash-checked build and dev installs | Passed | Passed | Installed versions checked |
| Non-editable package and repository-root import | Passed | Passed | Used existing editable install |
| `pip check` | Clean | Clean | Clean |
| Ruff 0.17.8 lint and formatting | Passed | Passed | Passed |
| Unit tests | 198 passed in 35.35 s | 198 passed in 35.98 s | 198 passed in 40.38 s |
| Phase 0 integration tests | Outside this run | Outside this run | 21 passed in 209.46 s |

The first integration attempt used the default Hugging Face cache and returned 19 failures and 2 passes. `evaluate` could not acquire its Arrow cache lock under the sandbox's read-only profile path (`WinError 5`). The rerun changed the cache location to a writable temporary directory and passed all 21 cases with the same project files and previously cached, pinned metric sources. The full Phase 0 baseline was outside this review's scope.

## CI readiness and remaining requirements

The [workflow](../.github/workflows/ci.yml) parsed as YAML. Its triggers are pushes to `main` or `scisum`, pull requests and manual dispatch. The matrix runs Python 3.11 and 3.13 on `ubuntu-24.04`, consistent with the approved plan and Colab's listed 2026.10 runtime. Both upstream action tags exist. [Colab runtime FAQ](https://research.google.com/colaboratory/runtime-version-faq.html), [checkout v7](https://github.com/actions/checkout/tree/v7), [setup-python v7](https://github.com/actions/setup-python/tree/v7).

Shell steps run from `scisum/` and install the two hashed locks before the non-editable package install and `pip check`. The cache paths resolve from the repository root. The workflow uses `contents: read`, disables persisted checkout credentials and references no project secrets. Explicit `tests/unit` collection includes both phases' unit tests and excludes the metric integration suite. `ruff check . --show-files` confirmed the intended scope, including the package, new tests and shared `conftest.py`. The frozen scorer, integration tests and two existing Phase 0 unit modules are excluded. Both Ruff checks passed locally.

The workflow is ready for its first remote run. Linux execution and GitHub Actions results remain unverified, as do Python 3.12 and Colab execution. For the owner-approved local commit, staging Phase 1 files by name keeps the six local runs untracked. After a separately approved push, both matrix jobs must pass before the owner can formally close Phase 1.

## Material findings and deferred limitations

**Material findings: none.** No new regression warrants reopening accepted Phase 0 debt.

- **Low · Sentence-boundary heuristic.** `validation.py` can miss a second sentence starting in lowercase or after an exempt abbreviation or initial. Its `[A-Z0-9]` check also misses an accented uppercase start, reproduced with `One thing. Élan follows.` Labels such as `Summary:` can pass. These cases may overstate compliance on some model output. Revisit alongside actual outputs in Phase 3.
- **Low · Action references.** The two official actions use moving major tags. This is the documented supply-chain hardening item for a later phase.

This report is the only project change made during the review. The verdict records commit readiness. Approval to commit, approval to push and formal Phase 1 closure are owner decisions.
