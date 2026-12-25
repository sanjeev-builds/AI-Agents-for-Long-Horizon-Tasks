# AAFLHT — AI Agents for Long-Horizon Tasks (*Agent World*)

**An Evidence-Gated Agentic AI Execution and Reliability Platform**  
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`  
- **Institution:** REVA University, School of Computer Science and Engineering (B.Tech CSE — AI & ML, 7th Semester, AY 2026–2027)  
- **Student:** Sanjeev Kumar (`R23EA106`)  
- **Assigned Individual Module:** Independent Verification and Selective Replanning  
- **Faculty Guide:** Dr. Shashikala N | **Centre Lead:** Dr. Nimrita Koul  
- **Release Baseline:** 24 December 2026 (SEE Engineering Freeze)

---

## 1. Project Overview

Long-horizon AI agents frequently fail on multi-step workflows due to context drift, hallucinated arithmetic, unverified tool side effects, or replanning goal drift where a model quietly drops an original requirement while still claiming completion.

**AAFLHT — Agent World** implements a modular, evidence-gated control loop (**`PLAN → EXECUTE → VERIFY → REMEMBER → REPLAN`**) in Python (`src/aaflht/`) backed by local Ollama inference (`qwen2.5:7b`), exposed via a FastAPI + Server-Sent Events (SSE) service (`api/`), and visualized in real time through an interactive 2D pixel-art **Agent World** laboratory and Engineering Inspector (`frontend/`):

1. **Immutable Caller-Bound Acceptance Contracts (2 Verifiable Domains):**
   - `revenue_v1` (`RevenueTaskSpec` / `RevenueTaskContract`): Pins workspace root, pre-execution CSV SHA-256, and custom `date_column`/`amount_column` mappings (`sales.csv → monthly_revenue.json`).
   - `structured_json_v1` (`StructuredJsonTaskSpec` / `StructuredJsonTaskContract`): Pins JSON source SHA-256 and `group_by_field`/`value_field` mappings (`records.json → category_summary.json`).
   - Neither initial plans (`U01`) nor revised plans (`U02`) can alter or drop the frozen contract.
2. **Zero-Trust Role Separation & Independent Verification:**
   - **Planner (`planner.py`):** Stateless LLM planner with lexical path validation, `depends_on` DAG acyclicity (DFS cycle detection), and rejection of weak `file_exists`-only criteria.
   - **Executor (`executor.py` + `tools.py`):** Runs one dependency-ready subtask at a time in a fresh context (`max_steps_per_subtask=5`) using **8 allowlisted workspace-sandboxed tools** with exact `decimal.Decimal` math and read-only pinned-input/internal-file protection (`B11`). Every `ExecutionReport` is unconditionally recorded as **`UNTRUSTED`**.
   - **Independent Verifier (`verifier.py`):** Read-only, zero-LLM deterministic auditor running 7 check types plus exact `decimal.Decimal` domain oracles, SHA-256 source/output integrity verification, and the mandatory final goal-contract gate (`verify_goal_contract()`).
3. **Dependency-Aware Selective Replanning & Authoritative State:**
   - **Task State Store (`state_store.py`):** Single-writer (`caller_role="orchestrator"` on all mutations including `mark_failed()`), NTFS atomic exclusive creation (`os.link`), per-path thread lock + Windows `PermissionError` retry safety, full `attempt_history`/`verification_history` retention (`B08`), SHA-256 reload integrity rechecks, and DAG downstream invalidation.
   - **Replanning Policy & Budget Controller (`policy.py`):** Deterministically separates local retry (`RETRY_SUBTASK`, same `plan_version`) from selective replanning (`REPLAN`, incremented `plan_version`, preserving already-verified `COMPLETED` subtasks by `subtask_id` and `compute_stable_requirement_id()`) and safe bounded termination (`ABORT_BLOCKED` / `BUDGET_EXCEEDED`).
4. **Full-Stack FastAPI/SSE & Pixel-Art Agent World (`api/` + `frontend/`):**
   - 12 `/api/v1/*` REST & SSE endpoints wrapping the canonical `Orchestrator` without duplicating orchestration logic, featuring synchronized metadata persistence (`N01`-hardened), opaque `artifact_id` downloads, and `Last-Event-ID` / `?after_seq=` replay.
   - React 18 + TypeScript + Tailwind + Phaser 3.87 pixel-art 8-room laboratory driven strictly by authoritative backend `schema_version="1.0"` events (`eventReducer.ts`), paired with a 5-tab `EngineeringInspector` and `ResearchAnalyticsView`.

---

## 2. Repository Structure

```text
AAFLHT/
├── pyproject.toml                   # Python package metadata, [api]/[dev] optional deps, pytest config
├── start_aaflht.ps1                 # One-command Windows launcher (FastAPI :8000 + Vite :5173)
├── demo_run.py                      # End-to-end live Ollama & offline controlled-recovery CLI runner
├── README.md                        # Main repository documentation (this file)
├── FINAL_SEE_RELEASE_REPORT.md      # Final SEE stabilization, QA, and engineering freeze report
├── AUDIT_AAFLHT_STATUS_20261224.md  # Independent 24 Dec 2026 post-implementation status audit
├── AUDIT_AAFLHT_SEE_READINESS.md    # Historical 4 Dec 2026 baseline audit (preserved)
├── FINAL_ENGINEERING_AUDIT.md       # Historical 4 Dec 2026 implementation audit (preserved)
├── PHASE_II_ROADMAP.md              # Deferred Phase-II capabilities & research roadmap
│
├── src/aaflht/                      # Core Python engine (11 modules, ~4,720 LOC)
│   ├── __init__.py                  # Package export surface
│   ├── schemas.py                   # Pydantic v2 schemas, frozen contracts, stable requirement_id, TaskState
│   ├── llm_client.py                # OllamaClient (loopback proxy-safe, structured JSON, usage capture)
│   ├── planner.py                   # Stateless LLM Planner, DAG DFS cycle check, validate_plan()
│   ├── tools.py                     # WorkspaceToolRegistry (8 sandboxed tools, exact Decimal, B11 locks)
│   ├── executor.py                  # Fresh-context bounded Executor (emits UNTRUSTED reports & tool events)
│   ├── verifier.py                  # Read-only IndependentVerifier, exact Decimal oracles, goal gate
│   ├── state_store.py               # Single-writer TaskStateStore, NTFS locks, DAG invalidation
│   ├── policy.py                    # BudgetController & deterministic ReplanningPolicy
│   ├── logger.py                    # Sequenced append-only v1.0 JSONL EventLogger + live hook
│   └── orchestrator.py              # Central PLAN->EXECUTE->VERIFY->REMEMBER->REPLAN Orchestrator
│
├── api/                             # FastAPI v1 service & SSE manager (6 modules, ~1,550 LOC)
│   ├── main.py                      # FastAPI app factory, loopback CORS, lifecycle
│   ├── models.py                    # Pydantic REST/SSE request & response schemas
│   ├── routes.py                    # 12 versioned `/api/v1/*` REST & SSE endpoints
│   ├── run_manager.py               # Isolated RunManager, RLock/retry metadata store, SSE broadcaster
│   └── scenarios.py                 # 7 built-in controlled scenarios (offline & fault injection)
│
├── frontend/                        # React 18 + TS + Tailwind + Phaser 3.87 UI (~2,980 LOC)
│   ├── package.json, vite.config.ts, tsconfig.json
│   └── src/
│       ├── App.tsx, api.ts, types.ts, main.tsx
│       ├── state/ (eventReducer.ts, activeRunStorage.ts, + 2 Vitest test suites)
│       ├── game/ (pixelArtFactory.ts, AgentWorldScene.ts)
│       └── components/ (AgentWorldCanvas.tsx, EngineeringInspector.tsx, NewRunPanel.tsx, ResearchAnalyticsView.tsx)
│
├── benchmarks/                      # Reproducible 12-dataset / 48-trial pilot ablation harness
│   ├── datasets/                    # generate_datasets.py (seed=42), manifest.json, 9 CSVs, 3 JSONs
│   ├── runner/run_pilot_benchmark.py # 4-config ablation (Baselines A/B/C vs Proposed AAFLHT)
│   └── results/                     # latest_summary.json & raw_trials.json
│
├── tests/                           # 10 Python test suites (132 tests: 129 offline + 3 live Ollama)
├── scripts/                         # validate_outputs.py & validate_demos.py
├── examples/                        # Canonical sales.csv, monthly_revenue.json & sample logs
├── docs/                            # API/Event contract, Frontend arch, Security, Methodology, Diagrams
│   ├── diagrams/                    # Updated Mermaid (.mmd) architecture, flow, sequence & DFD diagrams
│   └── review/                      # Major Project Phase-I, RIO Internship & SEE Final Evidence Pack
├── workspace/                       # Isolated runtime workspaces (demo_runs/, api_runs/)
└── artifacts/                       # Preserved historical audits & fresh SEE release verification logs
```

---

## 3. System Architecture & Event Flow

```mermaid
flowchart TB
    subgraph Client["Frontend — AAFLHT Agent World (frontend/, :5173)"]
        UI["React 18 + TypeScript Dashboard"]
        RED["Deterministic Event Reducer (eventReducer.ts)"]
        PHASER["Phaser 3.87 Pixel-Art 8-Room Lab"]
        INSP["Engineering Inspector & Research Analytics"]
        UI --> RED --> PHASER
        UI --> INSP
    end

    subgraph API["FastAPI Application Layer (api/, :8000)"]
        ROUTES["12 REST + SSE Endpoints (/api/v1/*)"]
        RM["RunManager (RLock + Bounded Worker + SSE Channel)"]
        SCEN["7 Controlled Scenario Drivers"]
        ROUTES --> RM
        RM -. "offline / fault mode" .-> SCEN
    end

    subgraph Core["Canonical AAFLHT Core Engine (src/aaflht/)"]
        ORCH["Orchestrator (orchestrator.py)"]
        PLAN["Planner (planner.py, DAG Cycle Check)"]
        EXEC["Executor (executor.py, Fresh Context <=5 Steps)"]
        TOOLS["WorkspaceToolRegistry (8 Tools, Decimal, B11 Lock)"]
        VER["IndependentVerifier (Read-Only Decimal + SHA-256)"]
        STORE["TaskStateStore (Single-Writer, Immutable Contract)"]
        POL["BudgetController & ReplanningPolicy"]
        LOG["EventLogger (v1.0 JSONL + Live Hook)"]

        ORCH -->|"bind_contract / verify_subtask / verify_goal_contract"| VER
        ORCH -->|"create_plan / replan"| PLAN
        ORCH -->|"execute_subtask"| EXEC
        EXEC --> TOOLS
        ORCH -->|"check_budget / evaluate_post_subtask"| POL
        ORCH -->|"caller_role='orchestrator'"| STORE
        ORCH --> LOG
    end

    subgraph LLM["Local Inference"]
        OLLAMA["OllamaClient (trust_env=False loopback) -> qwen2.5:7b"]
    end

    subgraph Storage["Isolated Per-Run Workspace (workspace/api_runs/{run_id}/)"]
        WS[("workspace/: sales.csv | records.json + outputs")]
        STATE[("task_state.json")]
        EV[("events.jsonl")]
        META[("run_meta.json")]
    end

    UI <-->|"Vite Proxy REST + SSE (Last-Event-ID)"| ROUTES
    RM --> ORCH
    LOG -->|"on_event -> SSE"| RM
    PLAN <--> OLLAMA
    EXEC <--> OLLAMA
    TOOLS <--> WS
    VER -->|"Read-Only"| WS
    STORE <--> STATE
    LOG --> EV
    RM <--> META
```

---

## 4. Supported Verification Domains & Individual Module

| Domain Kind | Contract Schema | Producer Tool | Independent Verifier Oracle |
|---|---|---|---|
| `revenue_v1` | `RevenueTaskSpec` / `RevenueTaskContract` (`source_csv`, `output_json`, custom `date_column`, `amount_column`) | `aggregate_csv_by_month` (exact `Decimal`) | `IndependentVerifier._reference_revenue()` — independent `csv.DictReader` + exact `Decimal` equality, SHA-256 source/output pinning, duplicate JSON key rejection |
| `structured_json_v1` | `StructuredJsonTaskSpec` / `StructuredJsonTaskContract` (`source_json`, `output_json`, `group_by_field`, `value_field`) | `transform_json_records` (exact `Decimal`) | `IndependentVerifier._reference_structured_json()` — independent JSON record grouping + exact `Decimal` equality, SHA-256 source/output pinning |

### Independent Verification & Selective Replanning (Individual Module)
- **Independent Verification (`verifier.py`, `schemas.py`):** Evaluates 7 deterministic check types (`file_exists`, `file_contains`, `json_valid`, `json_has_keys`, `json_field_equals`, `command_output_contains`, `file_unchanged`) plus domain exact-`Decimal` oracles and `verify_goal_contract()`. Zero LLM calls occur inside verification.
- **Dependency-Aware Selective Replanning (`policy.py`, `state_store.py`, `planner.py`, `orchestrator.py`):**
  - Retries local failures (`RETRY_SUBTASK`) on the same `plan_version` until `max_retries_per_subtask` is exhausted.
  - Escalates to selective replanning (`REPLAN`, up to `max_replans`), incrementing `plan_version`, deduplicating completed subtasks by both `subtask_id` and `compute_stable_requirement_id()`, emitting `verified_progress_preserved`, and validating `depends_on` DAG acyclicity.
  - Cascade-invalidates downstream dependents if an upstream verified artifact is tampered on disk (`TaskStateStore.load()`).

---

## 5. Installation & Quick Start (Windows)

### Prerequisites
- **Python:** `3.11+` (verified on Python `3.12.10`)
- **Node.js / npm:** `Node 20+` (verified on Node `v24.19.0`, npm `11.17.0`)
- **Local Ollama (for Live LLM mode):** [Ollama](https://ollama.com/) (`v0.40.23+`) with `qwen2.5:7b` installed (`ollama pull qwen2.5:7b`)

### Install Dependencies
```powershell
python -m pip install -e ".[api,dev]"
cd frontend; npm install; cd ..
```

### Launch Full-Stack AAFLHT — Agent World (Recommended for SEE Demo)
```powershell
# Live + Controlled Scenarios (starts FastAPI :8000 and React/Phaser :5173)
.\start_aaflht.ps1

# Offline Rehearsal Mode (no running Ollama required)
.\start_aaflht.ps1 -Offline
```
Open **http://127.0.0.1:5173** in Chrome or Edge (FastAPI OpenAPI docs at **http://127.0.0.1:8000/docs**).

### Run CLI Demonstrations Directly
```powershell
$env:PYTHONPATH = "src;."
python -B demo_run.py              # Genuine live Ollama qwen2.5:7b + controlled fault recovery
python -B demo_run.py --offline    # Deterministic offline rehearsal (no Ollama required)
```

---

## 6. Verified Automated Testing & QA Results (24 December 2026)

| Suite | Command | Result | Evidence |
|---|---|---|---|
| **Python Offline Suite (3 Consecutive Runs)** | `python -B -m pytest -m "not live_llm" -v` | **129 / 129 PASS × 3 runs** (`11.60s`, `12.32s`, `12.51s`; 0 flakes) | `artifacts/see-release-20261224/pytest_offline_run1..3.txt` |
| **Python Live Ollama (`qwen2.5:7b`) Suite** | `python -B -m pytest -m "live_llm" -v` | **3 / 3 PASS** (`55.87s`) | `artifacts/see-release-20261224/pytest_live_llm.txt` |
| **Frontend Vitest Suite** | `cd frontend; npm test` | **6 / 6 PASS** (`1.51s`) | `artifacts/see-release-20261224/frontend_vitest.txt` |
| **Frontend TypeScript + Production Build** | `cd frontend; npm run build` | **PASS** (`tsc -b && vite build`, `6.27s`) | `artifacts/see-release-20261224/frontend_build.txt` |
| **Live CLI Demo + Output Validator** | `python -B demo_run.py` + `scripts/validate_outputs.py` | **PASS** (`18250.75`, SHA-256 `dcddb143...`) | `artifacts/see-release-20261224/demo_live.txt` |
| **Real Chrome Browser QA (`start_aaflht.ps1`)** | Headless Chrome CDP against live `:5173` / `:8000` | **PASS** (0 console errors, 0 failed HTTP requests, 7 screenshots verified) | `artifacts/see-release-20261224/browser_qa_report.json` |

---

## 7. Controlled Pilot Comparative Benchmark Results (`benchmarks/`)

*Mode: `controlled_scripted_pilot` — deterministic fault-injection scripts driving the real AAFLHT engine across 12 synthetic datasets (`seed=42`, 9 `revenue_v1` + 3 `structured_json_v1`, 48 total trials). Separate from Phase-II live multi-model LLM benchmarks.*

| Configuration | Trials | Claimed Complete | Verified Complete | False Acceptances | Failures Detected | Recoveries | Repeated Completed Subtasks | Avg Tool Calls | Avg Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline A: Unverified Execution** | 12 | 12 | 3 | **9 (75.0%)** | 0 / 9 | 0 | 0 | 2.00 | 11.7 |
| **Baseline B: Verifier Only (No Recovery)** | 12 | 3 | 3 | **0 (0.0%)** | 9 / 9 | 0 | 0 | 2.00 | 105.5 |
| **Baseline C: Verifier + Full Replanning** | 12 | 10 | 10 | **0 (0.0%)** | 9 / 9 | 7 | **7** | 3.92 | 178.3 |
| **Proposed AAFLHT** | 12 | 10 | **10** | **0 (0.0%)** | **9 / 9** | **7** | **0** | **3.42** | **174.5** |

Reproduce with: `python -B benchmarks/runner/run_pilot_benchmark.py`

---

## 8. Known Limitations & Phase-II Roadmap

See [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) and [`PHASE_II_ROADMAP.md`](PHASE_II_ROADMAP.md) for full details:
- **Bounded Verifiable Domains:** Phase I deterministically verifies `revenue_v1` and `structured_json_v1`; arbitrary open-ended coding/web verification is out of Phase-I scope.
- **In-Process Safeguards (Not OS Sandboxing):** Tool allowlisting, `protect_read_only_path()`, and `caller_role="orchestrator"` are application-level boundaries inside one Python process.
- **No Cross-Restart Crash-Resume Journal:** Interrupted mid-step runs do not resume from a durable outbox journal (Phase II); SSE reconnection and historical inspection survive cleanly.
- **Pilot Benchmark Scope:** Current 48-trial ablation is scripted fault injection on synthetic datasets; multi-model live LLM benchmarks (`qwen2.5:7b` vs `qwen2.5:3b` / frontier models) are planned for Phase II.
- **Unverified Code Coverage Metric:** `pytest-cov` is not installed; test pass counts are reported directly without estimating coverage.
