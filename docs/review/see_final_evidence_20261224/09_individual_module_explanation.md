# Individual Module Explanation — Independent Verification & Selective Replanning

- **Student:** Sanjeev Kumar (`R23EA106`), REVA University
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`
- **Assigned Module:** Independent Verification and Selective Replanning

## 1. Core Architectural Rule
> **Executor claims. Verifier proves. Immutable contract locks the goal. Selective replanning preserves verified work.**

## 2. Mechanism & Source Implementation
1. **Zero-Trust State Recording (`src/aaflht/state_store.py`):**
   - `record_execution_report()` unconditionally stores `status = UNTRUSTED` regardless of `claimed_success=True`, recording full sanitized tool calls in `attempt_history`.
   - `TaskStateStore` enforces single-writer authority (`caller_role="orchestrator"` on every mutating method including `mark_failed()`), per-path thread locks + Windows retry safety, immutable `acceptance_contract` validation on `_save()`, and SHA-256 + DAG cascade invalidation on `load()`.
2. **Read-Only Deterministic Independent Verifier (`src/aaflht/verifier.py`):**
   - Zero LLM calls. Evaluates 7 deterministic check types (`file_exists`, `file_contains`, `json_valid`, `json_has_keys`, `json_field_equals`, `command_output_contains`, `file_unchanged`).
   - Recomputes ground truth independently from SHA-256-pinned input files using exact `decimal.Decimal` arithmetic for both `revenue_v1` (with custom CSV columns) and `structured_json_v1`.
   - Final goal-contract gate (`verify_goal_contract()`) prevents `U01` (initial omission) and `U02` (replan goal drift) false completions.
3. **Deterministic Retry vs. Selective Replanning (`src/aaflht/policy.py`, `planner.py`, `state_store.py`):**
   - Local failures within `max_retries_per_subtask` trigger `RETRY_SUBTASK` (same `plan_version`, verifier failure feedback injected into next attempt).
   - Repeated failures escalate to `REPLAN` (within `max_replans`): increments `plan_version`, validates `depends_on` DAG acyclicity via DFS (`validate_plan()`), preserves all verified `COMPLETED` requirements via both `subtask_id` and `compute_stable_requirement_id()`, and emits `verified_progress_preserved`.
   - Exhausted budgets terminate cleanly as `BLOCKED` or `BUDGET_EXCEEDED` — never false `COMPLETED`.

## 3. Executed Walkthrough Example (Verified in `05_selective_replanning_trace/`)
1. `task_initialized` pins `sales.csv` SHA-256 and binds `RevenueTaskContract`.
2. `subtask_1` inspects `sales.csv`, passes 2/2 deterministic checks → locked as `COMPLETED` (`attempts=1`).
3. `subtask_2` writes incorrect `99999.0` and claims `claimed_success=True` → recorded `UNTRUSTED` → Verifier rejects (`99999.0 != 18250.75`) → Policy triggers `RETRY_SUBTASK` (Attempt 2).
4. Attempt 2 fails again → Policy escalates to `REPLAN` → Plan v2 generated → `verified_progress_preserved` keeps `subtask_1` locked (`attempts=1`, zero re-execution).
5. Revised aggregation subtask (`subtask_2_revised`) writes exact `18250.75` → passes subtask + final goal-contract verification → `task_completed`.

## 4. Empirical Proof (48-Trial Controlled Pilot, `08_research_benchmarks/`)
- **False completion acceptance:** Reduced from **75.0%** (`9/12` unverified Baseline A) to **0.0%** (`0/12`).
- **Redundant re-execution of verified work:** Reduced from **7** repeated completed subtasks (full-replan Baseline C) to **0** (**-100%** redundant work, **-12.8%** average tool calls).
