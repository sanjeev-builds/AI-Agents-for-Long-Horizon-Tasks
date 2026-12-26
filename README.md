# AAFLHT — AI Agents for Long-Horizon Tasks (Agent World)

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20SSE-009688?logo=fastapi&logoColor=white)](api/main.py)
[![React 18 + TypeScript](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)](frontend/package.json)
[![Local LLM](https://img.shields.io/badge/Local%20LLM-Ollama%20qwen2.5%3A7b-111827)](src/aaflht/llm_client.py)
[![Container Isolation](https://img.shields.io/badge/Code%20Verification-Docker%20Fail--Closed-2496ED?logo=docker&logoColor=white)](SECURITY_AND_SANDBOX_DESIGN.md)
[![Offline Tests](https://img.shields.io/badge/Offline%20Pytest-192%20Passed-10B981)](tests/)

**An Evidence-Gated Autonomous Agent Execution, Verification, and Selective Recovery Framework**

> **Academic Identity (Individual Major Project)**  
> **Student:** Sanjeev Kumar (`R23EA106`) · **Program:** B.Tech CSE (Artificial Intelligence & Machine Learning)  
> **Institution:** REVA University, School of Computer Science and Engineering (2026–2027)  
> **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212` · **Faculty Guide:** Dr. Shashikala N · **Centre Lead:** Dr. Nimrita Koul

---

## Overview

Autonomous LLM agents perform well on short, single-step prompts but frequently break down on **long-horizon, multi-step workflows** due to:

1. **False Completions (Hallucinated Success):** The model claims a task succeeded while producing wrong calculations, broken patches, or missing outputs.
2. **Wasted Re-Execution:** When a late step fails, naive agents discard earlier verified progress and restart from scratch.
3. **Goal Drift:** During retries or replanning, original user requirements are silently dropped or weakened.
4. **State Loss & Unbounded Loops:** Process crashes lose intermediate progress, while unconstrained retries exhaust time, tool, and token budgets.
5. **Unsafe Code Execution:** Executing unverified model-generated code directly on the host machine creates security risks.

**AAFLHT (AI Agents for Long-Horizon Tasks)** addresses these failure modes by wrapping local language model inference (`qwen2.5:7b` via loopback Ollama) inside a deterministic, single-writer orchestration architecture built around **Independent Verification**, **Immutable Goal Contracts**, **Dependency-Aware Selective Replanning**, **4-Layer Persistent SQLite Memory**, **SHA-256 Checkpoints & Crash Recovery**, and **Fail-Closed Docker Container Execution** — paired with the **Agent World** real-time observability platform.

---

## Visual Tour

### Agent World — Real-Time Event-Driven Observability
Every station maps 1-to-1 to a real backend component (`Orchestrator`, `Planner`, `Executor`, `Verifier`, `Recovery`, `Archivist`, `Budget`, `Audit Log`) driven live by sequenced JSONL/SSE events.

![Agent World 4.0 Observability Interface](artifacts/agent-world-4/02-world.png)

### Repository Studio — Isolated Software Maintenance & Verified Diffs
Stages an approved local Python snapshot, reproduces a failing public test, proposes targeted edits via local Qwen, and verifies target, regression, and private suites inside disposable Docker containers.

![Repository Studio showing a verified discount patch](artifacts/phase3/browser7/patch.png)

### Command Centre & Workflow Studio (DAG + Selective Replanning Diff)
Live operational metrics, fail-closed capability transparency, interactive dependency graphs, and side-by-side plan diffs showing `PRESERVED` vs. `REVISED` subtasks.

| Command Centre | Workflow Studio (DAG & Replan Diff) |
|---|---|
| ![Command Centre](artifacts/frontend-redesign/after/after_01_command_centre.png) | ![Workflow Studio](artifacts/frontend-redesign/after/after_03_workflow_studio.png) |

---

## System Architecture

### Control & Evidence Flow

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

### Authoritative Subtask & Goal Lifecycle

```mermaid
stateDiagram-v2
  [*] --> Bound: Bind Immutable Goal Contract + Source SHA-256
  Bound --> Planned: Hierarchical Milestone & Subtask DAG
  Planned --> Pending
  Pending --> Untrusted: Executor Claim (Never Trusted Directly)
  Untrusted --> Verified: Independent Verifier PASS
  Untrusted --> Recovery: Independent Verifier REJECT
  Recovery --> Pending: Local Retry or Selective Replan (Preserve Verified)
  Recovery --> Blocked: Permanent Failure / Budget Exhausted
  Verified --> Pending: Next Dependency-Ready Subtask
  Verified --> GoalGate: All Obligations Satisfied
  GoalGate --> Completed: Original Contract + Output SHA-256 Match
  GoalGate --> Blocked: Missing / Drifted / Failed Contract Check
  Completed --> Untrusted: Post-Completion File Mutation Detected
```

---

## Core Engineering Capabilities

- **Zero-Trust Execution Gating:** Executor outputs are always recorded as `UNTRUSTED`. Only the read-only, zero-LLM **Independent Verifier** can promote a subtask to `COMPLETED` or an artifact to `verified=True`.
- **Immutable Goal-Level Acceptance Contracts:** Captures the original user obligation and pinned input `SHA-256` at task initialization (`U01`/`U02` anti-drift protection). Replanning cannot silently drop required deliverables.
- **Dependency-Aware Selective Replanning:** Validates subtask DAG acyclicity, tracks stable `requirement_id` identities, invalidates downstream dependents when upstream outputs change, and **locks/preserves already-verified work** (`0` repeated verified steps).
- **16-Category Adaptive Failure Recovery:** Deterministically classifies failures (`FailureClassifier`) into transient, repairable, structural, permanent, and budget classes — fast-failing permanent errors while bounding retries and replans.
- **4-Layer Isolated Persistent Memory (`SQLite WAL`):** Separates `Working`, `Episodic` (unverified observations), `Semantic` (verifier-proven facts tied to artifact hashes), and `Procedural` (verified sequences) with strict per-run isolation and automatic invalidation if artifacts mutate.
- **Durable SHA-256 Checkpoints & Crash Recovery:** Persists verified snapshots, an idempotent execution journal (`INTENDED` → `UNKNOWN_OUTCOME` → `VERIFIED`), and exclusive PID/TTL resume leases to recover safely after process termination without duplicating side effects.
- **Fail-Closed Docker Isolation (`controlled_code_v1` & Repository Maintenance):** Runs candidate Python checks inside disposable Linux containers (`--network none`, read-only/resource-bounded execution). Never silently falls back to executing untrusted generated code on the Windows host when Docker is offline.
- **Human-in-the-Loop (HITL) & Resource Budgets:** Enforces hard limits on rounds, tool calls, retries, replans, tokens, and elapsed time, with audited human approval/clarification pauses and versioned contract revisions.
- **Real-Time Observability Platform (`frontend/`):** React 18 + TypeScript + Tailwind + Phaser/3D Agent World with Command Centre, Repository Studio, Workflow Studio (DAG + Plan Diff), Memory Explorer, Recovery Centre, Research Lab (CSV/JSON export), Run History, Dark/Light themes, and Presentation Mode.

---

## Supported Verification Domains

| Domain | Scope | Independent Deterministic Oracle |
|---|---|---|
| `revenue_v1` | CSV ledger → monthly revenue JSON report | Exact `Decimal` recomputation from pinned CSV `SHA-256`, schema & value integrity |
| `structured_json_v1` | JSON record array → grouped category summary | Exact `Decimal` category aggregation, schema & source-hash verification |
| `structured_doc_v1` | Multi-document structured extraction & citations | Citation provenance, cross-file consistency & prompt-injection defense (Core/CLI) |
| `controlled_code_v1` | Controlled Python module repair | Hidden test suite inside fail-closed Docker container (disabled when Docker is off) |
| `repository_maintenance` | Local multi-file Python repository bug repair | AST import graph, baseline reproduction gate, target + full regression + private suite in fresh Docker containers |

---

## Repository Structure

```text
AAFLHT/
├── src/aaflht/                      # Core Python orchestration & reliability engine
│   ├── orchestrator.py              # Single-writer PLAN -> EXECUTE -> VERIFY -> RECOVER loop & resume_task
│   ├── planner.py                   # Hierarchical milestone & DAG planner + selective replanning
│   ├── executor.py                  # Bounded-context executor with allowlisted workspace tools
│   ├── verifier.py                  # Zero-LLM read-only independent verifier & immutable goal contracts
│   ├── policy.py                    # 16-category FailureClassifier & adaptive ReplanningPolicy
│   ├── state_store.py               # Authoritative JSON task state, stable requirement IDs & SHA-256 tracking
│   ├── memory.py                    # 4-layer trust-bounded SQLite WAL MemoryStore & ContextBuilder
│   ├── checkpoint.py                # SHA-256 CheckpointManager, idempotent execution journal & resume leases
│   ├── domains.py                   # Pluggable DomainRegistry (revenue, JSON, doc, code, repository)
│   ├── sandbox.py                   # Fail-closed Docker container builder & execution sandbox
│   ├── repository.py                # Local repo ingestion, AST import index, atomic patch staging
│   ├── maintenance.py               # Phase-III RepairPlanner, RepairExecutor & RepairVerifier composition
│   ├── router.py                    # Local ModelRouter with token/request budgets & fallback
│   ├── experience.py                # Anti-poisoning verified procedural ExperienceStore
│   ├── tools.py                     # Allowlisted sandboxed workspace & Decimal aggregation tools
│   ├── llm_client.py                # Loopback Ollama client (proxy-safe)
│   ├── logger.py                    # Append-only sequenced JSONL v1.0 EventLogger
│   └── schemas.py                   # Strict Pydantic v2 data contracts
├── api/                             # FastAPI REST & SSE server
│   ├── main.py                      # FastAPI application entrypoint
│   ├── routes.py                    # /api/v1/* endpoints (runs, SSE stream, memory, checkpoints, benchmarks)
│   ├── run_manager.py               # Thread-safe run lifecycle, atomic metadata & background execution
│   ├── repository_runs.py           # /api/v1/repositories endpoints for local Python repair workflows
│   ├── scenarios.py                 # Built-in verified offline & fault-injection demonstration scenarios
│   └── models.py                    # API request/response Pydantic models
├── frontend/                        # React 18 + TypeScript + Vite + Phaser/3D Agent World UI
│   ├── src/App.tsx                  # Global application shell, SSE subscriber, navigation & Presentation Mode
│   ├── src/components/              # CommandCentre, RepositoryStudio, OrbitLab, AgentWorldCanvas, WorkflowStudio, Memory, Recovery, ResearchLab, Inspector
│   ├── src/game/                    # Phaser 3 8-room pixel laboratory & sprite factory
│   └── src/state/                   # Pure eventReducer, activeRunStorage (N02), metrics & playback state
├── tests/                           # 192 offline + 3 live Ollama pytest unit, integration & adversarial tests
├── benchmarks/                      # Phase-I (48-trial), Phase-II (128-trial) & Phase-III live Qwen+Docker harnesses
├── scripts/                         # Demo runners, crash-recovery scripts & sandbox verification probes
├── docs/                            # Architecture Mermaid diagrams, Phase-II snapshots & review evidence
├── artifacts/                       # Captured screenshots, benchmark outputs & audit trails
├── start_aaflht.ps1                 # One-command Windows launcher (API + UI + preflight checks)
└── pyproject.toml                   # Python package metadata & dependencies
```

---

## Prerequisites & Installation

### Requirements
- **Python 3.12+**
- **Node.js 18+ & npm** (for the React/Vite frontend)
- **Ollama** running locally with `qwen2.5:7b` (`ollama pull qwen2.5:7b`) — *optional if using Offline / Controlled Demo mode*
- **Docker Desktop** (Linux container engine) with the local runner image (`aaflht-runner:offline-311`, recipe in [`benchmarks/phase3/Dockerfile`](benchmarks/phase3/Dockerfile)) — *required only for live untrusted Python code / repository repair*

### Install Dependencies

```powershell
# 1. Clone the repository
git clone https://github.com/sanjeev-builds/AI-Agents-for-Long-Horizon-Tasks.git
cd AI-Agents-for-Long-Horizon-Tasks

# 2. Create a Python virtual environment and install backend + API + dev dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[api,dev]"

# 3. Install frontend dependencies
Set-Location frontend
npm install
Set-Location ..
```

---

## Quickstart — Running AAFLHT

### Option 1: One-Command Windows Launcher (Recommended for Demos)

```powershell
# Full mode (checks Ollama qwen2.5:7b, launches FastAPI on :8000 and Frontend on :5173)
.\start_aaflht.ps1

# Offline / Controlled Fault-Injection mode (no Ollama or Docker required)
.\start_aaflht.ps1 -Offline
```

Open **http://127.0.0.1:5173** in Chrome or Edge.

### Option 2: Dedicated Phase-III Repository Studio Ports (Live Qwen + Docker)

Terminal 1 (FastAPI Backend on `:8138`):
```powershell
$env:PYTHONPATH = 'src'
docker version
ollama list
python -B -m uvicorn api.main:app --host 127.0.0.1 --port 8138
```

Terminal 2 (Frontend on `:5188`):
```powershell
Set-Location frontend
npm.cmd run dev -- --mode qa --port 5188 --strictPort
```

Open **http://127.0.0.1:5188** → select **Repository Studio** to run local Python repair, or **Agent World** → select **Scenario 4 — True Selective Replanning** → click **Launch** / **Present**.

### Option 3: CLI Demonstrations (No Browser Required)

```powershell
$env:PYTHONPATH = 'src;.'

# Phase-I / Core Live & Fault-Injection Demo (Revenue CSV -> JSON + Rejection & Retry)
python -B demo_run.py

# Phase-III Held-Out Local Repository Repair (requires Ollama qwen2.5:7b + Docker runner)
$demo = "artifacts/phase3/demo-" + (Get-Date -Format yyyyMMdd-HHmmss)
python -B benchmarks/phase3/transfer.py "$demo/heldout"
Get-Content "$demo/heldout/transfer/verified.patch"

# Controlled Process Crash & Fresh-Process Resume Experiment
python -B -m scripts.repository_crash "$demo/live-crash"
```

---

## Validation & Automated Tests

```powershell
$env:PYTHONPATH = 'src;.'

# Offline Python test suite (192 tests: core, API, crash recovery, adversarial security, repo maintenance)
python -B -m pytest -m "not live_llm"

# Live local Ollama integration tests (requires Ollama running qwen2.5:7b)
python -B -m pytest -m live_llm

# Recalculate Phase-III research metrics offline from raw trial logs
python -B benchmarks/phase3/recalculate.py artifacts/phase3

# Frontend Vitest suite & TypeScript production build
Set-Location frontend
npm.cmd test
npm.cmd run build
```

---

## Experimental & Research Summary

All experimental regimes are kept **strictly separated** — controlled scripted ablations are never pooled with genuine live local LLM trials.

### 1. Phase-I Controlled Pilot (48 Scripted Trials across 12 Synthetic Datasets)
| Configuration | Verified Success | False Acceptances | Repeated Completed Subtasks | Mean Tool Calls |
|---|---:|---:|---:|---:|
| Unverified Execution | 3 / 12 | **9 (75%)** | 0 | 2.00 |
| Verifier Only (No Recovery) | 3 / 12 | 0 (0%) | 0 | 2.00 |
| Verifier + Full Replanning | 10 / 12 | 0 (0%) | 7 | 3.92 |
| **AAFLHT (Independent Verifier + Selective Replanning)** | **10 / 12** | **0 (0%)** | **0** | **3.42** |

### 2. Phase-II Controlled Multi-Domain Ablation (128 Scripted Trials across 8 Configurations)
- **Full AAFLHT Stack (`E`):** `10 / 16` verified completions (vs. `5 / 16` unverified), **`0` false acceptances**, **`0` repeated completed subtasks**, **`0` wasted permanent retries** (vs. `10` under static Phase-I policy), and `2 / 2` checkpoint crash recoveries.

### 3. Phase-III Live Local Qwen (`qwen2.5:7b`) + Docker Software Repair (10 Generated Python Issues)
- **Honest Scope:** This is a **bounded research demonstrator**, not a general SWE-bench claim.
- Across 10 local Python issues (`discount`, `pages`, `inventory`, `config`, `expiry`, `serialize`, `date`, `shipping`, `dedupe`, `invoice`):
  - Both AAFLHT (`E`) and a conventional targeted-feedback retry loop (`L`) reproduced **10 / 10** baseline failures.
  - `L` delivered **4 / 10** verified repairs and `E` delivered **3 / 10** (`discount`, `pages`, `serialize` passed in both; `shipping` passed in `L` alone in the matched run and recovered in `E` during a separate follow-up policy run).
  - Crucially, **2 of `L`'s 6 target-passing candidates (`inventory` and `expiry`) failed private evaluation**, and across `E`, **18 of 21 untrusted repair claims were rejected** by independent checks.
  - On matched multi-step replanning (`config`), full replanning (`C`) repeated **6 completed stages**, while selective replanning (`D` / `E`) preserved **6 stages** with **0 repeats**.
  - **12 / 12** delivered benchmark patches (plus the held-out `returns` transfer repair) passed independent replay in fresh Docker containers.

See [`FINAL_RESEARCH_RESULTS.md`](FINAL_RESEARCH_RESULTS.md) and [`BENCHMARK_METHODOLOGY.md`](BENCHMARK_METHODOLOGY.md) for raw trial breakdowns, exclusions, and statistical caveats.

---

## Security & Known Limitations

- **Loopback Development Service Only:** The FastAPI backend has no multi-user authentication and must remain bound to `127.0.0.1`. Do not expose it to public networks or run sensitive/credentialed repositories without review.
- **Fail-Closed Untrusted Code Execution:** Candidate Python execution requires a running Linux Docker engine (`aaflht-runner:offline-311`). When Docker is unavailable, untrusted code execution is explicitly disabled rather than executed on the host.
- **Small Local Model Ceiling:** `qwen2.5:7b` handles localized single-file fixes reliably but frequently fails or repeats equivalent wrong edits on harder multi-file reasoning issues.
- **Bounded Research Scope:** Remote GitHub ingestion, full SWE-bench evaluation, power-loss crash schedules, and external multi-model comparisons remain documented future work in [`LIMITATIONS_AND_FUTURE_WORK.md`](LIMITATIONS_AND_FUTURE_WORK.md).

---

## Documentation Index

| Document | Purpose |
|---|---|
| [`SYSTEM_ARCHITECTURE.md`](SYSTEM_ARCHITECTURE.md) | End-to-end architecture, lifecycle diagrams & component boundaries |
| [`SOFTWARE_MAINTENANCE_WORKFLOW.md`](SOFTWARE_MAINTENANCE_WORKFLOW.md) | Repository ingestion, AST graph, patch staging & Docker test gates |
| [`LONG_HORIZON_MEMORY_AND_RECOVERY.md`](LONG_HORIZON_MEMORY_AND_RECOVERY.md) | 4-layer SQLite memory, SHA-256 checkpoints & crash reconciliation |
| [`SECURITY_AND_SANDBOX_DESIGN.md`](SECURITY_AND_SANDBOX_DESIGN.md) | Fail-closed Docker isolation, threat model & residual risks |
| [`IMPLEMENTATION_REFERENCE_MAP.md`](IMPLEMENTATION_REFERENCE_MAP.md) | Module-by-module symbol & source reference |
| [`BENCHMARK_METHODOLOGY.md`](BENCHMARK_METHODOLOGY.md) | Evaluation protocol, metrics & anti-contamination rules |
| [`FINAL_RESEARCH_RESULTS.md`](FINAL_RESEARCH_RESULTS.md) | Complete live & controlled experimental tables |
| [`RESEARCH_MANUSCRIPT_PHASE_III.md`](RESEARCH_MANUSCRIPT_PHASE_III.md) | Academic manuscript draft grounded in raw artifacts |
| [`FINAL_REQUIREMENT_TRACEABILITY.md`](FINAL_REQUIREMENT_TRACEABILITY.md) | 13 RIO requirements & 25 acceptance gates traceability |
| [`FINAL_DEMONSTRATION_GUIDE.md`](FINAL_DEMONSTRATION_GUIDE.md) | Step-by-step live & offline faculty demonstration guide |
| [`VIVA_PREPARATION_GUIDE.md`](VIVA_PREPARATION_GUIDE.md) | Viva Q&A preparation & architecture talking points |
| [`FRONTEND_COMPONENT_GUIDE.md`](FRONTEND_COMPONENT_GUIDE.md) | Frontend architecture, API bindings & lazy code-splitting |
| [`LIMITATIONS_AND_FUTURE_WORK.md`](LIMITATIONS_AND_FUTURE_WORK.md) | Documented scope limits & next experiments |
