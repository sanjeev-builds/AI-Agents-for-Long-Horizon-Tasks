# AAFLHT Phase II — Algorithm, Architecture & Student Viva Preparation Guide

- **Project:** AI Agents for Long Horizon Tasks (`AAFLHT — Agent World`)
- **Student & Sole Owner:** Sanjeev Kumar (`R23EA106`), B.Tech CSE (AI & ML), REVA University
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`
- **Faculty Guide:** Dr. Shashikala N | **Centre Lead:** Dr. Nimrita Koul
- **Ownership Clarification:** This is an **Individual Major Project**. Sanjeev Kumar designed, implemented, tested, and evaluated the entire system (planning, execution, verification, memory, checkpoint recovery, adaptive failure recovery, multi-domain sandboxing, API, benchmarking, and frontend). *Independent Verification and Selective Replanning* (extended in Phase II with Durable Crash Recovery and Adaptive Failure Recovery) are the project's distinctive research contributions.

---

## Quick 30-Second Elevator Pitch (For Viva Examiners)

> "Standard LLM agents fail on long-horizon tasks because they grade their own work, lose track of earlier verified facts, repeat completed steps during replanning, waste retries on permanent errors, and cannot recover safely after crashes. **AAFLHT** wraps a local open-weight model (`qwen2.5:7b` via Ollama) in a deterministic reliability architecture: every goal is locked by an immutable caller-bound contract, every executor output is marked `UNTRUSTED` until an independent zero-LLM verifier proves it against ground truth, progress is persisted in SHA-256 SQLite checkpoints and trust-boundary memory, and failures are classified into 16 categories so permanent errors fail fast while recoverable failures use selective retry or dependency-aware replanning without redoing verified work."

---

## Implementation-Grounded Phase-II Control Flow

```mermaid
flowchart TD
    START([User Goal + Domain Spec]) --> BIND["Bind Immutable Acceptance Contract\n(Pre-execution SHA-256 Pin + Read-Only Locks)"]
    BIND --> PLAN_MODE{Progressive\nHierarchical?}
    PLAN_MODE -->|Yes| MPLAN["Planner.create_milestone_plan()\nValidate Milestone DAG"]
    PLAN_MODE -->|No| FPLAN["Planner.create_plan()\nValidate Subtask DAG & Criteria"]
    MPLAN --> CP1["Save SHA-256 SQLite Checkpoint"]
    FPLAN --> CP1

    CP1 --> LOOP["Orchestrator Main Loop\nCheck ExecutionBudget"]
    LOOP -->|Budget Exceeded| END_BUDGET([BUDGET_EXCEEDED])
    LOOP --> REFINE{"Unrefined\nReady Milestone?"}
    REFINE -->|Yes| DO_REFINE["Planner.refine_milestone()\nRegister Subtasks + Checkpoint"]
    DO_REFINE --> LOOP
    REFINE -->|No| BATCH["Select Disjoint Ready Subtask Batch\n(max_concurrency, default 1)"]
    BATCH -->|None Ready| GOAL_GATE["IndependentVerifier.verify_goal_contract()\nExact Oracle + SHA-256 Re-check"]
    GOAL_GATE -->|Passed| END_OK([COMPLETED])
    GOAL_GATE -->|Failed| END_BLK([BLOCKED — 0 False Completion])

    BATCH --> JOURNAL["CheckpointManager.record_intent()\nIdempotent Journal Entry"]
    JOURNAL --> EXEC["Fresh-Context Executor\nAllowlisted Workspace Tools\nRecord Report as UNTRUSTED"]
    EXEC --> VER["Read-Only IndependentVerifier\nDeterministic Checks + Domain Oracle"]
    VER -->|Passed| PROMOTE["Promote Requirement -> COMPLETED\nPromote Verified Memory + Record Experience\nCommit Journal + Save Checkpoint"]
    PROMOTE --> LOOP
    VER -->|Failed| CLASSIFY["16-Category FailureClassifier\n+ Adaptive ReplanningPolicy"]
    CLASSIFY -->|RETRY / REPAIR| LOOP
    CLASSIFY -->|SELECTIVE_REPLAN| REPLAN["Increment plan_version\nPreserve Verified Subtasks\nRevise Only Incomplete Work"]
    REPLAN --> LOOP
    CLASSIFY -->|HUMAN_ESCALATE| HITL([APPROVAL / CLARIFICATION REQUIRED])
    CLASSIFY -->|ABORT_PERMANENT| END_BLK
```

---

## Stage-by-Stage Engineering Breakdown & 40 Viva Q&As

---

### Stage II-A — Hierarchical Planning & Advanced Goal Management

- **Problem Solved:** Flat plans overwhelm small local LLMs on 20+ step workflows, cannot distinguish mandatory deliverables from optional nice-to-have steps, and miss cross-milestone cycles or artifact-level dependencies.
- **Key Files & Symbols:** `src/aaflht/schemas.py` (`MilestoneStatus`, `MilestoneSpec`, `MilestonePlan`, `MilestoneRefinement`, `MilestoneRecord`), `src/aaflht/planner.py` (`validate_milestone_plan`, `_validate_dag`, `_detect_conflicting_criteria`, `create_milestone_plan`, `refine_milestone`), `src/aaflht/state_store.py` (`register_milestones`, `apply_milestone_refinement`, `_recompute_milestone_statuses`), `src/aaflht/orchestrator.py` (progressive refinement & optional subtask skipping).
- **Algorithm:**
  1. Generate a coarse `MilestonePlan` and validate milestone DAG acyclicity and uniqueness.
  2. When a milestone's milestone dependencies are all `COMPLETED`, call `refine_milestone()` just-in-time to expand it into concrete subtasks.
  3. Validate subtask DAG, cross-milestone dependency ordering (an earlier milestone cannot depend on a later milestone's subtask), conflicting acceptance criteria, and contract preservation.
  4. On state load, if a verified artifact's SHA-256 changes on disk, cascade-invalidate both `depends_on` AND `artifact_dependencies` downstream requirements.
- **Verification Evidence:** `tests/test_phase2a_hierarchical_planning.py` (`2/2 PASS`, including a 4-milestone, 12-subtask, 23+ tool-operation progressive workflow and tamper cascade test) + Demo 1 (`4/4` milestones, `12` subtasks, `23` tools, `14` checkpoints).

**5 Viva Questions — Stage II-A:**
1. *Q: Why use progressive milestone refinement instead of generating all 20 subtasks upfront?*  
   **A:** Small local models like `qwen2.5:7b` degrade in JSON quality when forced to plan too many fine-grained steps at once; expanding one milestone just-in-time uses verified outputs from earlier milestones as grounded context.
2. *Q: What happens if an optional subtask (`required=False`) fails?*  
   **A:** Its failure is logged and skipped (`optional_subtask_skipped`) without blocking overall completion, provided all required milestones/subtasks and the immutable goal contract pass.
3. *Q: Can the planner swap a required deliverable into an optional subtask to cheat completion?*  
   **A:** No — `validate_plan()` checks deliverable coverage, and the independent final `verify_goal_contract()` gate still fails closed if the contracted output is missing or wrong.
4. *Q: How do you prevent circular dependencies between milestones and subtasks?*  
   **A:** `_validate_dag()` runs DFS cycle detection on both the milestone graph and the subtask graph, plus a cross-milestone topological check ensuring subtasks in milestone $M_i$ never depend on subtasks in a downstream milestone $M_j$.
5. *Q: Does hierarchical planning break Phase-I flat plans?*  
   **A:** No — `milestones`, `milestone_id`, `artifact_dependencies`, and `required=True` are additive fields, so all 129 Phase-I tests continue passing unchanged.

---

### Stage II-B — Trust-Boundary Persistent Memory & Bounded Context Management

- **Problem Solved:** Long-horizon agents suffer from context window bloat, hallucination contamination (treating unverified guesses as ground truth), and cross-run data leakage.
- **Key Files & Symbols:** `src/aaflht/memory.py` (`MemoryCategory`, `MemoryTrustLevel`, `MemoryRecord`, `MemoryStore`, `ContextBuilder`, `MemoryTrustError`).
- **Algorithm:**
  1. Persist records in per-run SQLite WAL (`memory.sqlite`) tagged with one of 4 categories (`WORKING`, `EPISODIC`, `SEMANTIC`, `PROCEDURAL`) and 6 trust levels (`SYSTEM_CONSTRAINT` down to `RAW_OBSERVATION`).
  2. Pydantic validator enforces trust invariants (`RAW_OBSERVATION`/`UNVERIFIED_CLAIM` cannot be `verified=True`).
  3. `promote_to_verified()` requires passing `VerificationEvidence` and binds linked artifact SHA-256 digests.
  4. `invalidate_by_artifact()` marks memories stale whenever a linked artifact hash changes on disk.
  5. `ContextBuilder.build()` constructs a deterministic, character-bounded prompt payload containing only the immutable contract, active requirement, verified direct dependencies, recent failure feedback, and ranked memories wrapped with a `DATA_ONLY` prompt-injection firewall.
- **Verification Evidence:** `tests/test_phase2b_memory_and_context.py` (`3/3 PASS`) + Demo 2 (`PASS`).

**5 Viva Questions — Stage II-B:**
1. *Q: Why separate memory into 6 trust levels instead of one vector database?*  
   **A:** An unverified executor claim (e.g., fabricated revenue `99999`) must never be treated equally to a verifier-proven fact; trust levels guarantee untrusted claims cannot silently promote themselves into planning truth.
2. *Q: How does AAFLHT handle stale memories when a file on disk is edited?*  
   **A:** Verified memories record `artifact_hashes`; when `TaskStateStore.load()` or `Orchestrator` detects a SHA-256 mismatch, `invalidate_by_artifact()` marks those memories `invalidated=True` so `ContextBuilder` excludes them.
3. *Q: How do you isolate memory across different user runs?*  
   **A:** Every query filters strictly by `run_id` (and each API run has its own isolated `memory.sqlite`); only explicitly opted-in verified `PROCEDURAL` entries can be shared across runs.
4. *Q: Why use SQLite WAL instead of an external database like Postgres or Redis?*  
   **A:** Hardware constraints specify local-first execution on a Windows laptop without external services; SQLite WAL is stdlib-only, ACID-compliant, zero-ops, and fast.
5. *Q: How does `ContextBuilder` mitigate prompt injection from stored observations?*  
   **A:** Retrieved memory records are explicitly wrapped as `DATA_ONLY` structured evidence with provenance tags and never concatenated into system-level instructions or contract constraints.

---

### Stage II-C — Durable Checkpoints, Execution Journal & Crash Recovery

- **Problem Solved:** If a long-horizon agent crashes mid-run or corrupts `task_state.json`, restarting from scratch wastes verified work and risks duplicating side effects.
- **Key Files & Symbols:** `src/aaflht/checkpoint.py` (`CheckpointManager`, `CheckpointRecord`, `JournalEntry`, `JournalStatus`, `SideEffectKind`, `DuplicateResumeError`, `make_idempotency_key`), `src/aaflht/orchestrator.py` (`resume_task`), `src/aaflht/verifier.py` (`restore_contract`).
- **Algorithm:**
  1. Persist SHA-256-sealed `TaskState` snapshots in SQLite WAL (`synchronous=FULL`) at plan creation, milestone refinement, verification, replanning, and completion.
  2. Before executing a subtask, write an idempotent `execution_journal` record (`INTENDED` → `STARTED` → `EXECUTED` → `VERIFIED` → `COMMITTED` / `FAILED` / `UNKNOWN_OUTCOME`).
  3. On `resume_task(task_id)`: acquire an exclusive `resume_leases` row (rejecting concurrent resumes with `DuplicateResumeError` / HTTP 409), load `task_state.json` or fall back to the latest SHA-256-verified SQLite checkpoint, restore the frozen contract and pinned `source_sha256` onto the fresh `IndependentVerifier`, reconcile unfinished journal entries (if artifacts on disk already pass read-only verification, promote to `COMPLETED` without re-running tools; if an irreversible external action has `UNKNOWN_OUTCOME`, pause for explicit human confirmation), verify remaining budgets, and resume only incomplete work.
- **Verification Evidence:** `tests/test_phase2c_checkpoints_and_recovery.py` (`7/7 PASS` covering all 9 required crash scenarios) + Demo 5 (`calls_seen=["sub_1", "sub_2", "resumed:sub_2"]`, corrupt JSON restored, duplicate lease blocked).

**5 Viva Questions — Stage II-C:**
1. *Q: What happens if a process dies while rewriting `task_state.json` leaving half-written invalid JSON?*  
   **A:** `resume_task()` catches the parse error, loads the latest checkpoint from `checkpoints.sqlite`, verifies its SHA-256 digest, restores `task_state.json` atomically, and continues from the last verified step.
2. *Q: What if a crash occurs right after a tool wrote the correct output file, before verification finished?*  
   **A:** During reconciliation, the orchestrator runs read-only verification against the existing workspace artifact; if it passes deterministically, the subtask is committed without re-executing the tool.
3. *Q: How do you handle an irreversible external side effect whose outcome is unknown after a crash?*  
   **A:** Its journal entry is marked `UNKNOWN_OUTCOME`; `resume_task()` refuses to blindly retry it and pauses the task (`APPROVAL_REQUIRED`) until a human supplies `confirm_unknown_action="retry"` or `"abort"`.
4. *Q: What prevents two API requests from resuming the same run simultaneously?*  
   **A:** `CheckpointManager.acquire_resume_lease()` inserts into a primary-key-constrained `resume_leases(run_id)` table; any duplicate attempt raises `DuplicateResumeError`, which the API returns as `HTTP 409 Conflict`.
5. *Q: Why must `IndependentVerifier.restore_contract()` run during resume?*  
   **A:** A freshly constructed verifier after a restart does not automatically know the pre-execution `source_sha256` pinned before the crash; restoring the persisted immutable contract preserves tamper detection across restarts.

---

### Stage II-D — 16-Category Adaptive Failure Classification & Recovery

- **Problem Solved:** Phase-I policy treated all verification/tool failures identically, wasting retries on permanent errors (missing files, invalid schemas, security blocks).
- **Key Files & Symbols:** `src/aaflht/policy.py` (`FailureCategory` [16 categories], `FailureSeverity`, `FailureRecord`, `FailureClassifier`, `PolicyAction` [11+ actions], `ReplanningPolicy.evaluate_adaptive()`).
- **Algorithm:**
  1. Deterministic `FailureClassifier.classify()` inspects exception types, verification summaries, and tool errors to emit a structured `FailureRecord(category, severity, recoverable, recommended_action)`.
  2. `evaluate_adaptive()` maps transient errors to `RETRY_WITH_BACKOFF`, malformed tool args to `REPAIR_ARGUMENTS`, repeated subtask failures to `SELECTIVE_REPLAN`, security/permanent input errors to immediate `ABORT_BLOCKED` (0 wasted retries), model failures to `SWITCH_MODEL`, and ambiguous/high-impact blocks to `ESCALATE_HUMAN`.
- **Verification Evidence:** `tests/test_phase2d_adaptive_recovery.py` (`2/2 PASS`) + 128-trial ablation (`E_phase2_aaflht`: **0** wasted permanent retries vs. **10** in `D_phase1_aaflht` and `E2_no_adaptive`).

**5 Viva Questions — Stage II-D:**
1. *Q: Why is `FailureClassifier` deterministic code instead of asking the LLM why it failed?*  
   **A:** An LLM that just hallucinated an error can misclassify a permanent security block as transient and loop endlessly; deterministic classification over typed verifier/tool signals guarantees bounded, predictable recovery.
2. *Q: Give two examples of permanent failures that fail fast with zero retries.*  
   **A:** `PERMANENT_INPUT_ERROR` (e.g., corrupted/unparseable source input) and `SECURITY_VIOLATION` (e.g., attempting path traversal or overwriting a pinned read-only source file).
3. *Q: What quantitative improvement did adaptive failure recovery show in your ablation?*  
   **A:** In the 128-trial ablation, removing adaptive recovery (`E2_no_adaptive`) caused wasted permanent retries to jump from `0` to `10` and mean tool calls to increase from `2.62` to `3.25` with identical verified completion (`10/16`).
4. *Q: How does `RETRY_WITH_BACKOFF` respect overall runtime budgets?*  
   **A:** Backoff delays are strictly capped and checked against `BudgetController` remaining wall-clock time so backoff cannot exceed the task deadline.
5. *Q: When does adaptive policy choose `SELECTIVE_REPLAN` vs `RETRY_SUBTASK`?*  
   **A:** Local execution/arithmetic slips retry first within the subtask's retry allowance (same `plan_version`); structural failures or exhausted local retries escalate to `SELECTIVE_REPLAN`, preserving already-verified subtasks while revising only incomplete work.

---

### Stage II-E — Pluggable Domain Registry & Execution Sandbox

- **Problem Solved:** Expanding beyond CSV/JSON requires formal domain contracts and safe isolation for untrusted code verification without arbitrary host shell execution.
- **Key Files & Symbols:** `src/aaflht/domains.py` (`DomainRegistry`, 4 domain specs/validators), `src/aaflht/sandbox.py` (`ExecutionSandbox`, `validate_safe_python_module`, `build_scrubbed_env`, `probe_docker_availability`), `src/aaflht/verifier.py`.
- **Algorithm:**
  - **Domain 3 (`structured_doc_v1`):** Pins SHA-256 of every source document, marks all source docs read-only, validates every required extracted field is non-empty, and verifies every citation quote appears **verbatim** in its claimed source document (defeating hallucinated citations and embedded prompt injections).
  - **Domain 4 (`controlled_code_v1`):** Pins external hidden test file SHA-256 outside the agent workspace, statically parses target Python via `ast.parse()` rejecting forbidden imports (`os`, `subprocess`, `socket`, `ctypes`, `shutil`, `urllib`, `http`, `sys`, `importlib`) and calls (`eval`, `exec`, `open`, `__import__`), scrubs environment secrets, runs in Docker `--network none` (when daemon is running) or isolated `python -I -B` subprocess with hard timeout kill and output cap, and fails closed if `require_container=True` without Docker.
- **Verification Evidence:** `tests/test_phase2e_domains_and_security.py` (`4/4 PASS`) + Demo 6 (`PASS`, honestly reporting `restricted_local_subprocess` because host Docker Desktop daemon is stopped).

**5 Viva Questions — Stage II-E:**
1. *Q: How does Domain 3 (`structured_doc_v1`) stop prompt injections hidden inside a document?*  
   **A:** Source documents are read-only, the contract is bound by the caller before execution, and the verifier deterministically verifies verbatim source quotes and exact required fields — injected instructions inside text cannot weaken the verifier or change the contract.
2. *Q: Why is the Domain 4 hidden test file stored outside the agent workspace?*  
   **A:** Because `WorkspaceToolRegistry` jails all agent tools strictly inside `workspace_dir`, preventing the agent from reading or editing the grading tests to cheat.
3. *Q: Why did your system report `restricted_local_subprocess` instead of Docker?*  
   **A:** Docker CLI `28.5.1` is installed on this laptop, but the Docker Desktop daemon is not running; rather than faking containerization, `ExecutionSandbox` probes Docker live, discloses `restricted_local_subprocess`, enforces AST + `-I -B` + env-scrubbing + timeout limits, and fails closed if a caller sets `require_container=True`.
4. *Q: What does the `-I` flag do when running Python in `restricted_local_subprocess`?*  
   **A:** Isolated mode (`python -I -B`) ignores `PYTHONPATH`, user site-packages, and current directory auto-imports, preventing malicious shadowing while not leaving `.pyc` artifacts.
5. *Q: What cannot be deterministically verified in Domain 3?*  
   **A:** Subjective prose quality, tone, or semantic nuance beyond schema completeness and verbatim citation grounding — explicitly stated in `DomainRegistry`'s `deterministic_scope_note`.

---

### Stage II-F — Parallel Execution, Model Routing & Human-in-the-Loop Oversight

- **Problem Solved:** Independent branches in a DAG shouldn't be forced sequential when targets don't overlap; single-endpoint LLM calls lack token/fallback governance; high-impact actions and scope changes require traceable human approval.
- **Key Files & Symbols:** `src/aaflht/router.py` (`ModelRouter`, `RoutingTier`, `ModelRouteRecord`), `src/aaflht/orchestrator.py` (`_ready_requirements_disjoint_batch`, `request_human_intervention`, `submit_human_decision`, `cancel_task`), `src/aaflht/state_store.py` (audited versioned contract revision).
- **Algorithm:**
  1. `_ready_requirements_disjoint_batch()` selects up to `max_concurrency` dependency-ready subtasks whose target artifact paths have empty pairwise intersection; overlapping targets serialize automatically. Workers execute concurrently in a `ThreadPoolExecutor`, then the Orchestrator thread commits reports and runs read-only verification serially (preserving single-writer invariant).
  2. `ModelRouter` tracks total requests, total tokens, errors, and bounded fallbacks against explicit request/token caps.
  3. HITL pauses runs in `APPROVAL_REQUIRED` / `CLARIFICATION_REQUIRED`, blocks denied actions from running, and only allows contract changes via explicit `revise_contract` human decisions that increment `contract_version` and append an immutable `ContractRevisionRecord`.
- **Verification Evidence:** `tests/test_phase2f_parallel_routing_hitl.py` (`3/3 PASS`: `peak_concurrent==2` on disjoint subtasks, serialized conflicting targets, fallback + budget cap, `contract_version=2`, denied action never runs) + Demo 7 (`PASS`).

**5 Viva Questions — Stage II-F:**
1. *Q: How do you guarantee parallel execution cannot corrupt `task_state.json`?*  
   **A:** Only tool execution runs on worker threads for strictly disjoint target files; all `TaskStateStore` mutations and verification writes still occur serially on the single `Orchestrator` thread with `caller_role="orchestrator"`.
2. *Q: What happens if two ready subtasks write to the same output file?*  
   **A:** `_ready_requirements_disjoint_batch()` checks canonical target path intersections; the second subtask is held back so conflicting writes always run sequentially.
3. *Q: Can the LLM trigger a contract revision by itself?*  
   **A:** No — `TaskStateStore._save()` refuses any silent contract modification; `contract_version` can only increment through `apply_human_decision()` with an audited `HumanDecision(decision="revise_contract")`.
4. *Q: Why keep `max_concurrency=1` as the default?*  
   **A:** A single local GPU running Ollama `qwen2.5:7b` serializes inference anyway, so sequential execution is the safest predictable default while bounded parallelism is opt-in for disjoint multi-tool workloads.
5. *Q: What happens if a human rejects a proposed high-impact action?*  
   **A:** The decision is persisted in `human_decisions`, the denied subtask is blocked rather than executed, and the event log records `human_decision_recorded` for auditability.

---

### Stage II-G — Verified Experience Reuse & Research Benchmarks

- **Problem Solved:** Agents should learn successful tool/recovery patterns across runs without poisoning themselves from failed or unverified attempts, and claims must be backed by reproducible comparative experiments.
- **Key Files & Symbols:** `src/aaflht/experience.py` (`ExperienceStore`, `ExperienceRecord`), `benchmarks/phase2/run_phase2_benchmark.py` (128 trials), `benchmarks/phase2/run_live_llm_slice.py` (3 live local `qwen2.5:7b` trials).
- **Algorithm:** `ExperienceStore.record_verified_experience()` refuses to store any entry unless passing `VerificationEvidence` is supplied; retrieved hints verify tool compatibility and current artifact hashes, are formatted strictly as `DATA_ONLY` advisory hints, and can be deleted cleanly.
- **Verification Evidence:** `tests/test_phase2g_experience_and_benchmarks.py` (`1/1 PASS`), `benchmarks/phase2/results/phase2_ablation_summary.json` (128 trials), `benchmarks/phase2/results/live_llm_slice.json` (3 genuine live `qwen2.5:7b` trials), Demo 8 (`PASS`).

**5 Viva Questions — Stage II-G:**
1. *Q: How do you prevent "memory poisoning" in `ExperienceStore`?*  
   **A:** Unverified or failed attempts are strictly rejected at write time; only strategies backed by passing deterministic `VerificationEvidence` can be stored, and entries are invalidated if linked artifact hashes drift.
2. *Q: Why did you separate the 128-trial ablation from the 3-trial live Ollama slice?*  
   **A:** Scripted fault/crash drivers isolate architectural mechanisms (verification, checkpoints, adaptive policy) deterministically across identical failure injections, whereas live `qwen2.5:7b` trials measure real stochastic model behavior and latency. Mixing them would be scientifically dishonest.
3. *Q: In your live `qwen2.5:7b` slice, `live_json_01` ended as `BLOCKED`. Is that a failure of AAFLHT?*  
   **A:** No — it validates AAFLHT's core safety guarantee! When the local 7B model failed to produce a contract-compliant JSON summary even after selective replanning, AAFLHT refused to mark it complete (`0` false completions) and terminated safely with full audit evidence.
4. *Q: Which component produced the biggest reduction in wasted tool calls in Phase II?*  
   **A:** Adaptive 16-category failure recovery (`E` vs `E2_no_adaptive`) eliminated all `10` wasted permanent retries and cut average tool calls from `3.25` to `2.62` (and `6.31` vs `7.81` LLM calls).
5. *Q: Which component increased verified task completion from `8/16` to `10/16` in Phase II?*  
   **A:** Durable SHA-256 checkpoints & crash recovery (`E` vs `E1_no_checkpoints`) recovered `2/2` mid-run crash scenarios cleanly without losing verified work.

---

### Stage II-H — API, Agent World UI Integration & Quality Assurance

- **Problem Solved:** Make every internal Phase-II subsystem (hierarchy, trust-boundary memory, SQLite checkpoints, execution journal, adaptive recovery decisions, router telemetry, HITL interventions, and Phase-II benchmarks) transparently inspectable and controllable from the live web application without breaking Phase-I stability (`N01`/`N02`).
- **Key Files & Symbols:** `api/routes.py` (+9 endpoints: `/system/capabilities`, `/hierarchy`, `/memory`, `/checkpoints`, `/recovery`, `/resume`, `/interventions`, `/cancel`, `/benchmarks/phase2`), `api/run_manager.py`, `frontend/src/components/EngineeringInspector.tsx`, `ResearchAnalyticsView.tsx`, `App.tsx`, `eventReducer.ts`.
- **Verification Evidence:** `tests/test_phase2h_api.py` + `tests/test_api.py` (`14/14 PASS`), `152/152` offline pytest × 2 runs, `3/3` live Ollama pytest, `7/7` Vitest, production Vite build, real Chrome CDP QA (`all_checks_passed=true`, 0 console errors, 0 failed HTTP requests, 7 fresh screenshots under `docs/phase2/screenshots/`).

**5 Viva Questions — Stage II-H:**
1. *Q: Can the frontend declare a task completed when the animation finishes?*  
   **A:** Never — `eventReducer.ts` and Phaser only project persisted backend `events.jsonl` and `task_state.json`; completion is exclusively determined by the backend `Orchestrator` after `IndependentVerifier.verify_goal_contract()` passes.
2. *Q: How did you preserve Phase-I API compatibility while adding Phase-II domains and endpoints?*  
   **A:** `/api/v1/domains` retains the Phase-I contract expected by existing tests, while `/api/v1/system/capabilities` exposes all 4 `DomainRegistry` domains and live `ExecutionSandbox` status, and 8 new run/benchmark endpoints extend `/api/v1/` additively.
3. *Q: How did you verify the UI actually works rather than just compiling?*  
   **A:** We launched the real FastAPI + Vite servers and drove real headless Google Chrome via CDP (`run_phase2_browser_qa.py`), triggering a fresh Selective Replanning run, verifying SQLite checkpoints (`6`), journal (`4`), and memory (`4`) rendered live, checking 0 console errors and 0 failed HTTP requests, and visually inspecting all 7 PNG screenshots.
4. *Q: What concurrency fix (`N01`) protects the backend during high-frequency UI polling?*  
   **A:** `RunManager` synchronizes `run_meta.json` reads/writes with an `RLock` and bounded retry on transient Windows NTFS `PermissionError`, returning `HTTP 503` (never a false `404`) if storage remains locked.
5. *Q: How does the Research Benchmarks tab prevent misinterpreting scripted results as live LLM accuracy?*  
   **A:** It displays explicit badges (`CONTROLLED SCRIPTED ABLATION — NOT LIVE LLM` vs. `GENUINE LIVE LOCAL OLLAMA INFERENCE`) and renders the 128-trial ablation, 3-trial live `qwen2.5:7b` slice, and 48-trial Phase-I pilot in separate tables.
