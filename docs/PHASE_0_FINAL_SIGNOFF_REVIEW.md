# SciSum Phase 0 final focused independent re-review

## 1. Executive summary

**CHANGES REQUESTED.** The duplicate-header and canonical-publication reproductions now behave as specified. Dependency initialization returns exit 2 with working stderr, but an independently reproduced failure returns exit 1 when stderr is a broken, unbuffered pipe. No acceptance comparison runs. The fix can stay within the startup error boundary.

All 170 tests passed in both environments, including 21 integrations using real pinned metrics. Both guarded full runs reproduced the historical score CSV byte for byte. All 47 protected tracked files match their historical Git blobs after line-ending normalization. A network-enabled retry independently verified a clean Windows Python 3.11 install from both locks and an empty-cache metric fetch. The formal fresh-clone check remains outstanding.

The previous report at this path is preserved verbatim in the appendix. I read all twelve required documents in full. The V2 and Phase 0 plans govern the scope. Earlier reviews establish the original reproductions, and the final remediation report supplies author claims. The current review distinguishes independent execution, source inspection and author-reported evidence.

## 2. Reviewed Git state and scope

- Branch `scisum`, tracking `origin/scisum` as recorded locally. Actual `HEAD` `6f887105813ff743524930665a81060ac2248319`, equal to the named historical base `6f88710`.
- Nothing staged. `.gitignore` is the only tracked modification. `git diff --check HEAD` passed. There were 40 non-ignored untracked files, including the existing signoff report, 14 generated files across seven run directories, and the other Phase 0 code, tests, configuration, locks and documentation.
- The latest remediation is present in the untracked scorer, unit and integration test additions, and `scisum/README.md`. The scorer's LF-normalized SHA-256, `c53f1f0770ddb453edef94d2e307e2dd5adbf72500afccf6f805ac39bb5724e8`, differs from that of the previously reviewed scorer and matches the shipped canonical manifest. The pointer selects the last of the three post-remediation runs. Working-tree inspection and artifact provenance establish attribution because the Phase 0 implementation is untracked.
- The application, configuration, locks, tests and reports are under `scisum/`. The project instructions, docs and ignore rules follow the approved layout. The six other stageable run directories are local evidence. The virtual environment and caches are ignored. No Phase 1 implementation was present.
- Git initially refused the ownership mismatch. I used a repository-specific, process-scoped safe-directory setting and disabled optional locks. The test, install, mutation and failure probes ran outside the original working tree.

## 3. Resolution matrix

| Finding | Status | Original and current behavior |
| --- | --- | --- |
| R1 — Duplicate summary model headers | **Verified Resolved** | Previously pandas renamed the repeated header and acceptance passed 9/9. The current CLI rejects a fully quoted historical summary containing two `Qwen2.5-1.5B` columns and conflicting data, gives exit 2, and writes no run. The untouched summary passes. |
| R2a — Canonical publication commit point | **Verified Resolved** | Previously the final print or shutdown flush could report failure after replacement. Injected failures before and during the replace retained the old pointer. Broken output after publication retained exit 0, including an independently forced deferred flush. An intervening publisher retained its pointer. |
| R2b — Explicit same-path overrides | **Verified Resolved** | Previously explicit `--config` and `--output-dir` with their default values could publish. All five explicit equivalent paths now produce `custom` and retain the pointer. The unqualified passing baseline publishes. |
| R3 — Dependency initialization errors | **Partially Resolved** | Previously an import-time `ValueError` escaped and returned 1. The current CLI gives a useful diagnostic and exit 2 with functioning stderr. The same initialization failure returns 1 with broken, unbuffered stderr and 120 with broken, buffered stderr. No acceptance or publication occurs in any startup-failure case. |

## 4. Independent blocker reproductions

### R1 — CSV validation

I used Python's `csv.reader` and `csv.writer` with `QUOTE_ALL` to copy the historical summary, insert a second acceptance-model column next to the original and set every cell in that column to `0.9`. The original column retained its historical values. The actual entry point ran with `--files Qwen2.5-1.5B-Instruct --summary <duplicate-summary.csv> --sample-size 1` and exited **2** with `Error: The summary has duplicate column headers: 'Qwen2.5-1.5B'`. The input and pointer bytes and run directory inventory held. Both full runs with the untouched summary passed.

`check_summary_header` uses the ordinary pandas CSV tokenizer with `header=None, nrows=1`. Reading the header as data preserves duplicates before pandas can rename them. The check excludes the first, index column and runs before `index_col=0` parsing. Both parses and the input digest use the same bytes. No bypass reproduced for duplicate summary model headers. Result and test CSVs still use normal pandas header handling, as the author noted. Modified files cannot satisfy the approved baseline hashes. [Header check](../scisum/scripts/rescore_predictions.py#L219), [summary load](../scisum/scripts/rescore_predictions.py#L770).

### R2a — Publication and diagnostics

The scorer checks output paths before scoring and before publication. It writes the score and manifest in a hidden staging directory, includes the score hash in the manifest, and renames the complete directory into `runs/`. For a passing full run it constructs the pointer with the pair's checksums and commits with `os.replace` on a temporary file in the same output directory. Cleanup only unlinks the temporary path. Completion printing is best-effort, and the flush in `main` redirects failed descriptors before interpreter shutdown can retry them. [Output guard](../scisum/scripts/rescore_predictions.py#L575), [diagnostics and publication](../scisum/scripts/rescore_predictions.py#L609), [run outcome](../scisum/scripts/rescore_predictions.py#L853), [CLI flush](../scisum/scripts/rescore_predictions.py#L924).

| Independent probe | Observed outcome |
| --- | --- |
| Error while writing the staged manifest, before run-directory rename | Exit 2. Prior pointer byte-identical. No final run and no staging residue. |
| Error writing the temporary pointer, before replacement | Exit 2. Prior pointer byte-identical. One complete unreferenced run remained. |
| `PermissionError` from the pointer replacement operation | Exit 2. Prior pointer byte-identical. One complete unreferenced run remained. |
| `PermissionError` during temporary-pointer cleanup after replacement | Exit 0. New canonical pair and both checksums verified. |
| stdout and stderr routed to a pipe without a reader after commit | Exit 0 in buffered and `-u` child processes. New canonical pair and both checksums verified. |
| Output buffered after the normal completion message, followed by a broken descriptor | Exit 0 through the real `main` flush and interpreter teardown. New canonical pair and both checksums verified. |
| Publish another complete run between the first replace and the first run's failing diagnostics | Exit 0. The pointer retained the intervening publisher's complete run with valid checksums. The source has no rollback path. |
| Configure the summary inside the output tree | Exit 2. Input bytes, run inventory and pointer held. |

The subprocess I/O fault probes used the stock CLI control flow, shipped configuration and unaltered pins. I reused the shipped verified comparison records for these I/O probes. The two numerical verification runs separately recomputed every score. All 18 input files were raw-hash identical after the faults. An earlier review harness missed the replace hook because it compared Windows short and long paths directly. The subprocess probe resolved the destination first and observed the intended failure. The suite also exercised interruption before replacement and the hard-linked or foreign-pointer protections.

The evidence establishes process-level atomic replacement and the diagnostic behavior tested here. A hard kill or an interrupt at the commit boundary can still leave a committed pointer with a different process outcome. Filesystem power-loss durability was outside these tests.

### R2b — Explicit overrides and scope

I ran the real CLI parser and `main` with the full historical input set and shipped configuration. For repeated cases I memoized the output of the real comparison and sampling functions for matching inputs. The input reads, validation and hashing, scope decision, acceptance and publication ran each time. The canonical eligibility rules and pins remained in force. [Scope check](../scisum/scripts/rescore_predictions.py#L715), [argument presence](../scisum/scripts/rescore_predictions.py#L875).

| Case | Exit | Scope | Canonical pointer |
| --- | ---: | --- | --- |
| No arguments, complete approved historical input set | 0 | `full` | Advanced |
| `--output-dir` `scisum/reports/phase0` | 0 | `custom` | Held |
| `--config` `scisum/configs/phase0.toml` | 0 | `custom` | Held |
| `--results-dir` `results` | 0 | `custom` | Held |
| `--test-data` `dataset/test_data.csv` | 0 | `custom` | Held |
| `--summary` `results/result_summary.csv` | 0 | `custom` | Held |
| `--files Qwen2.5-1.5B-Instruct` | 0 | `subset` | Held |
| `--sample-size 9` on the full approved inputs | 0 | `custom` | Held |
| `--summary` pointing at a byte-identical file at a different path | 0 | `custom` | Held |
| Full file set with one deliberately incorrect summary comparison | 1 | `custom` | Held |
| Approved inputs, simulated public-API verification failure | 1 | `full` | Held |

The paths in the table identify the fixtures relative to the scratch checkout. Each exact default was supplied explicitly as an absolute path. Argparse now preserves option presence as `None` versus a provided path. `run_scope` still requires approved config and effective settings, exact file coverage and digests, and sample size of at least 10. Only `passed` plus `full` publishes.

### R3 — Startup and ordinary exit codes

I copied the entry point and metric loader into an isolated child directory and made a sibling `pandas.py` contain `raise ValueError("review-controlled pandas initialization failure")`. With stderr captured normally the child returned **2** and printed `Error: a dependency could not be loaded: ValueError: review-controlled pandas initialization failure`. It emitted no acceptance result and published no report. Section 11 documents the broken-stderr reproduction.

Ordinary CLI outcomes also held. The unchanged historical baseline returned **0** with acceptance passing. A finite, out-of-tolerance summary target returned **1** with a completed non-canonical report. A missing config and the duplicate summary each returned **2** before scoring and left the existing canonical pointer alone.

## 5. Complete test execution and regression quality

Windows 10 build 19045 (`Windows-10-10.0.19045-SP0`, pytest platform `win32`), Python **3.11.1** from the existing project environment, pytest **9.2.0**. From the scratch copy's `scisum/` in PowerShell, with `PYTHONDONTWRITEBYTECODE=1`, all three offline flags and isolated caches:

~~~powershell
& $existingPython -m pytest -p no:cacheprovider -ra --basetemp "$scratch/testtmp" tests
& $existingPython -m pip check
~~~

`$existingPython` was the original worktree's `scisum/.venv/Scripts/python.exe`. The explicit `tests` path includes both suites despite unit-only default collection.

| Suite | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Scorer unit tests | 138 | 0 | 0 |
| Metric-loader unit tests | 11 | 0 | 0 |
| Real-metric integration tests | 21 | 0 | 0 |
| **Total** | **170** | **0** | **0** |

Pytest exited 0 in **353.81 s**. `pip check` exited 0 with `No broken requirements found.` No suite execution errors occurred.

The R1 tests include raw duplicate cells and exercise the real CLI before pandas can rename their headers. R2 tests cause broken output in child processes with and without `-u`, assert process status, validate the pointer pair, and exercise each explicit default path. Those integration fixtures use real pinned metrics and substitute the fixture's approved input/config identity. My independent scope checks used the actual historical gate. The R3 tests inject three non-`ImportError` failures in child processes with working captured stderr. The startup diagnostic failure falls outside their coverage. The pre-fix suite totals are author-reported. [Unit regressions](../scisum/tests/unit/test_rescore.py#L775), [integration regressions](../scisum/tests/integration/test_cli.py#L185).

## 6. Historical baseline reproducibility

I invoked `& $existingPython "$scratch/guarded_baseline.py"` twice from the copied `scisum/`, with no scorer flags. The launcher set `HF_EVALUATE_OFFLINE=1`, `HF_HUB_OFFLINE=1`, `HF_DATASETS_OFFLINE=1`, `HF_HUB_DISABLE_IMPLICIT_TOKEN=1` and `HF_HUB_DISABLE_TELEMETRY=1`. Before loading the entry point through `runpy.run_path(..., run_name="__main__")`, it blocked and counted `socket.create_connection`, `socket.socket.connect` and `socket.socket.connect_ex`. Both children exited 0 with **zero connection attempts each**. They used the actual pinned metric source and recomputed every value independently. The Python socket guard covered the application process. Git lookups were local.

| Check | Run 1 | Run 2 |
| --- | ---: | ---: |
| Historical result files | 16 | 16 |
| Rows per file | 2,224 | 2,224 |
| Matching stored per-row recomputations | 427,008 | 427,008 |
| Acceptance metrics passed | 9/9 | 9/9 |
| Maximum absolute acceptance difference | 0.00043986647371965434 | 0.00043986647371965434 |
| Acceptance tolerance | 0.001 | 0.001 |
| Comparison records | 432 | 432 |
| `ok` / `differs` / `not_compared` | 318 / 9 / 105 | 318 / 9 / 105 |
| Public API spot checks | 434 | 434 |
| Public API differences | 0 | 0 |

An independent CSV read checked exact URL/reference alignment in order across all 16 result files, 2,224 unique test URLs and zero nonempty whitespace-only predictions. I counted 192 model/prompt/metric records for the four historical per-row recomputations. Each reported 2,224 rows and zero differing rows at the scorer's 1e-9 threshold with a displayed maximum difference of zero. The nine known aggregate word-count differences are all explained within 0.0005 by the empty-as-zero variant. The original aggregation rule remains an inference. BERTScore and sentence counts are stored-column comparisons in this phase.

The outputs are byte-identical to one another, to the preserved pre-remediation score file and to the shipped canonical file. The score CSV SHA-256 is `4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9`.

## 7. Canonical publication and provenance

| Evidence | Run directory | Manifest SHA-256 |
| --- | --- | --- |
| Shipped pointer | `runs/20261227T235554556361Z-8e37` | `b4cefc6b95466aa6a55bc123d2ee7bc3b37b3f48b3e925d4774eff8251455fea` |
| Independent full run 1 | `runs/20261228T104836423816Z-8592` | `bb541b361d6fbdafd34b2cf717f2c9e6ea934b86d4194ecb9642001ec058b04b` |
| Independent full run 2 | `runs/20261228T105924077351Z-4658` | `313c10f4f8ec252113aae4a81857c870720e49af75cf3fa29573280ca478e619` |

For each pointer I resolved the run directory, checked the complete two-file pair, recomputed the raw pointer hashes and verified the manifest's run ID and score hash. Both independent runs advanced the scratch pointer. In all seven shipped manifests I verified the 18 LF-normalized input digests and each score hash. All seven score files have the historical checksum. The older manifests document earlier source states.

I checked the current manifest's source/configuration digests directly and repeated the checks for both independent runs. The current scorer digest is in Section 2. The metric loader digest is `0817982ce93363cb347dcb831a7503361c5a14018d67509a365db16b2f46d7a8`, config digest `2c90da86cffb2ba268aeccab403c2f089cad03f9efc1cf923f05a915e07934e1`, and runtime lock digest `0dc60935f3ca0ea3ed3dfb606a97e6eb06bddf2fec367e5c33b3527d2fc15616`. The review independently hashed the build lock as `ef84e3e0a8ac92b085ee9bffd5be837c1d1617d361c87686ce58e78daefe1dcf`. The manifest schema does not record that build-lock digest.

The BLEU Hub pin is `4bc9d73a0ebdfcb960e09da5166c86591fc219b0` and the ROUGE Hub pin is `1bc20e7e9df922e5dfb597c31a4ea8467a89caff`. The loader pins `nmt_bleu.py` separately to tensorflow/nmt revision `afd0dfcaa8d57a6a3a4ab84959cfe1721a56b1fd`. All four cached source hashes matched the TOML and manifest. I added a harmless marker write to the cached BLEU source in a separate disposable copy. The real loader rejected the hash before import, with no marker and zero network attempts. Source inspection confirms the required file set is verified as data before the verified bytes are imported from a private temporary directory. [Metric loader](../scisum/scripts/metric_code.py#L72).

The independent run manifests report the actual branch, full HEAD, dirty status and no Git error. I used the original repository's Git metadata and index read-only with environment variables designating the scratch worktree. Each manifest's porcelain list matched a separately captured pre-run Git status for that scratch tree. The original shipped manifest also records `scisum`, the same full commit and a dirty tree. These manifests describe pre-commit working-tree runs. This scratch layout does not establish a fresh-clone result.

## 8. Fresh Python environment and installation

I created a new external venv in the restricted context with Python 3.11.1 and pip 22.3.1. From the copied scisum/ I ran the two install commands below with requirements/ paths relative to that directory and a 12-second timeout. The build attempt returned 1 for packaging==26.4 and the runtime availability probe returned 1 for absl-py==2.5.1. The partial venv contained only bootstrap pip and setuptools, so its successful pip check established no project installation. Anonymous reachability checks against the PyPI endpoints and an empty-cache metric fetch from the existing interpreter all hit Windows socket error 10013. That fetch returned 2 and left zero metric files.

I retried in a separately created disposable venv in the network-enabled execution context. Its configured pip index was pypi.org with no extra indexes. From the repository root, the successful install and consistency commands were:

~~~powershell
& $existingPython -m venv $scratchVenv
& $freshPython -m pip install --no-cache-dir --require-hashes --retries 0 --timeout 15 -r scisum/requirements/build.lock
& $freshPython -m pip install --no-cache-dir --require-hashes --no-build-isolation --retries 0 --timeout 15 -r scisum/requirements/local.lock
& $freshPython -m pip check
~~~

Both installs exited 0 with unmodified requirements and exact pins. The build install supplied packaging 26.4, setuptools 84.2.1 and wheel 0.48.0. The runtime install built rouge-score 0.1.2 from its locked source distribution. pip check exited 0 with ?No broken requirements found.?

From a new copy of the app and historical benchmark in the network-enabled scratch directory I used the same fresh interpreter:

~~~powershell
& $freshPython scripts/rescore_predictions.py --fetch-metrics
& $freshPython -m pytest -p no:cacheprovider -ra --basetemp $freshTestTemp tests
~~~

The documented fetch exited 0 from an empty metric cache and wrote four verified source files. The test command used the three offline flags and the suite's socket guards. The fresh suite exited 0 with 170 passed (149 unit and 21 real-metric integration), 0 failed and 0 skipped in 167.97 s.

The restricted attempt demonstrated an access limitation and the network-enabled attempt verified the documented install and fetch. The original environment also independently matched 51 active runtime entries out of 53, and its real integration suite and pip check passed. The earlier author's successful scratch run is separate evidence. A genuine fresh clone of the final commit is still outstanding.

## 9. Protected research artifacts

I enumerated the 48 files in the actual `6f88710` tree and compared each of the 47 outside `.gitignore` to its `git show 6f88710:<path>` blob using SHA-256 after CRLF-to-LF normalization. All 47 matched, with raw differences attributable to checkout line endings. This covers the research Python and collector code, notebooks, datasets, historical results and the other baseline files. I also compared the original worktree's raw bytes against the initial scratch snapshot before writing this report. All 88 original tracked and untracked paths matched their initial snapshots at that point. The shipped pointer and all seven shipped run pairs held. Nothing was staged or committed. Historical credential revocation is owner-attested in the project reports.

## 10. R4, R5 and remaining limitations

- **R4 stays open and non-blocking.** In a disposable historical subset I removed `standard_prompt_sentences_count` from the stored result CSV while keeping its valid summary value. The real run returned 0 and wrote 26 records in place of 27. The expected sentence-count comparison was absent and no pointer was written. `compare_file` only emits a stored-only record when the stored column exists. The historical benchmark contains the expected fields. [Scorer lines 437–444](../scisum/scripts/rescore_predictions.py#L437).
- **R5 stays open and non-blocking for source signoff.** The manifest does not include a build-lock digest or a per-file upstream revision for the cross-repository BLEU dependency. The loader contains that upstream revision. Independent clean installation and first fetch succeeded on Windows Python 3.11. Fresh-clone reproduction, Linux, Colab, Python 3.12/3.13 and power-loss durability remain unverified.
- The author reported that `discard_stream` changes the broken stream's descriptor process-wide. The implementation uses it at the CLI boundary. The documented abrupt-termination window remains outside the verified stream-failure cases.

## 11. Material remaining finding

**R3, medium, blocking. Dependency startup failure can still masquerade as a failed comparison.** The scoped import guard calls `traceback.print_exc()` and `print(..., file=sys.stderr)` before raising `SystemExit(2)`. A failed write escapes before that raise or leaves a buffered shutdown flush to override it. The startup path never reaches `main` and its guarded final flush. [Startup handler](../scisum/scripts/rescore_predictions.py#L39), [main error boundary](../scisum/scripts/rescore_predictions.py#L924), [documented exit contract](../scisum/README.md#L58).

I reproduced this with the exact script copied to a temporary directory, the `pandas.py` stand-in described in Section 4, and stderr attached to an OS pipe whose read end was closed. From a parent Python process, the core reproduction is:

~~~python
read_fd, write_fd = os.pipe()
os.close(read_fd)
try:
    result = subprocess.run(
        [sys.executable, "-u", str(copied_entry_point)],
        stdout=subprocess.PIPE,
        stderr=write_fd,
    )
finally:
    os.close(write_fd)
~~~

With normal stderr the code was 2 and the initialization failure was identified. With the broken pipe, the exact script returned **1** with `-u` and **120** with normal buffering. Both had empty stdout, no report and no pointer update. This independently confirms a possibility the author identified from source. It violates the existing reserved exit-1 contract and can cause a shell or CI consumer to classify an operational failure as a numerical acceptance result.

Make both startup diagnostic writes and their flush best-effort, using the existing output-failure handling or an equivalent local guard. Ensure the process still exits 2 and a broken stderr buffer cannot be retried unsuccessfully at interpreter shutdown. Retain the useful diagnostic for functioning stderr. Add a child-process regression for both buffering modes and assert exit 2 and no publication. The other three targeted findings have no remaining blocking reproduction.

## 12. Recommended explicit commit contents

After the startup fix, repeat its targeted tests and obtain owner authorization. Select these paths explicitly:

- `.gitignore`, `CLAUDE.md`, and the reviewed project plans, handoff, implementation, remediation, review and progress documents under `docs/`, including this report.
- `scisum/README.md`, `scisum/pyproject.toml`, `scisum/configs/phase0.toml`, `scisum/requirements/build.in`, `scisum/requirements/build.lock`, `scisum/requirements/local.lock`, both Phase 0 scripts and the tests under `scisum/tests/`.
- `scisum/reports/phase0/BASELINE.md`, `scisum/reports/phase0/latest.json` and the `manifest.json` and `scores.csv` from exactly the canonical run that the pointer references after re-verification. Regenerate through the CLI so the scorer digest covers the final fix.

Retain the six other runs as local review evidence. Keep metric caches, environments, temporary outputs and unrelated historical files outside the changeset.

## 13. Before formal Phase 0 closure

1. Fix and independently re-run R3 with a working stderr and both broken-stderr modes. Re-run the explicit full suite and confirm the historical score hash.
2. With the owner's approval, commit the explicit set. In a real fresh clone, use the intended package source to install both hashed locks on Python 3.11, run `pip check`, fetch metric code into an empty cache and run all unit and real integration tests.
3. Re-run the guarded full baseline from that clone with a clean initial tree. Verify the manifest names the new commit and the score checksum matches history. Record the platform coverage and remaining limits.
4. Obtain the owner's explicit Phase 0 closure. Phase 1 remains outside this review.

## 14. Final verdict

**CHANGES REQUESTED.** R1, R2a and R2b are independently verified resolved. R3 still has a concrete exit-code failure on the current code. The complete tests and numerical baseline passed, and the Windows Python 3.11 clean-install and metric-fetch checks succeeded. This review changes only the signoff document.

---

<details>
<summary>Archived signoff review of the pre-remediation implementation</summary>

# SciSum Phase 0 final focused independent review

## 1. Executive summary

**CHANGES REQUESTED.** The checkout still contains the implementation reviewed in the previous sign-off attempt. The duplicate-summary acceptance defect, the canonical publication outcome defect, the same-path override defect, and the startup exit-code defect remain. The complete test suite passes, and the historical data and shipped score artifacts are intact.

I reviewed the eleven available required documents and used the V2 and Phase 0 plans as the scope and acceptance authority. `docs/PHASE_0_FINAL_REMEDIATION_REPORT.md` is missing from this checkout. I could review the prior remediation report, but there were no latest-report claims to verify. The verdict is based on the source and reproduced behavior.

## 2. Reviewed Git and repository state

- Branch `scisum`, actual `HEAD` `6f887105813ff743524930665a81060ac2248319`. This is also the historical base specified for comparison.
- Only `.gitignore` has a tracked worktree change. No changes were staged. Before this report there were 32 stageable untracked files. They are the existing Phase 0 code, tests, configuration, locks, reports and documentation.
- `scisum/scripts/rescore_predictions.py` has LF-normalized SHA-256 `ac7fc374895ec1a4a9d591d47d0c26e1606498a5ec2692ae101c8715d20447c5`. It matches the shipped canonical manifest and still contains the specific branches identified in the prior review. I found no targeted remediation in the source or new regression tests for R1–R3.
- The application stays under `scisum/`, with project plans and reviews at the documented paths. The working tree includes ignored local environments and caches and four stageable run directories. The pointer selects one, and the other three are retained historical or intermediate evidence. There is no Phase 1 implementation in the reviewed tree.

## 3. Resolution matrix

Source line numbers refer to `scisum/scripts/rescore_predictions.py`.

| Finding | Status | Current implementation and independent result |
| --- | --- | --- |
| **R1 — Duplicate summary model headers** | **Not Resolved** | `213–218, 246–267, 711–716` parse with pandas and enforce unique summary row names. There is no raw header check. The real CLI accepted a fixture with conflicting duplicate `Qwen` columns, exited 0 and reported 9/9. This reproduces the previous false pass. |
| **R2a — Canonical publication commit point** | **Not Resolved** | `590–626, 790–807, 857–868` stage the report and atomically replace the pointer before completion diagnostics. The final status write can still fail after the pointer has committed. Pre-publication safeguards do work. |
| **R2b — Explicit path overrides** | **Not Resolved** | `660–681, 809–833, 837–842` compare effective config and approved input hashes and recognize several explicit overrides. They exclude `--output-dir` from the flag passed to the scope check, and argparse's `--config` default preserves no record that the option was explicitly supplied. Equivalent paths can therefore still qualify as canonical. See the executed matrix below. |
| **R3 — Dependency initialization errors** | **Not Resolved** | `37–46, 857–872` reserve exit 2 for `ImportError` at startup and handle other operational exceptions within `main()`. The controlled startup `ValueError` never reached `main()`. The child exited 1 with a traceback and created no pointer. |

## 4. Independent blocker reproductions

### R1 — Duplicate summary header

I created the duplicate header using Python's CSV reader and writer, preserving the valid acceptance-model column and adding a second column with the identical name and conflicting values of `0.9`. In a scratch layout seeded with the shipped canonical run, I executed the real CLI with the pinned metrics, `--files Qwen2.5-1.5B-Instruct --sample-size 1`, once with the historical summary and once with the duplicate-header file supplied through `--summary`. Both runs returned **0**, `PASS, 9/9 values`, and maximum difference `0.00043986647371965434`. The duplicate produced no header diagnostic. The summary and prediction inputs, existing pointer and its run files stayed byte-identical. An independent two-row real-metric fixture reproduced the false pass and confirmed ordinary exit codes 0 for a valid pass, 1 for a finite difference outside tolerance, and 2 for a blank required cell. The production parser allows pandas to rename the second column before any check. The later `summary.index.is_unique` tests row names only.

**Required behavior:** exit 2 with a diagnostic naming the duplicate header. Inspect the raw summary header with a CSV parser before pandas normalizes it, then reject duplicate model headers. Add a real CLI regression using conflicting values under the duplicated name, and retain the normal summary case. The pinned canonical input digest limits the observed defect to alternate summaries.

### R2a — Publication boundary

The code writes both files under a staging directory, renames the completed run and uses `os.replace()` for `latest.json`. The atomic replacement is the observable commit point. Source inspection at lines 613–626 found cleanup of the temporary pointer file and no rollback of the canonical pointer. In a disposable interleaving probe, I published a different completed run through `update_pointer()` during the original run's final diagnostic, then injected a failure. The original CLI returned 2 and left the later publisher's pointer intact, with valid checksums. I did not establish filesystem durability against power loss.

The injected write failures and checksum results are listed in Section 7. In a separate child process with a disposable publication fixture and a failing buffered stdout transport, `main()` returned 0, the canonical pointer advanced to a complete run with valid checksums, and interpreter shutdown exited **120** when stdout flushed. The smallest fix is to handle best-effort completion diagnostics and their explicit flush once publication has committed so a broken stream cannot reclassify the run at shutdown. Add regressions for synchronous and deferred failures. Preserve the existing pre-replacement tests and leave a subsequently published pointer intact.

### R2b — Explicit same-path overrides and other scopes

At `rescore_predictions.py:820–833`, excluding `output_dir` means an explicit equivalent value is treated like omission when the effective config still matches. At lines 837–842 an explicit default-valued `--config` is likewise indistinguishable from omission. `scisum/README.md:51–55` promises no path overrides for canonical runs. Preserve argument presence separately from path equality and use that flag for all five options. Keep the approved inputs, complete file-set and minimum sampling checks.

I ran the real CLI entry point against a copy of the complete historical dataset using its shipped configuration. For the repetition and fault probes, I reused real per-file metric outputs and sampled results in memory when the inputs and options matched. Input parsing, all approved hashes, scope logic, acceptance, and the publication functions were unchanged. Both standalone baseline runs in Section 6 recomputed everything independently.

| CLI path | Exit | Scope | Canonical pointer advanced |
| --- | ---: | --- | --- |
| No overrides | 0 | `full` | Yes, expected |
| `--config` with the exact default file | 0 | `full` | **Yes, defect** |
| `--results-dir` with the exact default directory | 0 | `custom` | No |
| `--test-data` with the exact default file | 0 | `custom` | No |
| `--summary` with the exact default file | 0 | `custom` | No |
| `--output-dir` with the exact default directory | 0 | `full` | **Yes, defect** |
| Acceptance-model subset | 0 | `subset` | No |
| Same full input set, `--sample-size 9` | 0 | `custom` | No |
| Different report output directory | 0 | `custom` | No |
| Subset with a finite summary difference outside tolerance | 1 | `subset` | No |

Pointer targets remained complete and matched both checksums after each of these calls.

### R3 — ValueError before the CLI boundary

In a disposable copy of the real entry point, a local pandas stand-in raised `ValueError("simulated dependency initialization failure")` at import. The actual child process exited **1**, printed the traceback and no acceptance result, and created no canonical publication. The existing `python -S` regression at `scisum/tests/unit/test_rescore.py:609–613` covers an unavailable dependency, which raises `ImportError`. It cannot verify the initialization case.

Extend the startup exception boundary to return 2 with the dependency and initialization error in the diagnostic. Add a real child-process test for the non-`ImportError` case. Keep exit 1 reserved for completed comparisons that fail acceptance.

## 5. Complete test execution

Using the existing SciSum **Python 3.11.1, 64-bit AMD64** environment on **Windows 10 build 19045**, I ran the following from the `scisum/` directory in an isolated checkout layout. `python` below resolves to the original intended venv interpreter. Python bytecode generation and pytest caching were disabled.

```text
python -B -m pytest -p no:cacheprovider -ra tests
python -B -m pip check
```

| Check | Result |
| --- | --- |
| Scorer and loader unit tests | 129 passed |
| Real-metric integration tests | 5 passed |
| Entire explicitly collected suite | 134 passed, 0 failed, 0 skipped in 46.63 s |
| `pip check` | Exit 0, no broken requirements |

The tests at `scisum/tests/unit/test_rescore.py:354–410, 625–629` exercise invalid values, duplicate prompts and duplicate summary **rows**. They miss duplicate raw headers. The publication tests at lines 490–535 and 680–765 cover ordinary subsets, failures, custom paths and pre-commit interruption, but miss a failing terminal after replace and the equal-path explicit options. The real-metric integration test at `scisum/tests/integration/test_cli.py:121–137` verifies golden scores and absence of a pointer for its custom fixture.

## 6. Historical baseline reproducibility

Two independent scratch checkout layouts used the unmodified scorer, default CLI arguments through `rp.main([])`, historical data, and the four hash-verified cached BLEU and ROUGE source files. Each launcher set `HF_EVALUATE_OFFLINE=1`, `HF_HUB_OFFLINE=1`, and `HF_DATASETS_OFFLINE=1`, then blocked and counted socket connections before importing the entry point. Both runs advanced only their copied canonical pointer and preserved all old run files in each copy. Their manifests recorded null Git commit, branch and dirty state, with a sanitized explanation that the copies lacked Git metadata.

| Independent run | Exit / network attempts | Acceptance / maximum gap | Public API sample | CSV records | Stored values matched |
| --- | --- | --- | --- | --- | --- |
| `20261227T231457814630Z-913f` | 0 / 0 | 9/9 at 0.001 / 0.00043986647371965434 | 0 differences of 434 | 432, with 318 `ok`, 9 `differs`, 105 `not_compared` | 427,008 of 427,008 |
| `20261227T231458071155Z-03aa` | 0 / 0 | 9/9 at 0.001 / 0.00043986647371965434 | 0 differences of 434 | 432, with 318 `ok`, 9 `differs`, 105 `not_compared` | 427,008 of 427,008 |

All 16 historical prediction files aligned by URL and reference with all 2,224 test rows. The test URLs were unique. The nine flagged means are the known historical word-count discrepancies. The prior baseline explains them within 0.0005 by counting empty outputs as zero words. The two independent score CSVs matched the pre-remediation CSV byte for byte and shared the same raw SHA-256 as all three later shipped score files:

```text
4ebfd02bc1c7f0b4b8117607e8867184743e23c3031005f51504bf7a2d65bcd9
```

## 7. Canonical publication and provenance

The shipped `scisum/reports/phase0/latest.json` still selects `runs/20261227T201145307099Z-9bf3`. Both pointer digests match the target's raw files. The manifest's normalized hashes match all 18 historical inputs, the current scorer and metric loader, the config and runtime lock. It records `scisum`, the actual reviewed commit, `dirty: true`, and no Git error. The latest run is explicitly a result from an uncommitted source tree. Both temporary full runs also passed independent checks of those hashes, the raw score and manifest pointer checksums, and all four metric source digests. Source inspection at `scisum/scripts/metric_code.py:72–112, 115–157` and the passing altered-cache sentinel test verify that source bytes are checked before import.

| Independent publication probe | Exit | Pointer and artifact result |
| --- | ---: | --- |
| Raise before pointer replacement after the run is staged and published | 2 | Previous pointer and its checksums preserved. The finished run was left unselected. |
| Fail writing the staged manifest | 2 | Previous pointer and its checksums preserved. No new run reached its final path. |
| Fail `os.replace()` for `latest.json` | 2 | Previous pointer and its checksums preserved. The finished run was left unselected. |
| Raise `BrokenPipeError` on the final status write after a successful replace | 2 | **Pointer advanced.** Its new target contained both files and both checksums matched. |
| Fail a buffered stdout write at interpreter finalization | 120 | **Pointer advanced.** `main()` returned 0 before the failing flush. The new target's checksums matched. |
| Use a summary placed inside the output tree | 2 | Rejected before publication. Input bytes and previous pointer preserved. |

The full publication probe used the approved input hashes and reported zero network attempts and no staging debris. The original reports and historical input copies were byte-identical after the probes. The interleaving test in Section 4 confirms the absence of rollback at the tested commit boundary. These checks cover process-level publication behavior.

## 8. Fresh Python environment

I made a new Python 3.11.1 venv outside the repository and used the documented locks without substitutions:

```text
python -m pip install --no-cache-dir --require-hashes -r requirements/build.lock
python -m pip install --no-cache-dir --require-hashes --no-build-isolation -r requirements/local.lock
python -m pip check
```

The build install exited 1 because the available index returned no matching distribution for `packaging==26.4`. A separate availability probe for the runtime command exited 1 at `absl-py==2.5.1`, before a package build. Fresh-environment `pip check` and integration could not verify an installed environment. A separate empty-cache `--fetch-metrics` invocation in a copied application returned 2 with Windows socket permission error 10013 and cached no files.

The existing environment matches all 51 active runtime requirements and passes `pip check`. It has setuptools 65.5.0 and lacks wheel, so it does not demonstrate the documented locked build. The runtime lock has 1,674 hashes and the build lock has 6. The normalized runtime lock digest matches the shipped manifest. The prior remediation report claims a successful two-lock install and fresh metric download in its environment. This review establishes package/source access limitations and does not establish a defect in the lock or a successful fresh installation.

## 9. Protected research artifact integrity

Using `git ls-tree -r --name-only -z 6f88710` and `git show 6f88710:<path>`, I compared the checkout with all 48 historical blobs. The raw checkout differs from the Git blobs due to line endings. After CRLF-to-LF normalization, all 47 files other than `.gitignore` match exactly. This includes the research code, notebooks, datasets and historical evaluation outputs. The original report pointer and report files stayed in place. No historical credential was printed or tested. The previous reports record owner confirmation of revocation.

## 10. R4, R5 and remaining limitations

- **R4 — Not Resolved, non-blocking.** In a disposable fixture with `standard_prompt_sentences_count` present in the summary and no stored sentence-count column, the run exited 0 and omitted the comparison. `scisum/scripts/rescore_predictions.py:363–374, 423–428` still skips this case. Existing historical comparisons are unaffected. A missing-column record or diagnostic would make it visible.
- **R5 — Verified in part.** The runtime lock, input, script and metric digests are recorded and match. `scisum/scripts/rescore_predictions.py:775–784` still lacks a separate build-lock digest and a separate origin revision for each helper file. Those are provenance enhancements. The related install/access limitations are documented in Section 8. Power-loss durability, a real fresh Git clone, Linux and other Python versions remain unverified.

## 11. Material issues

The four blocking rows in Section 3 are **Medium** severity and reproduce or extend the already-documented contract defects. The `--config` presence case at `scisum/scripts/rescore_predictions.py:809–833, 837–842` and deferred stdout flush at lines 790–807 and 870–872 are additional reproductions of the existing R2 defect. I identified no unrelated blocker. The missing latest report limits the documentation review. The blocking behaviors were reproduced directly.

## 12. Recommended explicit commit contents

After targeted fixes, rerun the focused checks and stage only with owner approval:

- `.gitignore`, `CLAUDE.md`, the plans and their referenced handoff/audit documents, the Phase 0 implementation, remediation and review documents, and `docs/PROGRESS.md`.
- `scisum/README.md`, `scisum/pyproject.toml`, and the intended files in `scisum/configs/`, `scisum/requirements/`, `scisum/scripts/` and `scisum/tests/`.
- `scisum/reports/phase0/BASELINE.md`, `scisum/reports/phase0/latest.json` and exactly the run directory selected by the re-verified pointer. Retain the three earlier runs locally and exclude them by explicit staging. A directory-wide add would also select those runs.

Keep local environments, caches, downloaded metric source, archives and temporary publication files outside the commit.

## 13. Remaining steps before formal Phase 0 closure

Make the targeted R1–R3 corrections on the reviewed branch and independently reproduce the expected regression outcomes. Verify the fresh Python 3.11 install, pinned fetch and real integration suite where the intended package source is reachable. After owner authorization and a local commit, verify a real fresh clone, run from a clean tree, and confirm the canonical manifest identifies the reviewed commit and the score CSV retains the historical digest. Phase 0 closure is a separate owner decision.

## 14. Final verdict

**CHANGES REQUESTED.** Passing tests and an intact historical baseline do not resolve the reproducible acceptance and publication failures. This report is the only persistent change made by the review.


</details>
