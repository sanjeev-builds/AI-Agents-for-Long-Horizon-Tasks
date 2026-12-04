# AAFLHT — AI Agents for Long-Horizon Tasks

**Phase-I Prototype & Verification Architecture (REVA University Major Project & RIO Internship)**  
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`  
- **Student:** Sanjeev Kumar (`R23EA106`), B.Tech in AI & ML, REVA University  
- **Faculty Guide:** Dr. Shashikala N  
- **Centre Lead:** Dr. Nimrita Koul  
- **Review Date:** 14 November 2026  

---

## 1. Project Overview

Long-horizon AI agents frequently fail on multi-step tasks due to context accumulation, unverified tool side effects, hallucinated arithmetic, or plan drift where a model drops required obligations during replanning while still claiming completion.

**AAFLHT** implements a modular, defense-in-depth agent control loop (**`PLAN → EXECUTE → VERIFY → REMEMBER → REPLAN`**) in Python (`src/aaflht/`) backed by local Ollama inference (`qwen2.5:7b` at `http://localhost:11434`):

1. **Immutable Goal-Level Acceptance Contracts (`RevenueTaskSpec` / `RevenueTaskContract`):** The caller defines the required input and output (`sales.csv -> monthly_revenue.json`) before planning begins. The verifier pins the workspace root and pre-execution SHA-256 hash of `sales.csv`. Neither initial plans nor replans can alter or weaken this contract.
2. **Strict Role Separation:**
   - The **Planner** decomposes goals into validated `SubtaskSpec` steps with machine-checkable `VerificationRule` criteria, but has no filesystem or state-store access.
   - The **Executor** runs one subtask at a time in a **fresh context** using 7 allowlisted workspace-sandboxed tools, returning an `ExecutionReport` that is always recorded as **`UNTRUSTED`**.
   - The **IndependentVerifier** performs read-only deterministic checks on physical workspace files, recomputing monthly and total revenue directly from pinned `sales.csv` using `decimal.Decimal` (exact equality for revenue totals and monthly values) and verifying the final goal contract (`verify_goal_contract`) before `TaskStateStore` permits `overall_status = "completed"`.
3. **Bounded Recovery & Auditability:** Failed verification triggers deterministic local retry (`RETRY_SUBTASK`) or selective replanning (`REPLAN`) that preserves already-verified `COMPLETED` subtasks under hard resource budgets (`max_rounds`, `max_tool_calls`, `max_replans`, `max_runtime_seconds`), with every transition persisted in `task_state.json` and `events.jsonl`.

---

## 2. Clean Repository Structure

```text
AAFLHT/
├── pyproject.toml                  # Package metadata, dependencies (pydantic>=2.0, httpx>=0.25), pytest config
├── README.md                       # Main project documentation (this file)
├── demo_run.py                     # End-to-end live Ollama & controlled fault-recovery CLI runner
├── PRESENTATION_GUIDE.md           # 5-minute review walkthrough, live demo script & viva Q&A
├── RELEASE_READINESS.md            # Phase-I release gate commands, expected totals & troubleshooting
├── GOAL_CONTRACT_REMEDIATION.md    # Engineering report on U01/U02 resolution via RevenueTaskContract
├── FINAL_PRE_REVIEW_CHECK.md       # Pre-review verification report (81/81 tests, SHA-256 integrity)
├── PHASE_II_ROADMAP.md             # Deferred Phase-II features & multi-domain evaluation roadmap
│
├── src/aaflht/                     # Core Python package (10 modules)
│   ├── __init__.py                 # Package export surface
│   ├── schemas.py                  # Pydantic v2 models, TaskState invariants & RevenueTaskContract
│   ├── llm_client.py               # LLMClientProtocol & local HTTP OllamaClient (/api/chat JSON schema)
│   ├── planner.py                  # Stateless LLM Planner, lexical path checks & validate_plan()
│   ├── tools.py                    # WorkspaceToolRegistry (7 sandboxed tools) & resolve_workspace_path()
│   ├── executor.py                 # Bounded fresh-context subtask Executor (returns untrusted reports)
│   ├── verifier.py                 # Read-only IndependentVerifier, Decimal CSV oracle & goal contract gate
│   ├── state_store.py              # Single-writer TaskStateStore, contract immutability & hash rechecks
│   ├── policy.py                   # BudgetController & deterministic ReplanningPolicy
│   ├── logger.py                   # Sequenced append-only JSONL EventLogger
│   └── orchestrator.py             # Central Orchestrator loop & _finalize_goal() gate
│
├── tests/                          # Automated unit, integration, adversarial & goal-contract test suite (81 tests)
│   ├── test_planner.py             # Planner validation, path safety & live Ollama planning test
│   ├── test_state_store.py         # Single-writer authority, untrusted gating & replan preservation
│   ├── test_execution_and_verification.py # Sandbox traversal, 7 check types, Decimal checks & live Executor test
│   ├── test_orchestrator.py        # End-to-end orchestration, retry, selective replanning & live workflow test
│   ├── test_audit_regressions.py   # Round 1 & Round 2 security/correctness regressions (R2-01..R2-10)
│   ├── test_deep_audit.py          # Deep audit regressions (1-cent error, duplicate headers, race protection)
│   └── test_goal_contract.py       # 18 goal-contract regressions (U01, U02, immutability, post-completion mutation)
│
├── examples/                       # Canonical sample input (sales.csv) & verified outputs (monthly_revenue.json)
├── scripts/                        # Standalone Decimal & SHA-256 output validation utilities
├── docs/
│   ├── diagrams/                   # 7 publication-quality Mermaid (.mmd), vector (.svg) & 4K (.png) diagrams
│   └── review/                     # Organized Phase-I & RIO Internship review evidence
│       ├── major_project_phase1/   # Phase-I Major Project review guide & readiness index
│       ├── rio_internship/         # RIO Internship module focus & verification evidence
│       ├── diagrams/               # Diagram sources, exports & slide renderer tools
│       ├── ppt_evidence/           # Complete PPT evidence package (demos, U01/U02 traces, 81/81 logs, PNGs)
│       ├── ppt_evidence.zip        # Zipped PPT evidence archive
│       └── audit_history/          # Historical Round 1, Round 2 & Deep Audit reports
│
├── workspace/                      # Sandboxed runtime workspace
│   └── demo_runs/                  # Latest verified live and offline CLI demo run directories
└── artifacts/                      # Archived pre-cleanup checkpoint, historical audit runs & old demo runs
```

---

## 3. System Architecture & Control Flow

```mermaid
flowchart LR
    CALL["User / Caller: user_goal + RevenueTaskSpec"] --> ORCH["Orchestrator (orchestrator.py)"]
    ORCH <-->|"1. bind_contract / 4. verify_subtask / 6. verify_goal_contract"| VER["IndependentVerifier (verifier.py)"]
    ORCH <-->|"2. create_plan / replan"| PLAN["Planner (planner.py)"]
    ORCH <-->|"3. execute_subtask (fresh context)"| EXEC["Executor (executor.py)"]
    EXEC -->|"execute_tool()"| TOOLS["WorkspaceToolRegistry (tools.py)"]
    TOOLS <-->|"Sandboxed Read/Write"| WS[("Workspace: sales.csv, monthly_revenue.json")]
    WS -->|"Read-only Decimal & SHA-256"| VER
    ORCH <-->|"5. check_budget & evaluate_post_subtask"| POL["BudgetController & ReplanningPolicy (policy.py)"]
    ORCH -->|"Single writer"| STORE["TaskStateStore (state_store.py)"]
    STORE <-->|"Atomic save & hash recheck"| STATE[("task_state.json")]
    ORCH -->|"log_event()"| LOG["EventLogger (logger.py)"]
    LOG --> EVENTS[("events.jsonl")]
    PLAN <-->|"Structured JSON"| LLM["OllamaClient (qwen2.5:7b)"]
    EXEC <-->|"Structured JSON"| LLM
```

### Module Responsibilities

| Module | Primary Classes / Functions | Responsibility & Trust Boundary |
|---|---|---|
| [`src/aaflht/schemas.py`](src/aaflht/schemas.py) | `RevenueTaskSpec`, `RevenueTaskContract`, `GoalVerification`, `TaskState`, `TaskPlan`, `SubtaskSpec`, `ExecutionReport`, `VerificationEvidence` | Defines strict Pydantic v2 (`extra="forbid"`) schemas. Separates untrusted execution claims (`ExecutionReport`) from deterministic evidence (`VerificationEvidence`, `GoalVerification`). |
| [`src/aaflht/llm_client.py`](src/aaflht/llm_client.py) | `LLMClientProtocol`, `OllamaClient`, `remaining_timeout()` | Connects to local Ollama (`http://localhost:11434/api/chat`), enforces JSON schema output via `format`, and bounds HTTP timeouts by remaining run deadline. |
| [`src/aaflht/planner.py`](src/aaflht/planner.py) | `Planner.create_plan()`, `Planner.replan()`, `validate_plan()`, `is_safe_workspace_relative_path()` | Stateless LLM planner. Rejects duplicate subtask IDs, unsafe non-relative paths, and plans whose criteria only check `file_exists` without inspecting content/structure. |
| [`src/aaflht/tools.py`](src/aaflht/tools.py) | `WorkspaceToolRegistry`, `resolve_workspace_path()`, `compute_sha256()` | Provides 7 allowlisted tools (`list_workspace_files`, `inspect_csv_file`, `aggregate_csv_by_month`, `read_text_file`, `write_text_file`, `write_json_file`, `compute_file_sha256`). Blocks `../`, drive letters, and symlink escapes; no shell or `eval`/`exec` exists. |
| [`src/aaflht/executor.py`](src/aaflht/executor.py) | `Executor.execute_subtask()`, `ExecutorStepDecision` | Executes one `SubtaskSpec` at a time in a fresh context capped at `max_steps_per_subtask=5`. Has no reference to `TaskStateStore` or `IndependentVerifier`. |
| [`src/aaflht/verifier.py`](src/aaflht/verifier.py) | `IndependentVerifier.bind_contract()`, `verify_subtask()`, `verify_goal_contract()`, `_reference_revenue()` | Read-only deterministic auditor. Pins pre-execution input CSV SHA-256 digests, recomputes revenue with `decimal.Decimal` (exact equality for revenue totals and monthly values), and gates final task completion against the bound `RevenueTaskContract`. |
| [`src/aaflht/state_store.py`](src/aaflht/state_store.py) | `TaskStateStore` | Single-writer (`caller_role="orchestrator"`) persistent JSON store. Enforces exclusive creation (`os.link`), immutable `acceptance_contract` on save, `UNTRUSTED` gating on execution reports, and SHA-256 artifact integrity rechecks on `load()`. |
| [`src/aaflht/policy.py`](src/aaflht/policy.py) | `BudgetController`, `ReplanningPolicy`, `ExecutionBudget` | Bounds `max_rounds`, `max_tool_calls`, `max_retries_per_subtask`, `max_replans`, and `max_runtime_seconds`. Selects `PROCEED_NEXT_SUBTASK`, `RETRY_SUBTASK`, `REPLAN`, or `ABORT_BLOCKED`. |
| [`src/aaflht/logger.py`](src/aaflht/logger.py) | `EventLogger`, `LogEntry` | Appends sequenced JSONL lifecycle events (`events.jsonl`) for full auditability. |
| [`src/aaflht/orchestrator.py`](src/aaflht/orchestrator.py) | `Orchestrator.run_task()`, `Orchestrator._finalize_goal()` | Coordinates contract binding, planning, subtask execution, independent verification, retry/replanning, and final goal-contract verification. |

---

## 4. Installation & Configuration

### Prerequisites
- **Python:** `3.11+` (tested on Python `3.12.10`, Windows 11)
- **Local LLM Server (for live mode):** [Ollama](https://ollama.com/) (`0.40.16+`) with `qwen2.5:7b` pulled:
  ```powershell
  ollama pull qwen2.5:7b
  ```

### Install Package & Dev Dependencies
From `c:\Users\Sanjeev\Desktop\STACK\AAFLHT`:
```powershell
python -m pip install -e ".[dev]"
```

---

## 5. How to Run the Application & Reproduce Demonstrations

The CLI runner [`demo_run.py`](demo_run.py) executes two back-to-back scenarios in a fresh timestamped workspace under `workspace/demo_runs/`:
1. **Demo 1 (End-to-End Revenue Workflow):** Seeds a 5-row `sales.csv` (January `5000.50`, February `7499.50`, March `5750.75` → Total **`18250.75`**), plans, executes `aggregate_csv_by_month`, verifies subtask and goal-level contracts, and commits `overall_status = "completed"`.
2. **Demo 2 (Controlled Fault Injection & Retry Recovery):** Injects a false execution report (`total_revenue = 99999.0` with `claimed_success = True`), demonstrates `TaskStateStore` recording it as `untrusted`, `IndependentVerifier` rejecting the `99999.0` mismatch against `18250.75`, `ReplanningPolicy` triggering `retry_subtask`, and Attempt 2 recovering to `18250.75` (`COMPLETED`).

### Run Live with Local Ollama (`qwen2.5:7b`)
```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py
```

### Run Offline Rehearsal (No Running Ollama Required)
```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py --offline
```
*(Offline mode explicitly labels scripted model decisions while executing the real Orchestrator, WorkspaceToolRegistry, TaskStateStore, ReplanningPolicy, and IndependentVerifier).*

---

## 6. How to Run the Automated Test Suite

The test suite contains **81 automated tests** across 7 test modules (`78` fast offline unit/integration/security/contract tests + `3` live Ollama `qwen2.5:7b` integration tests).

### 1. Focused Goal-Contract Regression Suite (`18 passed`)
Tests `U01` (source-only plan omitting report), `U02` (replan dropping report obligation), contract immutability, post-completion file mutation, duplicate JSON keys, and custom contract paths:
```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 tests/test_goal_contract.py -v
```

### 2. Fast Offline Suite (`78 passed, 3 deselected` in ~3.5s)
```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -m 'not live_llm' -v
```

### 3. Complete Test Suite Including Live Ollama Tests (`81 passed` in ~55s)
Requires local Ollama running with `qwen2.5:7b`:
```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -v
```
*(Note: `-p fixture_round2` uses [`audit-round2/fixture_round2.py`](audit-round2/fixture_round2.py) to create and clean up disposable test directories inside `artifacts/pytest_tmp/`, avoiding Windows temporary-directory ACL restrictions without mocking live inference or altering test assertions).*

---

## 7. Known Phase-I Limitations & Phase-II Roadmap

As documented in [`GOAL_CONTRACT_REMEDIATION.md`](GOAL_CONTRACT_REMEDIATION.md), [`RELEASE_READINESS.md`](RELEASE_READINESS.md), and [`PHASE_II_ROADMAP.md`](PHASE_II_ROADMAP.md):

- **Bounded Contract Domain (`revenue_v1`):** Phase-I enforces caller-configured `RevenueTaskSpec` (`sales.csv -> monthly_revenue.json`). It does not claim universal natural-language goal verification across arbitrary task domains.
- **Single-Process Application Boundaries:** Single-writer (`caller_role="orchestrator"`) and SHA-256 digest checks protect against model hallucination and post-run file tampering on load, but are not OS-level process isolation or transactional journal/outbox guarantees.
- **No Crash-Resume in Phase-I:** `initialize_task` safely refuses to overwrite existing state files (`os.link`), but resuming an interrupted multi-step run across process restarts is deferred to Phase-II.
- **Cooperative Runtime Deadlines:** `BudgetController` and `remaining_timeout()` enforce cooperative deadlines around LLM HTTP calls and tool dispatch rather than preemptive OS thread/process termination.

### Planned Phase-II Extensions ([`PHASE_II_ROADMAP.md`](PHASE_II_ROADMAP.md))
1. **Multi-Domain Contract Registry:** Extend versioned request/contract/verifier bindings to multi-file data transformation, text, and code workflows.
2. **Transactional Durability & Crash Resume:** Add an append-only outbox journal and idempotent step reconciliation to resume interrupted runs safely.
3. **Comparative Long-Horizon Benchmarking:** Evaluate multiple local and frontier models across held-out multi-step benchmarks with ablation studies comparing direct execution, unverified planning, and full verified replanning.

Generic `json_field_equals` numeric checks retain an absolute Decimal tolerance of `0.01`; the independent revenue checks and final goal contract require exact equality.

## Current Update (4 December 2026 — AAFLHT Agent World Release)

The repository has been advanced from the November CLI baseline to **AAFLHT — Agent World**:
- **Audited Defects Remediated (`B02`–`B12`):** Loopback-safe Ollama HTTP transport (`llm_client.py`), exact `Decimal` parity between producer tools and verifier (`tools.py`), configurable CSV column mappings (`date_column`, `amount_column`), read-only pinned input protection (`protect_read_only_path`), `mark_failed()` orchestrator authority check, non-completed fallback blocker selection, full retry tool-call & verification history (`attempt_history`, `verification_history`), one-time `requires_replan` trigger consumption, and contract-scoped verification.
- **Core Research Enhancements:** Stable `requirement_id` deduplication across renamed replans, `depends_on` DAG validation with cycle detection & downstream invalidation, a second deterministically verifiable domain (`structured_json_v1`), and versioned `schema_version="1.0"` events (`docs/API_EVENT_CONTRACT.md`).
- **Full-Stack Application (`api/` + `frontend/`):** FastAPI `/api/v1/*` service with SSE streaming and opaque artifact downloads + React/TypeScript/Tailwind/Phaser.js 2D pixel-art **Agent World** laboratory and side-by-side Engineering Inspector. Launch locally on Windows with `.\start_aaflht.ps1` (or `.\start_aaflht.ps1 -Offline`).
- **Pilot Benchmarks (`benchmarks/`):** 12 synthetic datasets across 2 domains and 48 controlled comparative trials comparing Baseline A (Unverified), Baseline B (Verifier Only), Baseline C (Full Replanning), and Proposed AAFLHT (`docs/RESEARCH_METHODOLOGY.md`).
- **Current Automated Test Suite:** **129 Python tests** (`126` offline + `3` live Ollama `qwen2.5:7b`) + **3 Frontend Vitest tests** + clean Vite production build. See [`FINAL_ENGINEERING_AUDIT.md`](FINAL_ENGINEERING_AUDIT.md) and [`docs/BACKEND_REMEDIATION_REPORT.md`](docs/BACKEND_REMEDIATION_REPORT.md) for verified results and remaining limitations.
