# AAFLHT — Phase II Target System Architecture

- **Project:** AI Agents for Long Horizon Tasks (`AAFLHT — Agent World`)
- **Author:** Sanjeev Kumar (`R23EA106`), REVA University (Individual Major Project)
- **Architectural Principle:** Extend the canonical Phase-I `src/aaflht/` engine cleanly with additive, backward-compatible modules while preserving every Phase-I verification and immutability invariant.

---

## 1. Evidence-Gated Phase-II Control Loop

```mermaid
flowchart TD
    G(["1. UNDERSTAND GOAL & BIND CONTRACT (DomainRegistry)"]) --> D["2. DECOMPOSE (Hierarchical Planner + Experience Retrieval)"]
    D --> S["3. SELECT READY WORK (DAG Scheduler: Sequential or Safe Parallel)"]
    S --> C["4. RETRIEVE CONTEXT (Bounded ContextBuilder + SQLite MemoryStore)"]
    C --> J1["5. JOURNAL INTENT (CheckpointJournal: INTENDED -> STARTED)"]
    J1 --> E["6. EXECUTE (Fresh-Context Executor + Sandboxed Tools + ModelRouter)"]
    E --> J2["7. JOURNAL OUTCOME (EXECUTED / UNKNOWN_OUTCOME)"]
    J2 --> V["8. INDEPENDENT VERIFY (Read-Only Structural + Semantic + SHA-256)"]
    V --> P["9. PERSIST VERIFIED EVIDENCE & CHECKPOINT (TaskStateStore + MemoryStore + Journal COMMITTED)"]
    P --> DEC{"10. ADAPTIVE DECISION (FailureClassifier + ReplanningPolicy)"}
    DEC -- "More Ready Work" --> S
    DEC -- "Transient / Local Fault" --> R["RETRY / REPAIR / RESTORE CHECKPOINT"] --> S
    DEC -- "Repeated / Structural Fault" --> RP["SELECTIVE REPLAN / INVALIDATE DEPENDENTS (Preserve Verified Work)"] --> S
    DEC -- "Ambiguous / Irreversible / Unknown Side Effect" --> HITL["HUMAN INTERVENTION (PAUSE -> CLARIFY / APPROVE / REVISE CONTRACT)"] --> S
    DEC -- "All Required Done" --> FIN["11. FINAL GOAL AUDIT (Domain Contract Gate)"]
    FIN -- Pass --> DONE(["12. COMPLETED + STORE VERIFIED EXPERIENCE"])
    FIN -- Fail / Exhausted / Cancelled --> TERM(["12. TERMINATE SAFELY (BLOCKED / BUDGET_EXCEEDED / CANCELLED)"])
```

---

## 2. Logical Responsibility Map (Canonical Modules)

| Logical Responsibility | Implementation Module(s) | Authority / Trust Boundary | Key Interfaces & Invariants |
|---|---|---|---|
| **Master Orchestrator** | `src/aaflht/orchestrator.py` | Sole writer to `TaskStateStore` (`caller_role="orchestrator"`) | `run_task()`, `resume_task()`, `submit_human_decision()`, `cancel_task()` |
| **Hierarchical Planner** | `src/aaflht/planner.py`, `schemas.py` | Stateless LLM consumer; zero filesystem/state mutation rights | `create_plan()`, `refine_milestone()`, `replan()`, `validate_plan()` (DAG, parent refs, optional vs required, conflicts) |
| **Goal & Dependency Manager** | `src/aaflht/schemas.py`, `state_store.py`, `planner.py` | Immutable contract + versioned explicit revisions (`contract_version`) | `MilestoneSpec`, `SubtaskSpec`, `compute_stable_requirement_id()`, `depends_on`, `artifact_dependencies`, cascade invalidation |
| **Task Scheduler** | `src/aaflht/orchestrator.py` | Deterministic dependency-ready selector | Default sequential (`max_concurrency=1`); safe bounded parallel batching only when `artifact_dependencies` & write targets are disjoint |
| **Memory & Context Manager** | `src/aaflht/memory.py` | SQLite (`WAL`, `busy_timeout=5000`); strict trust-tier separation | `MemoryStore` (Working/Episodic/Semantic/Procedural), `invalidate_by_artifact()`, `ContextBuilder.build()` (token/char budget, dedup, evidence citations) |
| **Durable Checkpoint & Journal** | `src/aaflht/checkpoint.py` | SQLite durable execution journal coordinated with `TaskStateStore` | `CheckpointManager` (`INTENDED`..`UNKNOWN_OUTCOME`), idempotency keys, `save_checkpoint()`, `load_latest_checkpoint()`, `reconcile_interrupted()` |
| **Failure Classifier & Adaptive Recovery** | `src/aaflht/policy.py` | Deterministic safety-authoritative policy | 16 `FailureCategory` types, `FailureRecord`, 11 `PolicyAction` actions, exponential backoff, permanent-failure fast-fail |
| **Multi-Domain Registry & Verifier** | `src/aaflht/domains.py`, `src/aaflht/verifier.py` | Zero-LLM read-only deterministic verification | `DomainRegistry`: `revenue_v1`, `structured_json_v1`, `structured_doc_v1`, `controlled_code_v1` |
| **Tool Registry & Secure Sandbox** | `src/aaflht/tools.py`, `src/aaflht/sandbox.py` | Strict tool allowlist + path/symlink/read-only locks + `ExecutionSandbox` | `DockerSandbox` (when daemon running) / `RestrictedLocalSandbox` (scrubbed env, wall-clock timeout, output cap, static AST policy) |
| **Model Router** | `src/aaflht/router.py`, `llm_client.py` | Availability-checked routing with bounded fallback | `ModelRouter` (tracks route reason, model ID, latency, token usage, fallback events; defaults to `qwen2.5:7b`) |
| **Human Intervention Manager** | `src/aaflht/schemas.py`, `state_store.py`, `orchestrator.py` | Explicit pause/resume/approve/clarify/cancel gate | `InterventionRequest`, `HumanDecision`, `ContractRevision` (never silently mutates original contract) |
| **Experience Store** | `src/aaflht/experience.py` | SQLite verified-only procedural memory | `record_verified_experience()`, `retrieve_experiences()`, `invalidate_by_artifact()`, anti-poisoning provenance checks |
| **Event Logger & Telemetry** | `src/aaflht/logger.py` | Append-only `schema_version="1.0"` JSONL + live SSE hook | Contiguous `seq`, sanitized payloads, milestone/requirement/checkpoint/recovery/HITL/routing events |
| **API & Agent World UI** | `api/*`, `frontend/src/*` | Read-only presentation & controlled command gateway | Extends `/api/v1/*`, preserves `N01` & `N02`, zero duplicated orchestration logic |

---

## 3. Core Non-Negotiable Invariants

1. **Evidence-Gated Completion:** No subtask, milestone, or overall task can reach `COMPLETED` without passing deterministic `VerificationEvidence` and final domain `GoalVerification`.
2. **Contract Immutability with Audited Revisions:** An LLM plan or replan can **never** weaken or drop required deliverables (`U01`/`U02`). Only an explicit `HumanDecision` can create a versioned `ContractRevision` linked to the original contract hash.
3. **Single Authoritative State:** `TaskStateStore` (backed by per-path locking + synchronized SQLite `CheckpointManager`) is the sole authority; unverified memory or LLM claims are quarantined as untrusted data.
4. **Safe Side-Effect Reconciliation:** On crash recovery, any journal entry left in `STARTED`/`UNKNOWN_OUTCOME` for a non-idempotent operation pauses for explicit human confirmation (`APPROVAL_REQUIRED`) instead of blindly re-executing.
5. **Honest Isolation & Benchmark Labeling:** Subprocess checks are never misrepresented as OS containers, and scripted fault-injection benchmarks are never merged with genuine live LLM trials.
