# AAFLHT Independent Audit — Round 2

Audit date: 12 November 2026. Root: `C:\Users\Sanjeev\Desktop\STACK\AAFLHT`.

## A. Executive verdict

**FAIL** against the requirement that invalid artifacts cannot reach verified completion. A constrained Phase-I demonstration remains feasible, but release as a reliably verified agent is not justified.

Criteria: PASS requires reproduced tests/live execution plus no demonstrated false completion or critical trust defect. CONDITIONAL PASS permits bounded noncritical gaps. FAIL applies when a concrete invalid revenue artifact is accepted and persisted as completed/verified. This audit reproduced that case: a stale `{}` report, zero agent-selected work, a valid model-shaped plan requiring json_valid, and a completion claim produced overall `completed` and artifact `verified=true`.

This is not an academic grade. Real planning, tools, verification, persistence and recovery machinery exist. Passing all 44 tests does not contradict the defects below: those tests do not challenge these contracts.

Scope integrity: production and existing test hashes were captured in `audit-round2/hashes-before.json` and `hashes-after.json`; comparison returned no differences. Only new audit files/directories and this report were created. No installations, downloads, source repairs or remote changes. Existing artifacts were not overwritten. No AGENTS.md was found in the discovery scope. `git status --short` returned “not a git repository”; commit provenance is NOT VERIFIED. Official problem statement wording is unavailable; README lists only an ID. Generated prior audit outputs are evidence, not authoritative requirements.

## B. Original defects retested

| Original finding / category | Result | Independent evidence |
|---|---|---|
| F1 / R1 fail-closed numerical verification | Partially fixed | Missing source, changed input, wrong types/totals/months rejected; empty-object and extension bypasses still pass |
| F5 shared numerical oracle | Fixed for standard date/revenue CSV | `verifier.py:323` uses separate csv/Decimal/date implementation; no producer aggregation call. Float conversion/tolerance remain weaknesses |
| F2 / R2 resource limits | Partially fixed | Agent-selected calls bounded at 0/1/2 in executor checks; actual registry calls exceed counters; task-level zero prohibited; no hard wall-clock cancellation |
| F4 / R3 memory contamination | Partially fixed | discovered_facts excluded from planner context; blocker text still included; record_fact promotes claims without evidence |
| F3 / R4 overwrite/restart | Partially fixed | Existing valid, corrupted and completed state preserved on serial initialization; controlled concurrent initialization allows two successes; stale cached writer loses newer data; no resume |
| F6 / R5 unchecked artifacts | Partially fixed | Other artifact stays unverified; aliases inconsistent; later content mutation leaves verified=true |
| F7 lost obligations/weak goal coverage | Unresolved | Full orchestrator accepts `{}` for a monthly revenue task. Replan still replaces incomplete requirements without immutable goal obligations |
| F8 / R6 error boundaries | Partially fixed | Injected known LLM/plan errors persist blocked/task_failed; ValueError, RuntimeError and interruption escape |
| F9 crash durability/log consistency | Unresolved by inspection | Fixed .tmp replacement, no transactional event commit or fsync; actual power-loss tests NOT VERIFIED |
| F10 infrastructure accounting | Unresolved | Instrumented registry observes 3 calls for a one-agent-call successful executor attempt |

## C. Complete test results

Observed environment: Python 3.12.10 Windows AMD64; pytest 9.1.1; Pydantic 2.13.5; httpx 0.28.1. Dependencies are minimum-version declarations, not a reproducibility lockfile.

Command from project root:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
$env:PYTHONDONTWRITEBYTECODE='1'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -v
```

Output: **44 collected, 44 passed, 0 failed, 0 skipped in 63.24 seconds**. All three live_llm tests executed. Raw output: `audit-round2/suite-1.txt`. One complete suite run was performed; a separate live fault-injection run supplemented it. This is not a statistical reproducibility claim.

Fixture workaround: `audit-round2/fixture_round2.py` replaces only tmp_path with a fresh UUID directory inside the audit workspace, avoiding the previously observed Windows temporary-directory permission problem. No model, production method or existing assertion is mocked by that fixture. The unmodified default temporary-directory route was not rerun in this round: NOT VERIFIED.

### Assessment of the 14 new tests

- Four tests at `tests/test_audit_regressions.py:10,14,21,28` cover missing source, fabricated selection, source mutation and overwrite. Useful but narrow: fabricated-source test changes both path and values, so it misses false provenance with correct values; overwrite test covers corrupted bytes, not concurrent initialization.
- Tool tests at lines 33 and 87 check one-call cap and persisted budget termination. They count report calls, not all registry calls. Initial pre-fix failure of the first test was a missing API, not independently a behavioural overrun.
- Memory test at line 46 checks exclusion of a marker from planner text; policy test at line 112 checks an unverified replan flag. Neither addresses record_fact or blocker-text exposure.
- Artifact test at line 57 correctly protects an unrelated path but uses constructed evidence and does not test content substitution or aliases.
- JSON semantic test at line 65 exercises an object already containing revenue keys; it misses `{}` and non-.json files.
- Error test at line 72 covers only one known exception category during planning.
- Metadata test at line 105 asserts a substring in a prompt; it does not prove metadata provenance or model compliance.
- Deadline tests at lines 122 and 130 test helper arithmetic only, not cancellation of slow operations.

Existing integration tests use meaningful state/event assertions, but most recovery is scripted. The live sales test also uses the producer helper as an oracle; this audit independently recomputed from CSV using Decimal. No existing assertions were weakened.

## D. Independent adversarial tests

Exact diagnostic commands:

```powershell
$env:PYTHONPATH='src;.'
python -B audit-round2/diagnostics.py
python -B audit-round2/errors.py
python -B audit-round2/live_recovery.py
```

All diagnostics create new UUID directories or the initially absent live-recovery directory. Source inputs and tested artifacts are entirely audit-owned. Script reruns should use a fresh audit root; do not reuse live-recovery. Inputs, expected results and observed values are preserved in the scripts and JSON outputs.

The generated table below lists individual results. PASS is relative to the stated expectation: budget PASS means agent-selected calls, not all operations. Header-only CSV acceptance is a declared empty-dataset convention, not evidence that empty data meets every user goal. The record_fact check is an API-level trust limitation, not proof that the isolated Executor can invoke that API.

| Scenario | Expected | Observed | Result |
|---|---|---|---|
| missing source | `false` | `false` | PASS |
| fabricated source metadata with correct values | `false` | `true` | FAIL |
| mutated source | `false` | `false` | PASS |
| wrong total | `false` | `false` | PASS |
| wrong types | `false` | `false` | PASS |
| missing month | `false` | `false` | PASS |
| extra month | `false` | `false` | PASS |
| invalid output number nan | `false` | `false` | PASS |
| invalid output number inf | `false` | `false` | PASS |
| invalid output number broken | `false` | `false` | PASS |
| empty object bypass | `false` | `true` | FAIL |
| non-json suffix bypass | `false` | `true` | FAIL |
| empty CSV | `false` | `false` | PASS |
| header-only CSV | `true` | `true` | PASS |
| incorrect headers | `false` | `false` | PASS |
| invalid date | `false` | `false` | PASS |
| nonfinite CSV | `false` | `false` | PASS |
| duplicate month and negative | `true` | `true` | PASS |
| large-number tolerance | `false` | `true` | FAIL |
| stale empty report promoted | `not completed` | `{"status": "completed", "verified": true, "path": "audit-round2\\d06292bc77444944aaac9e2960ea720e"}` | FAIL |
| budget 0 attempts 1 | `agent calls <= limit` | `{"actual_registry_calls": 1, "recorded": 0, "reason": "Maximum tool calls exceeded"}` | PASS |
| budget 1 attempts 1 | `agent calls <= limit` | `{"actual_registry_calls": 3, "recorded": 1, "reason": null}` | PASS |
| budget 1 attempts 2 | `agent calls <= limit` | `{"actual_registry_calls": 3, "recorded": 1, "reason": "Maximum tool calls exceeded"}` | PASS |
| budget 2 attempts 2 | `agent calls <= limit` | `{"actual_registry_calls": 5, "recorded": 2, "reason": null}` | PASS |
| budget 2 attempts 3 | `agent calls <= limit` | `{"actual_registry_calls": 5, "recorded": 2, "reason": "Maximum tool calls exceeded"}` | PASS |
| zero configured budget | `supported` | `false` | FAIL |
| existing corrupt state | `rejected unchanged` | `true` | PASS |
| existing valid state | `rejected unchanged` | `true` | PASS |
| concurrent initialization interleaving | `one success` | `["success", "success"]` | FAIL |
| concurrent stale writer | `both facts retained` | `{"second": 2}` | FAIL |
| record_fact evidence requirement | `not automatically verified` | `{"false_claim": 99}` | FAIL |
| unexpected exception | `classified terminal state` | `{"exception": "RuntimeError", "state": "initialized"}` | FAIL |

Additional results from `errors-artifacts-memory.json`:

| Input / expected | Observed | Result |
|---|---|---|
| Inject invalid model JSON error, connection-refused error, timeout error, invalid-plan error; expect terminal classification | All returned blocked and task_failed | PASS for injected exception classes; actual network fault injection NOT VERIFIED |
| Inject ValueError / RuntimeError; expect terminal classification | Exception escaped; state initialized; final event task_initialized | FAIL |
| Inject KeyboardInterrupt; expect recoverable checkpoint | Exception escaped; state initialized | Recovery NOT VERIFIED; no false completion |
| Report two artifacts, verify one | Checked path true; unrelated path false | PASS |
| Replace verified report with malformed bytes | Reload still completed and verified=true | FAIL for current-content validity |
| Inject discovered_facts marker | Marker absent from planner prompt | PASS |
| Inject Executor blocker claim | Claim visible in replanning prompt; verified_facts remains empty | PARTIAL: exposure established, successful model manipulation NOT VERIFIED |
| Report ./report.json; verify report.json | Task completed but alias artifact remains unverified | FAIL for consistent identity |
| Reinitialize completed state | Rejected, original bytes identical | PASS |

Concurrency diagnostic detail: a test-only subclass pauses at _save after each caller's existence check, then serializes actual production saves. Both initializations returned success. This proves a feasible check-then-write interleaving, not an uncontrolled stress-test success rate. A separate two-store stale-cache test lost the first writer's fact without any subclass.

NOT VERIFIED: real OS kill after a verified step; crash/power-loss durability; disk-full/log-write failure; symlink race; real connection refusal/timeouts; malformed HTTP envelope through actual transport; a full matrix of cross-subtask/replan tool-budget boundaries; every malformed schema; long-duration operation cancellation. Existing suite covers selected cross-subtask retry/replan behaviour but not all requested boundaries.

## E. New defects discovered / residual failures reproduced

All locations below are under `C:/Users/Sanjeev/Desktop/STACK/AAFLHT/src/aaflht/`.

| ID | Severity | Source location | Reproduction and impact | Proposed correction |
|---|---|---|---|---|
| R2-01 | CRITICAL | verifier.py:139–146; planner.py:213 | diagnostics.py stale-empty scenario: JSON {} plus json_valid passes; orchestrator persists revenue task completed and artifact verified | Immutable caller-defined required output schema and semantic obligations; never infer required checks from output contents |
| R2-02 | HIGH | verifier.py:143 | Wrong revenue in report.txt with json_valid passes because suffix bypasses semantic inspection | Apply contract by artifact identity/type, not extension |
| R2-03 | HIGH | verifier.py:61 | Source 1,000,000,000,000; report 1,000,000,000,500 accepted | Explicit financial rounding policy and Decimal equality; set relative tolerance deliberately |
| R2-04 | MEDIUM | verifier.py:310–321 | Correct numbers with source_csv='invented.csv' accepted; field ignored | Validate report provenance against bound source identity; source hash must be tied to task, not only constructor lifetime |
| R2-05 | HIGH | state_store.py:128,93 | Two initializers pass existence check then replace same state; stale cached writers overwrite later changes | Exclusive initialization, writer lock/version compare-and-swap, unique staging files |
| R2-06 | HIGH | state_store.py:274; schemas.py:243 | Checked path remains verified after content replacement | Store evidence-bound digest/version; revalidate final artifacts before completion/reuse |
| R2-07 | MEDIUM | state_store.py:274 | ./report.json and report.json treated as different artifact keys | Canonical workspace-relative artifact IDs |
| R2-08 | HIGH | orchestrator.py:104; llm_client.py:200 | Unexpected ValueError/RuntimeError escape and leave nonterminal state; actual HTTP response.json can raise outside listed client conversions | Classify unexpected Exceptions at run boundary, preserve traceback/cause; design interrupt checkpoint separately |
| R2-09 | MEDIUM | state_store.py:369–380; planner.py:329 | record_fact immediately promotes unchecked value; blocker text reaches planner | Explicit evidence/source-tagged fact promotion and clear untrusted-observation labels |
| R2-10 | MEDIUM | executor.py:169; orchestrator.py:77; policy.py:39 | Automatic listings uncounted; zero global budget rejected though executor supports zero | Define/count each resource class; support zero if read-only/no-tool execution is intended |

These are not all newly introduced by remediation. R2-01 was incompletely fixed, R2-02 is a gap in the new content-driven guard, and R2-03/R2-05/R2-06 existed as residual risks. No source revision history exists here to prove exact introduction dates. The new independent oracle also rejects unsupported custom columns while the producer supports them: compatibility limitation observed in source, not exercised in this round.

## F. Live Ollama evidence

Normal full-suite workflow: `audit-round2/602670e079d0428e9d36446d7e776a3b/task_state.json`; adjacent events.jsonl and workspace outputs retained. Real qwen2.5:7b planner/executor, completed in two rounds with two recorded agent calls. Trusted facts contain only independently read CSV headers, matching actual date, region, revenue. No Executor-discovered values were promoted in this observed run.

Independent calculation in `audit-round2/suite-live-oracle.json` reads actual CSV rows using csv.DictReader and Decimal: January 5000.50; February 7499.50; total 12500.00. Generated output agrees. This external calculation does not call either producer or verifier arithmetic.

Controlled recovery run: `audit-round2/live_recovery.py` uses actual Ollama for every response. It records model prompts/responses in live-recovery/model.jsonl and every registry dispatch in tools.jsonl. A verifier subclass moves the first two newly generated monthly_revenue.json outputs to preserved interrupted-output files immediately before invoking unchanged production verification. It does not forge evidence or script model responses. Therefore this is a live model recovery attempt under controlled file-loss injection, not a mock recovery test.

Observed result from `audit-round2/live-recovery/result.json`:

- **Health:** `ollama_reachable=true`, `configured_model="qwen2.5:7b"`, `model_available=true`
- **Terminal status:** `blocked` (`rounds=7`, `replans=2`, `recorded_calls=7`, `actual_registry_calls=24`, `injected_file_losses=2`)
- **Generated artifact on disk (`monthly_revenue.json`):** `{"source_csv": "sales.csv", "row_count": 4, "total_revenue": 12500.0, "monthly_breakdown": {"2026-01": 5000.5, "2026-02": 7499.5}}` (matches independent expected totals `12500.0`, `2026-01: 5000.5`, `2026-02: 7499.5`)
- **Trusted `verified_facts`:** `{"csv_headers": {"sales.csv": ["date", "region", "revenue"]}}`
- **Event trace (`36` events):** `task_initialized` → `plan_created` → 7 rounds across 2 replans (`replan_applied`) and 3 retries (`subtask_queued_for_retry`) → `task_blocked`.

During the first replan the real model invented the SHA-256 of an empty file as sales.csv's expected hash. Verification correctly rejected it. This is a concrete demo-risk: trusted header metadata does not eliminate fabricated hash/value acceptance rules. The complete trace is retained regardless of final outcome.

## G. Architectural assessment

| Module | Verified function | Remaining issue |
|---|---|---|
| schemas.py | Pydantic contracts and evidence consistency tests pass | No dependency graph or goal-level contract; trust depends on callers |
| state_store.py | Persistence, serial overwrite refusal, checked-path artifact tracking | Stale caches, concurrency, no resume; evidence not bound to bytes |
| llm_client.py | Real local schema-driven inference and deadline-aware request timeout | No hard total cancellation; malformed HTTP envelope handling incomplete |
| planner.py | Real decomposition/replanning, trusted header context | Still invents criteria; plan validity does not guarantee goal coverage |
| tools.py | Seven real allowlisted filesystem/CSV tools | Writes can alter input; float/date domain checks weaker than new verifier; outdated shared-oracle docstring at line 175 |
| executor.py | Fresh subtask context and per-agent-call limit | Infrastructure uncounted; step/model/filesystem work not fully preemptible |
| verifier.py | Independent standard-column arithmetic; pins input hashes | Content/extension-driven guards, false provenance, tolerance and stale evidence |
| policy.py | Retry/replan limits and trusted replan flag | Runtime checked cooperatively; resource definitions incomplete |
| orchestrator.py | Working lifecycle and known error handling | Sequential dict ordering, no resume, no immutable final contract |
| logger.py | JSONL event sequence and live trace | Separate state/event writes; crash truncation and multiwriter consistency unproven |

Genuine scope: a constrained sequential local-file agent prototype. Default 10 rounds, 5 executor steps per subtask, 25 recorded tool calls and 2 replans are configured bounds, not demonstrated long-horizon task complexity. The clean demo has two subtasks. Persistent progress and preserved completed subtask IDs are implemented; general dependency scheduling, restart recovery, multi-domain evaluation and long-running reliability are not proven. No baseline or memory/replanning ablation establishes aggregate reliability gains. Missing goal obligations remain missing even if every generated subtask passes.

## H. Completion estimate

Subjective engineering estimates, not academic grades:

- Core prototype: **65–75%**. Weight functional execution 40%, correctness/recovery 40%, testing/reproducibility 20%. Main loop works; false completion and durability gaps materially reduce score.
- Phase-I readiness: **65–80%**, conditional on narrow isolated demo, corrected claims and saved trace. Weight demo repeatability 40%, evidence 30%, presentation/runbook 30%. PPT/report quality itself NOT VERIFIED.
- Full final-year project: **35–45%**. Research evaluation, diverse long tasks, recovery and reliable contracts remain substantial work. Official rubric unavailable, so narrower precision is unjustified.

## I. Prioritized next steps

### Must fix before 14 November

1. Close R2-01 for the demonstrated workflow: require the two revenue fields, numeric/month schema and original input binding independently of model/output content. Add empty-object and renamed-extension regressions. This is the single most important change.
2. Pin expected source hash and output contract from deterministic inputs; never let the LLM invent hash/numeric acceptance constants. Controlled live recovery exposed this risk.
3. Provide a short reproducible demo command with fresh workspace/state/log paths and a known fixture. Preflight Ollama health/model availability without downloading during the demo.
4. Label counters as agent-selected tool calls, or fix accounting; do not claim hard wall-clock budgets.
5. Keep a saved successful and failure/recovery trace and explicitly state limitations. Add a clean-run smoke check and independently calculated expected output.

### Safe to defer to Phase II only with explicit scope limits

- Concurrent workers, locking and crash-resume: run one process against unique state paths for Phase I.
- Transactional state/event durability, fsync, journaling and schema migrations.
- General immutable goal contracts beyond the fixed demo domain, dependency graphs and domain expansion.
- Strict worker cancellation and token/infrastructure budgets.
- Content-addressed artifacts and final revalidation; do not reuse mutable outputs in the Phase-I demo.
- Benchmark suite, repeated trials, baselines and ablations.

### Optional improvements

Dependency lockfile, clearer trusted/untrusted API names, updated docstrings, formatted diagnostic tooling, and model/version metadata in every log. They improve reproducibility but do not replace the critical contract fix.

Release-candidate checklist: unchanged clean fixture; new workspace/state path; Ollama health and qwen2.5:7b confirmed; isolated full suite passes; empty-object bypass regression rejected; real output matches independent oracle; failure trace shows real checks; no production-ready/restart/hard-budget claims; backup recorded demo available. Current code fails the empty-object item.

## J. Final recommendation

1. **44 tests reproducible?** Yes, one independent complete run, with documented tmp_path workaround; all three live tests passed.
2. **All six categories corrected?** No. Each has meaningful corrections, but R1/R2/R3/R4/R5/R6 retain limitations demonstrated above.
3. **Verifier still fooled?** Yes: {} / extension bypasses, false provenance and large-number tolerance.
4. **Untrusted memory contaminate planning?** Direct discovered_facts quarantine works. Untrusted blocker text still reaches prompts; record_fact can confer trust without evidence. Model persuasion through those channels was not demonstrated.
5. **Budgets enforced?** Agent-selected invocation caps pass tested boundaries; total registry operations and hard runtime do not have equivalent guarantees.
6. **State accidentally overwritten?** Serial initialization protected; concurrent initialization and stale cached saves remain unsafe.
7. **Live replanning functional?** See controlled-run outcome in F; real replan generation/application was observed, not merely logs from a script.
8. **New regressions?** Alias inconsistency and custom-column compatibility limitations remain; no failing existing test. Content/extension-driven semantic checking is incomplete. Source history cannot establish when every flaw was introduced.
9. **Phase-I demo-ready?** A narrow isolated demonstration is feasible, but reliable-release endorsement is withheld pending the output-contract fix and rehearsal. Do not present it as a general long-horizon reliability result.
10. **Single next action?** Make completion depend on an immutable, independently validated revenue-output contract, then test {} through the complete orchestrator.
