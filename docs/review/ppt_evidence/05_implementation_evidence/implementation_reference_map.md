# Implementation Reference Map — Verification, Contracts, Selective Replanning & API

- **Project:** AI Agents for Long-Horizon Tasks (AAFLHT) — *Agent World*
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`
- **Student:** Sanjeev Kumar (`R23EA106`), REVA University
- **Verified Against Codebase:** 24 December 2026 (SEE Engineering Freeze)

All line numbers below were verified directly via Python `inspect.getsourcelines()` on 24 December 2026.

---

## 1. Immutable Goal-Level Acceptance Contracts (`src/aaflht/schemas.py` & `orchestrator.py`)

| Symbol | Location | Responsibility |
|---|---|---|
| `RevenueTaskSpec` | `src/aaflht/schemas.py` (lines 310–344) | Frozen (`extra="forbid"`) caller spec for `revenue_v1` (`source_csv`, `output_json`, custom `date_column`, `amount_column`) with lexical path validation. |
| `RevenueTaskContract` | `src/aaflht/schemas.py` (lines 347–359) | Bound contract pinning resolved `workspace_root`, pre-execution `source_sha256`, and deterministic `fingerprint()`. |
| `StructuredJsonTaskSpec` | `src/aaflht/schemas.py` (lines 362–396) | Frozen caller spec for `structured_json_v1` (`source_json`, `output_json`, `group_by_field`, `value_field`). |
| `StructuredJsonTaskContract` | `src/aaflht/schemas.py` (lines 399–410) | Bound JSON contract pinning `workspace_root`, `source_sha256`, and `fingerprint()`. |
| `GoalVerification` | `src/aaflht/schemas.py` (lines 417–422) | Immutable record of the final goal-level verification gate (`contract_sha256`, `source_sha256`, `output_sha256`, `verification`). |
| `compute_stable_requirement_id` | `src/aaflht/schemas.py` (lines 193–213) | Deterministic canonical requirement fingerprint used to deduplicate renamed completed subtasks across selective replans. |
| `TaskState` & `validate_overall_completion` | `src/aaflht/schemas.py` (lines 425–480; validator lines 452–480) | Pydantic model validator making `overall_status = COMPLETED` structurally impossible unless all requirements are `COMPLETED` with passing evidence AND `goal_verification` matches the frozen contract and verified artifact SHA-256. |
| `Orchestrator._run_task()` | `src/aaflht/orchestrator.py` (lines 194–575) | Binds caller contract before LLM planning, locks source file read-only (`protect_read_only_path`), coordinates `PLAN → EXECUTE → VERIFY → REMEMBER → REPLAN`. |
| `Orchestrator._finalize_goal()` | `src/aaflht/orchestrator.py` (lines 87–127) | Executes `verify_goal_contract()` and `record_goal_verification()` before emitting `task_completed` (or `task_blocked` on failure). |

---

## 2. Independent Deterministic Verifier (`src/aaflht/verifier.py`)

| Symbol | Location | Responsibility |
|---|---|---|
| `IndependentVerifier` | `src/aaflht/verifier.py` (lines 114–1104) | Read-only, zero-LLM auditor; pins pre-execution workspace source digests on initialization. |
| `bind_contract()` | `src/aaflht/verifier.py` (lines 156–189) | Validates distinct safe source/output paths inside workspace and binds `RevenueTaskContract` or `StructuredJsonTaskContract` with pre-execution `source_sha256`. |
| `verify_subtask()` | `src/aaflht/verifier.py` (lines 365–516) | Evaluates all 7 deterministic rule types plus contract-scoped semantic exact-`Decimal` verification (`B12`-scoped while preserving `R2-01`/`R2-02` defenses). |
| `_reference_revenue()` | `src/aaflht/verifier.py` (lines 689–721) | Re-checks pinned CSV SHA-256, parses custom `date_column`/`amount_column` via `csv.DictReader` + exact `decimal.Decimal` (**exact equality** for revenue totals & monthly values; rejects duplicate headers, invalid dates, `NaN`/`bool`, and 1-cent errors). |
| `_reference_structured_json()` | `src/aaflht/verifier.py` (lines 191–227) | Re-checks pinned JSON SHA-256 and independently computes grouped category totals using exact `decimal.Decimal`. |
| `verify_goal_contract()` | `src/aaflht/verifier.py` (lines 229–298) | Final completion gate verifying workspace binding, intact source SHA-256, non-duplicate-key JSON output, exact `Decimal` domain totals/breakdowns, and exact output byte SHA-256 (blocks `U01` and `U02`). |

*(Note: Generic non-revenue `json_field_equals` comparisons retain an absolute `Decimal("0.01")` tolerance; all `revenue_v1` and `structured_json_v1` domain checks and final goal-contract gates enforce **exact `Decimal` equality**.)*

---

## 3. Authoritative Task State Store, Policy & Planner (`state_store.py`, `policy.py`, `planner.py`)

| Symbol | Location | Responsibility |
|---|---|---|
| `TaskStateStore` | `src/aaflht/state_store.py` (lines 96–639) | Single-writer (`caller_role="orchestrator"` on every mutating method including `mark_failed()` lines 627–639). |
| `TaskStateStore._save()` | `src/aaflht/state_store.py` (lines 148–193) | Per-path `threading.RLock`, contract immutability check, exclusive NTFS `os.link` on initialization, bounded Windows `PermissionError` retry on atomic `temp_path.replace()`. |
| `TaskStateStore.load()` | `src/aaflht/state_store.py` (lines 208–265) | Per-path locked load with bounded retry, SHA-256 artifact revalidation, and DAG downstream cascade invalidation if an upstream artifact is tampered on disk. |
| `TaskStateStore.apply_plan()` | `src/aaflht/state_store.py` (lines 297–364) | Preserves verified `COMPLETED` requirements across replans by `subtask_id` and `compute_stable_requirement_id()`, consumes one-time `requires_replan` flag (`B09`). |
| `record_execution_report()` | `src/aaflht/state_store.py` (lines 366–421) | Unconditionally records status as `UNTRUSTED` (never `COMPLETED`) and appends to `attempt_history` (`B08`). |
| `record_verification_outcome()` | `src/aaflht/state_store.py` (lines 423–480) | Promotes subtask to `COMPLETED` only on passing `VerificationEvidence`, appends to `verification_history`, pins verified artifact SHA-256. |
| `record_goal_verification()` | `src/aaflht/state_store.py` (lines 482–511) | Re-checks contract fingerprint and live disk SHA-256 digests before committing `overall_status = COMPLETED`. |
| `Planner.validate_plan()` | `src/aaflht/planner.py` (lines 213–280) | Validates unique IDs, safe relative paths, non-trivial criteria, and `depends_on` DAG acyclicity via DFS cycle detection. |
| `BudgetController` & `ReplanningPolicy` | `src/aaflht/policy.py` (lines 58–93, 114–211) | Enforces hard bounds (`max_rounds`, `max_tool_calls`, `max_retries_per_subtask`, `max_replans`, `max_runtime_seconds`) and selects `PROCEED_NEXT_SUBTASK`, `RETRY_SUBTASK`, `REPLAN`, or `ABORT_BLOCKED`. |
| `WorkspaceToolRegistry` | `src/aaflht/tools.py` (lines 335–565) | 8 allowlisted tools with exact `Decimal` math, `resolve_workspace_path()`, `protect_read_only_path()`, and internal file deny list (`task_state.json`, `events.jsonl`). |
| `EventLogger` | `src/aaflht/logger.py` (lines 48–121) | Append-only `schema_version="1.0"` JSONL (`events.jsonl`) with monotonic `seq` and live listener hook for SSE. |

---

## 4. FastAPI Application & Agent World Frontend (`api/`, `frontend/src/`)

- **`api/run_manager.py`:** Isolated per-run workspaces (`workspace/api_runs/{run_id}/`), bounded single-worker `ThreadPoolExecutor`, synchronized `_meta_lock` + monotonic terminal-state guard + bounded Windows `PermissionError` retries (`N01`-hardened, translating persistent lock errors to `MetadataStorageError` → HTTP `503` instead of false `404`), opaque `artifact_id` resolution, and live SSE streaming with `Last-Event-ID` / `?after_seq=` catch-up.
- **`api/routes.py`:** 12 versioned `/api/v1/*` endpoints (`health`, `model/status`, `domains`, `runs`, `runs/{id}`, `events`, `stream`, `artifacts`, `artifacts/{art_id}`, `verification`, `benchmarks`).
- **`frontend/src/state/eventReducer.ts` & `activeRunStorage.ts`:** Pure backend-event reducer driving Phaser animations + `N02`-hardened `localStorage` run reconciliation (clears genuinely deleted 404 run IDs while preserving temporary 5xx/network errors).
- **`frontend/src/game/AgentWorldScene.ts` & `pixelArtFactory.ts`:** Phaser 3.87 (`Phaser.CANVAS`) 8-room laboratory, procedural 16-bit sprites, orthogonal corridor pathfinding (`DATA & EVIDENCE BUS`), and playback controls decoupled from backend status.
