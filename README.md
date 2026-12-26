# AAFLHT — AI Agents for Long-Horizon Tasks (Agent World)

**Student:** Sanjeev Kumar (`R23EA106`) · **Individual Major Project**  
**Program:** B.Tech CSE (Artificial Intelligence and Machine Learning) · **REVA University** (2026–2027)  
**Problem Statement:** `CAIML_Nimrita_Koul_3_PS_212` · **Faculty Guide:** Dr. Shashikala N · **Centre Lead:** Dr. Nimrita Koul

---

## Problem Statement

Autonomous LLM agents degrade on multi-step, long-horizon workflows because they accept hallucinated outputs as complete, discard previously verified steps when later failures occur, drift away from original user obligations during retries, lose progress across process interruptions, and pose security risks when executing unverified generated code on the host machine.

## Project Objective

Build an evidence-gated autonomous agent execution framework that wraps local LLM inference (`qwen2.5:7b` via Ollama) with deterministic independent verification, immutable goal-level acceptance contracts, dependency-aware selective replanning, persistent memory, durable checkpoints, fail-closed Docker isolation, and real-time observability.

---

## System Architecture

```mermaid
flowchart LR
  UI["Agent World / Repository Studio / CLI"] -->|REST + SSE| RM["FastAPI RunManager"]
  RM --> ORCH["Orchestrator (Single-Writer Loop)"]
  ORCH --> PLAN["Planner / RepairPlanner"]
  ORCH --> EXEC["Executor / RepairExecutor"]
  ORCH --> VER["IndependentVerifier / RepairVerifier"]
  ORCH --> POL["Adaptive ReplanningPolicy"]
  EXEC -->|Loopback HTTP| OLL["Local Ollama (qwen2.5:7b)"]
  EXEC --> WS["Sandboxed Workspace / Versioned Repo"]
  VER -->|Read-Only Checks| WS
  VER -->|Disposable Container| DOCK["Fail-Closed Docker Runner"]
  ORCH --> STATE["TaskStateStore (JSON + SHA-256)"]
  ORCH --> MEM["SQLite WAL Memory & Checkpoints"]
  ORCH --> LOG["Append-Only EventLogger (JSONL v1.0)"]
  LOG -->|SSE Stream| UI
```

![Agent World 4.0 — Real-Time Event-Driven Observability](artifacts/agent-world-4/02-world.png)

![Repository Studio — Isolated Software Repair and Verified Diff](artifacts/phase3/browser7/patch.png)

---

## Main Features

- **Zero-Trust Independent Verification:** Executor outputs are recorded as `UNTRUSTED`; only deterministic, zero-LLM verification oracles promote subtasks or artifacts to `VERIFIED`.
- **Immutable Goal Contracts:** Pins the original user obligation and input `SHA-256` at startup so retries and replans cannot silently drop requirements.
- **Dependency-Aware Selective Replanning:** Validates DAG dependencies, classifies failures across 16 deterministic categories, and revises only failed branches while preserving locked verified subtasks.
- **Persistent 4-Layer Memory & Durable Checkpoints:** Isolates `Working`, `Episodic`, `Semantic`, and `Procedural` memory in SQLite WAL, paired with SHA-256 checkpoints, an idempotent execution journal, and PID/TTL resume leases.
- **Fail-Closed Docker Isolation:** Evaluates candidate Python repository repairs (targeted, regression, and private suites) inside fresh Linux containers (`--network none`) and refuses host execution when Docker is unavailable.
- **Five Verification Domains:** `revenue_v1` (CSV → JSON), `structured_json_v1` (JSON aggregation), `structured_doc_v1` (multi-document citation extraction), `controlled_code_v1` (hidden-test module repair), and `repository_maintenance` (multi-file local Python repository repair).
- **Agent World & Repository Studio UI:** Live FastAPI + SSE observability interface featuring Command Centre, Repository Studio, 3D/Phaser Agent World, Workflow DAG & Plan Diff, Memory Explorer, Recovery Centre, Research Lab, and Presentation Mode.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Backend & Orchestration** | Python 3.12, Pydantic v2, SQLite (WAL), FastAPI, Uvicorn, Server-Sent Events (SSE) |
| **Local Inference** | Ollama (`qwen2.5:7b`, loopback HTTP) |
| **Isolated Execution** | Docker Desktop (Linux container runner `aaflht-runner:offline-311`, fail-closed) |
| **Frontend** | React 18, TypeScript 5, Vite 5, Tailwind CSS 3, Phaser 3, Three.js, Lucide Icons |
| **Testing & Benchmarks** | Pytest, Vitest, Chrome DevTools Protocol (CDP) browser QA |

---

## Repository Structure

```text
AAFLHT/
├── src/aaflht/                      # Core agent engine (orchestrator, planner, executor, verifier, policy, memory, checkpoint, sandbox, repository, maintenance, router, tools)
├── api/                             # FastAPI REST + SSE service & Repository Studio intake
├── frontend/                        # React + TypeScript + Agent World / Repository Studio UI
├── tests/                           # 192 offline + 3 live Ollama pytest tests
├── benchmarks/                      # Phase I, Phase II & Phase III benchmark harnesses & datasets
├── scripts/                         # Demo runners, crash-recovery scripts & archive verification
├── examples/                        # Sample CSV/JSON inputs & reference audit traces
├── artifacts/                       # Verified Phase III & Phase II research evidence and UI captures
├── docs/
│   ├── architecture/                # System architecture, workflow, memory, security & component docs
│   ├── research/                    # Benchmark methodology, measured results, manuscript & limits
│   ├── evaluation/                  # Requirement traceability, engineering audit & viva Q&A
│   └── diagrams/                    # Mermaid (.mmd) and rendered (.png/.svg) architecture diagrams
├── academic/                        # Unpacked SEE documentation evidence bundle
├── demo_run.py                      # Standalone CLI revenue & fault-injection demonstration
├── start_aaflht.ps1                 # Windows launcher for FastAPI + Frontend
├── FINAL_DEMONSTRATION_GUIDE.md     # Step-by-step live & offline SEE demonstration guide
├── FINAL_REPOSITORY_CLEANUP_REPORT.md # Cleanup audit, validation evidence & restore instructions
└── pyproject.toml                   # Python package metadata & dependencies
```

---

## Installation Requirements

- **Python 3.12+**, **Node.js 18+**, and **npm**
- **Ollama** with `qwen2.5:7b` (`ollama pull qwen2.5:7b`) — *optional for offline controlled demos*
- **Docker Desktop** (Linux engine) with runner image `aaflht-runner:offline-311` (build recipe in [`benchmarks/phase3/Dockerfile`](benchmarks/phase3/Dockerfile)) — *required only for live repository code repair*

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[api,dev]"

Set-Location frontend
npm install
Set-Location ..
```

---

## Startup Instructions

### Standard Launcher (Data Domains & Agent World)
```powershell
# Full mode (API on :8000, UI on :5173)
.\start_aaflht.ps1

# Offline / controlled fault-injection mode (no Ollama or Docker needed)
.\start_aaflht.ps1 -Offline
```

### Repository Studio & Live Docker Repair (Dedicated Ports)
Terminal 1 (Backend on `:8138`):
```powershell
$env:PYTHONPATH = 'src'
python -B -m uvicorn api.main:app --host 127.0.0.1 --port 8138
```
Terminal 2 (Frontend on `:5188`):
```powershell
Set-Location frontend
npm.cmd run dev -- --mode qa --port 5188 --strictPort
```

---

## Demonstration Procedure

Follow [`FINAL_DEMONSTRATION_GUIDE.md`](FINAL_DEMONSTRATION_GUIDE.md) for the complete 9-step examiner walkthrough (startup, Repository Studio inspection & bug reproduction, local Qwen repair, independent Docker verification, selective replanning, real process crash recovery, verified patch delivery, benchmark recalculation, and zero-risk offline fallback).

### Automated Validation Commands
```powershell
$env:PYTHONPATH = 'src;.'
python -B -m pytest -m "not live_llm"
python -B -m pytest -m live_llm
python -B benchmarks/phase3/recalculate.py artifacts/phase3
python -B scripts/check_phase3_archive.py

Set-Location frontend
npm.cmd test
npm.cmd run build
```

---

## Measured Results

Controlled scripted ablations and genuine live LLM experiments are reported separately:

- **Phase-I Controlled Pilot (48 scripted trials):** Unverified execution produced **75% false acceptances** (`9/12`), and full replanning repeated **7 completed subtasks**. AAFLHT achieved **10/12 verified completions**, **0% false acceptances**, and **0 repeated completed subtasks**.
- **Phase-II Multi-Domain Ablation (128 scripted trials, 8 configs):** Full AAFLHT stack achieved **10/16 verified completions** (vs. `5/16` unverified), **0 false acceptances**, **0 repeated subtasks**, **0 wasted permanent retries** (vs. `10` under static policy), and **2/2 checkpoint crash recoveries**.
- **Phase-III Live Local Qwen (`qwen2.5:7b`) + Docker Software Repair (10 generated Python issues):**
  - Both AAFLHT (`E`) and a conventional targeted-feedback loop (`L`) reproduced **10/10** baseline failures.
  - `L` delivered **4/10** verified repairs and `E` delivered **3/10**; however, **2 of `L`'s 6 target-passing candidates failed private evaluation**, and `E` independently rejected **18/21** untrusted repair claims.
  - On matched multi-step replanning (`config`), full replanning (`C`) repeated **6 completed stages**, while selective replanning (`D`/`E`) preserved **6 stages** with **0 repeats**.
  - **12/12** delivered benchmark patches plus the held-out `returns` transfer repair passed fresh-container replay.

Full tables and statistical caveats: [`docs/research/FINAL_RESEARCH_RESULTS.md`](docs/research/FINAL_RESEARCH_RESULTS.md).

---

## Documented Limitations

- **Bounded Research Demonstrator:** Evaluated on local Python snapshots and structured data domains; remote GitHub ingestion and external SWE-bench evaluation are deferred.
- **Local Loopback Only:** FastAPI has no multi-user authentication and must remain bound to `127.0.0.1`.
- **Fail-Closed Docker Requirement:** Candidate Python code never runs on the Windows host when Docker Desktop or `aaflht-runner:offline-311` is unavailable.
- **Small Local Model Ceiling:** `qwen2.5:7b` handles localized fixes well but struggles with harder multi-file reasoning tasks.

---

## Documentation

- **Architecture & Design:** [`SYSTEM_ARCHITECTURE.md`](docs/architecture/SYSTEM_ARCHITECTURE.md) · [`SOFTWARE_MAINTENANCE_WORKFLOW.md`](docs/architecture/SOFTWARE_MAINTENANCE_WORKFLOW.md) · [`LONG_HORIZON_MEMORY_AND_RECOVERY.md`](docs/architecture/LONG_HORIZON_MEMORY_AND_RECOVERY.md) · [`SECURITY_AND_SANDBOX_DESIGN.md`](docs/architecture/SECURITY_AND_SANDBOX_DESIGN.md) · [`IMPLEMENTATION_REFERENCE_MAP.md`](docs/architecture/IMPLEMENTATION_REFERENCE_MAP.md) · [`FRONTEND_COMPONENT_GUIDE.md`](docs/architecture/FRONTEND_COMPONENT_GUIDE.md)
- **Research & Evidence:** [`BENCHMARK_METHODOLOGY.md`](docs/research/BENCHMARK_METHODOLOGY.md) · [`FINAL_RESEARCH_RESULTS.md`](docs/research/FINAL_RESEARCH_RESULTS.md) · [`RESEARCH_MANUSCRIPT_PHASE_III.md`](docs/research/RESEARCH_MANUSCRIPT_PHASE_III.md) · [`LIMITATIONS_AND_FUTURE_WORK.md`](docs/research/LIMITATIONS_AND_FUTURE_WORK.md)
- **Evaluation & Viva:** [`FINAL_REQUIREMENT_TRACEABILITY.md`](docs/evaluation/FINAL_REQUIREMENT_TRACEABILITY.md) · [`FINAL_PHASE_III_ENGINEERING_AUDIT.md`](docs/evaluation/FINAL_PHASE_III_ENGINEERING_AUDIT.md) · [`VIVA_PREPARATION_GUIDE.md`](docs/evaluation/VIVA_PREPARATION_GUIDE.md) · [`FINAL_REPOSITORY_CLEANUP_REPORT.md`](FINAL_REPOSITORY_CLEANUP_REPORT.md)
