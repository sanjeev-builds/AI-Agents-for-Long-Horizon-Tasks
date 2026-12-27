# Test cases and debugging record

## Strategy and final recorded selections

Use controlled fixtures for reproducible policy and filesystem boundaries, mocks for negative API and model conditions, genuine Ollama for model integration, real Docker probes for isolation, Chrome for browser behavior and dedicated processes for interruption. Preserve unexpected failures and retest the changed invariant. A successful negative test means the unsafe outcome was refused.

| 25 Dec 2026 evidence | Observed | Interpretation |
|---|---|---|
| [final-check-offline](raw_results/final-check-offline.log) | 192 passed, 3 deselected, 64.18 s | Offline pytest. Counted 192 PASSED rows |
| [final-check-live](raw_results/final-check-live.log) | 3 passed, 192 deselected, 49.50 s | test_live_ollama_planner_generation, test_live_ollama_executor_and_verifier_on_sales_csv and test_live_ollama_end_to_end_orchestrator_sales_workflow |
| [freeze-ui](raw_results/freeze-ui.log) | 25 passed in 6 files, 2.14 s | Metrics 4, repository 1, eventReducer 4, playback 5, activeRunStorage 3, studio 8 |
| [freeze-build](raw_results/freeze-build.log) | Built in 7.96 s | TypeScript and Vite build, separate from test count |
| [Chrome browser7](raw_results/browser7/qa.json) | Eight captures, errors array empty | Script checks a new POST, four positive indicators, seven console entries, imports, evidence, Present, Research Lab, theme and reload. No exhaustive browser or accessibility claim |

[Readable log extracts](raw_results/test-log-extract.md) reproduce the summaries. The three selections each passed 100% of selected checks. No measured statement, branch or line coverage percentage was established. Build, browser, pilot and fault probes stay outside the unit-test totals. Some PowerShell logs retain UTF-16 encoding.

## Representative cases

Rows 01–12 cite passing lines in final-check-offline and assertions under tests/. Inputs are controlled unless indicated. Rows 13–17 use separate records.

| ID · kind | Input or action | Expected | Observed and locator |
|---|---|---|---|
| 01 Functional | Index the price fixture | Link price to rates and rank test_price | Passed. test_repository.py · test_index also bounds a 1,000-character context |
| 02 Transaction | Change price and rates, interrupt os.replace | Preserve baseline and previous complete candidate | Passed. test_atomic_generation also detects later tampering |
| 03 Security | Traversal, absolute, test, hidden and alternate-stream paths | Deny changes | All five test_denied variants passed |
| 04 Contract | Submit a source-only revenue plan | Missing report prevents completion | Blocked in contract_history/u01*.json and test_u01_initial_source_only_plan_cannot_complete passed |
| 05 Contract revision | Drop the report during replan | Preserve required output | Blocked in contract_history/u02*.json and test_u02_replan_cannot_drop_report_obligation passed |
| 06 Gate | Simulate no failure, skipped tests, regression or private failure | No delivery. No model call if unreproduced | Four test_maintenance.py · test_gate variants passed |
| 07 Integrity | Change candidate service, candidate test or baseline after approval | Clear goal evidence and distrust repair | Three test_dependency_invalidation variants passed |
| 08 API | Invalid path key, unknown key, unavailable image, changed issue | 422, 404, 503, 422 respectively | Passed. test_unavailable_and_api_paths |
| 09 Policy | Force replan on C, D and E | Explore twice in corrected C and once in D/E | Passed. test_replay_vs_preserve |
| 10 Recovery | Simulate worker death with and without checkpoint | Only dead owner plus checkpoint qualifies in tested running state | Passed. test_worker_eligibility |
| 11 Persistence | Reopen memory in another instance | Retain same run and isolate other runs | Passed. test_phase2b_memory_persistence_across_restart_and_run_isolation |
| 12 Recovery boundary | Simulate crash during state write | Use verified SQLite fallback | Passed. test_phase2c_04_crash_during_state_persistence_restores_from_verified_sqlite_checkpoint |
| 13 Live repair | Receipt adds refund | Reproduce wrong total then subtract refund | 11.50 vs 8.50 became accepted. heldout/transfer events 23, 62, 68–77 |
| 14 Live negative | Inventory patch passes visible tests | Reject wrong private behavior | Three private rejections. live/E-inventory events 54, 69, 84 |
| 15 Scripted integration | Scripted constant patch satisfies target only | Reject public regression and retain valid steps | recovery2/results.json records regression_rejected=true, three preserved stages and completed recovery |
| 16 Real process | Exit after live publication | Resume without second edit or duplicate completion | live-crash3/result.json, exit 74, one publication, duplicate refused |
| 17 Docker | Probe isolation, excessive output, sleep and cancel | Restrict access, cap text, terminate and clean up | probes1.log shows isolation passed, truncation true, timeout and cancellation flagged, zero remaining |

## Eight historical defects and corrections

| Defect | Cause | Correction | Evidence after correction |
|---|---|---|---|
| U01 false completion | Plan could finish after merely checking input | Bind output obligation before planning | contract_history/u01 and case 04 |
| U02 omitted output on revision | Replacement plan became the effective goal | Retain original contract independently of plan | contract_history/u02 and case 05 |
| Full-replay comparison retained work | Authoritative state reload restored completed requirements | Disable reuse in FullReplayStore and clear previous work in apply_plan | Original C retained separately. Corrected C repeats six stage instances. Case 09 |
| Duplicate repair proposals | Identical rejected edits could be published again | Interactive revision and explicit history comparison | test_revision_blocks_duplicate_proposal and staged-trial trace. Earlier E remains unchanged |
| Dead run appeared active | A persisted running flag outlived the worker | Persist worker ownership, check liveness and checkpoint before resume | Case 10 and live-crash3 |
| One missing tool after crash | Candidate pointer was published before the executor report | Reconcile completed tool events from unfinished attempt | live-crash3 event 51 recovers one, event 61 reports eleven. Earlier result lacks a tools field |
| NameError labelled assertion | Parser matched an assert in caller source | Read pytest exception diagnostics with multiline support | diagnostic-before.log has two failures. diagnostic-after.log has 25 passes. Six of 86 labels changed, zero pass/fail changes in diagnostic-final.json |
| QA navigation stalled | Sidebar hidden during presentation | Exit Present before selecting Research Lab and wait for server/UI evidence | browser5.log timeout, browser6 and browser7 QA records, repository.mjs.txt. Harness correction |

## Experiment boundaries

[Docker probes](raw_results/probes1.log) used a real local image. scripts/verify_repository_sandbox.py checks non-root UID, read-only files, loopback-only interfaces, denied outbound connection, memory and PID limits, absent host socket and dropped capabilities. The large-output test deliberately fails. Both sleep and cancellation are represented by timed_out=true. Zero remaining repository containers was observed at the end of that probe.

[Controlled recovery](raw_results/recovery2/results.json) used scripted edits, exit 73 and processes 133096 → 66220. [Live restart](raw_results/live-crash3/result.json) used Qwen, Docker and FastAPI TestClient across two actual processes. See [10](10_RESEARCH_RESULTS.md). Browser reconnect, arbitrary crash windows, concurrent hostile use and broad rollback guarantees remain untested.
