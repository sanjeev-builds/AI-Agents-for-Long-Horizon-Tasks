# Implementation reference for the viva

Every stage belongs to Sanjeev Kumar's individual project. The stage sequence describes engineering work.

| Stage | Why and how | Failure behavior | Source and evidence to show |
|---|---|---|---|
| 0 | Protect pre-existing edits with an archive and hash inventory | Compare files individually before restoring | PHASE_III_BASELINE_AUDIT.md, artifacts/phase3/manifest.json |
| A | Copy filtered text, parse imports and rank excerpts to conserve prompt space | Bad paths, credentials, excessive size or missing tests stop intake | repository.py, memory.py, tests/test_repository.py, heldout/transfer/issue.json |
| B | Execute approved operations in resource-limited disposable containers | Missing image refuses startup, timeout requests cleanup | sandbox.py, scripts/verify_repository_sandbox.py, probes1.log |
| C | RepairPlanner specializes milestone steps, RepairExecutor proposes exact replacements and publishes immutable trees | Refuse nonunique, stale or protected edits | maintenance.py, repository.py, heldout/transfer/verified.patch |
| D | RepairVerifier compares behavior and TaskStateStore rehashes required artifacts | Failed independent checks prevent delivery | state_store.py, schemas.py, live/E-inventory/events.jsonl |
| E | MemoryStore links facts to artifacts, CheckpointManager journals effects and leases restarts | Invalidate changed work or reverify published edits | orchestrator.py, memory.py, checkpoint.py, recovery2/results.json, live-crash3/result.json |
| F | Generate fresh multi-module trials and compare common cases | Reject duplicates and checksum mismatches | benchmarks/phase3/cases.py, run.py, recalculate.py, audit_delivery.py |
| G | Reuse RunManager, typed API client, event reducer and Phaser | Unavailable Docker disables launch, invalid snapshots fail closed | api/repository_runs.py, RepositoryStudio.tsx, eventReducer.ts, browser7/qa.json |
| H | Live, controlled and recorded demos exercise different claims | Use labelled recordings when services are down | transfer.py, recovery.py, scripts/repository_crash.py and FINAL_DEMONSTRATION_GUIDE.md |
| I | Attempt invalid edits, false completion, replay and cross-boundary access | Preserve failure traces for diagnosis | tests/test_maintenance.py, frontend/tests/repository.mjs, FINAL_PHASE_III_ENGINEERING_AUDIT.md |
| J | Relate measured behavior to the research question and prior work | Restrict conclusions to actual samples | RESEARCH_MANUSCRIPT_PHASE_III.md and VIVA_PREPARATION_GUIDE.md |

Python module names without a path are under src/aaflht. Frontend views are under frontend/src/components and reducers under frontend/src/state. Short evidence paths are relative to artifacts/phase3.

## Reading order

Start with maintenance.build_run, then Orchestrator._run_task and _execute_loop. Follow RepairExecutor.execute_subtask into Repository.apply. After the executor reports, follow record_execution_report, verify_subtask, record_verification_outcome and _finalize_goal. Finally inspect TaskStateStore.load to see why a post-verification edit changes status. For a rejected repair, follow FailureClassifier.classify and ReplanningPolicy.evaluate_adaptive into RepairPlanner.replan.
