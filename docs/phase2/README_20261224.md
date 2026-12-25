# AAFLHT — AI Agents for Long-Horizon Tasks (*Agent World*)

**An Evidence-Gated Autonomous Agent Execution and Reliability Framework**  
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`  
- **Institution:** REVA University, School of Computer Science and Engineering (B.Tech CSE — AI & ML, 7th Semester, AY 2026–2027)  
- **Student & Sole Owner:** Sanjeev Kumar (`R23EA106`) — **Individual Major Project** (sole developer responsible for planning, execution, verification, memory, checkpoint recovery, adaptive policy, sandboxed domains, orchestration, research evaluation, and frontend integration)
- **Distinctive Research Contributions:** Independent Verification, Immutable Goal-Level Contracts, Dependency-Aware Selective Replanning, Durable Crash Recovery, and 16-Category Adaptive Failure Recovery
- **Faculty Guide:** Dr. Shashikala N | **Centre Lead:** Dr. Nimrita Koul
- **Status:** Phase-I Stabilized Freeze (preserved) + **Phase-II Advanced Reliability Framework Implemented & Verified** (24 December 2026)

---

## 1. Project Overview

Long-horizon AI agents frequently fail on multi-step workflows due to context drift, hallucinated arithmetic, unverified tool side effects, crash/restart state corruption, wasted retries on permanent failures, or replanning goal drift where a model quietly drops an original requirement while still claiming completion.

**AAFLHT — Agent World** implements a modular, evidence-gated control loop (**`PLAN → EXECUTE → VERIFY → CHECKPOINT & REMEMBER → ADAPTIVE REPLAN`**) in Python (`src/aaflht/`, 17 modules, 9,025 LOC) backed by local Ollama inference (`qwen2.5:7b`), exposed via a 21-endpoint FastAPI + Server-Sent Events (SSE) service (`api/`, 6 modules, 2,034 LOC), and visualized in real time through an interactive 2D pixel-art **Agent World** laboratory, 7-tab Engineering Inspector, and Phase-II Research Analytics dashboard (`frontend/`, 4,529 LOC).

### Core Phase-I & Phase-II Capabilities

1. **Hierarchical Planning & Progressive Refinement (`planner.py`, `schemas.py`, `orchestrator.py`):**
   - Supports both flat DAG plans (100% Phase-I backward-compatible) and hierarchical `MilestonePlan` → `MilestoneRefinement` progressive planning with cross-milestone cycle detection, optional-subtask non-blocking rules, conflicting-criteria detection, and `artifact_dependencies` cascade invalidation.
2. **4 Registered Verifiable Domains (`domains.py`, `verifier.py`, `sandbox.py`):**
   - `revenue_v1` (`RevenueTaskSpec`): Exact `decimal.Decimal` CSV → JSON revenue aggregation with configurable `date_column`/`amount_column` and pre-execution SHA-256 input pinning.
   - `structured_json_v1` (`StructuredJsonTaskSpec`): Exact `decimal.Decimal` JSON record grouping with pinned source JSON integrity.
   - `structured_doc_v1` (`StructuredDocTaskSpec`): Multi-document extraction with verbatim quote citation verification, read-only protection on all source documents, and prompt-injection resistance.
   - `controlled_code_v1` (`ControlledCodeTaskSpec`): Controlled Python module repair independently verified against external hidden test files inside `ExecutionSandbox` (static AST import/builtin blocklist, environment secret scrubbing, isolated `-I -B` subprocess or Docker `--network none`, timeout kill, and output truncation).
3. **Zero-Trust Role Separation & Independent Verification (`verifier.py`, `tools.py`):**
   - Executor outputs are unconditionally recorded as **`UNTRUSTED`**.
   - Read-only, zero-LLM `IndependentVerifier` runs 7 deterministic check types, exact domain oracles, SHA-256 artifact/source verification, and mandatory final goal-contract verification (`verify_goal_contract()`).
4. **Trust-Boundary SQLite Memory & Bounded Context Builder (`memory.py`):**
   - Per-run isolated SQLite WAL `MemoryStore` with 4 memory categories (`WORKING`, `EPISODIC`, `SEMANTIC`, `PROCEDURAL`) and 6 trust boundaries; promotion to `VERIFIED_FACT` requires passing `VerificationEvidence`; artifact tampering automatically invalidates linked memories.
   - Deterministic `ContextBuilder` injects provenance-linked `DATA_ONLY` summaries within strict character budgets while excluding unverified claims and cross-run data.
5. **Durable Checkpoints, Execution Journal & Crash Recovery (`checkpoint.py`, `orchestrator.py`):**
   - SQLite WAL (`synchronous=FULL`) SHA-256-sealed checkpoints, idempotent side-effect `execution_journal` (`INTENDED` → `STARTED` → `EXECUTED` → `VERIFIED` → `COMMITTED` / `UNKNOWN_OUTCOME`), and exclusive `resume_leases` blocking duplicate resumes (`HTTP 409`).
   - `Orchestrator.resume_task()` restores corrupt/missing `task_state.json` from the latest verified checkpoint, restores the immutable contract onto a fresh verifier, reconciles unfinished journal items without duplicating completed work, and pauses on `UNKNOWN_OUTCOME` irreversible side effects.
6. **16-Category Adaptive Failure Recovery (`policy.py`):**
   - `FailureClassifier` maps failures into 16 structured categories (`transient_model_error`, `permanent_input_error`, `security_violation`, `artifact_corrupted`, `goal_drift`, etc.) and routes across 11+ deterministic `PolicyAction` outcomes — eliminating wasted retries on permanent failures while preserving verified progress during selective replanning.
7. **Safe Parallel DAG Execution, Model Routing & Human Oversight (`router.py`, `orchestrator.py`, `state_store.py`):**
   - Disjoint-target bounded parallel batch execution (`max_concurrency`, default `1` sequential; conflicting artifact targets remain strictly serialized).
   - `ModelRouter` with tier-aware routing, bounded fallback, token/request budgets, and per-run telemetry.
   - Pausable Human-in-the-Loop (`APPROVAL_REQUIRED` / `CLARIFICATION_REQUIRED`), audited versioned contract revisions (`contract_version` 1 → 2+), and clean cancellation (`CANCELLED`).
8. **Anti-Poisoning Verified Experience Store (`experience.py`):**
   - Stores reusable procedural strategies **only** after independent verification passes, invalidates entries when artifact digests change, checks tool applicability, injects hints strictly as `DATA_ONLY`, and supports user deletion.

---

## 2. Repository Structure

```text
AAFLHT/
├── pyproject.toml                       # Package metadata, [api]/[dev] deps, pytest config
├── start_aaflht.ps1                     # One-command Windows launcher (FastAPI :8000 + Vite :5173)
├── demo_run.py                          # Phase-I CLI live Ollama & controlled-recovery demo
├── README.md                            # Main repository documentation (this file)
├── PHASE_II_MASTER_PLAN.md              # Gated Phase-II roadmap (Stages 0, II-A..II-H)
├── PHASE_II_ARCHITECTURE.md             # Target & implemented Phase-II architecture specification
├── PHASE_II_EXECUTION_TRACKER.md        # Verified stage-by-stage completion & evidence tracker
├── FINAL_PHASE_II_ENGINEERING_AUDIT.md  # Independent Phase-II engineering, research & readiness audit
├── FINAL_SEE_RELEASE_REPORT.md          # Preserved Phase-I SEE stabilization & freeze report
├── AUDIT_AAFLHT_STATUS_20261224.md      # Preserved Phase-I 24 Dec 2026 audit
├── AUDIT_AAFLHT_SEE_READINESS.md        # Preserved Phase-I 4 Dec 2026 baseline audit
│
├── src/aaflht/                          # Core Python engine (17 modules, 9,025 LOC)
│   ├── __init__.py                      # Export surface
│   ├── schemas.py                       # Pydantic v2 schemas, milestones, 4 contracts, HITL, TaskState
│   ├── llm_client.py                    # OllamaClient (loopback trust_env=False, structured JSON, usage)
│   ├── router.py                        # ModelRouter (tiers, fallback, token/request budgets, telemetry)
│   ├── planner.py                       # Hierarchical & flat Planner, DAG cycle & conflict validation
│   ├── tools.py                         # WorkspaceToolRegistry (8 tools, exact Decimal, B11 read-only locks)
│   ├── executor.py                      # Fresh-context bounded Executor (UNTRUSTED reports & tool events)
│   ├── domains.py                       # Pluggable DomainRegistry (4 domains + security policies)
│   ├── sandbox.py                       # ExecutionSandbox (AST blocklist, env scrub, Docker/subprocess)
│   ├── verifier.py                      # Read-only IndependentVerifier (7 checks + 4 domain contracts)
│   ├── memory.py                        # SQLite WAL MemoryStore (4 layers, 6 trust levels) + ContextBuilder
│   ├── checkpoint.py                    # SQLite WAL CheckpointManager (SHA-256 checkpoints, journal, leases)
│   ├── experience.py                    # Anti-poisoning Verified ExperienceStore (DATA_ONLY procedural hints)
│   ├── state_store.py                   # Single-writer TaskStateStore, NTFS locks, DAG/artifact invalidation
│   ├── policy.py                        # BudgetController, FailureClassifier (16 cats), adaptive ReplanningPolicy
│   ├── logger.py                        # Sequenced append-only v1.0 JSONL EventLogger + live hook
│   └── orchestrator.py                  # Central Orchestrator (hierarchical, resume, parallel, HITL, adaptive)
│
├── api/                                 # FastAPI v1 service (6 modules, 2,034 LOC, 21 endpoints)
│   ├── main.py, models.py, routes.py, run_manager.py, scenarios.py
│
├── frontend/                            # React 18 + TS + Tailwind + Phaser 3.87 UI (4,529 LOC)
│   └── src/
│       ├── App.tsx, api.ts, types.ts, main.tsx
│       ├── state/ (eventReducer.ts, activeRunStorage.ts + 7 Vitest unit tests)
│       ├── game/ (pixelArtFactory.ts, AgentWorldScene.ts)
│       └── components/ (AgentWorldCanvas, 7-tab EngineeringInspector, NewRunPanel, ResearchAnalyticsView)
│
├── benchmarks/
│   ├── datasets/ & runner/ & results/   # Preserved Phase-I 48-trial pilot ablation
│   └── phase2/                          # Phase-II 128-trial 8-config ablation + live qwen2.5:7b slice
│
├── tests/                               # 19 Python suites (155 tests: 152 offline + 3 live Ollama)
├── scripts/                             # run_phase2_demos.py (Demos 1–8), validate_outputs.py, validate_demos.py
├── docs/
│   ├── phase2/                          # ALGORITHM_AND_STAGE_GUIDE.md, RESEARCH_MANUSCRIPT_DRAFT.md, screenshots/
│   ├── diagrams/                        # Mermaid architecture, flow, sequence & DFD diagrams
│   └── review/                          # Preserved Phase-I SEE evidence pack
└── artifacts/
    ├── phase2-baseline-backup-20261224/ # 46-file SHA-256 non-destructive Phase-I backup
    ├── phase2-evidence/                 # Validation logs, 8-demo manifest, Chrome QA report
    └── see-release-20261224/            # Preserved Phase-I SEE verification logs
```

---

## 3. System Architecture (Phase II)

```mermaid
flowchart TB
    subgraph UI["Frontend — AAFLHT Agent World (:5173)"]
        APP["React 18 + TS Shell"]
        RED["Event Reducer (v1.0 + Phase-II Events)"]
        LAB["Phaser 3.87 8-Room Pixel-Art Lab"]
        INSP["7-Tab Inspector (Verifier, Plan, Memory/CP, DAG/Routing, HITL)"]
        RES["Research Analytics (128-Trial Ablation + Live Slice + Phase-I Pilot)"]
        APP --> RED --> LAB
        APP --> INSP
        APP --> RES
    end

    subgraph API["FastAPI v1 Service (:8000 — 21 Endpoints)"]
        ROUTES["REST + SSE (/runs, /hierarchy, /memory, /checkpoints, /recovery, /resume, /interventions, /benchmarks/phase2)"]
        RM["RunManager (RLock N01-Hardened + SSE Broadcaster + Lease Check)"]
        ROUTES --> RM
    end

    subgraph Core["Canonical AAFLHT Core Engine (src/aaflht/)"]
        ORCH["Master Orchestrator (Sequential / Bounded Parallel / Resume / HITL)"]
        PLAN["Hierarchical Planner (MilestonePlan -> Refinement + DAG/Conflict Validation)"]
        EXEC["Fresh-Context Executor (8 Sandboxed Tools, Decimal, B11 Read-Only Lock)"]
        VER["Read-Only IndependentVerifier (4 Registered Domains + SHA-256 + Hidden Tests)"]
        SB["ExecutionSandbox (AST Blocklist, Env Scrub, Docker / Restricted Subprocess)"]
        POL["16-Category FailureClassifier + Adaptive ReplanningPolicy + BudgetController"]
        RTR["ModelRouter (Tier Routing, Fallback, Token/Request Budgets)"]
        STORE["Single-Writer TaskStateStore (Versioned Contracts + Cascade Invalidation)"]
        MEM["SQLite WAL MemoryStore (4 Layers, 6 Trust Levels) + ContextBuilder"]
        CP["SQLite WAL CheckpointManager (SHA-256 Checkpoints, Journal, Resume Leases)"]
        EXP["Verified ExperienceStore (Anti-Poisoning Procedural Hints)"]

        ORCH --> PLAN & EXEC & VER & POL & STORE & MEM & CP & EXP
        PLAN & EXEC --> RTR
        VER --> SB
    end

    RTR <-->|"Local Loopback"| OLLAMA["Ollama (qwen2.5:7b)"]
    UI <-->|"REST + SSE"| ROUTES
    RM --> ORCH
```

---

## 4. Installation, Running & Reproducing Demonstrations (Windows)

### Prerequisites
- **Python:** `3.11+` (verified on Python `3.12.10`)
- **Node.js / npm:** `Node 20+` (verified on Node `v24.19.0`, npm `11.17.0`)
- **Local Ollama:** Ollama (`v0.40.23+`) with `qwen2.5:7b` (`ollama pull qwen2.5:7b`)

### Launch Full-Stack Agent World
```powershell
.\start_aaflht.ps1           # Starts FastAPI (:8000) + React/Phaser (:5173)
.\start_aaflht.ps1 -Offline  # Offline rehearsal mode (no Ollama required)
```
Open **http://127.0.0.1:5173** (API OpenAPI docs at **http://127.0.0.1:8000/docs**).

### Run Tests & Reproducible Benchmarks
```powershell
$env:PYTHONPATH = "src;."
python -B -m pytest -p no:cacheprovider -m "not live_llm" -v     # 152 offline Python tests
python -B -m pytest -p no:cacheprovider -m "live_llm" -v         # 3 genuine live Ollama qwen2.5:7b tests
python -B scripts/run_phase2_demos.py                            # All 8 Phase-II acceptance demonstrations
python -B benchmarks/phase2/run_phase2_benchmark.py              # 128-trial 8-config Phase-II ablation
python -B benchmarks/phase2/run_live_llm_slice.py                # 3-trial genuine live Ollama slice
cd frontend; npm test; npm run build; cd ..                      # 7 Vitest tests + production build
```

---

## 5. Verified Automated Validation Results (24 December 2026)

| Suite | Result | Raw Evidence |
|---|---|---|
| **Python Offline Suite (2 Consecutive Runs)** | **152 / 152 PASS × 2 runs** (`36.82s`, 0 flakes; all 129 Phase-I + 23 Phase-II tests) | `artifacts/phase2-evidence/validation/pytest_offline_run1..2.txt` |
| **Python Live Ollama (`qwen2.5:7b`) Suite** | **3 / 3 PASS** (`54.74s`) | `artifacts/phase2-evidence/validation/pytest_live_llm.txt` |
| **Frontend Vitest Suite** | **7 / 7 PASS** (`0.60s`) | `artifacts/phase2-evidence/validation/frontend_vitest.txt` |
| **Frontend TypeScript + Vite Prod Build** | **PASS** (`tsc -b && vite build`, `5.31s`) | `artifacts/phase2-evidence/validation/frontend_build.txt` |
| **Phase-II 8-Demo Acceptance Suite** | **8 / 8 PASS** (Hierarchical 23-tool pipeline, Memory, Verification, Selective Replan, Crash Resume, 4 Domains, HITL v2 Contract, Benchmarks) | `artifacts/phase2-evidence/demos/phase2_demos_manifest.json` |
| **Real Chrome CDP Browser QA** | **PASS** (`all_checks_passed=true`, **0** console errors, **0** failed HTTP requests, 7 fresh screenshots visually verified) | `artifacts/phase2-evidence/validation/phase2_browser_qa_report.json` |

---

## 6. Comparative Research Evaluation (Scripted Ablations Strictly Separated from Live LLM)

### A. Phase-II 128-Trial Multi-Domain Ablation (`benchmarks/phase2/results/phase2_ablation_summary.json`)
*Mode: `controlled_scripted_phase2_ablation` — 16 multi-domain tasks across all 4 registered domains × 8 system configurations (128 real engine trials). Scripted fault/crash drivers — NOT live LLM accuracy.*

| Configuration | Verified | False Accept | CP Recov | Repeated Subtasks | Wasted Permanent Retries | Avg Tools | Avg LLM | Avg ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **A: Unverified Execution** | 5/16 | **9** | 0 | 0 | 0 | 1.94 | 3.88 | 48.8 |
| **B: Verifier Only (No Recovery)** | 3/16 | 0 | 0 | 0 | 0 | 1.94 | 4.81 | 144.6 |
| **C: Verifier + Full Replanning** | 8/16 | 0 | 0 | **2** | **10** | 3.31 | 7.94 | 253.9 |
| **D: Phase-I AAFLHT (Selective Replan)** | 8/16 | 0 | 0 | 0 | **10** | 3.19 | 7.69 | 173.9 |
| **E: Phase-II AAFLHT (Full Stack)** | **10/16** | **0** | **2** | **0** | **0** | **2.62** | **6.31** | 568.3 |
| **Ablation E1: Phase-II w/o Checkpoints** | 8/16 | 0 | 0 | 0 | 0 | 2.50 | 6.06 | 171.9 |
| **Ablation E2: Phase-II w/o Adaptive Policy** | 10/16 | 0 | 2 | 0 | **10** | 3.25 | 7.81 | 484.3 |
| **Ablation E3: Phase-II w/o Experience Reuse** | 10/16 | 0 | 2 | 0 | 0 | 2.69 | 6.44 | 382.8 |

### B. Genuine Live Local Ollama `qwen2.5:7b` Trial Slice (`benchmarks/phase2/results/live_llm_slice.json`)
*Strictly separated real local 7B inference on RTX 4070 Laptop GPU (`8 GB VRAM`), with SQLite `MemoryStore`, `CheckpointManager`, and `ModelRouter` active:*

| Task ID | Domain | Final Status | Plan | Tools | LLM Calls | Tokens | Checkpoints | Verified Memories | Time (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `live_rev_01` | `revenue_v1` | **COMPLETED** | v1 | 2 | 5 | 7,254 | 4 | 2 | 28.38s |
| `live_rev_02_custom_cols` | `revenue_v1` | **COMPLETED** | v1 | 2 | 5 | 7,103 | 4 | 2 | 27.61s |
| `live_json_01` | `structured_json_v1` | **BLOCKED** *(0 false completion)* | v2 | 7 | 12 | 17,719 | 4 | 3 | 65.66s |

---

## 7. Honest Limitations & Future Work

- **Docker Container Daemon Offline on Development Laptop:** Docker CLI `28.5.1` is installed, but the Docker Desktop daemon is not running (`//./pipe/dockerDesktopLinuxEngine` absent). `ExecutionSandbox` honestly reports `isolation_mode="restricted_local_subprocess"` (enforcing AST blocklist, scrubbed env, `-I -B`, timeout kill, output truncation) and fails closed if `require_container=True`. Containerized Domain-4 verification requires starting Docker Desktop.
- **Single Local Model Evaluated Live:** Only `qwen2.5:7b` is installed locally; cross-model live comparisons (e.g., `3B` vs `7B` vs `14B`/API models) remain future work.
- **Bounded Deterministic Domains:** Verification guarantees apply to the 4 formally specified domains (`revenue_v1`, `structured_json_v1`, `structured_doc_v1`, `controlled_code_v1`); open-ended subjective prose quality and arbitrary external web/API side effects are intentionally outside deterministic verification scope.
- **Documentation & Viva References:** See [`docs/phase2/ALGORITHM_AND_STAGE_GUIDE.md`](docs/phase2/ALGORITHM_AND_STAGE_GUIDE.md), [`docs/phase2/RESEARCH_MANUSCRIPT_DRAFT.md`](docs/phase2/RESEARCH_MANUSCRIPT_DRAFT.md), and [`FINAL_PHASE_II_ENGINEERING_AUDIT.md`](FINAL_PHASE_II_ENGINEERING_AUDIT.md).
