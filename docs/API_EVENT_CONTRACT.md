# AAFLHT — API & Event Stream Contract (`v1.0`)

## 1. Versioned Event Envelope (`src/aaflht/logger.py`)

Every event persisted to `events.jsonl` and streamed over Server-Sent Events (SSE) conforms to `LogEntry` (`extra="forbid"`, `schema_version="1.0"`):

```json
{
  "schema_version": "1.0",
  "run_id": "run_20261204_110621_a1b2c3d4",
  "seq": 10,
  "timestamp": "2026-12-04T05:36:35.123456Z",
  "task_id": "run_20261204_110621_a1b2c3d4",
  "event_type": "verification_completed",
  "component": "verifier",
  "subtask_id": "subtask_2",
  "requirement_id": "req_8f9a12bc34de5678",
  "attempt": 1,
  "plan_version": 1,
  "payload": {
    "passed": false,
    "resulting_status": "untrusted",
    "summary": "Subtask 'subtask_2' FAILED independent verification ...",
    "checks": []
  }
}
```

### Invariants
- `seq` is strictly contiguous (`1..N`) and monotonic per run.
- Events are append-only on disk before SSE listeners are notified.
- `task_completed` is emitted **only** after `goal_verification_completed` with `passed: true`.

## 2. Event-to-Agent-World Visual Mapping (`frontend/src/state/eventReducer.ts`)

| `event_type` | `component` | Source → Dest Station | Package Visual | Authority Note |
|---|---|---|---|---|
| `task_initialized` | `orchestrator` | Orchestrator → State Vault | Dataset Crate | Contract bound & input SHA-256 pinned |
| `planning_started` | `planner` | Orchestrator → Planner | Dataset Crate | Goal & trusted headers dispatched |
| `plan_created` | `planner` | Planner → Orchestrator | Blue Plan Doc | Validated `TaskPlan` v1 |
| `subtask_started` | `executor` | Orchestrator → Executor | Plan Doc (`#attempt`) | Fresh subtask context initiated |
| `tool_call_started` / `completed` | `executor` | Executor | Crate / Red Folder | Allowlisted sandbox tool execution |
| `artifact_created` | `executor` | Executor → State Vault | Amber Untrusted Folder | Output written; explicitly `UNTRUSTED` |
| `execution_reported` | `state_store` | Executor → State Vault | Amber Untrusted Folder | Includes sanitized `tool_calls` (B08) |
| `verification_started` | `verifier` | State Vault → Verifier | Amber Folder | Deterministic read-only checks start |
| `verification_completed` (pass) | `verifier` | Verifier → State Vault | Green Sealed Package | Subtask reaches `COMPLETED` |
| `verification_completed` (fail) | `verifier` | Verifier → Recovery | Red Rejected Folder | Subtask remains `UNTRUSTED` |
| `policy_decision` | `policy` | Verifier → Recovery/Orch | Evidence / Blueprint | Deterministic next action |
| `subtask_queued_for_retry` | `recovery` | Recovery → Executor | Red Folder (`RETRY`) | Same `plan_version`; increments attempt |
| `replanning_started` | `recovery` | Recovery → Planner | Purple Blueprint | Escalation after repeated failure |
| `verified_progress_preserved` | `state_store` | State Vault | Emerald Archive Box | Locked `COMPLETED` IDs preserved |
| `replan_applied` | `recovery` | Planner → Orchestrator | Purple Blueprint (`v+1`) | Increments `plan_version` & `replan_count` |
| `goal_verification_started` | `verifier` | Orchestrator → Verifier | Evidence File | Final immutable contract gate |
| `goal_verification_completed` | `verifier` | Verifier → State/Recovery | Green Seal / Red Folder | Authoritative goal verdict |
| `task_completed` | `orchestrator` | State Vault → Orchestrator | Green Sealed Package | Terminal success |
| `task_blocked` / `budget_exceeded` / `task_failed` | `recovery`/`budget`/`orchestrator` | Recovery/Budget → Orch | Red Rejected Folder | Terminal non-success |

## 3. REST & SSE Endpoints (`api/routes.py`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/health` | Service health, version, active/total run counts |
| `GET` | `/api/v1/model/status` | Live preflight of local Ollama (`qwen2.5:7b`) |
| `GET` | `/api/v1/domains` | Supported domains (`revenue_v1`, `structured_json_v1`) & built-in scenarios |
| `POST` | `/api/v1/runs` | Multipart form: domain, goal, mode (`live`, `offline_demo`, `controlled_failure`), optional CSV/JSON upload (<= 2 MB), column mapping, budgets |
| `GET` | `/api/v1/runs` | List persisted runs under `workspace/api_runs/` |
| `GET` | `/api/v1/runs/{run_id}` | Authoritative `TaskState` snapshot, run metadata, artifacts |
| `GET` | `/api/v1/runs/{run_id}/events` | Persisted events (`?after_seq=N`) |
| `GET` | `/api/v1/runs/{run_id}/stream` | Live SSE stream supporting `Last-Event-ID` & `?after_seq=` replay |
| `GET` | `/api/v1/runs/{run_id}/artifacts` | Artifact inventory with opaque `artifact_id` & SHA-256 |
| `GET` | `/api/v1/runs/{run_id}/artifacts/{artifact_id}` | Controlled artifact download (never raw client paths) |
| `GET` | `/api/v1/runs/{run_id}/verification` | Full contract, attempt history, verification history, goal gate |
| `GET` | `/api/v1/benchmarks` | Measured pilot benchmark JSON from `benchmarks/results/latest_summary.json` |
