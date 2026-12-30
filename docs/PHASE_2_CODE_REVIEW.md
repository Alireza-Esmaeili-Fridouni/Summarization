# SciSum Phase 2 independent implementation review

2026-12-30 · **CONDITIONAL GO**

## 1. Executive summary

The frozen splits are scientifically defensible for SciSum, regenerate on both supported Python versions, and preserve the historical test cohort. The new ROUGE and BLEU paths reproduce the stored Qwen2.5-1.5B results. Windows process-level locking and restart recovery passed independent tests. The external test set design and the extended metrics study satisfy the written Phase 2 scope.

Before an owner-approved local commit, close the validation gaps in the public scoring and prediction entry points and make the Qwen3-4B parity gate enforce the approved row-level comparison. Before the approved Colab run, make the notebook enforce the selected commit, CUDA runtime and successful smoke check. These are targeted corrections. Remote GitHub Actions and full-model BERTScore parity remain pending.

## 2. Repository state and scope

- **Verified locally.** Branch `scisum-phase-2-data-evaluation` and `HEAD` at `87982e9106352e1bcb51c82e174f5bd57cd3be5b`. This is also the tip of local `scisum` and its tracking ref `origin/scisum`. The branch reflog shows creation from `scisum` and no Phase 2 commit. The index has no staged changes. The read-only GitHub branch search returned no matching branch. Direct `git ls-remote` was blocked by the local network boundary. No remote workflow was started.
- **Tracked changes.** Five paths were modified at review entry. They are `.github/workflows/ci.yml`, `docs/PROGRESS.md`, `scisum/README.md`, `scisum/pyproject.toml`, and `scisum/requirements/dev.lock`.
- **Phase 2 untracked files.** The data and evaluation packages, two scripts, the Colab notebook, five split artifacts, eight new unit test modules plus their fakes, one integration test module, the implementation report and two design documents. The working Phase 2 plan and prior independent plan review are also untracked. No unexpected application scope changes were found.
- **Protected paths.** Research files, datasets and results match the research base `6f88710` under Git's line-ending rules. Phase 0 scripts, config, frozen locks and canonical artifacts match `d38d700`. Both files referenced by the canonical Phase 0 pointer match its raw digests. Phase 1 source and tests match `fad3e28`. The current raw SHA-256 values and UTC modification times of all 35 entries in the prior plan-review dataset, results and run inventories match, including the 12 files in the six pre-existing untracked run directories. Keep those directories local and stage explicit paths when authorized.
- **Independent plan review.** Its raw SHA-256 at entry was `3f34641514d1551e7424b41b3d463fa4de3f7ad0c76eaa7596ffbf74c601c410`. It matches the exit snapshot. The file is untracked and the prior hash inventory does not include it. Its preservation during this review is independently verified. Its unchanged state before entry is the implementation report's attestation.

I applied the dedicated-branch, approval and materiality policies in `CLAUDE.md`, the V2 plan, progress and handoff, the approved Phase 2 plan, the independent plan review, the implementation report and the two design documents. Closed phases were checked for preservation. This review is the only project file added.

## 3. Independent verification commands and results

Windows, Python 3.11.1 and 3.13.18. I copied the relevant checkout files to `%TEMP%\scisum-phase2-code-review-t62qjvcn` and used two new virtual environments. An index-based pip attempt could not obtain the first build pin in this environment. I recovered 33 original distribution archives from the existing package cache by matching SHA-256 values from the locks, then installed offline with pip's own hash enforcement. This tests the locked Windows artifacts and builds. GitHub-hosted resolution and Linux execution remain pending.

From the repository root, with the per-command trust setting for this checkout:

```powershell
$g = @('-c','safe.directory=C:/Users/Administrator/Desktop/scisum/Summarization','--no-optional-locks')
git @g status --porcelain=v1 -b
git @g rev-parse HEAD scisum origin/scisum
git @g diff --cached --name-status
git @g diff --check
git @g reflog -4 --format='%h %gs'
git @g for-each-ref --format='%(refname) %(objectname)' refs/heads refs/remotes
git @g diff --name-status 6f88710 -- . ':!.gitignore' ':!docs' ':!CLAUDE.md' ':!scisum' ':!.github'
git @g diff --name-status d38d700 -- scisum/reports/phase0 scisum/configs scisum/scripts scisum/requirements/local.lock scisum/requirements/build.lock scisum/requirements/build.in
git @g diff --name-status fad3e28 -- scisum/src/scisum/ingestion scisum/src/scisum/summarization scisum/tests/unit/test_package.py scisum/tests/unit/test_prompts.py scisum/tests/unit/test_schemas.py scisum/tests/unit/test_validation.py
git @g ls-remote --exit-code --heads origin refs/heads/scisum-phase-2-data-evaluation
wsl --list --quiet
```

I also ran `Get-FileHash` for the canonical run, the plan review and all entries in the prior integrity inventories, and compared the prior UTC ticks and SHA-256 values. The entry and exit inventory compared raw bytes for all 136 existing tracked and visible untracked files. Every digest matched and this review was the only added path. Git's protected diffs and staged diff were empty. `git diff --check` reported only the checkout's LF-to-CRLF notices. WSL returned `Wsl/E_ACCESSDENIED` and Docker and Podman were unavailable.

For each interpreter, from the scratch copy's `scisum` directory, `$py` is the new venv's executable, `$ruff` is its Ruff executable, `$r` is the scratch root and `$v` is `311` or `313`. `build$v` is a separate copy of the package tree for each build. I cleared `PYTHONPATH` and `PYTHONSTARTUP` and set `PYTHONDONTWRITEBYTECODE=1`.

```powershell
$env:PIP_NO_INDEX = '1'
$env:PIP_FIND_LINKS = "$r/wheelhouse"
$env:PIP_NO_CACHE_DIR = '1'
& $py -m pip install --require-hashes -r requirements/build.lock
& $py -m pip install --require-hashes --no-build-isolation -r requirements/dev.lock
& $py -m pip install --no-deps --no-build-isolation "$r/build$v"
& $py -m pip check
& $ruff check --no-cache .
& $ruff format --check --no-cache .
& $py -m pytest -q -p no:cacheprovider --basetemp "$r/test$v-recheck" tests/unit
& $py scripts/make_splits.py --verify
& $py -m pytest -q -p no:cacheprovider --basetemp "$r/integration$v" tests/integration/test_historical_scores.py
```

| Check | Python 3.11.1 | Python 3.13.18 |
| --- | --- | --- |
| Hash-checked build and dev installs, non-editable package, `pip check` | Passed | Passed |
| Import provenance and lazy metric imports | `site-packages`, model stack absent | `site-packages`, model stack absent |
| Ruff check and format | Passed, 35 files formatted | Passed, 35 files formatted |
| Offline unit suite | 311 passed in 114.18 s | 311 passed in 115.95 s |
| Split regeneration | All five artifacts identical after LF normalization | All five artifacts identical after LF normalization |
| New historical integration suite | 4 passed in 24.33 s | 4 passed in 20.52 s |

The first unit invocation had 310 passes and one failure on each interpreter because I omitted the root research `config.py` from the scratch copy. The test reads its prompt constants as source. I copied that unchanged input and reran the complete suite. The unit suite includes a socket guard and runs using the installed package.

I ran the following additional commands from the scratch root. The scratch scripts read the copied dataset, results and artifacts. `edge_audit.py` used the scratch source tree and fake scorers. `token_audit.py` used `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, a scratch `HF_HOME` and previously available tokenizer files plus the released packages from the plan-review scratch area. It executed only the upstream `sent_encode` function extracted from source. `lock_audit.py` ran from the original repository so it could compare with Git.

```powershell
python -B "$r/split_oracle.py"
& "$r/v311/Scripts/python.exe" -B "$r/shortfall.py"
$env:PYTHONPATH = "$r/scisum/src"
python -B "$r/edge_audit.py"
python -B "$r/token_audit.py"
python -B "$r/token_lf_audit.py"
python -B "$r/lock_audit.py"
python -B "$r/preservation.py"
```

The independent oracle reproduced all memberships, exclusions, links and digests. The shortfall probe returned `890 888 2`. The edge probe imported all 16 historical files and reproduced the numerical results and failure cases below. The lock audit found zero mismatched shared pins. I did not repeat the closed Phase 0 baseline.

## 4. Original CONDITIONAL GO clarifications

| Clarification | Independent assessment |
| --- | --- |
| Precisely define the split recipe and derive counts | Met. Independent membership reconstruction and both package regenerations agree. Groups remain whole if the validation target cannot be reached. |
| Separate historical BERTScore parity from legacy over-limit failures and verify the real scorer later | Cohort separation is correct. The Qwen3 in-limit acceptance gate can pass with material per-row error. Section 12 gives the required correction. The real model gate remains open. |
| Define a committed JSONL record and use strict import and separate reporting | The newline commit boundary, Windows locking, tail recovery and historical importer are verified. The batch generator has a validation gap that can permanently commit incorrect text. The direct report API also accepts duplicate rows and supplied non-finite BERTScore values. |

## 5. Data and split verification

Source URLs parse to case-sensitive `openreview:<forum id>` values. Network access is unnecessary. The independent oracle normalized titles and abstracts using NFKC, Unicode lowercasing, `[^\w\s]+` replaced by a space, and collapsed whitespace. It indexed **sets** of consecutive five-word shingles, checked equality of normalized titles and Jaccard similarity at **at least 0.20**, and built connected components across both source splits before assigning anything. Production code uses integer arithmetic for the inclusive test. Equal nonempty normalized titles link even without a shingle match. There were no empty normalized titles in these sources.

The oracle found 44 links and 44 two-paper components plus 11,032 singletons, and agreed with every manifest link and overlap exclusion. The production implementation also handles transitive components and has unit coverage. Training members of any component containing a test paper are excluded first. The remaining whole groups are ordered by SHA-256 of UTF-8 `42:<smallest full case-sensitive ID>`, with the full ID as the tie-breaker. The target is computed as the ceiling of 10% of source training. The ordered greedy selection skips groups that would overshoot. With 8,896 synthetic training rows in groups of four, I observed 888 validation rows and a shortfall of two, with no group split. That greedy policy is the approved recipe.

| Partition or count | Independently observed |
| --- | ---: |
| Source training | 8,896 |
| Overlap exclusions | 13 |
| Validation | 890 |
| Validation references of at most 30 words | 784 |
| Long-reference exclusions after validation selection | 1,102 |
| Final training, all references at most 30 words | 6,891 |
| Historical test, membership preserved | 2,224 |
| Historical test references of at most 30 words | 1,957 |

Training, validation and exclusions cover source training exactly. They and the historical test are disjoint. The oracle found zero shared IDs, URLs, normalized titles, normalized abstracts or qualifying shingle links between the three retained cohorts. The 30-word exclusion applies only to final training. `load_split` checks the relevant artifact hash, count, uniqueness, source hash and ID lookup. `--verify` checks all five files against full regeneration. The verified source and artifact digests are for LF-canonical bytes.

| File | SHA-256 |
| --- | --- |
| `train_data.csv` | `de0f34239f5b212eeaaacbdcb12b3d38231dc23dc171711238a6adf069e57657` |
| `test_data.csv` | `299ed5723f6f7c81ccbdb971feece8eedb0ecee9695f25ffdf93c18e08aed072` |
| `train.txt` | `ed86401eb7b292292ba24a5209e2df868c96129cd10c039cb07af913e45dc5c4` |
| `validation.txt` | `fa55a394ddba49c9b2d3c299ba21481d8713300bcc0d323f8c57fd956cd43368` |
| `test.txt` | `10090278a208bab1358cceedda7c0bf64e88546fb6788c37ab48df1ce12b29ae` |
| `excluded.csv` | `611e593a3d71f835def467cd3fb0a7cdfcd368ac6c867ef93abca8500b48c31e` |
| `manifest.json` | `ab056e74ad74cd9451e4ab5a419da32076d6abc43c524742780a0bde4ce5a187` |

This bounds leakage under the approved lexical heuristic. A paraphrased, translated or substantially rewritten work can evade it. The historical benchmark was previously used for comparisons and retains that status.

## 6. Evaluation harness

ROUGE-1/L is non-stemmed F1 from `rouge-score`, macro-averaged over papers. Sentence BLEU uses case-sensitive 13a tokenization, clipped n-gram counts to order four, no smoothing and a 0–1 scale. Corpus BLEU pools the clipped counts and text lengths before applying the geometric mean and corpus brevity penalty. Sentence BLEU remains useful for historical parity. Empty predictions stay in the denominator, and an all-empty nonempty corpus returns zero. An empty subset has count zero and unavailable scores. The report keeps quality for the full cohort and the ≤30-word reference subset at full precision, with separate whole-cohort format compliance and factual consistency marked as unassessed.

| Qwen2.5-1.5B prompt | Sentence BLEU mean | Corpus BLEU | Maximum stored sentence BLEU difference |
| --- | ---: | ---: | ---: |
| Standard | 0.018411037859 | 0.039423275634 | `5.56e-17` |
| CoT | 0.019367986532 | 0.041131121075 | `2.78e-17` |
| DSP | 0.019439866474 | 0.039498292906 | `2.78e-17` |

For all 6,672 evaluations both ROUGE scores matched stored values exactly after historical rounding. Each ROUGE and sentence BLEU aggregate matched its summary within 0.001. The importer aligned all 16 files with the historical cohort by forum URL ID, checked exact reference text, required all stored columns, and rejected duplicate headers, ragged CSV, duplicate IDs, missing or foreign IDs and non-finite scores in tests. A separate raw URL comparison matched all 2,224 exact URL strings in each result file. The importer permits additional unique columns and equivalent URL encodings of the same forum ID. A malformed roster raises but currently names only the file. The intended mapping-based join checks missing and unknown IDs. ROUGE failures and non-finite scores raise in the scoring path.

The archived Phase 0 scorer and R4 can stay frozen. The new importer requires the stored-only columns affected by R4. It has no dependency on the Phase 0 metric loader. The direct reporting boundary still needs the checks in Section 12.

## 7. BERTScore implementation and Colab readiness

**Source and fake-scored checks.** The approved SciBERT snapshot is pinned by full revision `24f92d32b1bfb0bcaf9ab193ff3ad01e87732fc1`. The same resolved local directory supplies model and tokenizer. Explicit layer 8, no IDF and no baseline rescaling match the historical reconstruction. The released BERTScore defaults are single-layer output and `use_fast_tokenizer=False`. Transformers can resolve the latter to a fast backend. The phase does not establish the old runtime's exact dependencies and backend. The implementation sets the limit and right truncation on the actual scorer tokenizer. It measures untruncated lengths including special tokens for both scored sides, marks clipping per row and reports prefix-based aggregates and counts. A blank candidate bypasses BERTScore with a documented zero. A nonblank no-content-token candidate has a separate zero status. Blank or contentless references fail, as do missing predictions, invalid scorer shapes and non-finite results. On an unexpected batch exception, at most one retry per row isolates offending IDs and the original batch failure still stops the run.

**Lightweight reproduction.** With Transformers 5.24.1 and Tokenizers 0.23.3, the actual SciBERT tokenizer reported `BertTokenizer`, fast, with sentinel `1000000000000000019884624838656`. The released upstream encoder raised `OverflowError` on ordinary text at that limit and `AttributeError` on an empty string. With the wrapper's limit, 509/510/511/600 one-token words produced 511/512/513/602 original tokens and 511/512/512/512 kept tokens. Changing the suffix after the first 510 content tokens left encoded IDs unchanged. A NUL-only candidate encoded to the two special tokens, while punctuation retained content tokens. These results validate tokenizer behavior without model weights.

**Historical cohorts.** All 10,004 blank historical prediction instances had stored zero triplets. The separate 1,846 nonblank all-zero instances across 1,169 papers were exactly the over-limit instances in the tokenizer audit. The original research scorer's bare exception fallback and the exact correspondence strongly support the over-length failure explanation. Archived exception logs are unavailable. All 6,672 main-fixture predictions fit and are nonempty. The table gives **stored row mean minus published summary**, before any new model scoring.

| Qwen2.5-1.5B prompt | Precision delta | Recall delta | F1 delta |
| --- | ---: | ---: | ---: |
| Standard | −0.000183004 | −0.000248201 | −0.000393435 |
| CoT | −0.000007644 | +0.000312050 | +0.000286421 |
| DSP | −0.000009442 | +0.000336331 | +0.000457734 |

The command tests all nine new means after per-row three-decimal rounding against the published summary at absolute tolerance 0.001. It emits unrounded results and per-row difference diagnostics. The frozen research BERTScore code uses Python `round(tensor.item(), 3)`, while Phase 2 currently routes the comparison through NumPy rounding shared with ROUGE. The two can differ on a float64 boundary such as `0.0875`. For exact historical policy, use Python rounding in BERTScore comparison and keep the independently verified NumPy ROUGE rule. This distinction is secondary to validating the real scorer and the Qwen3 row-level gate.

For Qwen3-4B standard, the tokenizer audit reproduced 1,784 in-limit and 440 over-limit predictions. The latter IDs exactly equal the nonempty stored-zero IDs. The command keeps them out of the accepted parity cohort and records their new prefix scores separately. It checks the cohort sizes and stored-zero membership. Its current pass criterion for the 1,784 rows is a mean difference per metric, despite computing useful row-level diagnostics. Section 12 explains the resulting false pass.

**Command and notebook.** The thin command checks the real model's eight-layer path, an ordinary identical/related/unrelated case, the 512-token boundary, prefix equality, empty predictions and repeatability before full scoring. A false smoke result stops the command and produces an incomplete report with exit 1. Expected setup or scoring errors give exit 2 and a diagnostic on stderr. Save that log when the model or scoring raises before an artifact exists. The successful reporting path captures the actual commit, tracked status, revision, Python and scoring-library versions, dtype, device/GPU, attention mode, effective tokenizer, batch size, four input hashes and all new and stored row scores. A smoke-only result is marked incomplete.

The notebook selects a commit and ordinarily uses Colab's preinstalled Torch and Transformers. Its shell calls do not enforce checkout, install or smoke exit status, and the command can default to CPU. The full command repeats smoke internally, which helps guard scoring. It does not prove that the approved commit and GPU setup were used. The published GPU snapshot shows Torch `2.14.1+cu130`, Transformers `5.24.1` and Tokenizers `0.23.3`. The live runtime still needs checking. The pinned `.bin` path requires Torch ≥2.6 under the inspected Transformers version. Keep Colab's compatible CUDA Torch. If needed, use a separately recorded compatible Transformers 4 release with the same model revision and unchanged acceptance tolerance. No GPU runtime or weights were loaded for this review. [Published Colab GPU inventory](https://raw.githubusercontent.com/googlecolab/backend-info/main/pip-freeze.gpu.txt) · [Colab runtime versions](https://research.google.com/colaboratory/runtime-version-faq.html) · [BERTScore release](https://pypi.org/project/bert-score/0.3.13/)

## 8. Prediction storage and restart

The writer holds an OS lock for the run, publishes `run.json` with a same-directory temporary file and atomic replace, and compares settings, caller-supplied data hashes and the sorted expected-ID digest before reading committed rows. It refuses to adopt a predictions file without a manifest. The ordinary `Prediction` constructor checks field types and rejects unexpected fields. Resume scans bytes through the last newline, validates each complete record and checks IDs for membership and uniqueness before truncating a tail. This ordering preserves a corrupt file for diagnosis. Committed lines survive a local process kill after flush, and a partial final line is redone. `read_predictions` is a read-only completed-run check and rejects gaps or a trailing incomplete line.

On both Windows interpreters, the tests cut the final JSONL record at every byte, including inside a multibyte UTF-8 character, and recovered exactly the committed prefix. They rejected invalid complete JSON, invalid UTF-8, unknown and duplicate row IDs and mismatched settings, hashes and roster. A second writer was rejected while the first held the lock, and the run reopened with its flushed record after the first process was killed. Another test interrupted generation between batches and recovered only the pending ID. The Linux branch calls nonblocking exclusive `fcntl.flock` and retains the handle until close. This matches the single-writer design by inspection. Linux execution was unavailable locally. Google Drive, distributed filesystems and power-loss durability remain outside the verified contract.

The edge probe showed that a scalar string can be split into one-character predictions and committed when its length equals the batch count. A negative batch size silently does no work. Additional hardening opportunities concern JSON edge cases: Python equality accepts `true` and `1` as the same setting, Pydantic accepts repeated JSON member names with the last value winning, and mutating a record's nested metadata after construction can serialize a non-finite float as `null`. These cases are separate from the verified duplicate-row, torn-write and malformed-line behavior. The batch input guard is material for downstream generation. Explicit schema and canonical JSON validation can be tightened as richer settings and metadata are introduced.

## 9. Dependencies, packaging and CI

Using NumPy rather than pandas in `metrics` is proportionate. The CSV parser is standard library, the historical ROUGE rounding has an observed NumPy dependency, and both frozen source CSVs and all result files were read successfully. Moving the historical BERTScore comparison into `bertscore_check.py` keeps the command thin and permits focused tests of the acceptance gate. Both deviations fit the approved architecture.

The Phase 0 `local.lock`, `build.lock`, `build.in` and `eval` extra are unchanged. Shared pins matched for both interpreter versions when evaluated with Windows and Linux platform markers. The offline dev installations validated hashes and built the locked `rouge-score` sdist with the frozen build prerequisites and build isolation disabled. The non-editable package imported from `site-packages`. Importing the evaluation modules did not load numerical or metric libraries. The clean dev environments contained neither Torch nor Transformers, Tokenizers, BERTScore or Hugging Face Hub.

The CI diff adds the flat `scisum-phase-*` push filter, keeps Ubuntu 24.04 and both Python versions, installs hashed build prerequisites before locked dependencies, builds the app non-editable, runs `pip check`, Ruff and offline unit tests. Phase 0 lint exemptions are by frozen filename, so new scripts and integration tests are linted. The two integration suites are excluded from remote CI by the explicit test path. The documented `dev.lock` path is complete. An install using only `.[dev]` does not install `rouge-score` declared in `metrics`. Clarify that those extras must be combined for unlocked test installs or align `dev` with the test dependency set when touching packaging. The inherited major-version action pins remain under P1-2. [GitHub branch-filter syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushbranches-tags-branches-ignoretags-ignore)

## 10. External test set design

The design reserves the external data for assessment after model, prompt, generation and metric choices are frozen. ICLR 2025 onward with author-submitted TL;DRs measures a later sample of a similar population. The fallback recent arXiv set with owner-written references measures a different population and is reported separately. Both use a fixed eligibility frame, version-independent work IDs where available, lexical overlap checks against all 11,120 original papers, within-pool deduplication and deterministic sampling. At collection, apply the connected-component rule consistently when a new candidate bridges to an original paper, and record any borderline adjudication before sampling.

The ICLR reference comes from the same revision as the title and abstract. The fallback owner writes from title and abstract before viewing outputs, pilots ten papers outside the set, measures time, logs replacements for unfamiliar topics and checks their own repeatability. That design makes workload visible, and the resulting fallback claim remains limited by one annotator and the exclusions. A permitted immutable text snapshot plus a versioned manifest, hashes and revisions makes the frozen dataset recoverable. The plan correctly limits independence claims to SciSum training and selection. Public preprints and summaries may predate the submission year or appear in pretraining.

I independently recomputed the stored standard-prompt paired ROUGE-L SD as 0.102681. Under the stated approximation it gives 95% half-widths of about 0.009 and 0.020 for 500 and 100 independent papers. The illustrative 80% power effects of about 0.013 and 0.029 assume that same variance and a two-sided 5% test. These are budget and precision illustrations. The actual interval depends on the new population, groups and observed paired differences.

Official OpenReview notes and revisions provide an appropriate access path. Confirm venue, read permissions and TL;DR storage and redistribution rights before selection or snapshotting. The design allows official access checks and forbids bypassing the challenge. The arXiv plan is consistent with published descriptive-metadata and legacy API terms. No access probe against paper records, rights determination for specific text or external collection was performed. [OpenReview submission API](https://docs.openreview.net/how-to-guides/data-retrieval-and-modification/how-to-get-all-notes-for-submissions-reviews-rebuttals-etc) · [OpenReview terms](https://openreview.net/legal/terms) · [arXiv API terms](https://info.arxiv.org/help/api/tou.html)

## 11. Extended evaluation metrics study

The study meets the approved investigation objectives. It records source and tokenizer evidence, identifies feasible candidates, separates clipping from human agreement and proposes validation-only selection and held-out confirmation. The branch adds no alternative scorer, embedding module or model dependency for candidates. No full candidate model was executed in this review, and the implementation artifacts contain no evidence of a candidate run or metric adoption. The historical claim of no candidate execution is based on the study and available artifacts. A pre-existing MPNet cached weights entry at a different revision gives no execution evidence and was not used.

### Measurements and candidate evidence

The tokenizer-only audit reproduced the SciBERT distribution among 96,748 nonblank outputs: median 42, p99 522 and maximum 1,033, with 1,846 above 512 (1.91%) and 30 above 1,024. The longest reference was 60 tokens. Of the 1,846 clipped outputs, zero passed the current format validator and 1,498 had a `<think>` or `</think>` tag. The tags are observable evidence of reasoning leakage for that group. Length alone cannot establish what the remaining text contains. The global 1.9% is clipping prevalence, and effects can be large in particular slices, such as Qwen3-4B standard (440/2,224) and DSP (618/2,224). Changing encoders can change scores for in-limit summaries as well. Fewer clipped rows establish broader token coverage. Human agreement requires separate evidence.

At the study's pinned tokenizer revisions, LF-canonical text reproduced the other two distributions as well. Longformer had median/p99/max 46/540/1,153, with 3,308 above 512 and one above 1,024. ModernBERT had 44/530/768, with 2,636 above 512 and zero above 1,024. The over-256/384/512 abstract counts were 812/30/1 and 722/21/0 respectively. Retaining embedded CRLF from the Windows checkout gave 3,736 and 2,777 predictions above 512. Record LF canonicalization and the tokenizer backend in any subsequent experiment so that whitespace-sensitive counts can be reproduced.

Longformer and ModernBERT are plausible BERTScore-compatible encoders at their inspected revisions. Tokenizer and released-source probes support the 4,096 and 8,192 effective limits, ordinary encoding and the 1,024 boundary. Neither candidate would clip a stored prediction at its own limit. Longformer needs the same sentinel correction and uses a published BERTScore layer 7 from a different task. ModernBERT needs layer calibration. The current snapshot file allowlist would need model-specific additions. Without explicit global attention, Longformer's attention is local per layer, but information propagates across stacked layers and the BERTScore token-similarity stage still matches across the kept sequences. The study's statement that it never compares the whole text overstates the limitation. The tokenizer spacing and final-normalization observations are configuration-sensitive source findings. Effective contextual quality, batch invariance, memory and elapsed time remain empirical questions, especially on a T4 for long or poorly batched inputs. [BERTScore reference implementation](https://github.com/Tiiiger/bert_score) · [Transformers model sources](https://github.com/huggingface/transformers/tree/v5.24.1/src/transformers/models)

The embedding shortlist is coherent. MPNet uses mean pooling and a 384-token wrapper cap, while its tokenizer can expose a longer limit. Its clipping percentage in the study is a proxy computed using other tokenizers. Treat it as an estimate until measured with MPNet's pinned tokenizer. GTE ModernBERT offers CLS embeddings and an explicit 8,192-token inference cap. SciNCL's scientific citation training and title-plus-abstract inputs fit source relevance more closely than single-sentence factual grading. Source relevance, reference similarity and claim support are distinct outcomes. High cosine can survive negation or numerical reversals, and published factuality results on other corpora motivate a pilot without establishing transfer. Declared licenses must be checked at the pinned artifacts before reuse or redistribution. The study's limited future package changes and model-free test plan are proportionate. [MPNet pinned wrapper configuration](https://huggingface.co/sentence-transformers/all-mpnet-base-v2/blob/e8c3b32edf5434bc2275fc9bab85f82640a19130/sentence_bert_config.json) · [GTE ModernBERT model card](https://huggingface.co/Alibaba-NLP/gte-modernbert-base) · [SciNCL model card](https://huggingface.co/malteos/scincl) · [Sentence similarity and factual consistency study](https://arxiv.org/abs/2409.15090)

### Human agreement and adoption

The stratified technical pilot is appropriate for exposing failures, long outputs and cost. Keep its historical test cohorts descriptive and retain denominators and failure counts alongside paired comparisons. The human protocol has separate task-relevant dimensions, a blinded paper-and-abstract view, repeat ratings and inter-rater reporting where feasible. Kendall's tau-b addresses ordinal ties. Pair metrics on the same outputs and bootstrap papers or related-work components to preserve repeated outputs. With only three outputs per paper, within-paper pairwise concordance with an explicit tie rule is easier to interpret than per-paper correlation. Predeclare empty-output handling, the primary human outcome and the analysis of rare error flags. The example uncertainty intervals are planning illustrations. A 20-paper confirmation sample can yield wide or inconclusive intervals. [Resampling methods for summarization metrics](https://aclanthology.org/2021.tacl-1.67/) · [Limits of metric meta-evaluation](https://aclanthology.org/2024.findings-emnlp.869/)

| Proposed threshold | Scientific assessment |
| --- | --- |
| **More than 5% clipped** | A provisional cost and prevalence trigger for a long-context pilot. Choose the denominator and report rates per model/prompt and by compliance. A threshold crossing says nothing by itself about agreement or practical value. At a rate near 5%, the proposed human sample may leave very few clipped cases for confirmation. |
| **Tau-b difference above −0.05 on the in-limit cohort** | A defensible noninferiority design structure. The 0.05 margin needs a task-based justification and owner approval before viewing results. The interval must support the margin. An imprecise estimate warrants an inconclusive decision. |
| **Rank correlation below 0.9 with each existing metric** | A provisional redundancy screen. Low correlation can reflect noise, and high correlation can coexist with useful incremental signal. Make paired held-out improvement on the predeclared human dimension the decision criterion. Predeclare the outcome, baseline, fitting procedure, performance measure and practically meaningful improvement. |

Freeze the validation selection and confirmation paper groups before inspecting their ratings. Fit and tune encoder, layer, pooling, input form and any regression using selection papers only. Hash the entire choice, then assess it once on separate held-out paper groups, for example the proposed 40/20 partition, preserving the dependence structure. Use neither the descriptive historical pilot nor the external test set for configuration selection. Record overlap with model-selection validation and keep the current metrics if evidence is inconclusive. The three numerical thresholds are provisional design choices requiring owner approval. Their validation and any full candidate run belong to future work. The document's existence and investigation are sufficient for Phase 2.

## 12. Material findings and proportionate remediation

1. **Qwen3 in-limit parity can pass with material row-level error.** `evaluation/bertscore_check.py::check_legacy` sets acceptance from the signed mean difference. With two in-limit fake rows whose recalls changed by +0.02 and −0.02, and a separately clipped legacy-zero row, it returned `passed=True` while reporting a 0.02 maximum row error. The approved Qwen3 check covers the stored values of individual in-limit rows. Before commit, enforce a per-row criterion across P/R/F1 after historical rounding, or make material row mismatches require a documented owner-reviewed discrepancy before the gate can pass. Keep the nine Qwen2.5 comparisons at aggregate tolerance 0.001 and the 440 prefix results outside parity. Add the cancelling-error case to the existing focused tests.
2. **Public evaluation entry points accept inputs that can silently change the cohort.** Two copies of the same `Example` produced a two-paper report, supplied BERTScore precision `NaN` reached the report, and `score_bert(batch_size=-1)` returned no scored rows. The strict importer and ordinary scorer output checks passed. Before commit, reject duplicate IDs at the public scoring/report boundary, check finite precomputed BERTScore values before aggregation, and require a positive batch size in the public runner and Colab command. Cover the demonstrated cases with focused tests.
3. **Prediction batching can durably commit invalid generator output.** A generator returning the scalar string `"xy"` for two inputs passed the length check and committed `"x"` and `"y"` as two predictions. With `batch_size=-1`, generation returned with the run still pending. Before commit, require a positive batch size and a batch of strings, reject scalar text at the generator boundary, and assert that invalid batches leave the JSONL file unchanged.
4. **The Colab entry point needs a checked preflight.** Notebook shell lines can continue after a failed clone, checkout, install or smoke run, and the scoring command can fall back to CPU. Before the separately approved Colab acceptance run, enforce the full approved commit and successful install, request CUDA explicitly, and abort the notebook path after a failed smoke. A checked subprocess invocation or an explicit preflight and acceptance log is sufficient. Preserve the full report on a genuine comparison failure. This safeguard can be incorporated in the initial commit.

## 13. Non-blocking limits and deferred improvements

- Git verifies tracked preservation and the recorded hashes establish the untracked run files' preservation. The historical plan review's pre-entry provenance rests on the implementation attestation.
- The lexical leakage check has bounded recall. The test split is a historical benchmark. The format validator's known P1-1 sentence-boundary limitations still apply.
- Improve importer diagnostics by naming missing and unknown IDs. Consider stronger malformed-manifest error messages and stricter JSON member/type checks when run settings become richer. Windows locking evidence covers a local filesystem. CI is the next Linux check. The project needs no database or power-loss durability claim for Phase 2.
- Check the exact BERTScore rounding policy and keep precise runtime provenance. Candidate agreement, optimization, cost and licensing remain future decisions. Existing closed-phase debt retains its current disposition.

## 14. Pending GitHub Actions and full-model Colab acceptance

1. After an owner-approved push of the phase branch, verify both Ubuntu jobs on 3.11 and 3.13 for the approved commit. This is the pending remote workflow and Linux writer-lock evidence.
2. After separate owner authorization for Colab, use the approved clean commit with the checked GPU procedure. Record the actual runtime, CUDA Torch, package versions, backend, device, dtype and pinned revision. Require a passing real eight-layer smoke check on ordinary scientific examples and the 512-token boundary before historical scoring.
3. Require all nine Qwen2.5 rounded aggregates within 0.001 of the published summary or the V2-approved evidenced explanation. Examine Qwen3's 1,784 in-limit rows against their stored scores at the approved row criterion. Confirm the 440 stored zero triplets and report finite new prefix values separately. Preserve the complete report, row CSV and diagnostic log. If parity misses, diagnose with row differences and the documented single fallback to an exact compatible Transformers 4 environment. Leave acceptance open for unexplained gaps.

## 15. Final verdict

**CONDITIONAL GO: Ready subject to specified material safeguards or corrections.** Address the locally demonstrated parity, evaluation and prediction-validation gaps before the owner-approved local commit. The notebook preflight is required before the approved Colab acceptance run. The verified splits, ROUGE/BLEU results, Windows recovery behavior and written designs support proceeding under those conditions. GitHub Actions and full-model BERTScore acceptance are pending. Phase 2 remains open.
