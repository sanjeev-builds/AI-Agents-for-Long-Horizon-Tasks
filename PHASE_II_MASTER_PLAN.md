# AAFLHT — Phase II Master Implementation Plan

- **Project Title:** AI Agents for Long Horizon Tasks (`AAFLHT — Agent World`)
- **Subtitle:** An Evidence-Gated Autonomous Agent Execution and Reliability Framework
- **Student & Sole Owner:** Sanjeev Kumar (`R23EA106`), B.Tech CSE (AI & ML), REVA University
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`
- **Faculty Guide:** Dr. Shashikala N | **Centre Lead:** Dr. Nimrita Koul
- **Ownership Clarification:** Entirely individual major project; Sanjeev Kumar owns planning, execution, verification, memory, recovery, orchestration, benchmarking, and frontend integration. Independent Verification and Selective Replanning are distinctive research contributions within the overall system.
- **Protected Baseline:** 24 Dec 2026 Phase-I freeze (`artifacts/phase2-baseline-backup-20261224/`, 46 hashed files, `132/132` Python tests + `6/6` Vitest + Chrome QA).

---

## 1. Verified Hardware & Runtime Constraints (24 Dec 2026)

| Resource | Measured Value | Engineering Impact |
|---|---|---|
| System RAM | `15.19 GB` usable | Keep in-process SQLite + single local 7B model; no heavy distributed services or multi-model parallel loading |
| GPU | `NVIDIA GeForce RTX 4070 Laptop GPU` (`8,188 MiB` VRAM, `7,553 MiB` free) | Fits local `qwen2.5:7b` (`Q4_K_M`, `4.68 GB`) cleanly with fast GPU offload |
| Python / Node | `Python 3.12.10` / `Node v24.19.0`, `npm 11.17.0` | Use stdlib `sqlite3`, `ast`, `concurrent.futures`, `pydantic v2`, `fastapi`, React/Phaser — **zero unauthorized external installs** |
| Local Ollama | `v0.40.23`, `qwen2.5:7b` installed (`845dbda0ea48`) | Default live local model; no unauthorized model downloads |
| Docker | CLI `v28.5.1` installed; **daemon NOT currently running** (`//./pipe/dockerDesktopLinuxEngine` absent) | Implement `ExecutionSandbox` interface supporting Docker when running + strict policy-gated `RestrictedLocalSandbox` fallback; never claim subprocesses equal OS container isolation |

---

## 2. Backward-Compatibility Strategy & Risk Matrix

All Phase-II capabilities extend the canonical `src/aaflht/` engine rather than introducing a competing framework:

| Risk Area | Compatibility Mitigation | Verification Gate |
|---|---|---|
| Flat `TaskPlan` vs. Hierarchical Milestones | `milestones: list[MilestoneSpec] = []`, `milestone_id: str | None = None`, `required: bool = True`, `artifact_dependencies: list[str] = []` default cleanly on existing Pydantic models; flat plans continue working identically | All `132` Phase-I Python tests stay 100% green without modification |
| Dual Truth Between JSON State & SQLite | `TaskStateStore` remains the single authoritative state API; `CheckpointJournal` (SQLite) records durable operation intent/outcomes and atomic checkpoint snapshots synchronized strictly by `Orchestrator`, never competing independently | Crash-recovery suite verifies state/journal reconciliation without split-brain |
| Memory Prompt-Injection / Poisoning | Strict trust tiers (`raw_observation`, `unverified_claim`, `verified_fact`, `historical_experience`, `user_instruction`, `system_constraint`); retrieved memory is serialized as data, never instruction authority; artifact mutation invalidates linked memories | Phase II-B & II-G poisoning and invalidation tests |
| Windows NTFS Concurrency (`N01`) | Retain `TaskStateStore` per-path `RLock` + retries, `RunManager` `_meta_lock`, and use SQLite WAL mode with `busy_timeout=5000` for memory/journal/experience DBs | Multi-threaded stress tests across API + persistence |
| Host Security Without Running Docker | Never enable unrestricted shell/Python `exec()` on host; Domain 4 (`controlled_code_v1`) enforces static AST policy + read-only hidden tests + scrubbed env + timeout subprocess (or Docker when daemon is active), explicitly documenting isolation boundaries | Security regression suite (traversal, symlinks, env scrubbing, hidden test tamper, forbidden imports) |

---

## 3. Dependency-Aware Stage-Gated Roadmap

```mermaid
flowchart LR
    S0["Stage 0: Baseline Backup & Governance"] --> A["II-A: Hierarchical Planning & DAG"]
    A --> B["II-B: Persistent Memory & Context Builder"]
    B --> C["II-C: Durable Checkpoints & Crash Recovery"]
    C --> D["II-D: Adaptive Failure Classification & Recovery"]
    D --> E["II-E: Multi-Domain Registry & Secure Sandbox"]
    E --> F["II-F: Parallel Exec, Model Router & HITL"]
    F --> G["II-G: Experience Store & Research Benchmarks"]
    G --> H["II-H: API, Frontend, Chrome QA & Final Audit"]
```

| Stage | Priority | Core Modules Added / Extended | Primary Acceptance Gate |
|---|---|---|---|
| **Stage 0** | P0 | `artifacts/phase2-baseline-backup-20261224/`, `PHASE_II_*.md`, `README.md` | Backup SHA-256 manifest written; ownership corrected; Phase-I baseline intact |
| **Phase II-A** | P0 | `schemas.py`, `planner.py`, `state_store.py`, `orchestrator.py` | Validated Milestone→Requirement→Subtask hierarchy, progressive refinement, 20+ op multi-milestone demo, invalid DAG/conflict/optional-substitution rejections |
| **Phase II-B** | P0 | `src/aaflht/memory.py` + `orchestrator.py`/`planner.py` | SQLite 4-layer memory (Working/Episodic/Semantic/Procedural), trust tiers, artifact-hash invalidation, run isolation, bounded `ContextBuilder` |
| **Phase II-C** | P0 | `src/aaflht/checkpoint.py` + `orchestrator.py` (`resume_task()`) | SQLite durable execution journal (`INTENDED`..`UNKNOWN_OUTCOME`), idempotency keys, all 9 crash-recovery tests passing |
| **Phase II-D** | P0 | `src/aaflht/policy.py` + `schemas.py` + `orchestrator.py` | 16-category `FailureCategory` taxonomy, 11 `PolicyAction` recovery actions, backoff & no-retry on permanent failures, comparative recovery proof |
| **Phase II-E** | P1 | `src/aaflht/domains.py`, `src/aaflht/sandbox.py`, `verifier.py`, `tools.py` | Pluggable `DomainRegistry` (`revenue_v1`, `structured_json_v1`, `structured_doc_v1`, `controlled_code_v1`), `ExecutionSandbox` (Docker/restricted local), full security tests |
| **Phase II-F** | P1/P2 | `src/aaflht/router.py`, `orchestrator.py`, `schemas.py`, `state_store.py` | Bounded dependency-aware parallel scheduler (`max_concurrency`, write-conflict serialization), `ModelRouter` with usage/fallback logs, HITL pause/approve/clarify/cancel + versioned contract revision |
| **Phase II-G** | P1/P2 | `src/aaflht/experience.py`, `benchmarks/phase2/` | Verified-only `ExperienceStore` (anti-poisoning, non-blind retrieval) + Configs A–E + ablations + separate bounded genuine live `qwen2.5:7b` trial slice |
| **Phase II-H** | P1 | `api/*`, `frontend/src/*`, `docs/phase2/*`, `FINAL_PHASE_II_ENGINEERING_AUDIT.md` | Extended REST/SSE endpoints, progressive Agent World UI panels, 2+ full offline pytest runs + live Ollama tests + Vitest + Vite build + real Chrome QA + final audit & viva guides |
