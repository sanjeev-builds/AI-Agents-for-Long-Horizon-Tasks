# AAFLHT Phase-I Presentation Evidence Package

**Project:** AI Agents for Long-Horizon Tasks (AAFLHT)  
**Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`  
**Student:** Sanjeev Kumar (`R23EA106`), REVA University  
**Review Date:** 14 November 2026  
**Generated From:** Live workspace execution (`run_20261113_171920_980057`) and full `pytest` verification (`81 passed in 53.98s`) on 13 November 2026.

---

## Package Contents & Directory Guide

### 1. `01_successful_demo/` — Live End-to-End Execution Evidence (`sales.csv -> monthly_revenue.json`)
Captured from running `python -B demo_run.py` against local Ollama (`qwen2.5:7b` at `http://localhost:11434`):
- **`demo_run_live_stdout.txt`**: Full verbatim console output of `python -B demo_run.py` (`run_20261113_171920_980057`).
- **`sales.csv`**: Exact 5-row input CSV (`SHA-256: ad7a0ca3329e0678ead267e42929255fc3dc462b73627640a28837d58206a740`).
- **`monthly_revenue.json`**: Actual generated JSON report (`SHA-256: dcddb1431cbbf91ba7c042790f1e9743223178a52c9202994b4e4d8cdd6a1e97`):
  - `2026-01`: `5000.5` (`5000.50`)
  - `2026-02`: `7499.5` (`7499.50`)
  - `2026-03`: `5750.75`
  - `total_revenue`: `18250.75`
- **`demo1_task_state.json`**: Persisted `TaskState` showing `overall_status: "completed"`, bound `acceptance_contract`, passing `goal_verification` (`contract_sha256: 4ebbc65988f1a971d12b9398ab51fa24925c2b652d291360987db2bee22830d7`), and verified artifact hashes.
- **`demo1_events.jsonl`**: Complete 11-event JSONL audit trail (`task_initialized` -> `plan_created` -> subtask 1 & 2 execution/verification -> `goal_verification_completed` -> `task_completed`).
- **`independent_oracle_verification.json`**: Independent `Decimal`-oracle verification cross-checking `sales.csv`, `monthly_revenue.json`, `task_state.json`, and SHA-256 digests.

---

### 2. `02_failure_and_recovery/` — Controlled Fault Injection (`99999.0`) & Retry Recovery (`18250.75`)
Captured from Demo 2 of `python -B demo_run.py` (`run_20261113_171920_980057\demo2_controlled_recovery`):
- **`demo2_recovery_stdout.txt`**: Console trace showing Attempt 1 claiming success with wrong total `99999.0`, rejection by `IndependentVerifier`, `ReplanningPolicy` selecting `retry_subtask`, and Attempt 2 passing with `18250.75`.
- **`demo2_events.jsonl`**: 12-event JSONL audit log showing:
  - `seq 4` (`execution_reported`): `claimed_success: true`, `recorded_status: "untrusted"` (`total=99999.0`)
  - `seq 5` (`verification_completed`): `passed: false`, `resulting_status: "untrusted"`, reason: `Numerical verification FAILED on 'monthly_revenue.json': observed total_revenue=99999.0 does not match source CSV 'sales.csv' ground-truth total_revenue=18250.75.`
  - `seq 6` (`policy_decision`): `action: "retry_subtask"`
  - `seq 10` (`verification_completed`): `passed: true`, `resulting_status: "completed"`
  - `seq 11–12`: `goal_verification_completed` (`passed: true`) -> `task_completed`
- **`demo2_task_state.json`**: Final persisted state showing `attempts: 2`, `previous_attempt_verification_failure` preserved in `facts`, and `overall_status: "completed"`.
- **`demo2_final_monthly_revenue.json`**: Final corrected output (`total_revenue: 18250.75`).

---

### 3. `03_testing_evidence/` — Full Test Suite Execution (`81/81 Passed`)
- **`pytest_full_81_passed_live.txt`**: Full verbatim output of:
  ```powershell
  $env:PYTHONPATH='audit-round2;src;.'
  python -B -m pytest -p no:cacheprovider -p fixture_round2 -v
  ```
  Confirming **`81 collected, 81 passed in 53.98s` (0 failed, 0 skipped)**, including all 3 live Ollama `qwen2.5:7b` integration tests:
  - `tests/test_planner.py::test_live_ollama_planner_generation`
  - `tests/test_execution_and_verification.py::test_live_ollama_executor_and_verifier_on_sales_csv`
  - `tests/test_orchestrator.py::test_live_ollama_end_to_end_orchestrator_sales_workflow`
- **`pytest_goal_contract_18_passed.txt`**: Focused output of `tests/test_goal_contract.py` (`18 passed in 1.35s`).

---

### 4. `04_u01_u02_debugging_evidence/` — U01 & U02 Goal-Contract Remediation Evidence
- **`u01_u02_before_remediation_failures.txt`**: Historical pytest transcript (`goal-contract-20261113_014021/before.txt`) showing how `test_u01_initial_source_only_plan_cannot_complete` and `test_u02_replan_cannot_drop_report_obligation` failed before the goal-contract gate was added (returning `overall_status='completed'` without producing a valid `monthly_revenue.json`).
- **`u01_missing_output_rejected_trace.json`**: Actual post-remediation state and event log for U01 (a plan that only checks `sales.csv` and omits `monthly_revenue.json`). Even though the `inspect` subtask is `completed`, the final goal gate fails (`Required output does not exist: monthly_revenue.json`) and transitions the task to `overall_status: "blocked"` (`task_blocked`).
- **`u02_replan_dropped_output_rejected_trace.json`**: Actual post-remediation state and event log for U02 (a replan that drops `subtask_2` after failure while preserving `subtask_1`). Shows `replan_count: 1`, `subtask_1` preserved as `completed` (`attempts: 1`), `acceptance_contract` unchanged, and final status `overall_status: "blocked"` because `monthly_revenue.json` was not produced.
- **`contract_immutability_rejection_trace.txt`**: Actual exception trace showing (1) `ValidationError` when attempting to mutate a field on the frozen `RevenueTaskContract` instance, and (2) `StateStoreError: Task acceptance_contract is immutable and cannot be replaced.` when attempting to save a modified contract to `TaskStateStore`.

---

### 5. `05_implementation_evidence/` — Code Architecture & Class Reference Map
- **`implementation_reference_map.md`**: Detailed mapping of classes, methods, and exact line numbers in `src/aaflht/schemas.py`, `src/aaflht/verifier.py`, `src/aaflht/state_store.py`, and `src/aaflht/orchestrator.py`.

---

### 6. `screenshots_png/` — High-Resolution PNG Captures of Verbatim Terminal Outputs
Rendered directly from the verbatim `.txt` and `.json` files above in `1600px`-wide dark-mode `Consolas` terminal format for immediate insertion into PowerPoint slides:
1. **`01_demo1_live_success_terminal.png`** — Live Ollama `demo_run.py` Demo 1 output (`COMPLETED`, `18250.75`).
2. **`02_demo2_failure_and_retry_terminal.png`** — Demo 2 wrong-revenue (`99999.0`) rejection and retry recovery trace.
3. **`03_pytest_81_passed_summary.png`** — Full `81 passed in 53.98s` pytest output.
4. **`04_u01_u02_rejection_evidence.png`** — `18 passed` goal-contract suite + U01/U02 `blocked` JSON traces + `StateStoreError` immutability check.
5. **`05_contract_and_verifier_implementation.png`** — Key class signatures and invariants for slide reference.

