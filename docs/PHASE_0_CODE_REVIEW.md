# SciSum Phase 0 independent code review

## Verdict

**Changes requested.** The shipped historical benchmark is numerically consistent with its stored inputs. The CLI can also report acceptance when a required summary value is missing, overwrite a configured input, and import metric code before verifying its pinned bytes. Those defects block sign-off.

The review uses the approved [V2 plan](SCISUM_MVP_PLAN_V2.md) and [Phase 0 plan](Phase_0_plan_reproducible_baseline.md). I inspected the tracked change to `.gitignore` and all 17 non-ignored untracked files present at the start, including the project instructions, planning documents, implementation report, application and lock files, tests, reports, and ZIP contents. I used the historical evaluator as the metric specification and Git `HEAD` at `6f88710` as the artifact baseline. Generated virtual-environment files and interpreter caches were treated as local build artifacts.

## Acceptance and verification

| Criterion | Independent result |
| --- | --- |
| Historical ROUGE and BLEU within 0.001 | **Passed independently.** An acceptance-only run with the pinned BLEU and ROUGE source passed all nine Qwen2.5-1.5B-Instruct comparisons. The maximum absolute difference was 0.00043986647371965434. All 30 public API spot checks matched, and the socket guard recorded zero network attempts. |
| All other differences reported | The shipped report has 432 comparison rows across 16 models, 3 prompts and 2,224 examples per model. The nine flagged means are historical word counts. Treating empty output as zero words accounts for all nine within 0.0005. The original aggregation rule remains an inference. |
| Clean Python 3.11 install from the lock | Independently unverified. The documented hash-checked pip command in a fresh 3.11.1 virtual environment found no distribution for the first pin, `absl-py==2.5.1`, through the available index. An offline uv attempt with a copy of the local cache lacked the required `aiohttp==3.14.5` artifact for Windows. These attempts do not establish that the lock fails with the original package source. |
| Offline unit tests and dependency consistency | **39 passed** on Windows with Python 3.11.1 using `python -m pytest -p no:cacheprovider -ra`. `python -m pip check` passed. All 51 active lock pins matched the installed environment. Torch, Transformers, spaCy and BERTScore were absent. |
| Two runs give identical scores | **Passed independently.** Both full runs exited 0 and produced byte-identical score CSVs that also matched the shipped report. Each run found zero differences in 434 public API spot checks. |
| Input alignment and historical artifacts | All 16 prediction tables match the test CSV by URL and reference in order. The 2,224 test URLs are unique. The 8,896 train rows and 2,224 test rows share no URL, title or abstract after trimming and case folding. All 22 declared hashes for the shipped inputs, scorer, config, lock and score CSV matched. The normalized bytes of all 47 tracked files other than `.gitignore` match `HEAD`, including all research code, datasets, notebooks and historical results. The ZIP contains no historical research artifacts. |
| Credential revocation | The implementation report at line 676 records owner confirmation. Revocation is owner-attested. A filename-only search confirmed matches in the two historical notebook revisions named in the plan. A token-pattern scan of the new source and documentation found no credential-shaped matches. |
| Layout and status documentation | The phase-specific files are under `scisum/`. `docs/PROGRESS.md` is missing, and the extra ZIP is undocumented. |

The scorer's basic architecture is appropriate for this phase. It keeps the historical evaluator and model stack out of the local runtime, passes metrics into `run()` for testing, and preserves text cells and embedded newlines. The BLEU values are means of unsmoothed sentence-level four-gram BLEU, and the ROUGE values are means of per-row F-measures rounded with NumPy. These choices reproduce the historical pipeline in `evaluation.py:20–30`. The benchmark was previously used for model and prompt comparisons. The results describe reproducibility of scoring saved predictions, with sentence counts and BERTScore taken from stored columns.

## Findings

### High

#### H1. Acceptance can pass with missing or repeated comparisons

**Location.** `scisum/scripts/rescore_predictions.py:99–102, 269–270, 310–325`.

**Issue and evidence.** A blank summary cell becomes `NaN`. The acceptance list excludes only `None`, and Python's `max()` can retain a preceding finite value when a later comparison is `NaN`. In the three-row test fixture, blanking the acceptance model's ROUGE-1 summary cell produced exit 0 and `PASS, 3/3 values` while that row's status was `differs`. Configuring the same valid prompt three times produced `PASS, 9/9 values` covering only three distinct comparisons. An empty prompt list raised `ValueError`. The TOML tolerance also accepts non-finite values or a tolerance above the approved 0.001.

**Recommended solution.** Validate finite numeric values before comparisons and validate the approved acceptance model, three distinct required prompts and tolerance for the Phase 0 gate. Track comparisons by distinct `(prompt, metric)` keys and require every expected key exactly once. Add regressions for a blank summary value after a finite gap and for duplicate prompts.

#### H2. Metric source is executed before its hash is checked

**Location.** `scisum/scripts/rescore_predictions.py:370–386`, `scisum/configs/phase0.toml:28–42`, `scisum/tests/test_rescore.py:304–311`.

**Issue and evidence.** The installed `evaluate/loading.py:746–759` imports the metric and constructs its instance inside `evaluate.load()`. The project verifies files only after that call returns. The installed library's cached-module selector at lines 527–556 chooses the latest cached module by modification time. The post-import check therefore cannot prevent execution of an unexpected cached copy. It also checks only filenames in the configured mapping, so an empty mapping vacuously succeeds. The existing hash test exercises the helper in isolation.

**Recommended solution.** Resolve approved sources as data, enforce a complete nonempty file list and verify the bytes before any import. Use a private, controlled directory for verified sources, or check in the reviewed metric implementations with their license notices and upstream revisions. Test that rejected source never reaches the loader.

#### H3. A supported output path can overwrite a configured input

**Location.** `scisum/scripts/rescore_predictions.py:392–398, 458–463, 481–492, 508–510`.

**Issue and evidence.** The directory guard protects the results directory and the test CSV's parent. It omits the independently configurable summary path and checks neither final output file against the complete input set. In a disposable three-row fixture, I placed the valid summary at `reports/run/scores.csv` and used `reports/run` as the output directory. The run returned 0, replaced the input summary, and recorded the replacement file's digest as the input hash. The default historical inputs remained intact.

**Recommended solution.** Validate final output targets against all resolved input files and protected research paths before scoring. Reject overlapping paths and linked output targets. Stage outputs in new regular files before publishing them. Add a regression for the summary collision and assert that input bytes remain unchanged on both success and failure.

### Medium

#### M1. Row-level corruption can be reported as `ok`

**Location.** `scisum/scripts/rescore_predictions.py:243–280, 287–307`.

**Issue and evidence.** `pd.to_numeric()` turns an empty stored cell into `NaN`. The mean and maximum skip it and the row mismatch count treats it as a non-mismatch. Blanking the fixture's second BLEU value reported zero differing rows and zero maximum row difference. Equal and opposite changes of 0.1 to two stored BLEU values produced two differing rows, a maximum row difference of 0.1, and status `ok` because `status` only reflects mean gaps. The two signals can disagree even when the approved aggregate gate passes.

**Recommended solution.** Reject missing or non-finite cells in required stored metrics. Give row agreement an explicit status or include it in the report's overall status, while retaining the approved aggregate-only acceptance criterion. Report unavailable historical columns for summary-covered files explicitly. Test blank numeric cells and cancelling differences.

#### M2. Subset and interrupted runs can invalidate the canonical report

**Location.** `scisum/configs/phase0.toml:8`, `scisum/scripts/rescore_predictions.py:458–492, 510–531`, `scisum/README.md:44–48`.

**Issue and evidence.** An acceptance-only `--files` run takes the same default output directory used for the 16-model baseline. An acceptance-only run generates 27 rows, while the shipped baseline has 432. The CLI writes the CSV directly before writing the manifest. A failure during manifest generation, or two concurrent runs targeting the same directory, can leave the CSV and manifest from different runs. The static `BASELINE.md` will still describe the full benchmark.

**Recommended solution.** Require a distinct output directory for subsets and make the default report resistant to partial publication. Stage the CSV and manifest together and publish a complete run directory or a pointer to a completed run. Include the run scope in the manifest and explain output behavior in the CLI README.

#### M3. The manifest does not describe the exact bytes and settings used

**Location.** `scisum/scripts/rescore_predictions.py:126–136, 332–357, 431–450, 465–488`.

**Issue and evidence.** Inputs and config are read first, then reopened for hashing after scoring. An edit during a multi-minute run can cause the manifest to identify different bytes than the parser used. H3 demonstrates this directly. The config digest identifies the TOML on disk, while the manifest omits effective CLI settings such as sample size. A Git failure is silently represented by null fields. Plain Git in this review returned a dubious-ownership error, so the review runs used a per-process repository-specific Git setting. Also, `os.path.relpath()` raises on Windows when an otherwise valid path override is on a different drive.

**Recommended solution.** Hash normalized bytes at the point of parsing and record resolved input identities, effective scoring and sampling options, and report scope. Record a sanitized Git diagnostic when provenance is unavailable. Represent cross-volume paths with a stable, documented identifier that avoids leaking local account names.

#### M4. Invalid input can produce the same exit status as a valid metric failure

**Location.** `scisum/scripts/rescore_predictions.py:85–105, 139–167, 520–538`.

**Issue and evidence.** `main()` catches only `RescoreError`. I invoked the real CLI with a nonexistent `--config` path and got a traceback and exit 1. Calling alignment with a test CSV missing the reference column raised `KeyError`. The real pinned BLEU raised `ZeroDivisionError` on an empty reference paired with normal text, and on a whitespace-only prediction paired with a valid reference. The scorer handles only a literally empty prediction. Malformed TOML, parser errors and metric loading errors can also escape the boundary. Exit 1 is documented as a completed run that failed acceptance.

**Recommended solution.** Validate both CSV schemas and config values early, including blank references. Define how whitespace-only predictions should be handled while preserving the historical scoring rules for the stored benchmark. Translate expected file, parsing, schema, numeric and dependency errors into contextual `RescoreError` instances at their source. Exercise the CLI boundary for exit 0, exit 1 and exit 2 with assertions on diagnostics and report creation.

#### M5. Public metric downloads rely on ambient credential state

**Location.** `scisum/scripts/rescore_predictions.py:377–385`, `scisum/README.md:41–42`.

**Issue and evidence.** The README guarantees unauthenticated downloads. `setdefault()` preserves an existing false value of `HF_HUB_DISABLE_IMPLICIT_TOKEN` and cannot update a library constant initialized by an earlier import. The installed `evaluate/utils/file_utils.py:225–233` passes its download token to the Hub header builder, and `datasets/download/download_config.py:69` defaults that argument to `None`. The installed Hub header builder may use the cached token in this case. No credential transmission was tested or observed.

**Recommended solution.** Pass an explicit unauthenticated download configuration, such as `DownloadConfig(token=False)`, or fetch verified sources through a client configured for anonymous access. Test that the request remains unauthenticated under inherited Hub settings using mocked headers.

#### M6. Automated tests miss the production metric integration

**Location.** `scisum/tests/test_rescore.py:20–48, 101–109, 207–214, 314–319`, `scisum/tests/conftest.py:18–23`.

**Issue and evidence.** Every scorer test injects fakes. Fake BLEU aliases `compute` to `_compute`, and fake ROUGE ignores the aggregator and metric arguments. The suite cannot detect a change in real tokenizer behavior, package compatibility, or the real public/private API boundary. The socket guard applies during test function execution, after module collection. The implementation report documents 18 historical ROUGE tie differences that passed the earlier suite and public API sample.

**Recommended solution.** Add a small offline integration test through the actual CLI and verified metric code. Use fixed expected values for sentence BLEU, ROUGE-L and a NumPy rounding tie, and enforce the network guard before importing the entry point. Keep the synthetic tests for narrowly scoped failure cases.

### Low

#### L1. The source-build toolchain is outside the runtime lock

**Location.** `scisum/requirements/local.lock:1418–1420`, `scisum/README.md:13–20`, `docs/PHASE_0_IMPLEMENTATION_REPORT.md:295–299`.

**Issue and evidence.** The lock hashes the `rouge-score==0.1.2` source distribution. The documented pip command can resolve build dependencies in a separate build environment, so the build toolchain can change without changes to the lock. The author documents this limit. No build failure was reproduced because independent fresh installation did not reach this package.

**Recommended solution.** Record and constrain the build backend requirements, or use a reproducibly prepared and hash-checked wheel. Verify the setup instructions from a fresh Python 3.11 environment with access to the intended package source.

#### L2. The documented offline command uses the wrong flag for Evaluate

**Location.** `docs/PHASE_0_IMPLEMENTATION_REPORT.md:443`, `scisum/README.md:41–42`.

**Issue and evidence.** The implementation report labels its second run offline based on `HF_HUB_OFFLINE=1`. The installed `evaluate/config.py:139–144` reads `HF_EVALUATE_OFFLINE` separately. Its file utilities check the latter before calling Requests, and its loader can also make a download-count request. The Hub flag alone therefore does not establish that the run avoided network attempts.

**Recommended solution.** Document setting `HF_EVALUATE_OFFLINE=1` for cached runs and use a network guard when verifying offline behavior. Report the exact flags used for the evidence run.

#### L3. The implementation handoff contains incomplete evidence and a broken status link

**Location.** `docs/PHASE_0_IMPLEMENTATION_REPORT.md:449, 461–463, 677, 689`, `scisum/README.md:9`, `CLAUDE.md:14–18`, `docs/SCISUM_MVP_PLAN_V2.md:5`.

**Issue and evidence.** The implementation report leaves `REPRO_RESULT` and `REPRO_SECTION` as placeholders, then cites command 18 as proof of clean installation. Command 11 has a recorded author result. The application README links to `docs/PROGRESS.md`, which is absent. The implementation report says that write was declined.

**Recommended solution.** Replace the placeholders with actual command results or mark the scratch reproduction unverified. Align the status link and the approved progress-document decision.

#### L4. The untracked ZIP packages duplicate sources and generated caches

**Location.** `scisum/scisum.zip`, archive entry `tests/__pycache__/test_rescore.cpython-311-pytest-9.2.0.pyc` (binary, no source line).

**Issue and evidence.** The archive passed its ZIP integrity check. It includes 10 files identical to the corresponding application files and 7 cache files, including Python bytecode and pytest cache entries. It is absent from the implementation inventory at `docs/PHASE_0_IMPLEMENTATION_REPORT.md:71–85` and is eligible for accidental inclusion in a broad Git add. No datasets, notebooks, historical results or dotenv files were found in the archive.

**Recommended solution.** Keep the archive out of the source changeset. If the archive is an intentional handoff, document its purpose and build it from an explicit file list that excludes generated caches.

## Independent execution log

- Unit tests ran from `scisum/` with `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -ra`. All 39 passed in 3.61 seconds. `.\.venv\Scripts\python.exe -m pip check` reported no broken requirements.
- Both full re-scoring runs used the documented scorer with `--output-dir` pointing to separate review directories. I copied the four cached metric source files into a temporary cache and verified their digests against the TOML pins before loading. Each run returned 0, produced 432 rows, matched all 427,008 stored BLEU, ROUGE and word-count values, and found zero differences in 434 public API spot checks. Both score CSVs and the shipped report had SHA-256 `4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9`.
- The acceptance-only offline run used `--files Qwen2.5-1.5B-Instruct`, `HF_EVALUATE_OFFLINE=1`, `HF_HUB_OFFLINE=1`, and a socket guard. Its 27 score records matched the same model's records in the shipped CSV. The run exited 0 with zero network attempts.
- All 144 metric values shown in the 16-model table in `scisum/reports/phase0/BASELINE.md` agree with the shipped CSV at the displayed precision. Its empty-output counts and summary coverage labels also match.
- The missing-config exit-code defect was reproduced against the real CLI. The comparison and output-collision cases used disposable fixtures and did not alter historical files.
