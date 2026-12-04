# AAFLHT — Comprehensive Engineering Audit, Research Validation & SEE Readiness Assessment

- **Project:** AI Agents for Long-Horizon Tasks (AAFLHT)
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`
- **Institution:** REVA University, School of Computer Science and Engineering
- **Program:** B.Tech Computer Science and Engineering (AI & ML) — 7th Semester (AY 2026–2027)
- **Evaluation:** Major Project Phase-I Semester End Evaluation (SEE)
- **Student:** Sanjeev Kumar (`R23EA106`)
- **Assigned Module (per audit brief):** Independent Verification and Selective Replanning
- **Audit Date:** 2026-12-04 (Asia/Calcutta)
- **Repository Root:** `C:\Users\Sanjeev\Desktop\STACK\AAFLHT`
- **Fresh Audit Evidence Directory:** `artifacts/audit-see-20261204/`

---

## 1. Executive Summary

This report documents an independent, non-destructive, repository-wide engineering and academic readiness audit of **AAFLHT** as it exists on disk on **4 December 2026**. Zero production source files, tests, configs, or historical artifacts were modified, deleted, or overwritten during this audit.

### Headline Findings

1. **Working Modular Control Loop (Bounded Domain):** AAFLHT genuinely implements a clean, strictly typed 3,735-LOC Python architecture (`src/aaflht/`, 11 files) executing `PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN` with strict Pydantic v2 (`extra="forbid"`) schemas, 7 workspace-sandboxed tools, an independent read-only deterministic verifier, an immutable caller-bound goal contract (`RevenueTaskSpec` / `RevenueTaskContract`), and bounded recovery (`BudgetController`, `ReplanningPolicy`). However, the `Orchestrator` is **explicitly hardcoded to one task domain (`revenue_v1`: CSV -> `monthly_revenue.json`)**.
2. **Test Suite Grew Since November Review, With a Real Live-Mode Proxy Defect:** Total collected tests increased from the historical **81** (13 November) to **94** (due to 13 tests added in `tests/test_final_audit.py` on 14 November). Today, **91/91 offline tests PASS** (`4.89s`), and the offline end-to-end demo (including controlled fault injection `99999.0 -> rejected -> retry -> 18250.75`) passes both independent validators. However, **3/3 live Ollama tests and live `demo_run.py` FAILED** in this audit shell with `HTTP 403 Forbidden` because `HTTP_PROXY`/`HTTPS_PROXY` are set in the environment and `OllamaClient` (`src/aaflht/llm_client.py:128,191`) constructs `httpx.Client` with default `trust_env=True`, routing `http://localhost:11434` through the proxy even though native PowerShell confirmed local Ollama is running with `qwen2.5:7b` (`7.6B`, `Q4_K_M`, digest `845dbda0...`) available.
3. **Genuine Engineering Defects Identified via Controlled Probes:**
   - **Producer/Verifier Precision Mismatch (`tools.py:226-227` vs `verifier.py:516-520`):** `aggregate_csv_by_month` uses `float` + per-row `round(..., 2)` while `IndependentVerifier` uses exact `Decimal`, causing false rejections on sub-cent CSV inputs (`0.004 * 3 = 0.012` vs `0.0`).
   - **Hardcoded CSV Columns in Verifier (`verifier.py:509`):** `tools.py` accepts custom `date_column`/`amount_column`, but `verifier._reference_revenue` hardcodes `{"date", "revenue"}`.
   - **Single-Writer Authority Bypass (`state_store.py:538`):** `TaskStateStore.mark_failed()` omits `caller_role` and never calls `_assert_orchestrator_authority()`.
   - **Completed Requirement Overwrite Risk (`orchestrator.py:232-233`):** Fallback blocker path calls `next(iter(state.requirements.keys()))`, which can mark an already `COMPLETED` first requirement as `BLOCKED`.
   - **Retry Audit Traceability Loss (`state_store.py:304`, `orchestrator.py:272-283`):** After a retry succeeds, Attempt 1's exact tool names and arguments are overwritten in `task_state.json` and absent from `events.jsonl`.
   - **ID-Keyed Selective Replanning (`state_store.py:245-265`):** No `depends_on` dependency graph exists; completed work is preserved strictly by matching exact `subtask_id` string, so a renamed subtask in a replan re-executes completed work.
4. **Major Academic / SEE Submission Gaps:**
   - **No `.git` repository exists** in the workspace (blocking Git history inspection, commit-based individual attribution, and GitHub link validation).
   - **Empty Linked Audit File:** `README.md:201` links to `artifacts/audit-20261114-current/AUDIT.md`, which is **0 lines / 3 bytes (empty UTF-8 BOM)**.
   - **Stale Documentation Claims:** `docs/review/rio_internship/README.md:21` wrongly states `0.01` tolerance for `_reference_revenue()`, and `docs/review/ppt_evidence/05_implementation_evidence/implementation_reference_map.md` contains wrong line numbers and nonexistent method names.
   - **Missing Academic Deliverables:** No formal literature survey, no 9-chapter SEE report draft, no 12-slide `.pptx` presentation, no formal Module 1/Module 2 team split specification, no guide meeting log, and no comparative baseline/ablation experiments exist in the repository.

### Final Verdict

**`CONDITIONALLY READY — SPECIFIC FIXES REQUIRED`** (Provisional internal SEE readiness estimate: **61 / 100** in current repository state; improvable to **~80–85 / 100** after targeted fixes and academic documentation completion).

---

## 2. Audit Scope and Methodology

- **Static Code Audit:** Line-by-line inspection of all 11 modules in `src/aaflht/`, `demo_run.py`, `pyproject.toml`, `audit-round2/fixture_round2.py`, `scripts/validate_demos.py`, `scripts/validate_outputs.py`, all 8 test files in `tests/`, all 7 Mermaid diagrams in `docs/diagrams/`, and all project Markdown documentation.
- **Dynamic Verification (Non-Destructive):**
  1. Full offline test suite: `python -B -m pytest -m "not live_llm" -v --tb=short`
  2. Live LLM test suite: `python -B -m pytest -m "live_llm" -v --tb=short`
  3. 12 isolated non-destructive challenge probes written to `artifacts/audit-see-20261204/probes/` testing precision drift, custom CSV columns, `mark_failed` authorization, renamed-subtask replanning, input overwrite, retry traceability, unrecoverable failure termination, planner validation, offline demo, official validators, and live demo invocation.
  4. Native PowerShell preflight check of `http://localhost:11434/api/tags` and Python `httpx` proxy behavior check (without altering environment variables or bypassing proxy restrictions).
- **Integrity Constraint Compliance:** No production files were edited; no packages or models were installed; no historical logs, checkpoints, or demo runs were overwritten.

---

## 3. Repository and Git Baseline

| Baseline Property | Verified Observation |
|---|---|
| Repository Root | `C:\Users\Sanjeev\Desktop\STACK\AAFLHT` |
| Repository Name | `AAFLHT` (`pyproject.toml` package name `aaflht` v`0.1.0`) |
| Git Repository Present? | **NO** — `git rev-parse` / `git status` / `git log` all exit with `fatal: not a git repository (or any of the parent directories): .git` |
| Current Branch / Commit / Date | **Not available (no `.git` directory)** |
| Working-Tree Status | **Not measurable via Git** (last file modifications on disk: `2026-11-14 03:08–14:32`) |
| Production Source Size | 11 files in `src/aaflht/` (`3,735` LOC) + `demo_run.py` (`355` LOC) |
| Automated Test Suite Size | 9 files in `tests/` (`2,490` LOC; `94` collected pytest cases) |
| Execution Path (Current App) | `demo_run.py` -> `src/aaflht/orchestrator.py` (`Orchestrator.run_task`) |

### What Changed Since the 13 November Pre-Review Baseline (`FINAL_PRE_REVIEW_CHECK.md`)

Cross-checking `artifacts/audit-20261114-current/change-manifest.json` and filesystem timestamps reveals 7 post-November-13 modifications made on **14 November 2026**:

1. `src/aaflht/llm_client.py` (`2026-11-14 03:08`): Added malformed response envelope validation (`lines 217–221`) checking `dict`, `message`, and string `content`.
2. `pyproject.toml` (`2026-11-14 03:08`): Added `pythonpath = ["src", "audit-round2"]` and `addopts = "-v -p fixture_round2 -p no:cacheprovider"`.
3. `tests/test_final_audit.py` (`2026-11-14 03:10`): Added 13 parametrized tests (raising total collected tests from **81 → 94**).
4. `scripts/validate_demos.py`, `scripts/validate_outputs.py`, `scripts/README.md` (`2026-11-14 03:10`): Updated validators to accept explicit run directories and refuse `-O` execution (`if not __debug__`).
5. `README.md` (`2026-11-14 03:10`): Appended `## Current audit update (14 November 2026)` referencing `artifacts/audit-20261114-current/AUDIT.md`.
6. `artifacts/audit-20261114-current/AUDIT.md` (`2026-11-14 09:16`): Currently **empty (3 bytes)** — broken link from `README.md`.
7. `DEMO_COMMANDS_NOTES.md` (`2026-11-14 14:32`): Quick demo command cheat sheet added at repo root.

### Repository Inventory

| Component | File / Path | Purpose | Current Status | Evidence |
|---|---|---|---|---|
| Package manifest | `pyproject.toml` | Dependencies (`pydantic>=2.0`, `httpx>=0.25`) & pytest config | Active, verified | Read lines 1–31; `pytest` auto-loads config |
| Package init | `src/aaflht/__init__.py` | Exports `__version__ = "0.1.0"` | Active | 9 LOC |
| Data contracts | `src/aaflht/schemas.py` | Pydantic v2 models, `RevenueTaskSpec`, `RevenueTaskContract`, `GoalVerification`, `TaskState` invariants | Active, tested | 361 LOC; covered by 94-test suite |
| LLM HTTP client | `src/aaflht/llm_client.py` | `LLMClientProtocol`, `OllamaClient`, `RUN_DEADLINE` / `remaining_timeout` | Active; **proxy defect on loopback** | 242 LOC; 3/3 live tests failed with HTTP 403 via `HTTP_PROXY` |
| Planner | `src/aaflht/planner.py` | Stateless `Planner.create_plan()`, `replan()`, `validate_plan()`, lexical path checks | Active, tested (offline) | 360 LOC; `test_planner.py` (8 offline pass, 1 live blocked) |
| Constrained tools | `src/aaflht/tools.py` | `WorkspaceToolRegistry` (7 tools), `resolve_workspace_path()`, `compute_sha256()`, float CSV aggregator | Active; **float vs Decimal mismatch** | 408 LOC; probe `precision_mismatch_float_vs_decimal` |
| Executor | `src/aaflht/executor.py` | Fresh-context bounded `Executor.execute_subtask()` (`max_steps_per_subtask=5`) | Active, tested (offline) | 299 LOC; `test_execution_and_verification.py` |
| Independent Verifier | `src/aaflht/verifier.py` | `IndependentVerifier`, 7 checks, Decimal `_reference_revenue()`, `verify_goal_contract()` | Active, tested; **hardcoded CSV cols** | 832 LOC; probe `custom_csv_columns_verifier_support` |
| Task State Store | `src/aaflht/state_store.py` | Single-writer JSON store, `os.link` atomic init, contract immutability, load SHA-256 rechecks | Active; **`mark_failed` auth gap** | 543 LOC; probe `state_store_mark_failed_authority` |
| Policy & Budgets | `src/aaflht/policy.py` | `ExecutionBudget`, `BudgetController`, `ReplanningPolicy` | Active, tested | 212 LOC; `test_orchestrator.py`, `test_audit_regressions.py` |
| Event Logger | `src/aaflht/logger.py` | Sequenced append-only `EventLogger` (`events.jsonl`) | Active; **omits per-call tool args** | 88 LOC; probe `retry_attempt1_tool_call_traceability` |
| Orchestrator | `src/aaflht/orchestrator.py` | Central `Orchestrator.run_task()` and `_finalize_goal()` | Active, domain-locked (`revenue_v1`) | 381 LOC; `test_orchestrator.py`, `test_goal_contract.py` |
| CLI Demo Runner | `demo_run.py` | Step 0 health check, Demo 1 (live/offline), Demo 2 (scripted `99999.0` fault & retry) | Active; offline passes, live proxy-blocked | 355 LOC; `artifacts/audit-see-20261204/demo_offline_run/` |
| Test fixture plugin | `audit-round2/fixture_round2.py` | Overrides `tmp_path` to UUID dirs in `artifacts/pytest_tmp/` | Active (loaded via `pyproject.toml`) | 16 LOC |
| Test suite | `tests/*.py` (8 test files) | Unit, integration, regression, deep-audit, goal-contract, final-audit, 3 live tests | 91/91 offline pass; 3/3 live fail (proxy) | `artifacts/audit-see-20261204/pytest_*.txt` |
| Validation scripts | `scripts/validate_demos.py`, `validate_outputs.py` | Independent Decimal/SHA-256/JSONL validators for demo runs | Active, **overlapping duplication** | Both pass on offline demo; 90%+ overlapping logic |
| Diagrams | `docs/diagrams/` & `docs/review/diagrams/` | 7 Mermaid diagrams (`.mmd`, `.svg`, 4K `.png`) | Present, **duplicated across 2 folders** | Validated `.mmd` sources |
| Review evidence | `docs/review/ppt_evidence/` & `.zip` | Historical 13-Nov traces, PNGs, reference map | Present; **reference map has stale lines/names** | Read `implementation_reference_map.md` |
| Examples | `examples/` | 5-row `sales.csv`, `monthly_revenue.json`, sample state & events | Present | 5 files |
| Obsolete / clutter | `.audit-run-20261112/`, `artifacts/audit-20261114-current/AUDIT.md`, `workspace/demo_runs/` (10 old runs) | Empty dir, 3-byte stub file, historical runs | Clutter / broken reference | Verified via `Get-ChildItem` |
| Academic Docs | Literature survey, SEE Report, 12-slide PPT, Guide log | Required SEE academic artifacts | **MISSING from repository** | Recursive `.pdf`/`.docx`/`.pptx`/`.bib` scan = 0 files |

### Duplicated, Conflicting, or Obsolete Items Identified

1. **Duplicate Validator Scripts:** `scripts/validate_demos.py` (58 lines) and `scripts/validate_outputs.py` (52 lines) perform nearly identical independent CSV/Decimal/SHA-256/JSONL validation.
2. **Duplicate Diagram Trees:** All 7 `.mmd` files exist in both `docs/diagrams/` and `docs/review/diagrams/`.
3. **Broken Link / Empty File:** `artifacts/audit-20261114-current/AUDIT.md` is empty (3 bytes) despite being linked as the authoritative current audit in `README.md:201`.
4. **Empty Historical Folder:** `.audit-run-20261112/` is an empty directory at the repository root.
5. **No Conflicting Source Prototypes:** Only a single canonical application exists (`src/aaflht/` + `demo_run.py`).

---

## 4. Environment and Dependency Assessment

| Tool / Package | Declared (`pyproject.toml`) | Installed & Verified | Notes |
|---|---|---|---|
| OS | Not formally pinned | Windows (win32) | NTFS `os.link` used for exclusive state creation |
| Python | `>=3.11` | `3.12.10` | Matches requirement |
| `pydantic` | `>=2.0.0` | `2.13.5` | Strict schema validation (`extra="forbid"`) |
| `httpx` | `>=0.25.0` | `0.28.1` | Synchronous HTTP client; inherits `HTTP_PROXY` by default |
| `pytest` (dev) | `>=8.0.0` | `9.1.1` | Plugins loaded: `anyio-4.15.1`, `langsmith-0.14.1`, `fixture_round2` |
| `coverage` / `pytest-cov` | Not declared | **Not installed** | Code coverage cannot be measured without installing tools |
| Local Ollama | `http://localhost:11434` | Installed (`ollama.exe`) & **running** | Verified via native PowerShell `GET /api/tags` |
| Configured Model | `qwen2.5:7b` (`llm_client.py:33`) | **Installed locally** (`qwen2.5:7b`, 7.6B, `Q4_K_M`, 4.68 GB, context 32,768, digest `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`) | Capabilities: `["completion", "tools"]` |
| Environment Proxy | Undocumented | `HTTP_PROXY` and `HTTPS_PROXY` present (values redacted) | Causes `httpx.Client` (`trust_env=True`) to fail against `localhost:11434` with HTTP `403` |
| `.env` / `.env.example` | None | None | Configuration is hardcoded defaults in `llm_client.py` / `policy.py` |

*(Note: The global Python environment also contains unrelated packages like `langchain-*`, `langgraph`, `openai`, `streamlit`, `pandas`, `numpy` — **none** of these are imported or used by `src/aaflht/`.)*

---

## 5. Actual Architecture Reconstruction

### End-to-End Execution Control Flow (Traced Directly From Source)

1. **Goal & Contract Entry (`orchestrator.py:56-80, 121-180`):** Caller constructs `Orchestrator(..., acceptance=RevenueTaskSpec(source_csv=..., output_json=...))` and calls `run_task(task_id, user_goal)`. `run_task` refuses to run if `task_state.json` already exists (`line 123`), sets `RUN_DEADLINE` `ContextVar` (`line 126`), calls `verifier.bind_contract(self.acceptance)` to bind the resolved workspace root and pre-execution SHA-256 of `source_csv` (`line 168`), and persists initial state via `state_store.initialize_task()` (`line 164`). If `acceptance is None` or `source_sha256 is None`, it raises `ValueError`, which `run_task` catches and persists as `overall_status = BLOCKED` + `task_failed` event.
2. **Trusted Metadata & Initial Planning (`orchestrator.py:182-204`, `planner.py:261-292`):** Orchestrator lists workspace files (`list_workspace_files`), extracts verified CSV headers via `verifier.input_metadata()` (re-checking source SHA-256), records them into `verified_facts`, and calls `planner.create_plan()`. Planner invokes `llm_client.generate_structured(..., response_model=TaskPlan, temperature=0.0)` and runs `validate_plan()` (unique IDs, safe relative paths, valid `expected_value`, at least one content check). `state_store.apply_plan(..., is_replan=False)` registers `PENDING` requirements and transitions `overall_status` to `IN_PROGRESS`.
3. **Orchestration Loop (`orchestrator.py:207-379`):**
   - **Budget Check (`lines 208-222`):** `BudgetController.check_budget(state, elapsed)` enforces `max_runtime_seconds`, `max_rounds`, and `max_tool_calls`. Exceeding any bound transitions task to `BUDGET_EXCEEDED`.
   - **Next Subtask Selection (`lines 224-239`):** `_next_pending_requirement()` picks the first `PENDING` requirement in dictionary insertion order (no dependency graph). If none remain and all are `COMPLETED`, calls `_finalize_goal()`.
   - **Fresh-Context Execution (`lines 240-265`, `executor.py:135-298`):** Builds `context_facts` from `state.verified_facts` only (never untrusted `state.facts`) plus `previous_attempt_verification_failure` on retry. `Executor.execute_subtask()` runs up to `max_steps_per_subtask` LLM steps (`call_tool`, `finish_subtask`, `report_blocker`) against `WorkspaceToolRegistry`, enforcing remaining `max_tool_calls` and `deadline`.
   - **Zero-Trust State Recording (`lines 268-289`, `state_store.py:279-333`):** `record_execution_report()` increments `attempts`, `total_rounds`, `total_tool_calls`, merges `discovered_facts` into untrusted `state.facts` (NOT `verified_facts`), marks reported artifacts `verified=False`, and transitions requirement to `BLOCKED` (if blocker reported) or **`UNTRUSTED`** (NEVER `COMPLETED`).
   - **Independent Read-Only Verification (`lines 292-312`, `verifier.py:210-332`):** If not `BLOCKED`, `verifier.verify_subtask(subtask_spec)` evaluates all declared `VerificationRule`s PLUS implicit revenue semantic checks (`lines 235-309`). `record_verification_outcome()` transitions requirement to `COMPLETED` (and hashes checked artifacts) ONLY if `evidence.passed == True`; otherwise keeps `UNTRUSTED`. Because `acceptance_contract` is non-null, `record_verification_outcome` does **NOT** mark `overall_status = COMPLETED`.
   - **Final Goal Gate (`lines 81-99, 311-312`, `verifier.py:148-208`, `state_store.py:393-422`):** When all subtasks are `COMPLETED`, `_finalize_goal()` runs `verifier.verify_goal_contract(state.acceptance_contract)` (checking workspace root, pinned source SHA-256, JSON parse without duplicate keys or NaN/Inf, `source_csv` identity, exact Decimal `total_revenue` and `monthly_breakdown`, and byte stability) and commits via `state_store.record_goal_verification()`, which re-hashes source and output files before setting `overall_status = COMPLETED` (or `BLOCKED` on failure).
   - **Policy & Selective Replanning (`lines 315-378`, `policy.py:123-211`):** If not all subtasks completed, `ReplanningPolicy.evaluate_post_subtask()` deterministically returns `PROCEED_NEXT_SUBTASK`, `RETRY_SUBTASK` (calls `queue_for_retry`), `REPLAN` (calls `planner.replan()` + `state_store.apply_plan(is_replan=True)` preserving `COMPLETED` IDs), or `ABORT_BLOCKED` (terminates `BLOCKED`).

### Implementation-Grounded Diagrams

#### 1. Actual System Architecture Diagram
```mermaid
flowchart TB
    CALL["Caller / Application<br/>task_id + user_goal + RevenueTaskSpec"]
    ORCH["Orchestrator (src/aaflht/orchestrator.py)<br/>Single Coordinator & State Writer"]
    PLAN["Planner (src/aaflht/planner.py)<br/>create_plan / replan / validate_plan"]
    EXEC["Executor (src/aaflht/executor.py)<br/>Fresh-Context Loop (max_steps_per_subtask=5)"]
    VER["IndependentVerifier (src/aaflht/verifier.py)<br/>Read-Only 7 Checks + Decimal Oracle + Goal Gate"]
    POL["Policy & Budget (src/aaflht/policy.py)<br/>BudgetController + ReplanningPolicy"]
    STORE["TaskStateStore (src/aaflht/state_store.py)<br/>Atomic Save, Contract Immutability, Hash Recheck"]
    LOG["EventLogger (src/aaflht/logger.py)<br/>Sequenced Append-Only JSONL"]
    LLM["OllamaClient (src/aaflht/llm_client.py)<br/>HTTP /api/chat JSON Schema (qwen2.5:7b)"]
    TOOLS["WorkspaceToolRegistry (src/aaflht/tools.py)<br/>7 Allowlisted Sandboxed Tools (No Shell/Exec)"]
    WS[("Sandboxed Workspace<br/>sales.csv, monthly_revenue.json")]
    STATE[("task_state.json")]
    EVENTS[("events.jsonl")]
    P2["[PROPOSED / NOT IMPLEMENTED]<br/>Multi-Domain Contracts, DAG Scheduler,<br/>Crash Resume, OS Isolation"]

    CALL -->|run_task| ORCH
    ORCH <-->|TaskPlan| PLAN
    ORCH <-->|SubtaskSpec / ExecutionReport| EXEC
    ORCH <-->|Contract / VerificationEvidence / GoalVerification| VER
    ORCH <-->|BudgetCheckResult / PolicyDecision| POL
    ORCH -->|Mutates State| STORE
    ORCH -->|log_event| LOG
    PLAN <-->|Structured JSON| LLM
    EXEC <-->|Structured JSON| LLM
    EXEC -->|execute_tool| TOOLS
    TOOLS <-->|Sandboxed I/O| WS
    WS -->|Read-Only Bytes & SHA-256| VER
    WS -->|Hash Recheck on load/commit| STORE
    STORE <-->|JSON Persistence| STATE
    LOG -->|Append| EVENTS
    ORCH -.->|Phase-II Roadmap| P2
```

#### 2. End-to-End Execution Flowchart
```mermaid
flowchart TD
    S([Start: Orchestrator.run_task]) --> EX{task_state.json exists?}
    EX -->|Yes| ERR1([Raise StateStoreError])
    EX -->|No| INIT[Bind RevenueTaskContract & initialize_task via os.link]
    INIT --> CCHK{acceptance != None AND<br/>source_sha256 != None?}
    CCHK -->|No| FAIL([mark_failed -> BLOCKED + task_failed])
    CCHK -->|Yes| META[Extract verified csv_headers & contract metadata]
    META --> PLAN[Planner.create_plan -> validate_plan -> apply_plan]
    PLAN --> BCHK{BudgetController.check_budget<br/>rounds, tools, runtime OK?}
    BCHK -->|No| BEX([mark_budget_exceeded -> BUDGET_EXCEEDED])
    BCHK -->|Yes| NEXT{Next PENDING subtask?}
    NEXT -->|None & all COMPLETED| FG[_finalize_goal: verify_goal_contract + record_goal_verification]
    NEXT -->|None & incomplete| BLK1([mark_requirement_blocked -> BLOCKED])
    NEXT -->|Found| EXEC[Executor.execute_subtask in fresh context]
    EXEC --> REC[record_execution_report -> UNTRUSTED or BLOCKED]
    REC --> BR2{Tool or runtime budget exceeded?}
    BR2 -->|Yes| BEX
    BR2 -->|No| ISBLK{Status == BLOCKED?}
    ISBLK -->|No| VER[IndependentVerifier.verify_subtask -> record_verification_outcome]
    ISBLK -->|Yes| POL
    VER --> ALLC{All requirements COMPLETED?}
    ALLC -->|Yes| FG
    ALLC -->|No| POL[ReplanningPolicy.evaluate_post_subtask]
    POL -->|PROCEED_NEXT_SUBTASK| BCHK
    POL -->|RETRY_SUBTASK| QRY[queue_for_retry -> PENDING] --> BCHK
    POL -->|REPLAN| RPLN[Planner.replan -> apply_plan preserving COMPLETED IDs] --> BCHK
    POL -->|ABORT_BLOCKED| BLK2([mark_requirement_blocked -> BLOCKED + task_blocked])
    FG -->|Passed & hashes match| DONE([COMPLETED + task_completed])
    FG -->|Failed| BLK3([BLOCKED + task_blocked])
```

#### 3. Planner–Executor–Verifier Sequence Diagram
```mermaid
sequenceDiagram
    actor Caller
    participant Orch as Orchestrator
    participant Ver as IndependentVerifier
    participant Store as TaskStateStore
    participant Plan as Planner
    participant LLM as OllamaClient (qwen2.5:7b)
    participant Exec as Executor
    participant Tools as WorkspaceToolRegistry

    Caller->>Orch: run_task(task_id, user_goal)
    Orch->>Ver: bind_contract(RevenueTaskSpec)
    Ver-->>Orch: RevenueTaskContract (pinned source_sha256)
    Orch->>Store: initialize_task(acceptance_contract)
    Orch->>Ver: input_metadata()
    Orch->>Plan: create_plan(user_goal, files, verified_metadata)
    Plan->>LLM: generate_structured(TaskPlan)
    LLM-->>Plan: JSON TaskPlan
    Plan-->>Orch: Validated TaskPlan (v1)
    Orch->>Store: apply_plan(v1)
    loop While overall_status == IN_PROGRESS
        Orch->>Exec: execute_subtask(subtask, verified_facts, limits)
        Exec->>LLM: generate_structured(ExecutorStepDecision)
        LLM-->>Exec: call_tool / finish_subtask / report_blocker
        Exec->>Tools: execute_tool(name, args)
        Tools-->>Exec: Tool result JSON
        Exec-->>Orch: ExecutionReport (claimed_success=UNTRUSTED)
        Orch->>Store: record_execution_report -> status=UNTRUSTED
        Orch->>Ver: verify_subtask(subtask)
        Ver-->>Orch: VerificationEvidence (passed=True/False)
        Orch->>Store: record_verification_outcome
        alt Verification Failed (attempts <= max_retries)
            Orch->>Store: queue_for_retry -> PENDING
        else Repeated Failure / Blocker (replan_count < max_replans)
            Orch->>Plan: replan(state_snapshot, trigger_reason)
            Plan->>LLM: generate_structured(TaskPlan v+1)
            LLM-->>Plan: Revised TaskPlan
            Orch->>Store: apply_plan(v+1, is_replan=True)
        end
    end
    Orch->>Ver: verify_goal_contract(acceptance_contract)
    Ver-->>Orch: GoalVerification (source/output SHA-256 + Decimal exact check)
    Orch->>Store: record_goal_verification -> COMPLETED or BLOCKED
    Orch-->>Caller: Final TaskState
```

#### 4. Verification and Selective Replanning Decision Flowchart
```mermaid
flowchart TD
    V0[Subtask ExecutionReport Recorded] --> V1{Executor reported blocker?}
    V1 -->|Yes: status=BLOCKED| R0{replan_count < max_replans?}
    V1 -->|No: status=UNTRUSTED| V2[Run IndependentVerifier.verify_subtask]
    V2 --> V3[Evaluate explicit VerificationRules<br/>+ implicit revenue semantic checks]
    V3 --> V4{All deterministic checks passed?}
    V4 -->|Yes| C1[Status -> COMPLETED; hash checked artifacts]
    C1 --> C2{All requirements COMPLETED?}
    C2 -->|Yes| G1[Run verify_goal_contract]
    G1 --> G2{Original contract passed<br/>& commit hashes intact?}
    G2 -->|Yes| FIN([Overall: COMPLETED])
    G2 -->|No| GFAIL([Overall: BLOCKED])
    C2 -->|No| C3{verified_facts.requires_replan == True<br/>AND replan_count < max_replans?}
    C3 -->|Yes| RP[Action: REPLAN]
    C3 -->|No| NX([Action: PROCEED_NEXT_SUBTASK])
    V4 -->|No| F1[Status stays UNTRUSTED; attach failure evidence]
    F1 --> F2{attempts <= max_retries_per_subtask?}
    F2 -->|Yes| RT([Action: RETRY_SUBTASK -> queue_for_retry])
    F2 -->|No| R0
    R0 -->|Yes| RP[Action: REPLAN -> Planner.replan -> apply_plan<br/>Preserve COMPLETED subtask_ids; replace incomplete]
    R0 -->|No| AB([Action: ABORT_BLOCKED -> Overall: BLOCKED])
```

#### 5. Task-State & Requirement Lifecycle Diagram
```mermaid
stateDiagram-v2
    state "TaskOverallStatus" as TOS {
        [*] --> INITIALIZED : initialize_task()
        INITIALIZED --> IN_PROGRESS : apply_plan()
        INITIALIZED --> BLOCKED : missing contract/source (mark_failed)
        IN_PROGRESS --> COMPLETED : record_goal_verification(passed=True)
        IN_PROGRESS --> BLOCKED : ABORT_BLOCKED / goal failed / exception
        IN_PROGRESS --> BUDGET_EXCEEDED : rounds / tools / runtime exceeded
        COMPLETED --> IN_PROGRESS : load() detects file hash tampering
    }
    state "RequirementStatus" as RS {
        [*] --> PENDING : apply_plan()
        PENDING --> UNTRUSTED : record_execution_report(no blocker)
        PENDING --> BLOCKED : record_execution_report(blocker_reason)
        UNTRUSTED --> COMPLETED : record_verification_outcome(passed=True)
        UNTRUSTED --> PENDING : queue_for_retry()
        UNTRUSTED --> BLOCKED : mark_requirement_blocked()
        COMPLETED --> UNTRUSTED : load() detects artifact SHA-256 mismatch
    }
```

#### 6. Module Integration Diagram
```mermaid
flowchart LR
    subgraph M1["Planning & Execution Components"]
        LLM["llm_client.py<br/>OllamaClient"]
        PLAN["planner.py<br/>Planner"]
        EXEC["executor.py<br/>Executor"]
        TOOLS["tools.py<br/>WorkspaceToolRegistry"]
    end
    subgraph CTRL["Central Coordination & Audit"]
        ORCH["orchestrator.py<br/>Orchestrator"]
        SCH["schemas.py<br/>Shared Pydantic Contracts"]
        LOG["logger.py<br/>EventLogger"]
    end
    subgraph M2["Student Assigned Module:<br/>Independent Verification & Selective Replanning"]
        VER["verifier.py<br/>IndependentVerifier"]
        POL["policy.py<br/>ReplanningPolicy + BudgetController"]
        STORE["state_store.py<br/>TaskStateStore (Contract & Preservation)"]
    end
    ORCH <--> PLAN
    ORCH <--> EXEC
    PLAN --> LLM
    EXEC --> LLM
    EXEC --> TOOLS
    ORCH <--> VER
    ORCH <--> POL
    ORCH <--> STORE
    ORCH --> LOG
    PLAN -.-> SCH
    EXEC -.-> SCH
    VER -.-> SCH
    POL -.-> SCH
    STORE -.-> SCH
    ORCH -.-> SCH
```

#### 7. Level-0 and Level-1 Data Flow Diagrams

**Level-0 Context DFD:**
```mermaid
flowchart LR
    EXT_U["External Entity:<br/>User / Application Caller"]
    EXT_L["External Entity:<br/>Local Ollama Daemon<br/>(qwen2.5:7b)"]
    P0(("0.0<br/>AAFLHT<br/>Agent Orchestration<br/>& Verification System"))
    EXT_U -->|"user_goal, task_id,<br/>RevenueTaskSpec, input CSV"| P0
    P0 -->|"TaskState, verified JSON report,<br/>audit logs, terminal status"| EXT_U
    P0 -->|"System/User Prompts +<br/>Pydantic JSON Schema"| EXT_L
    EXT_L -->|"Structured JSON:<br/>TaskPlan / ExecutorStepDecision"| P0
```

**Level-1 DFD:**
```mermaid
flowchart TB
    U["User / Caller"]
    L["Ollama LLM"]
    P1(("1.0<br/>Bind Contract &<br/>Orchestrate Loop"))
    P2(("2.0<br/>Plan & Validate<br/>Subtasks"))
    P3(("3.0<br/>Execute Subtask &<br/>Sandboxed Tools"))
    P4(("4.0<br/>Independent<br/>Verification & Gate"))
    P5(("5.0<br/>Evaluate Policy<br/>& Budgets"))
    D1[("D1: Workspace Files<br/>(sales.csv, monthly_revenue.json)")]
    D2[("D2: task_state.json")]
    D3[("D3: events.jsonl")]

    U -->|"goal, RevenueTaskSpec"| P1
    P1 -->|"Final TaskState"| U
    P1 <-->|"goal, verified_facts / TaskPlan"| P2
    P2 <-->|"Prompt / JSON Plan"| L
    P1 <-->|"SubtaskSpec, facts / ExecutionReport"| P3
    P3 <-->|"Prompt / StepDecision"| L
    P3 <-->|"Sandboxed Read/Write"| D1
    P1 <-->|"Spec, Subtask / Evidence, GoalVerification"| P4
    D1 -->|"Read-only CSV & Artifact Bytes"| P4
    P1 <-->|"TaskState, elapsed / PolicyDecision"| P5
    P1 <-->|"Atomic Save / Hash-Verified Load"| D2
    D1 -->|"SHA-256 Recheck"| D2
    P1 -->|"Sequenced LogEntry"| D3
```

### Discrepancies Between Reconstructed Architecture and Existing Documentation

1. **`docs/review/rio_internship/README.md:21`** claims `_reference_revenue()` uses `0.01` absolute tolerance. **Actual code (`verifier.py:187-196, 610, 629-631`):** Revenue checks enforce **exact Decimal equality (`!=`)**, NOT `0.01` tolerance (`DECIMAL_TOLERANCE = Decimal("0.01")` is only used in generic `_values_equal()` for `json_field_equals`).
2. **`docs/review/ppt_evidence/05_implementation_evidence/implementation_reference_map.md`** cites inaccurate line ranges (`schemas.py:223-242` vs actual `259-285`; `orchestrator.py:324-370` vs actual `81-99`), nonexistent method names (`_validate_contract_path`, `_should_verify_revenue_semantics`, `_ensure_orchestrator_caller`, `_recheck_artifact_integrity`), and falsely states `record_verification_outcome` promotes `discovered_facts` into `verified_facts` (it does not; only `record_fact()` writes `verified_facts`).
3. **`README.md:201`** links to `artifacts/audit-20261114-current/AUDIT.md`, which is empty (3 bytes).
4. **`README.md:158` & `FINAL_PRE_REVIEW_CHECK.md:21`** still state `81` tests across 7 modules, while the repository now contains **94** tests across 8 modules (`tests/test_final_audit.py` added 13 tests).

---

## 6. Component Implementation Matrix

| Module | Source File | Key Classes / Functions | Inputs | Outputs | Dependencies | Status |
|---|---|---|---|---|---|---|
| Schemas | `src/aaflht/schemas.py` | `TaskState`, `TaskPlan`, `SubtaskSpec`, `VerificationRule`, `ExecutionReport`, `VerificationEvidence`, `RevenueTaskSpec`, `RevenueTaskContract`, `GoalVerification` | Raw dicts / model kwargs | Validated Pydantic v2 objects | `pydantic`, `hashlib`, `pathlib` | **Implemented & Tested** |
| LLM Client | `src/aaflht/llm_client.py` | `LLMClientProtocol`, `OllamaClient`, `extract_json_payload`, `remaining_timeout`, `RUN_DEADLINE` | Prompts, Pydantic `response_model`, temperature | Validated Pydantic instance or `LLMError` | `httpx`, `pydantic` | **Implemented; Proxy Bug on Loopback** |
| Planner | `src/aaflht/planner.py` | `Planner.create_plan`, `replan`, `validate_plan`, `validate_verification_rule`, `is_safe_workspace_relative_path` | `user_goal`, `workspace_files`, `known_facts` / `TaskState` | Validated `TaskPlan` | `llm_client`, `schemas` | **Implemented & Offline-Tested** (live blocked by proxy) |
| Tools | `src/aaflht/tools.py` | `WorkspaceToolRegistry` (7 tools), `resolve_workspace_path`, `compute_sha256`, `compute_csv_monthly_aggregation` | Tool name, raw args dict | Dict payload or `WorkspaceToolError` | `pydantic`, `csv`, `json`, `hashlib` | **Implemented; Float Rounding Mismatch** |
| Executor | `src/aaflht/executor.py` | `Executor.execute_subtask`, `ExecutorStepDecision`, `ExecutorActionType` | `SubtaskSpec`, `known_facts`, `max_tool_calls`, `deadline` | `ExecutionReport` (untrusted) | `llm_client`, `tools`, `schemas` | **Implemented & Offline-Tested** (live blocked by proxy) |
| Verifier | `src/aaflht/verifier.py` | `IndependentVerifier.bind_contract`, `input_metadata`, `verify_subtask`, `verify_goal_contract`, `_reference_revenue`, 7 check handlers | `SubtaskSpec` / `RevenueTaskContract`, workspace files | `VerificationEvidence` / `GoalVerification` | `schemas`, `tools`, `decimal`, `csv` | **Implemented & Tested; Domain/Column Hardcoded** |
| State Store | `src/aaflht/state_store.py` | `TaskStateStore` (`initialize_task`, `apply_plan`, `record_execution_report`, `record_verification_outcome`, `record_goal_verification`, `load`, `mark_failed`) | Domain objects + `caller_role` | Persisted `TaskState` JSON | `schemas`, `tools`, `os` | **Implemented; `mark_failed` Missing Role Check** |
| Policy & Budget | `src/aaflht/policy.py` | `ExecutionBudget`, `BudgetController.check_budget`, `ReplanningPolicy.evaluate_post_subtask` | `TaskState`, `elapsed_seconds`, `RequirementRecord`, `ExecutionReport` | `BudgetCheckResult`, `PolicyDecision` | `schemas`, `pydantic` | **Implemented & Tested** |
| Event Logger | `src/aaflht/logger.py` | `EventLogger.log_event`, `read_events`, `LogEntry` | `event_type`, `payload`, `subtask_id` | Appended JSONL line | `schemas`, `pydantic` | **Implemented; Tool Args Omitted** |
| Orchestrator | `src/aaflht/orchestrator.py` | `Orchestrator.run_task`, `_run_task`, `_finalize_goal` | `task_id`, `user_goal`, `RevenueTaskSpec` | Final `TaskState` | All above modules | **Implemented; Single-Domain (`revenue_v1`), No Resume** |

---

## 7. Planner and LLM Integration Audit

- **Configured LLM:** `DEFAULT_OLLAMA_MODEL = "qwen2.5:7b"` (`src/aaflht/llm_client.py:33`) via `DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"` (`line 35`), with `FALLBACK_LIGHTWEIGHT_MODEL = "qwen2.5:3b"` defined as a constant (`line 34`) but not automatically invoked.
- **Model Availability:** Native PowerShell `Invoke-RestMethod http://localhost:11434/api/tags` confirmed local Ollama is running and `qwen2.5:7b` (`7.6B`, `Q4_K_M`, digest `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`, context length `32768`) is installed locally.
- **Ollama Coupling & Replaceability:** Ollama is optional for offline testing because Planner and Executor depend strictly on `LLMClientProtocol` (`llm_client.py:70-82`), making the backend cleanly replaceable without altering orchestrator logic. Inference is strictly local HTTP (`/api/chat` and `/api/tags`).
- **Structured Output & Parsing:** Sends `"format": response_model.model_json_schema()` and `"temperature": 0.0` (`llm_client.py:184-187`). Validates outer JSON envelope (`lines 217-225`), strips markdown fences or leading/trailing prose via `extract_json_payload()` (`lines 85-103`), parses JSON, and validates via `response_model.model_validate()`. Malformed envelopes/JSON/schemas raise `LLMOutputValidationError` (`test_planner.py`, `test_final_audit.py`).
- **Semantic Plan Validation (`planner.py:129-247`):** Rejects duplicate `subtask_id`s, lexical path traversal (`../`, `/`, `~`, `:`, `.`, null bytes), malformed `expected_value` types, and plans containing only `file_exists` checks without content/structure verification (`CONTENT_VERIFICATION_CHECKS`). Verified by probe `planner_semantic_validation` and `test_planner.py`.
- **Dependencies & Determinism:** `SubtaskSpec` has **no `depends_on` field** — plans are strictly sequential lists. `temperature=0.0` reduces stochasticity, but live LLM generation remains non-deterministic across runs (subtask count/wording can vary).
- **Replanning Evidence & Goal Preservation:** `Planner.replan()` (`planner.py:294-360`) receives completed subtask summaries, incomplete subtask attempts + `last_verification_summary`, and `state_snapshot.verified_facts` (untrusted `facts` and raw `blocker_reason` text are quarantined — verified by `test_r2_09_fact_promotion_requires_evidence_and_blocker_text_quarantined`). The Planner **can** emit a replan that drops original requirements (U02), **but** the immutable `RevenueTaskContract` prevents that dropped obligation from ever producing `overall_status = COMPLETED`.
- **Timeout & Unavailable Service Handling:** `remaining_timeout()` (`llm_client.py:44-51`) bounds each HTTP request timeout by `RUN_DEADLINE` and raises `RuntimeBudgetExceeded` if expired. Connection/404/timeout errors raise `LLMConnectionError` / `LLMModelNotFoundError`, caught by `Orchestrator.run_task()` and recorded as `BLOCKED` + `task_failed` event.
- **Live Inference Result in This Audit:** **BLOCKED by proxy defect.** All 3 `@pytest.mark.live_llm` tests and live `demo_run.py` failed with `LLMConnectionError: Client error '403 Forbidden' for url 'http://localhost:11434/api/tags'` (or `/api/chat`) because `HTTP_PROXY`/`HTTPS_PROXY` are set in the shell and `httpx.Client` defaults to `trust_env=True`. Offline/mocked tests (`91/91`) do **NOT** prove live inference; live inference requires fixing `trust_env` for loopback URLs or configuring `NO_PROXY=localhost,127.0.0.1` and re-running.

### AI vs. Deterministic Component Classification

| Technology | Used in AAFLHT? | Exact Evidence |
|---|---|---|
| Pretrained model inference | **Yes** | Local `OllamaClient` calling pretrained `qwen2.5:7b` (`llm_client.py:164-241`) |
| Prompt engineering & structured output | **Yes** | `PLANNER_SYSTEM_PROMPT` (`planner.py:60-126`), `_build_executor_system_prompt` (`executor.py:92-111`), Ollama JSON schema `format` |
| Deterministic Python engineering | **Yes (Core)** | `IndependentVerifier`, `WorkspaceToolRegistry`, `TaskStateStore`, `BudgetController`, `ReplanningPolicy`, `EventLogger`, `Orchestrator` |
| Fine-tuning / Model training | **No** | Zero training scripts, datasets, weights, or LoRA configs |
| Retrieval-Augmented Generation (RAG) | **No** | No embeddings, vector store, or retrieval pipeline |
| Reinforcement Learning (RL) | **No** | No reward model, policy gradient, or RL loop |

---

## 8. Executor and Tool Execution Audit

- **Architecture Classification:** **Hybrid LLM-driven action selector + deterministic tool runner.** The LLM decides `ExecutorStepDecision` (`call_tool`, `finish_subtask`, or `report_blocker`) at each step (`executor.py:45-90`), while all file I/O and CSV aggregation run via 7 deterministic Python handlers in `WorkspaceToolRegistry` (`tools.py:250-258`).
- **Fresh Context & Isolation:** `Executor` holds references ONLY to `llm_client` and `tool_registry` (`executor.py:118-133`), never `TaskStateStore` or `IndependentVerifier`. Each `execute_subtask()` starts with a clean `step_history` and receives only the current `SubtaskSpec`, `state.verified_facts`, and current workspace listing.
- **Tool Allowlist (7 Tools):** `list_workspace_files`, `inspect_csv_file`, `aggregate_csv_by_month`, `read_text_file`, `write_text_file`, `write_json_file`, `compute_file_sha256`. No shell (`subprocess`), `os.system`, `eval`, or `exec` tool exists.
- **Sandboxing & Validation:** Every tool validates arguments via strict Pydantic v2 models (`extra="forbid"`, `tools.py:58-112`) and resolves paths via `resolve_workspace_path()` (`tools.py:120-157`), blocking `../`, absolute paths, drive letters, `~`, `.`, null bytes, and symlink escapes via `Path.resolve().is_relative_to()`.
- **False-Success Claim Handling:** An Executor CAN return `claimed_success=True` without creating any file or after writing fabricated numbers (`99999.0`), **and** `TaskStateStore.record_execution_report()` unconditionally sets `status = UNTRUSTED` (`state_store.py:329`), never `COMPLETED`.

### Executor & Tool Controlled Behavior Matrix

| Scenario | Observed Behavior | Evidence |
|---|---|---|
| Missing input file | `WorkspaceToolError` caught in `executor.py:264`, recorded as `succeeded=False` in `ToolCallRecord` & fed back to LLM | `tools.py:183,331,377`, `executor.py:264-266` |
| Invalid tool arguments | `ToolArgumentValidationError` raised by Pydantic `model_validate`, caught as `succeeded=False` | `test_tool_registry_rejects_unpermitted_tools_and_invalid_arguments` (PASS) |
| Unsupported tool (`run_arbitrary_shell`, `exec_python`) | `UnknownToolError` raised immediately | `test_tool_registry_rejects_unpermitted_tools_and_invalid_arguments` (PASS) |
| Invalid / traversal output path (`../`, `C:\...`, `/etc/...`) | `WorkspaceSecurityError` raised by `resolve_workspace_path()` | `test_workspace_boundary_blocks_path_traversal_and_absolute_paths` (PASS) |
| Incorrect output generation (`99999.0`) | Tool writes JSON; Executor claims success; StateStore sets `UNTRUSTED`; Verifier rejects | Offline Demo 2 & `test_orchestrator_controlled_failure_triggers_retry_and_recovers` (PASS) |
| Unexpected exception (`OSError`, `RuntimeError`) | Propagates to `Orchestrator.run_task()`, caught at `orchestrator.py:133`, persisted as `BLOCKED` + `task_failed` | `test_boundary_failure_never_emits_completion`, `test_r2_08` (PASS) |
| Step / Tool / Runtime budget exhaustion | Stops before exceeding `max_steps_per_subtask`, `max_tool_calls`, or `deadline`; sets `budget_exceeded_reason` | `test_executor_exhausts_step_budget_safely`, `test_executor_tool_budget_stops_before_second_write` (PASS) |
| Overwriting input `sales.csv` | **Allowed by `write_text_file`** (no read-only lock on inputs), **caught & rejected** by `IndependentVerifier` SHA-256 pinning | Probe `input_overwrite_protection` (`blocked_at_tool=False`, `verifier_rejected=True`) |

---

## 9. Independent Verification Deep Audit (Student Module — Part 1)

### 9.1 Verification Independence

- **Logical Independence:** **YES.** `IndependentVerifier` (`src/aaflht/verifier.py`) has zero LLM calls, zero references to `Executor` or `Planner`, and uses its own `Decimal`-based `_reference_revenue()` (`lines 502-528`) rather than calling `tools.compute_csv_monthly_aggregation()`.
- **Artifact vs. Claim Inspection:** Inspects physical files on disk directly; never accepts `ExecutionReport.claimed_success` as input.
- **Deterministic Pass/Fail:** **YES** — 100% deterministic Python checks.
- **Read-Only Workspace Guarantee:** `IndependentVerifier` only calls `.open("r")`, `.open("rb")`, `.read_text()`, `.read_bytes()`, `.stat()`, `.rglob()`. Zero write calls exist anywhere in `verifier.py`.
- **Bypass Prevention & Enforcement:** Within `Orchestrator`, the Executor cannot bypass verification (`orchestrator.py:292-312, 81-99`), and `TaskState` Pydantic validators (`schemas.py:218-243, 332-360`) enforce passing `VerificationEvidence` and `GoalVerification` before any `COMPLETED` state can even serialize. *(Caveat: logical same-process independence, not OS process isolation.)*

### 9.2 Implemented Verification Operations Matrix

| Check / Gate | Implementation Location | Input | Pass Condition | Failure Condition | Test Evidence |
|---|---|---|---|---|---|
| `file_exists` | `verifier.py:381-399` | `target_path` | Resolved file exists inside workspace and `is_file()` | Missing, directory, or path escape | `test_independent_verifier_all_seven_check_types` |
| `file_contains` | `verifier.py:401-425` | `target_path`, `expected_value: str` | UTF-8 file contains exact substring | Missing file or substring absent | `test_independent_verifier_all_seven_check_types` |
| `json_valid` | `verifier.py:427-455` | `target_path` | `json.loads()` succeeds | Missing file or `JSONDecodeError` | `test_independent_verifier_all_seven_check_types` |
| `json_has_keys` (+ revenue check) | `verifier.py:530-667` | `target_path`, `expected_value: list[str]` | Dict contains all keys; if `total_revenue`/`monthly_breakdown` checked, exact `Decimal` match against unambiguous pinned source CSV | Missing key, missing/ambiguous/mutated source CSV, or any exact `Decimal` discrepancy (even `0.01`) | `test_verifier_detects_incorrect_numerical_values_against_source_csv`, `test_revenue_rejects_one_cent_error`, `test_r2_03`, `test_r2_04` |
| `json_field_equals` | `verifier.py:669-728` | `target_path`, `{"field": str, "value": Any}` | Nested dot-path exists and `_values_equal()` matches (`Decimal("0.01")` abs tol for numbers; strict bool) | Missing field, type/bool mismatch, or diff > `0.01` | `test_independent_verifier_all_seven_check_types` |
| `file_unchanged` | `verifier.py:730-757` | `target_path`, expected SHA-256 hex | Live `compute_sha256(target)` equals expected digest | Missing file or hash mismatch | `test_independent_verifier_all_seven_check_types` |
| `command_output_contains` | `verifier.py:759-830` | Safe allowlisted query (`list_files`, `line_count:<p>`, `csv_headers:<p>`, `json_keys:<p>`) | Diagnostic string contains expected substring (no OS shell spawned) | Unlisted command, path escape, or substring absent | `test_independent_verifier_all_seven_check_types` |
| Implicit revenue check | `verifier.py:235-309` | Any non-source target in revenue/CSV context | Auto-injects `json_has_keys(["total_revenue", "monthly_breakdown"])` | Empty `{}` or wrong numbers even under `json_valid` or `.txt` extension | `test_r2_01`, `test_r2_02`, `test_json_valid_cannot_bypass_revenue_check` |
| Goal-level contract gate | `verifier.py:148-208` | `RevenueTaskContract` | Workspace match, pinned source SHA-256 match, unambiguous JSON (no duplicate keys, no NaN/Inf), required keys, `source_csv` resolves to bound source, exact Decimal total & months, pre/post byte hash stability | Any violation -> `GoalVerification(passed=False)` -> `overall_status = BLOCKED` | `test_goal_contract.py` (18/18 PASS), `test_final_audit.py` |

*(Not implemented: general JSON Schema (`jsonschema`) validation, arbitrary cross-artifact consistency beyond `sales.csv -> report`, or general domain verifiers beyond `revenue_v1`.)*

### 9.3 Acceptance Contract Analysis

- **Established before execution:** **YES** — `verifier.bind_contract(self.acceptance)` runs before `planner.create_plan()` (`orchestrator.py:168, 187`).
- **Genuinely immutable:** **YES (application-level)** — `RevenueTaskContract` is Pydantic `frozen=True`, AND `TaskStateStore._save()` (`state_store.py:130-133`) reloads previous disk state and raises `StateStoreError` if `validated.acceptance_contract != previous.acceptance_contract`.
- **Survives retries and replanning:** **YES** — verified in `test_u02_replan_cannot_drop_report_obligation` (`test_goal_contract.py:158-170`).
- **Subtask pass vs. goal incomplete:** **YES** — U01 proves `subtask_1` can be `COMPLETED` while `overall_status` terminates `BLOCKED` with `goal_verification.verification.passed == False`.
- **Missing / unsupported contract:** `acceptance=None` or missing `source_csv` (`source_sha256 is None`) explicitly blocks before planning (`test_no_contract_is_explicitly_blocked`).

### 9.4 Verification Challenge Tests & Risk Boundaries

| Challenge Scenario | Expected Behavior | Observed Behavior | Verdict | Evidence |
|---|---|---|---|---|
| Missing output artifact | Reject (`BLOCKED`) | Rejected; `goal_verification.passed=False` | **PASS** | `test_u01_initial_source_only_plan_cannot_complete`, `test_final_contract_rejects_bad_files[missing]` |
| Empty output artifact (`{}`) | Reject | Rejected by R2-01 implicit revenue check & goal gate | **PASS** | `test_r2_01_empty_json_object_and_stale_report_rejected` |
| Incorrect numeric result (`99999.0` or `0.01` off) | Reject | Rejected with exact `Decimal` comparison | **PASS** | Demo 2, `test_revenue_rejects_one_cent_error`, `test_r2_03` |
| Malformed JSON (`{broken`) | Reject | Rejected (`JSONDecodeError`) | **PASS** | `test_final_contract_rejects_bad_files[malformed]` |
| Missing JSON field / month | Reject | Rejected | **PASS** | `test_goal_rejects_uncovered_artifact_variants[missing_month]` |
| Extra month / wrong path | Reject | Rejected | **PASS** | `test_goal_rejects_uncovered_artifact_variants[extra_month/wrong_path]` |
| Wrong data type (`bool` total, `null` source, duplicate JSON keys) | Reject | Rejected (`_to_decimal` rejects `bool`; `unique_object` rejects duplicates) | **PASS** | `test_final_contract_rejects_bad_files[bool_total/null_identity/duplicate_json]` |
| Modified previously verified artifact | Invalidate on `load()` | `verified=False`, requirement -> `UNTRUSTED`, task -> `IN_PROGRESS`, `goal_verification=None` | **PASS** | `test_post_completion_mutation_invalidates_contract`, `test_r2_06_and_r2_07` |
| False executor success claim | Stay `UNTRUSTED`, reject | Recorded `UNTRUSTED`, rejected by verifier | **PASS** | Demo 2, `test_executor_claim_is_marked_untrusted_never_completed` |
| Weakened replan dropping report (U02) | Reject final goal | `replan_count=1`, `subtask_1` preserved, final `BLOCKED` | **PASS** | `test_u02_replan_cannot_drop_report_obligation` |
| Unsupported check type (`llm_self_grade`) | Reject at schema validation | Raises `LLMOutputValidationError` | **PASS** | `test_ollama_client_rejects_unsupported_verification_check_type` |
| **Sub-cent CSV precision (`0.004 * 3`)** | Official tool output should pass | **FALSE REJECTION:** tool outputs `0.0`, verifier expects `0.012` | **FINDING (P2)** | Probe `precision_mismatch_float_vs_decimal` |
| **Custom CSV columns (`tx_date`, `amount`)** | Consistent between tool & verifier | **FALSE REJECTION:** tool succeeds (`100.0`), verifier fails (`Expected date and revenue columns`) | **FINDING (P2)** | Probe `custom_csv_columns_verifier_support` |

- **False Acceptance Risks:** Low within `revenue_v1`; note that optional fields like `row_count` are NOT checked by `verify_goal_contract()`, and a pre-existing valid `monthly_revenue.json` matching the pinned `sales.csv` can satisfy the contract without fresh execution (explicitly documented in `GOAL_CONTRACT_REMEDIATION.md:101-103`).
- **False Rejection Risks:** Confirmed on sub-cent CSV precision (`tools.py` float rounding vs `verifier.py` exact Decimal), custom CSV column names, non-revenue JSON files inside workspaces that happen to contain a `.csv` file (`verifier.py:236, 292`), and multi-CSV workspaces during subtask verification (`verifier.py:491`, since `orchestrator.py:293` does not pass `source_csv_for_numerical_check`).
- **Boundaries of Deterministic Verification:** Cannot verify open-ended natural-language summaries, visual/UI quality, creative writing, or arbitrary multi-domain workflows without explicit domain-specific contracts and verifiers.

---

## 10. Selective Replanning Deep Audit (Student Module — Part 2)

### Verified Decision Table (`src/aaflht/policy.py:123-211`, `orchestrator.py:315-378`)

| Trigger Condition | Policy Decision | State Transition | Implementation Ref | Test / Probe Evidence |
|---|---|---|---|---|
| `status == COMPLETED` and not `requires_replan` | `PROCEED_NEXT_SUBTASK` | Continue loop to next `PENDING` subtask | `policy.py:170-173`, `orchestrator.py:325-326` | `test_orchestrator_end_to_end_success_and_jsonl_logging` |
| `status == COMPLETED` and `verified_facts["requires_replan"] is True` and `replan_count < max_replans` | `REPLAN` | `planner.replan()` -> `apply_plan(is_replan=True)` (`replan_count += 1`) | `policy.py:157-169`, `orchestrator.py:341-360` | Code-verified *(untested positive path; note flag is never cleared!)* |
| `status == UNTRUSTED` and `attempts <= max_retries_per_subtask` | `RETRY_SUBTASK` | `queue_for_retry()` -> `PENDING` (preserves `attempts` & failure feedback) | `policy.py:184-191`, `orchestrator.py:328-339` | Demo 2, `test_orchestrator_controlled_failure_triggers_retry_and_recovers` |
| `status == UNTRUSTED` and `attempts > max_retries_per_subtask` and `replan_count < max_replans` | `REPLAN` | `planner.replan()` -> `apply_plan(is_replan=True)` preserving `COMPLETED` IDs | `policy.py:194-202`, `orchestrator.py:341-360` | `test_orchestrator_selective_replanning_preserves_verified_subtasks` |
| `status == BLOCKED` and `replan_count < max_replans` | `REPLAN` | `planner.replan()` -> `apply_plan(is_replan=True)` | `policy.py:136-145` | Code-verified |
| `status in {UNTRUSTED, BLOCKED}` and `replan_count >= max_replans` | `ABORT_BLOCKED` | `mark_requirement_blocked(..., mark_task_blocked=True)` -> `overall_status = BLOCKED` | `policy.py:146-152, 204-211`, `orchestrator.py:362-378` | Probe `demo4_unrecoverable_safe_termination` |

### Selective Replanning Capabilities vs. Limitations (Honest Assessment)

What **IS genuinely selective** today (`state_store.py:242-265`):
- Retry (`RETRY_SUBTASK`) and Replan (`REPLAN`) are strictly distinct operations driven by deterministic policy (`ReplanningPolicy`), while the replacement plan itself is generated by the LLM (`Planner.replan()`).
- On `apply_plan(is_replan=True)`, `TaskStateStore` first copies every existing `RequirementStatus.COMPLETED` record into `updated_requirements`, then inserts only non-completed subtasks from the replacement plan (skipping any incoming `subtask_id` already `COMPLETED`). Thus verified `subtask_1` keeps `attempts=1` and is NOT re-executed (`test_orchestrator_selective_replanning_preserves_verified_subtasks`).
- Because `apply_plan()` calls `_require_loaded_state()` -> `load()`, any verified artifact modified on disk before replanning is automatically demoted from `COMPLETED` to `UNTRUSTED` (`state_store.py:164-176`) before preservation runs!
- Bounded by `max_retries_per_subtask` (default `1`), `max_replans` (default `2`), `max_rounds` (default `10`), and `max_runtime_seconds` (default `300.0`), preventing infinite loops.
- Malformed replacement plans raise `LLMOutputValidationError` / `PlanValidationError`, caught by `Orchestrator.run_task()` -> safely terminates `BLOCKED` + `task_failed`.

What is **PARTIALLY IMPLEMENTED / MISSING** in Selective Replanning:
1. **No Task Dependency Graph (`depends_on`):** `SubtaskSpec` (`schemas.py:173-182`) has no dependency edges. Downstream dependent subtasks cannot be automatically identified or invalidated when an upstream artifact changes.
2. **ID-Only Deduplication (Probe-Confirmed):** Probe `replan_renamed_completed_subtask_dedup` proved that if the Planner renames a completed subtask (`subtask_1` -> `subtask_1_renamed`), `apply_plan` preserves `subtask_1` AND schedules + re-executes `subtask_1_renamed`.
3. **Unclear Flag Lifecycle (`requires_replan`):** If `verified_facts["requires_replan"] = True` is ever set, nothing in `Orchestrator` or `TaskStateStore` clears it after `REPLAN`, risking redundant replans on subsequent completed subtasks until `max_replans` is exhausted.
4. **No Automatic Replan on Final Goal-Contract Failure:** When U01/U02 fails `_finalize_goal()`, the task terminates immediately as `BLOCKED` rather than triggering a targeted contract-repair replan (explicitly documented as intentional in `GOAL_CONTRACT_REMEDIATION.md:126-127`).

---

## 11. Task State, Memory and Persistence Assessment

- **Format & Schema:** Indented UTF-8 JSON (`task_state.json`), strictly validated by `TaskState` (`schemas.py:305-360`, `extra="forbid"`). Stores `task_id`, `user_goal`, `acceptance_contract`, `goal_verification`, `overall_status`, `plan_version`, `replan_count`, `total_rounds`, `total_tool_calls`, `requirements`, `artifacts`, `verified_facts`, `facts`, timestamps.
- **Atomicity & Initialization Safety (`state_store.py:123-155`):** Writes to a UUID `.tmp` file first. On initial creation (`_initializing=True`), publishes via NTFS exclusive hard link `os.link(temp_path, state_file_path)` (cannot overwrite a concurrent winner — verified by `test_initialization_cannot_replace_a_concurrent_winner`). Subsequent updates use atomic `temp_path.replace(state_file_path)`. No `fsync` or cross-process file lock is used.
- **Corrupted State Handling:** Truncated/corrupt JSON raises Pydantic `ValidationError` on `load()` without overwriting bytes (`test_corrupt_state_fails_closed`).
- **Single-Writer Authority Audit:** Cooperative `caller_role="orchestrator"` check in `_assert_orchestrator_authority()` (`state_store.py:98-104`). **DEFECT FOUND:** `mark_failed(self, reason: str)` (`state_store.py:538-543`) omits `caller_role` and does NOT call `_assert_orchestrator_authority()` (verified by probe `state_store_mark_failed_authority`). Also, default `caller_role="orchestrator"` on all other methods means enforcement is cooperative rather than capability-enforced.

### Memory & Recovery Capability Distinction

| Capability | Status | Evidence |
|---|---|---|
| In-memory execution state | **Implemented** | `TaskStateStore._state` + fresh `step_history` in `Executor` |
| Persisted structured task state (`task_state.json`) | **Implemented** | Written on every transition via `TaskStateStore._save()` |
| LLM conversational context | **Deliberately ephemeral** | Stateless per call in `Planner`; fresh per subtask in `Executor` |
| Long-term cross-task agent memory | **Missing** | Each run creates an isolated `task_state.json`; no cross-task memory |
| Checkpointing (state snapshots on disk) | **Partially implemented** | Latest state persisted after each step, but no outbox/intent journal before tool side effects |
| Crash recovery / Full execution resumption | **NOT IMPLEMENTED** | `Orchestrator.run_task()` (`orchestrator.py:123-124`) explicitly raises `StateStoreError` if `task_state.json` exists; no `resume_task()` method exists |

---

## 12. Budget Controller and Termination Assessment

| Limit | Configurable? | Default | Enforced? | Implementation Ref | Test Evidence |
|---|---|---|---|---|---|
| Maximum execution rounds | Yes (`ExecutionBudget.max_rounds`) | `10` | **Enforced** | `policy.py:74-81`, `orchestrator.py:209` | `test_orchestrator_terminates_when_budget_exceeded` |
| Maximum tool calls | Yes (`max_tool_calls`) | `25` | **Enforced** (agent-selected tools only; excludes auto `list_workspace_files`) | `policy.py:82-92`, `executor.py:244-245`, `orchestrator.py:263` | `test_orchestrator_enforces_tool_limit`, `test_r2_10` (`max_tool_calls=0`) |
| Maximum retries per subtask | Yes (`max_retries_per_subtask`) | `1` | **Enforced** | `policy.py:184` | Demo 2, `test_orchestrator_selective_replanning_preserves_verified_subtasks` |
| Maximum replans | Yes (`max_replans`) | `2` | **Enforced** | `policy.py:133, 138, 194` | Probe `demo4_unrecoverable_safe_termination` |
| Maximum steps per subtask | Yes (`Executor.max_steps_per_subtask`) | `5` | **Enforced** | `executor.py:166` | `test_executor_exhausts_step_budget_safely` |
| Wall-clock runtime limit | Yes (`max_runtime_seconds`) | `300.0s` | **Cooperatively enforced** (bounded HTTP timeouts + loop checks; not preemptive OS kill) | `llm_client.py:44-51`, `orchestrator.py:126, 208, 285, 294` | `test_expired_deadline_stops_model_request`, `test_request_timeout_cannot_exceed_remaining_budget` |
| LLM request count limit | **Missing** | — | Not implemented | — | — |
| Token budget | **Missing** | — | Not implemented | — | — |
| Memory / CPU / Disk quota | **Missing** | — | Not implemented (except 1 MB `MAX_READ_BYTES` in `_read_text_file` only) | `tools.py:50, 379` | — |

- **Terminal States (`TaskOverallStatus`, `schemas.py:50-58`):** `COMPLETED`, `BLOCKED`, `BUDGET_EXCEEDED` (non-terminal: `INITIALIZED`, `IN_PROGRESS`). Budget exhaustion transitions strictly to `BUDGET_EXCEEDED` and can never produce `COMPLETED`.

---

## 13. Logging, Traceability and Security Assessment

### Logging & Traceability (`src/aaflht/logger.py`, `orchestrator.py`)

- **Recorded Events:** `task_initialized` (includes `user_goal` and `acceptance_contract`), `plan_created`, `subtask_started`, `execution_reported`, `verification_completed`, `policy_decision`, `subtask_queued_for_retry`, `replan_applied`, `goal_verification_completed`, `task_completed`, `task_blocked`, `budget_exceeded`, `task_failed`.
- **JSONL Validity:** Strictly sequenced (`seq = 1..N`), UTC-timestamped, Pydantic `LogEntry`-validated lines verified by `scripts/validate_demos.py` and `scripts/validate_outputs.py`.
- **Traceability Gap (Confirmed by Probe `retry_attempt1_tool_call_traceability`):** `execution_reported` in `events.jsonl` logs only `tool_calls_count` (`orchestrator.py:277`), NOT individual tool names, arguments, or outputs. Meanwhile `task_state.json` stores only `last_execution_report`, which is overwritten on retry. Consequently, **after Attempt 2 succeeds, Attempt 1's `write_json_file` call (`99999.0`) is completely lost from both `events.jsonl` and `task_state.json`**!

### Non-Destructive Security Review

| Risk Area | Severity | Affected Component | Current Posture & Evidence | Recommendation |
|---|---|---|---|---|
| Workspace path traversal / symlink escape | Mitigated | `planner.py:129`, `tools.py:120`, `verifier.py:348` | Defense-in-depth lexical + `Path.resolve().is_relative_to()` checks verified by tests | Retain; add symlink test in CI |
| Arbitrary command / code execution | Mitigated | `tools.py:250`, `verifier.py:759` | No shell, `subprocess`, `eval`, or `exec`; `command_output_contains` allowlists 4 Python-native diagnostics | Retain strict allowlist |
| Prompt injection via input files | **P2 (Medium)** | `planner.py`, `executor.py`, `tools.py` | CSV/text contents read by `inspect_csv_file`/`read_text_file` enter Executor's `step_history` unescaped; mitigated from falsely completing tasks by immutable contract + deterministic verifier, but could trigger wasted tool calls or overwrite workspace files | Separate data delimiters; make pinned inputs read-only |
| Mutable input files in sandbox | **P2 (Medium)** | `tools.py:386-401` | `write_text_file`/`write_json_file` can overwrite `sales.csv` (verified by probe `input_overwrite_protection`); verifier detects tampering and blocks, causing avoidable DoS/failure | Protect pinned contract `source_csv` against tool writes |
| State authority gap (`mark_failed`) | **P2 (Medium)** | `state_store.py:538` | `mark_failed()` lacks `caller_role` check; all other methods use default `"orchestrator"` | Add `caller_role` check to `mark_failed()`; remove default in Phase II |
| Unbounded file sizes in CSV/verifier reads | **P3 (Low)** | `tools.py:328-373`, `verifier.py` | `MAX_READ_BYTES` (1 MB) enforced only in `_read_text_file`, not `_inspect_csv_file`, `aggregate_csv_by_month`, or `verifier.py` | Apply consistent file-size cap across all file readers |
| Loopback HTTP proxy leakage | **P1 (High)** | `llm_client.py:128, 191` | `httpx.Client` routes `localhost:11434` through `HTTP_PROXY`, leaking local prompt traffic to proxy and breaking local Ollama with `403 Forbidden` | Set `trust_env=False` for loopback base URLs (with user approval) |
| Sensitive info leakage | Low | Repo scan | No hardcoded API keys or `.env` secrets found in repository | Keep `.gitignore` excluding `.env` once Git is initialized |

---

## 14. Automated Test Results

### Exact Commands & Environment (4 December 2026)

- **Environment:** Windows (win32), Python `3.12.10`, pytest `9.1.1`, Pydantic `2.13.5`, httpx `0.28.1`
- **Auto-loaded `pyproject.toml` config:** `pythonpath = ["src", "audit-round2"]`, `addopts = "-v -p fixture_round2 -p no:cacheprovider"`
- **Code Coverage:** **Not measured** (`coverage` / `pytest-cov` not installed; none installed per Rule 6).

| Suite Run | Exact Command | Collected | Selected | Passed | Failed | Skipped | Duration | Evidence Log |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Offline Suite | `python -B -m pytest -m "not live_llm" -v --tb=short` | 94 | 91 | **91** | **0** | 0 (3 deselected) | `4.89s` | `artifacts/audit-see-20261204/pytest_offline.txt` |
| Live LLM Suite | `python -B -m pytest -m "live_llm" -v --tb=short` | 94 | 3 | **0** | **3** | 0 (91 deselected) | `0.39s` | `artifacts/audit-see-20261204/pytest_live_llm.txt` |
| **Combined Total** | — | **94** | **94** | **91** | **3** | **0** | **`5.28s`** | — |

### Test Breakdown by Module & Category

| Test File | Total | Offline | Live LLM | Primary Categories Covered |
|---|---:|---:|---:|---|
| `tests/test_planner.py` | 9 | 8 | 1 | Unit, Negative, Security (path traversal), Mocked LLM, 1 Live LLM |
| `tests/test_state_store.py` | 8 | 8 | 0 | Unit, Negative, Authority, Invariants, Replan preservation |
| `tests/test_execution_and_verification.py` | 8 | 7 | 1 | Unit, Security (sandbox/allowlist), Verifier 7 checks, Numerical check, 1 Live LLM |
| `tests/test_orchestrator.py` | 5 | 4 | 1 | Integration, E2E scripted, Retry, Selective Replanning, Budget, 1 Live LLM |
| `tests/test_audit_regressions.py` | 23 | 23 | 0 | Regression, Negative, Edge-case, Security, Concurrency, Budgets (R1 & R2-01..10) |
| `tests/test_deep_audit.py` | 10 | 10 | 0 | Edge-case, Concurrency (`os.link`), Exact 1-cent error, Duplicate CSV headers |
| `tests/test_goal_contract.py` | 18 | 18 | 0 | Functional, Negative, Contract immutability, U01/U02, Post-completion mutation |
| `tests/test_final_audit.py` | 13 | 13 | 0 | Negative, Malformed API envelopes, Validator script tamper tests, Boundary crashes |
| **Total** | **94** | **91** | **3** | — |

### Failed Tests Analysis

| Test | Failure | Root Cause | Severity | Recommended Fix |
|---|---|---|---|---|
| `test_planner.py::test_live_ollama_planner_generation` | `LLMConnectionError: 403 Forbidden for url 'http://localhost:11434/api/tags'` | `HTTP_PROXY` is set in shell; `OllamaClient` (`llm_client.py:128`) uses `httpx.Client` with `trust_env=True`, sending loopback traffic to HTTP proxy (`Port 11434 not allowed for HTTP`) | **P1** | Disable `trust_env` in `OllamaClient` when `base_url` host is `localhost`/`127.0.0.1`/`::1` (or configure `NO_PROXY=localhost,127.0.0.1` on host) |
| `test_execution_and_verification.py::test_live_ollama_executor_and_verifier_on_sales_csv` | `LLMConnectionError: 403 Forbidden for url 'http://localhost:11434/api/chat'` | Same root cause (`llm_client.py:191`) | **P1** | Same fix |
| `test_orchestrator.py::test_live_ollama_end_to_end_orchestrator_sales_workflow` | `AssertionError: assert BLOCKED == COMPLETED` | Same root cause — `Orchestrator.run_task()` cleanly caught `LLMConnectionError` and transitioned to `BLOCKED` | **P1** | Same fix |

### Test Quality Critique

- **Strengths:** High signal-to-noise ratio; tests exercise genuine production classes (`Planner`, `Executor`, `IndependentVerifier`, `TaskStateStore`, `Orchestrator`, `WorkspaceToolRegistry`), real disk I/O, real SHA-256 digests, and adversarial edge cases (duplicate JSON keys, boolean totals, race conditions, mid-commit mutation). Very few trivial or mock-only assertions.
- **Comparison vs. Historical 81-Test Claim:** The historical claim of 81 tests is **superseded** — the suite now has **94** tests (+13 in `test_final_audit.py`). All 91 offline tests pass cleanly; the 3 live tests could not pass in this proxy-configured shell without fixing the `httpx` loopback proxy bug.
- **Missing Critical Test Cases:**
  1. Sub-cent CSV precision (`0.004 * 3`) end-to-end tool + verifier compatibility.
  2. Custom `date_column`/`amount_column` end-to-end verification.
  3. `verified_facts["requires_replan"] = True` positive trigger & loop termination test.
  4. `TaskStateStore.mark_failed()` authorization rejection test.
  5. Live Ollama fault-recovery test (currently Demo 2 is scripted in both modes).

---

## 15. End-to-End Demonstration Results

All fresh demonstrations ran in isolated directories under `artifacts/audit-see-20261204/`.

### Independent Ground-Truth Recalculation of `DEMO_SALES_CSV` (`demo_run.py:53-59`)
- `2026-01`: `3000.00 + 2000.50` = **`5000.50`**
- `2026-02`: `4500.25 + 2999.25` = **`7499.50`**
- `2026-03`: `5750.75` = **`5750.75`**
- **Total Revenue (5 rows):** **`18250.75`** (`source_sha256`: `ad7a0ca3329e0678ead267e42929255fc3dc462b73627640a28837d58206a740`)

| Demo | Mode | Execution Path | Final Status | Key Observed Evidence | Runtime | Verdict |
|---|---|---|---|---|---|---|
| **Demo 1: Normal Success** | Offline scripted LLM + real engine | `run_live_demo(..., offline=True)` -> `demo1_offline_success` | `COMPLETED` | 1 round, 1 tool call (`aggregate_csv_by_month`), `total_revenue=18250.75`, output SHA-256 `dcddb1431cbbf...`, `goal_verification_completed` -> `task_completed` (7 events); validated by `validate_demos.py` & `validate_outputs.py` (exit 0) | `0.235s` (both Demo 1 & 2) | **PASS (Offline)** |
| **Demo 2: False-Success Rejection & Retry Recovery** | Scripted fault injection + real engine | `demo2_controlled_recovery` | `COMPLETED` (after rejection & retry) | Attempt 1 wrote `99999.0` with `claimed_success=True` -> recorded `untrusted` -> Verifier FAILED (`2/3` checks; `99999.0 != 18250.75`) -> Policy `retry_subtask` -> Attempt 2 ran `aggregate_csv_by_month` -> `18250.75` PASSED (`3/3`) + Goal Contract PASS (12 events) | Included above | **PASS** |
| **Demo 3: Selective Replanning Recovery** | Scripted LLM + real engine | `tests/test_orchestrator.py::test_orchestrator_selective_replanning_preserves_verified_subtasks` | `COMPLETED` | `subtask_1` completed (attempts=1); `subtask_2` failed twice -> `REPLAN` (`plan_version=2`, `replan_count=1`); `subtask_1` preserved without re-execution (`attempts=1`); `subtask_2_v2` succeeded | `<0.1s` | **PASS (Integration Test)** |
| **Demo 4: Unrecoverable Failure** | Scripted LLM + real engine | Probe `demo4_unrecoverable_safe_termination` (`artifacts/audit-see-20261204/probes/unrecoverable_failure/`) | `BLOCKED` | `subtask_1` completed; `subtask_2` failed 2x -> replan -> `subtask_2_v2` failed 2x -> `ABORT_BLOCKED` (`replan_count=1`, `total_rounds=5`, `subtask_1` preserved `completed`, last event `task_blocked`, zero false completion) | `<0.1s` | **PASS** |
| **Demo 5: Live Ollama Execution** | Live `qwen2.5:7b` via `OllamaClient` | `run_live_demo(..., offline=False)` | **BLOCKED (HTTP 403)** | Failed at Step 0 (`LLMConnectionError: 403 Forbidden for url 'http://localhost:11434/api/tags'`) due to `HTTP_PROXY` + `httpx.Client(trust_env=True)` defect | `<0.5s` | **FAILED / BLOCKED** |

*(Historical note: Previous live runs from 14 November 2026 such as `workspace/demo_runs/run_20261114_132747_703681` exist on disk from a non-proxied shell, but per Rule 12 they are treated as historical artifacts, not current audit passes.)*

---

## 16. Module Integration Assessment

### Academic Module Definition Check

- **Finding:** No formal university document in the repository explicitly defines **"Module 1" vs. "Module 2"** or names team members beyond single author `Sanjeev Kumar (R23EA106)`.
- The closest documented boundary is `docs/review/rio_internship/README.md` and `docs/diagrams/07_rio_internship_module.mmd`, which highlight **Deterministic Verification & Contract-Bound State (`schemas.py`, `verifier.py`, `state_store.py`)** (plus `policy.py` per the audit brief's *"Independent Verification and Selective Replanning"* assignment) inside the unified `src/aaflht/` package. Note line 29 of `07_rio_internship_module.mmd`: `%% RIO is a presentation focus, not a package boundary or proof of authorship.`

### Integration Matrix

| Source Module | Destination Module | Interface | Data Exchanged | Integration Status | Evidence |
|---|---|---|---|---|---|
| `Orchestrator` | `IndependentVerifier` | `bind_contract()`, `input_metadata()`, `verify_subtask()`, `verify_goal_contract()` | `RevenueTaskSpec` -> `RevenueTaskContract`; `SubtaskSpec` -> `VerificationEvidence`; `GoalVerification` | **Fully integrated and execution-verified** | Offline demos, `test_goal_contract.py` (18/18), `test_orchestrator.py` |
| `Orchestrator` | `TaskStateStore` | `initialize_task()`, `apply_plan()`, `record_execution_report()`, `record_verification_outcome()`, `record_goal_verification()`, `queue_for_retry()`, `mark_*()` | `TaskPlan`, `ExecutionReport`, `VerificationEvidence`, `GoalVerification`, `TaskState` | **Fully integrated and execution-verified** | All 91 offline tests + validators |
| `Orchestrator` | `ReplanningPolicy` & `BudgetController` | `check_budget()`, `evaluate_post_subtask()` | `TaskState`, elapsed time, `RequirementRecord`, `ExecutionReport` -> `BudgetCheckResult`, `PolicyDecision` | **Fully integrated and execution-verified** | Demo 2, `test_orchestrator.py`, Probe `demo4` |
| `Orchestrator` | `Planner` | `create_plan()`, `replan()` | `user_goal`, `workspace_files`, `verified_facts`, `TaskState` snapshot -> `TaskPlan` | **Integrated (offline-verified; live proxy-blocked)** | `test_orchestrator.py` (offline PASS); live test blocked by proxy |
| `Orchestrator` | `Executor` | `execute_subtask()` | `SubtaskSpec`, `verified_facts`, `max_tool_calls`, `deadline` -> `ExecutionReport` | **Integrated (offline-verified; live proxy-blocked)** | `test_orchestrator.py` (offline PASS); live test blocked by proxy |
| `Executor` | `WorkspaceToolRegistry` | `execute_tool()`, `get_tool_descriptions_for_prompt()` | Tool name + JSON args -> dict result or `WorkspaceToolError` | **Fully integrated and execution-verified** | Offline demos, `test_execution_and_verification.py` |
| `Planner` / `Executor` | `OllamaClient` | `generate_structured()` (`LLMClientProtocol`) | Prompts + JSON schema -> validated Pydantic model | **Partially verified (mocked HTTP passes; live proxy-blocked today)** | `test_planner.py`, `test_final_audit.py` vs live 403 failure |
| `Orchestrator` | `EventLogger` | `log_event()` | `event_type`, payload dict, `subtask_id` -> `events.jsonl` | **Fully integrated and execution-verified** | `scripts/validate_demos.py` |

- **Strongest Proof of Integration:** `tests/test_goal_contract.py::test_u02_replan_cannot_drop_report_obligation` + `tests/test_orchestrator.py::test_orchestrator_selective_replanning_preserves_verified_subtasks` + `demo_run.py` Demo 2 — together proving that Planner, Executor, WorkspaceToolRegistry, TaskStateStore, IndependentVerifier, ReplanningPolicy, and EventLogger interact end-to-end across failure detection, untrusted gating, retry, selective replanning, progress preservation, and immutable goal-contract enforcement.

---

## 17. Research Contribution and Novelty Assessment

### Problem Coverage Assessment

| Research Problem | Addressed in Code Today? | Evidence & Caveat |
|---|---|---|
| False completion claims | **Yes (Strong)** | `ExecutionReport` forced to `UNTRUSTED`; `TaskState` validator + `IndependentVerifier` gate `COMPLETED` |
| Goal drift during replanning | **Yes (Bounded to `revenue_v1`)** | Frozen `RevenueTaskContract` + `_finalize_goal()` defeats U01 & U02 |
| Verification independence | **Yes (Logical, single-process)** | Read-only deterministic Decimal verifier independent of LLM and aggregation tool |
| Artifact integrity | **Yes (Application-level)** | Pre-execution source pinning + output SHA-256 commit & `load()` revalidation |
| Bounded failure recovery | **Yes** | `ExecutionBudget` + `ReplanningPolicy` (`RETRY` -> `REPLAN` -> `ABORT_BLOCKED`) |
| Execution traceability | **Mostly** | `events.jsonl` + `task_state.json` (minus Attempt-1 tool-call loss on retry) |
| Repeated execution of completed work | **Partial** | Preserves matching `subtask_id`s; does not prevent re-execution if replan renames ID |
| Error accumulation across long horizons | **Only architectural foundation** | Demonstrated on 1–2 subtasks (`sales.csv`); no multi-step (>5–10 subtask) DAG benchmark yet |

### Literature Survey Audit

- **Present in Repository:** Zero literature survey files, zero `.bib` files, zero comparative tables. Only two informal references appear in source docstrings:
  1. `PLAN-AND-ACT (ICML 2025)` — cited informally in `schemas.py:6`, `planner.py:6`, `executor.py:6` for separating planning from execution. *(No authors, full title, DOI, limitations, or empirical comparison documented.)*
  2. `LongHorizon-Harness (2026)` — cited informally in `schemas.py:6`, `planner.py:6`, `executor.py:6`, `verifier.py:6`, `state_store.py:10`, `orchestrator.py:7` for separating Auditor/Verifier, Manager, and fresh-context Executor. *(No authors, venue, URL/DOI, or verification that this paper exists in published literature — must be verified by student before citing in SEE report!)*

### Novelty & Research Positioning

- **Existing Research Concepts:** Plan-then-execute separation, fresh-context sub-execution, external tool verification, bounded retries.
- **Engineering Contributions Implemented:** Combining (1) read-only deterministic independent verification, (2) immutable caller-bound goal contracts (`RevenueTaskContract`), (3) evidence-gated single-writer task state with SHA-256 revalidation, and (4) deterministic retry-then-selective-replanning policy in a lightweight local-LLM (`qwen2.5:7b`) Python harness without LangChain/LangGraph overhead.
- **Potential Research Novelty (Requires Literature Validation & Experiments):** Formalizing immutable contract-bound goal gates that prevent model-driven replanning from silently dropping obligations (U01/U02) under small local LLMs (7B class).

### Candidate Research Questions & Testable Hypotheses (Not Yet Experimentally Validated)

- **RQ1:** Does deterministic independent verification + immutable goal contracts reduce false completion acceptance compared to unverified LLM execution on small local models (`qwen2.5:7b`)?
- **RQ2:** Does selective replanning preserve verified progress and reduce total tool calls / runtime compared to full-plan regeneration on multi-step tasks with mid-horizon faults?
- **RQ3:** Does evidence-gated `verified_facts` quarantine reduce cascading error propagation compared to passing raw Executor outputs into Planner context?
- **Required Experiments for a Defensible Manuscript:** Multi-task held-out benchmark (≥30–50 tasks across ≥3 domains, 4–10 subtasks each), ≥3 repeated live trials per model (`qwen2.5:7b`, `qwen2.5:3b`, plus another 7B–14B local model), controlled fault-injection rates, paired ablations (Baseline A vs. B vs. Full-Replan vs. Selective-Replan), and confidence intervals.

---

## 18. Benchmarking and Ablation Readiness

- **Current Status:** **NOT IMPLEMENTED.** Zero benchmark runners, datasets beyond 5-row `sales.csv`, or baseline comparison scripts exist in the repository (`PHASE_II_ROADMAP.md:64-75` explicitly defers comparative evaluation to Phase II).
- **Can Current Code Run Fair Baselines Without Modifying Production Code?** **Partially via an external harness** (wrapping `Orchestrator` components in a separate `scripts/benchmark.py` for Phase II), because `Planner`, `Executor`, `IndependentVerifier`, `TaskStateStore`, and `ReplanningPolicy` are cleanly decoupled. However, `Orchestrator` currently refuses contractless runs (`acceptance=None` -> `BLOCKED`), and only `revenue_v1` is supported, so meaningful multi-task benchmarking is **Pending (Phase II)**.

### Reproducible Experimental Protocol (Pending — Phase II)

1. **Configurations:**
   - **Baseline A (No Verifier):** `Planner` + `Executor` accepting `ExecutionReport.claimed_success` directly (evaluated post-hoc by external ground-truth oracle).
   - **Baseline B (Verifier, No Replanning):** `Planner` + `Executor` + `IndependentVerifier` with `max_retries_per_subtask=0, max_replans=0`.
   - **Baseline C (Full Replanning):** Same as Proposed, except `apply_plan(is_replan=True)` resets all requirements to `PENDING` instead of preserving `COMPLETED`.
   - **Proposed System (AAFLHT):** Full loop with immutable goal contract, independent verifier, retry (`1`), and selective replanning (`2`).
2. **Metrics to Collect (per trial & aggregated with 95% CI):** Verified goal success rate, false completion acceptance rate, failure detection rate, recovery success rate, repeated subtask count, agent tool calls, replan count, LLM request count, prompt/completion tokens (from Ollama `/api/chat` response fields `prompt_eval_count` / `eval_count`), wall-clock latency, and goal contract preservation rate.

---

## 19. Official REVA SEE Rubric-Based Assessment

*(Internal readiness estimates based strictly on verifiable repository evidence on 4 December 2026 — NOT official examiner marks.)*

| Evaluation Category | Max Marks | Available Evidence | Missing Evidence | Est. Readiness | Provisional Estimate | Key Actions to Improve |
|---|---:|---|---|---|---:|---|
| 1. Literature survey and requirement analysis | 15 | Problem framing in `README.md`, `GOAL_CONTRACT_REMEDIATION.md`, 2 paper names in docstrings | Formal 10–15 paper survey table, real citations/DOIs, gap matrix, formal FR/NFR SRS, dataset justification | **Low–Medium (33%)** | **5 / 15** | Write Chapter 2 with 10+ verified peer-reviewed papers (ReAct, Reflexion, Plan-and-Solve, SWE-agent, PLAN-AND-ACT, etc.), formal FR/NFR tables, and honest dataset explanation |
| 2. System and detailed design | 20 | Clean 10-module architecture, strict Pydantic schemas, 7 Mermaid diagrams (`.mmd`/`.svg`/4K `.png`) | Dependency graph (`depends_on`) design, stale line/method refs in `implementation_reference_map.md`, formal Module 1/2 split diagram | **High (85%)** | **17 / 20** | Fix stale reference map, add Task-State Lifecycle & Decision Flowcharts from Section 5, document Module 1/2 boundary |
| 3. Implementation and functionality | 20 | 3,735 LOC clean Python, immutable `revenue_v1` contract, Decimal verifier, sandboxed tools, atomic state store | Loopback proxy fix in `llm_client.py`, float/Decimal precision fix in `tools.py`, `mark_failed` role check, single-domain scope, no crash resume | **Medium–High (75%)** | **15 / 20** | Fix `OllamaClient` loopback proxy bug + `mark_failed` auth + `tools.py` Decimal aggregation |
| 4. Testing, debugging and integration | 20 | 91/91 offline tests pass, U01/U02 before/after traces, Round 1/2/Deep/Final audit logs, offline demo + validators pass | 3/3 live Ollama tests currently fail under proxy; no code coverage metric; no multi-trial live reliability data | **Medium–High (75%)** | **15 / 20** | Re-verify 94/94 tests (including 3/3 live Ollama) after proxy fix; capture fresh live demo transcript + optional coverage report |
| 5. Viva, project documentation, publication/patent/startup progress | 25 | `PRESENTATION_GUIDE.md`, `ppt_evidence` PNGs/traces, clear technical narrative | **9-chapter SEE report draft, 12-slide PPT, Git/GitHub repo, guide meeting log, publication/patent/startup evidence**; live viva unassessable | **Low (36%)** | **9 / 25** | Initialize Git & push to GitHub; draft 9-chapter report & 12-slide PPT; gather guide meeting minutes & paper abstract/plan; rehearse viva |
| **Total** | **100** | — | — | **Moderate (61%)** | **61 / 100** | — |

---

## 20. Requirement-Level Implementation Completion Assessment

### Weighting Methodology

Because no formal SRS exists in the repo, weights are derived transparently from the documented Phase-I architecture in `README.md`, `GOAL_CONTRACT_REMEDIATION.md`, `PHASE_II_ROADMAP.md`, and REVA's Phase-I SEE milestones (~30% Core, ~55% Refinement & Debugging, ~70% Module 1 + Module 2 Integration). Total functional weight = `100` points across 10 core requirements:

| # | Requirement | Priority | Weight | Impl. Status | Verif. Status | Earned | Evidence | Remaining Work |
|---|---|---|---:|---|---|---:|---|---|
| R1 | Typed schemas & zero-trust state contracts (`schemas.py`) | P0 | 10 | Implemented | Verified | 10.0 | `schemas.py`, `test_state_store.py`, `test_goal_contract.py` | None for Phase I |
| R2 | Local LLM structured client (`llm_client.py`) | P0 | 10 | Implemented (proxy bug) | Offline verified; live blocked | 7.0 | `test_planner.py`, `test_final_audit.py`; live 403 error | Fix `trust_env` for loopback & re-run live tests |
| R3 | Dynamic Planner & semantic plan validation (`planner.py`) | P0 | 10 | Implemented (flat list) | Offline verified | 9.0 | `planner.py`, `test_planner.py`, probe `planner_semantic_validation` | Add `depends_on` DAG in Phase II |
| R4 | Fresh-context bounded Executor & 7 sandboxed tools (`executor.py`, `tools.py`) | P0 | 12 | Implemented (float rounding issue) | Offline verified | 10.5 | `tools.py`, `executor.py`, `test_execution_and_verification.py` | Switch aggregator to `Decimal`; protect pinned input CSV |
| R5 | Independent Read-Only Verifier & 7 checks (`verifier.py`) | P0 | 15 | Implemented (`revenue_v1` + 7 checks) | Verified | 13.5 | `verifier.py`, `test_deep_audit.py`, `test_audit_regressions.py` | Support custom CSV columns; multi-domain in Phase II |
| R6 | Immutable Goal-Level Acceptance Contract (`RevenueTaskContract`) | P0 | 12 | Implemented (`revenue_v1`) | Verified (18/18 tests) | 11.5 | `test_goal_contract.py`, U01/U02 proofs | Generalize beyond `revenue_v1` in Phase II |
| R7 | Selective Replanning & Retry Policy (`policy.py`, `state_store.py`) | P0 | 12 | Partially implemented (ID-only, no DAG) | Verified (offline) | 9.5 | `test_orchestrator.py`, probes `replan_renamed`, `demo4` | Clear `requires_replan`; add dependency/semantic dedup in Phase II |
| R8 | Persistent Task State & Integrity Rechecks (`state_store.py`) | P1 | 8 | Implemented (`mark_failed` gap, no resume) | Verified | 6.5 | `test_state_store.py`, `test_r2_05..07`, probe `mark_failed` | Fix `mark_failed` auth; crash-resume in Phase II |
| R9 | Budget Controller & Safe Termination (`policy.py`, `orchestrator.py`) | P1 | 6 | Implemented (no token/LLM call budget) | Verified | 5.0 | `test_orchestrator.py`, `test_r2_10` | Add LLM call & token accounting in Phase II |
| R10 | JSONL Audit Trail & End-to-End Orchestration (`logger.py`, `orchestrator.py`, `demo_run.py`) | P1 | 5 | Implemented (retry tool-arg loss; live proxy block) | Offline verified | 3.5 | `demo_run.py`, `scripts/validate_demos.py`, probe `retry_traceability` | Log tool call details in `events.jsonl`; fix live proxy |
| | **Total (Phase-I Prototype Scope)** | — | **100** | — | — | **86.0** | — | — |

### Separated Readiness & Completion Scores

| Dimension | Score / Estimate | Denominator & Rationale |
|---|---|---|
| **Phase-I Core Prototype Implementation (`revenue_v1` scope)** | **86.0%** (`86/100`) | Weighted rubric above across R1–R10 |
| **Overall Final-Year (Phase I + Phase II) Project Implementation** | **~55–60%** (Qualitative) | Strong single-domain verified engine (~86% of Phase I), but multi-domain contracts, DAG dependencies, crash resume, durable journaling, UI/benchmark harness, and comparative evaluation (Phase II) are not yet built |
| **Student Module (`Independent Verification & Selective Replanning`)** | **~85%** (Phase-I scope) | Verification & immutable contracts ~92% complete for `revenue_v1`; Selective Replanning ~78% (ID-only preservation, no DAG, `requires_replan` clear missing) |
| **Module Integration Completion** | **~85%** | All modules genuinely integrated in `Orchestrator` and verified offline; pending live Ollama re-verification after proxy fix |
| **Phase-I Milestone Attainment (~30% / ~55% / ~70%)** | **Meets ~70% Phase-I Engineering Milestone** | Core (~30%), debugging/refinement (~55%, 4 audit rounds), and integrated workflow (~70%) are genuinely achieved for the bounded `revenue_v1` prototype |
| **Testing Readiness** | **75%** | 91/91 offline PASS, but 3/3 live failed (proxy bug) and coverage unmeasured |
| **Documentation & Academic Deliverable Readiness** | **40%** | Strong technical engineering notes & diagrams, but 9-chapter report, 12-slide PPT, literature survey, Git repo, and guide logs are missing |
| **Demonstration Readiness** | **70%** | Offline demo 100% ready; live demo blocked by `HTTP_PROXY` bug until fixed/tested on presentation laptop |
| **Research Readiness** | **30%** | Clear problem framing and testable hypotheses, but zero literature survey, zero multi-domain benchmarks, and zero ablation results |

---

## 21. Official SEE Report Readiness (9-Chapter Structure)

| Chapter | Evidence Available in Repo | Missing Information | Readiness | Required Action |
|---|---|---|---|---|
| **Ch. 1: Introduction** | Problem motivation, PS ID `CAIML_Nimrita_Koul_3_PS_212`, bounded scope & limitations (`README.md`, `GOAL_CONTRACT_REMEDIATION.md`) | Formal measurable objectives list; formal individual vs. team contribution breakdown | **Medium (60%)** | Draft Ch. 1; confirm team roster & Module 1/2 split |
| **Ch. 2: Literature Survey & Requirement Analysis** | 2 paper names in docstrings (`PLAN-AND-ACT`, `LongHorizon-Harness`); implicit stack (`Python 3.12`, `Pydantic`, `httpx`, `Ollama qwen2.5:7b`); 5-row `sales.csv` | **Actual 10–15 paper literature survey with verified citations/DOIs, gap table, formal FR/NFR specs, dataset source justification** | **Low (20%)** | Conduct & write genuine literature review (verify `LongHorizon-Harness` citation!); write FR/NFR tables |
| **Ch. 3: System Design** | Architecture diagrams (`01_system_architecture`), module table (`README.md`), Pydantic schemas (`schemas.py`) | Updated line/interface references; formal Module 1/2 interface spec | **High (85%)** | Incorporate Section 5–6 tables & fixed references |
| **Ch. 4: Detailed Design** | Flowcharts, UML Class/Sequence, Level-0/1 DFDs in `docs/diagrams/` (`.mmd`/`.svg`/`.png`) | Task-State Lifecycle & Selective Replanning Decision diagrams (provided in Section 5 above) | **High (85%)** | Embed existing 4K PNGs + Section 5 lifecycle diagram |
| **Ch. 5: Implementation** | Full 3,735-LOC codebase, 4 audit/remediation reports documenting 30%->55%->70% evolution (`audit_history/`, `GOAL_CONTRACT_REMEDIATION.md`) | **GitHub repository URL & commit history** (no `.git` exists!) | **Medium–High (75%)** | Initialize Git, commit cleanly, push to GitHub, add repo link & screenshots |
| **Ch. 6: Testing** | 94 tests across 8 files, U01/U02 & R2-01..10 bug/fix logs (`audit_history/`), fresh `pytest_offline.txt` | **Passing live Ollama test run (`94/94`)**; code coverage report | **Medium–High (75%)** | Fix proxy bug, re-run full `94/94` suite, summarize bug log table |
| **Ch. 7: Results & Discussion** | Offline Demo 1 & 2 traces, independent Decimal validation (`18250.75`), 5 PNGs in `docs/review/ppt_evidence/screenshots_png/`, honest limitations | Fresh live Ollama run metrics; baseline/ablation charts (honestly mark as Phase II) | **Medium–High (70%)** | Capture fresh live demo screenshot after proxy fix; present honest Phase-I metrics |
| **Ch. 8: Phase-I Status & Phase-II Plan** | `PHASE_II_ROADMAP.md`, `RELEASE_READINESS.md`, completion status | **Guide meeting logs/dates/signatures, LMS screenshots, publication/patent/startup status, Gantt/timeline** | **Low–Medium (40%)** | Student must supply genuine guide meeting records, timeline, and publication plan |
| **Ch. 9: Conclusion & Future Work** | Achievements, verified guarantees, Phase-II roadmap | Student learning outcomes reflection | **High (80%)** | Write concise summary from verified results |

---

## 22. Official SEE Presentation Readiness (12-Slide Structure)

| Slide | Verified Content Available | Diagrams / Visuals Required | Code / Metric Evidence | Missing Evidence | Likely Examiner Questions |
|---|---|---|---|---|---|
| **1. Title & Student Details** | Title, PS ID `CAIML_Nimrita_Koul_3_PS_212`, Sanjeev Kumar (`R23EA106`), Dr. Shashikala N, Dr. Nimrita Koul | REVA template | — | Team members (if any), date of SEE | *"Is this an individual or team project?"* |
| **2. Introduction** | Long-horizon agent failure modes: context drift, hallucinated arithmetic, false completion | Simple problem contrast visual | `PRESENTATION_GUIDE.md` opening | — | *"Why not just use a bigger LLM or prompt better?"* |
| **3. Literature Gaps & Requirements** | 2 informal references + gap summary | Literature gap table | — | **Verified 8–10 paper survey table + formal FR/NFR** | *"Which exact papers did you compare against, and what is your delta?"* |
| **4. Problem & Objectives** | Prevent false completion & replan goal drift via deterministic verification + contracts | Objective checklist | U01 / U02 failure definitions | Quantitative target objectives | *"Why is your dataset only 5 rows?"* |
| **5. System Design** | 10-module architecture & trust boundaries | `01_system_architecture.png` | `README.md` module table | Module 1/2 highlight | *"How is the Verifier actually independent of the Executor?"* |
| **6. Detailed Design** | Control loop, sequence, class, DFD, state lifecycle | `02_execution_flowchart.png`, `04_uml_sequence_diagram.png`, `06_dfd_level_1.png` | `schemas.py` invariants | State lifecycle diagram | *"What is the exact difference between retry and selective replanning?"* |
| **7. Implementation Progress** | 3,735 LOC Python, 7 sandboxed tools, immutable `RevenueTaskContract`, `qwen2.5:7b` | `07_rio_internship_module.png` | `verifier.py`, `state_store.py`, `policy.py` snippets | Milestone table (30% / 55% / 70%) | *"Show me where the code blocks a false completion."* |
| **8. Testing & Bug Fixes** | 94 tests (91 offline pass), U01/U02 & R2-01..10 bug fixes | `03_pytest_81_passed_summary.png` (**stale count: 81 vs 94!**), `04_u01_u02_rejection_evidence.png` | `test_goal_contract.py` (18/18) | **Updated 94/94 pytest screenshot** after proxy fix | *"Why did you have 4 audit rounds? What bugs did you catch?"* |
| **9. Results & Demonstration** | Demo 1 (`18250.75`), Demo 2 (`99999.0 -> untrusted -> retry -> 18250.75`) | `01_demo1_live_success_terminal.png`, `02_demo2_failure_and_retry_terminal.png` | `events.jsonl` & SHA-256 hash | Fresh live run on presentation laptop; Demo 3 replan slide | *"Is Demo 2 live LLM or scripted fault injection?"* |
| **10. Phase-I Status & Phase-II Plan** | `PHASE_II_ROADMAP.md` (multi-domain, crash resume, journaling, benchmarks/ablations) | Phase-II roadmap table/timeline | Completion matrix | Guide meeting & publication status | *"What happens if the process crashes mid-run?"* |
| **11. Conclusion** | Separation of powers: Executor claims, Verifier proves, Contract locks goal | Summary takeaways | Verified Phase-I guarantees | — | *"Can your system verify an arbitrary coding or research task today?"* |
| **12. Thank You & Repo Link** | Contact details | — | — | **Live GitHub repository URL** | *"Can we inspect your Git commit history?"* |

---

## 23. Individual Contribution Validation

**Assigned Module:** *Independent Verification and Selective Replanning*

### Attribution & Authorship Caveat (Strict Compliance with Rule 16)
- Because **no `.git` repository exists** in `C:\Users\Sanjeev\Desktop\STACK\AAFLHT`, Git commit attribution cannot be independently verified.
- `pyproject.toml`, `README.md`, and `docs/review/rio_internship/README.md` list only one author (`Sanjeev Kumar (R23EA106)`), and `07_rio_internship_module.mmd:29` explicitly states it is a presentation focus, not proof of authorship.
- Therefore, the mapping below identifies the **technical implementation scope of the assigned module** within the codebase; **formal team vs. individual sign-off requires student/guide confirmation**.

### Assigned Module Technical Scope

| Sub-Capability | Source Files & Exact Symbols | Lines | Automated Tests |
|---|---|---|---|
| Immutable Goal Contract & Evidence Schemas | `schemas.py`: `VerificationRule`, `VerificationCheckResult`, `VerificationEvidence`, `RequirementRecord.validate_status_invariants`, `RevenueTaskSpec`, `RevenueTaskContract`, `GoalVerification`, `TaskState.validate_overall_completion` | `60–138, 195–360` | `test_state_store.py`, `test_goal_contract.py` (18 tests) |
| Read-Only Independent Verifier & Decimal Oracle | `verifier.py`: `IndependentVerifier` (`__init__` source pinning, `bind_contract`, `verify_goal_contract`, `verify_subtask`, `run_single_check`, `_reference_revenue`, 7 check methods) | `112–832` (832 LOC) | `test_execution_and_verification.py`, `test_audit_regressions.py`, `test_deep_audit.py`, `test_goal_contract.py` |
| Deterministic Retry & Selective Replanning Policy | `policy.py`: `ExecutionBudget`, `BudgetController`, `PolicyAction`, `ReplanningPolicy.evaluate_post_subtask` | `33–212` (212 LOC) | `test_orchestrator.py`, `test_audit_regressions.py`, Probe `demo4` |
| Evidence-Gated State & Verified Progress Preservation | `state_store.py`: `TaskStateStore` (`_save` immutability, `load` SHA-256 revalidation, `apply_plan` preserving `COMPLETED` IDs, `record_execution_report` -> `UNTRUSTED`, `record_verification_outcome`, `record_goal_verification`, `queue_for_retry`) | `71–543` (543 LOC) | `test_state_store.py`, `test_goal_contract.py`, `test_audit_regressions.py` |
| Orchestrator Verification & Replan Wiring | `orchestrator.py`: `_finalize_goal()`, verification step (`292–312`), policy dispatch (`315–378`) | `81–99, 292–378` | `test_orchestrator.py`, `demo_run.py` Demo 2 |

### Viva Defense Summary (For Student)
> *"My module enforces two invariants across the agent lifecycle: **zero-trust verification** and **bounded selective recovery**. First, every Executor output is stored as `UNTRUSTED` in `TaskStateStore`; only `IndependentVerifier`—which is read-only, uses zero LLM calls, pins input CSV SHA-256 hashes pre-execution, and recomputes revenue independently using exact Python `Decimal` arithmetic—can emit passing `VerificationEvidence` and satisfy the frozen `RevenueTaskContract` final gate (`verify_goal_contract`). Second, when verification fails, `ReplanningPolicy` deterministically separates a local retry (`RETRY_SUBTASK`, injecting verifier failure evidence into Attempt 2) from `REPLAN` (invoking `Planner.replan` while `TaskStateStore.apply_plan` preserves already-`COMPLETED` subtasks) and terminates safely as `BLOCKED` or `BUDGET_EXCEEDED` when bounds are hit. I explicitly acknowledge Phase-I boundaries: contracts are currently bounded to `revenue_v1`, selective preservation matches `subtask_id` without a full dependency DAG, and crash-resume is planned for Phase II."*

---

## 24. Bug, Technical Debt, and Risk Register

| ID | Sev | Component | Issue | Evidence | Impact | Recommended Fix | Effort |
|---|---|---|---|---|---|---|---|
| **B01** | **P0** | Academic / Repo Governance | Missing `.git` repo & missing SEE deliverables (Literature Survey, 9-ch Report, 12-slide PPT, Guide log) | `git status` fails (`not a git repository`); 0 `.pdf`/`.docx`/`.pptx`/`.bib` files in repo | Directly costs up to 35–40 marks in SEE Rubric Categories 1 & 5 | Initialize Git, push to GitHub, author missing SEE report/PPT/literature survey | Medium–High (2–4 days) |
| **B02** | **P1** | `src/aaflht/llm_client.py:128,191` | `httpx.Client` uses default `trust_env=True`, routing `localhost:11434` through `HTTP_PROXY` -> `403 Forbidden` | 3/3 live tests & live `demo_run.py` failed in this audit shell | Live demo can fail on campus/proxy networks even when Ollama is running | Pass `trust_env=False` when `base_url` targets loopback (`localhost`/`127.0.0.1`/`::1`) | Low (15 min) |
| **B03** | **P1** | `README.md:201` & `docs/review/` | Broken/empty `artifacts/audit-20261114-current/AUDIT.md` (3 bytes); wrong tolerance claim in `rio_internship/README.md:21`; wrong lines & method names in `implementation_reference_map.md` | Direct file inspection | Examiner checking cited docs or line numbers will spot contradictions immediately | Link `AUDIT_AAFLHT_SEE_READINESS.md` (or populate `AUDIT.md`); fix tolerance text & line/method map; update 81->94 test count | Low (30 min) |
| **B04** | **P1** | `src/aaflht/orchestrator.py:232-237` | Fallback when `next_req is None` calls `mark_requirement_blocked(next(iter(state.requirements.keys())), ...)` | Source code inspection (`lines 232-233`) | Can overwrite a `COMPLETED` first requirement's status to `BLOCKED` | Pick the first non-`COMPLETED` requirement ID instead of `next(iter(...))` | Low (10 min) |
| **B05** | **P2** | `src/aaflht/tools.py:226-227` vs `verifier.py:516-520` | Producer uses `float` + per-row `round(..., 2)` while Verifier uses exact `Decimal` | Probe `precision_mismatch_float_vs_decimal` (`0.0 != 0.012`) | False rejection of official `aggregate_csv_by_month` tool on >2-decimal CSVs | Use `Decimal` in `compute_csv_monthly_aggregation()` | Low (20 min) |
| **B06** | **P2** | `src/aaflht/state_store.py:538-543` | `mark_failed()` omits `caller_role` parameter and `_assert_orchestrator_authority()` check | Probe `state_store_mark_failed_authority` | Single-writer invariant inconsistency | Add `caller_role: str = "orchestrator"` + `_assert_orchestrator_authority(caller_role)` | Low (5 min) |
| **B07** | **P2** | `src/aaflht/verifier.py:509` | `_reference_revenue()` hardcodes `{"date", "revenue"}` columns | Probe `custom_csv_columns_verifier_support` | Breaks any CSV with non-default column names despite `tools.py` supporting them | Parameterize `date_column`/`amount_column` on `RevenueTaskSpec` | Low (30 min) |
| **B08** | **P2** | `src/aaflht/orchestrator.py:272-283` & `state_store.py:304` | Attempt 1 tool names/arguments lost from both `events.jsonl` and `task_state.json` after Attempt 2 | Probe `retry_attempt1_tool_call_traceability` | Incomplete forensic audit trail on retried subtasks | Log compact tool-call list (`tool_name`, `arguments`, `succeeded`) in `execution_reported` event | Low (15 min) |
| **B09** | **P2** | `src/aaflht/policy.py:157` | `verified_facts["requires_replan"]` flag is never cleared after replan executes | Source inspection (`policy.py:157`, `orchestrator.py:341-360`) | Could trigger repeated replans up to `max_replans` if ever used | Clear `requires_replan` after applying replan | Low (10 min) |
| **B10** | **P2** | `src/aaflht/state_store.py:245-265` & `schemas.py:173` | Selective replanning matches only exact `subtask_id`; no `depends_on` DAG | Probe `replan_renamed_completed_subtask_dedup` | Renamed completed subtasks re-execute; downstream invalidation unsupported | Phase II: add `depends_on` DAG + target-artifact deduplication | High (Phase II) |
| **B11** | **P2** | `src/aaflht/tools.py:386-401` | Executor tools can overwrite pinned input `sales.csv` (caught by Verifier later, causing avoidable failure) | Probe `input_overwrite_protection` | Prompt injection or bad tool call can corrupt inputs mid-run | Pass read-only pinned paths to `WorkspaceToolRegistry` | Low–Medium (Phase II) |
| **B12** | **P2** | `src/aaflht/verifier.py:236, 491` & `orchestrator.py:293` | Multi-CSV workspace causes subtask verification failure because `orchestrator.py:293` doesn't pass `source_csv_for_numerical_check`; any `.json` triggers revenue check if a CSV exists | Code inspection (`verifier.py:236-295, 491`) | Limits multi-file workflows | Pass contract `source_csv` into `verify_subtask` & scope revenue check to contract output | Medium (Phase II) |
| **B13** | **P3** | `scripts/`, `docs/`, `.audit-run-20261112/` | Duplicate validator scripts (`validate_demos.py` vs `validate_outputs.py`), duplicate diagram dirs, empty `.audit-run-20261112/` | Repo inventory | Minor maintenance clutter | Consolidate validators & remove empty dir (after approval) | Low (15 min) |

- **Mandatory Fixes Before SEE:** `B01`, `B02`, `B03` (plus optional quick 1-hour engineering polish `B04–B08`).
- **Safely Deferred to Phase II:** `B10`, `B11`, `B12`, multi-domain contracts, crash resume, durable journaling, token accounting, comparative benchmarks.

---

## 25. Phase-II Roadmap (Grounded in Audit Findings)

| Pending Feature | Audit-Grounded Reason | Dependencies | Effort | Priority | Acceptance Criteria |
|---|---|---|---|---|---|
| Multi-Domain Contract Registry | Currently locked to `revenue_v1` (`schemas.py:266`, `orchestrator.py:77`) | Versioned `TaskContract` base protocol + per-domain verifier registry | High | P0 (Phase II) | ≥3 domains (CSV aggregation, multi-file JSON/Markdown ETL, Python code/test verification) passing U01/U02 gates |
| Dependency-Aware Selective Replanning (DAG) | `SubtaskSpec` has no `depends_on`; renamed subtasks re-run (`B10`) | DAG validator + downstream invalidation in `TaskStateStore` | Medium–High | P0 (Phase II) | Upstream artifact mutation invalidates only dependent downstream subtasks; unrelated completed work preserved even across renamed IDs |
| Genuine Crash Resume & Outbox Journal | `Orchestrator.run_task` refuses existing state (`orchestrator.py:123`); no `resume_task()` | Append-only intent/outbox log + idempotent reconciliation + `fsync` | High | P1 (Phase II) | Subprocess killed mid-write/mid-verify resumes cleanly with zero duplicate side effects and preserved verified progress |
| Full Resource & Token Accounting | No LLM request limit or token budget (`policy.py:33-46`) | Capture Ollama `prompt_eval_count` & `eval_count` in `OllamaClient` | Low–Medium | P1 (Phase II) | Configurable `max_llm_calls` and `max_tokens` enforced & logged in `events.jsonl` |
| Comparative Benchmarks & Ablation Suite | Zero empirical baselines/ablations exist today (Section 18) | Multi-domain tasks + external benchmark runner | High | P0 (Research) | ≥30 tasks × ≥3 live trials comparing Baseline A, B, Full-Replan, and Proposed AAFLHT with 95% CIs |
| Read-Only Pinned Input Protection | Tools can overwrite `sales.csv` (`B11`) | Immutable path set in `WorkspaceToolRegistry` | Low | P2 (Phase II) | Write attempts to pinned inputs raise `WorkspaceSecurityError` |
| Research Manuscript Preparation | Required for publication/patent SEE rubric & final year | Literature survey + Benchmark/Ablation results | High | P1 (Phase II) | Complete IEEE/Springer-formatted draft with verified references and reproducible results |

---

## 26. Prioritized Remediation Plan (Awaiting Approval Before Editing)

1. **Immediate Mandatory Fixes (Before SEE):**
   - **Fix `B02` (`llm_client.py`):** Bypass proxy (`trust_env=False`) for loopback URLs (`localhost`/`127.0.0.1`/`::1`) so live Ollama works reliably on university/proxy networks; re-run full `94/94` pytest suite + live `demo_run.py`.
   - **Fix `B03` (Docs):** Repair `artifacts/audit-20261114-current/AUDIT.md` link in `README.md`, fix `0.01` tolerance wording in `docs/review/rio_internship/README.md`, correct line/method references in `implementation_reference_map.md`, and update test counts (`81 -> 94`).
   - **Fix `B01` (Git/GitHub):** Initialize Git repository, add `.gitignore` (excluding `__pycache__/`, `workspace/demo_runs/`, `artifacts/pytest_tmp/`, `.env`), make clean initial commit, and push to GitHub for Slide 12 & Chapter 5.
2. **High-Value Quick Engineering Improvements Before SEE (~1 hour total):**
   - Fix `B04` (`orchestrator.py:233` non-completed fallback), `B05` (`tools.py` Decimal aggregation), `B06` (`state_store.py:538` `mark_failed` authority check), `B08` (log tool call names/args in `events.jsonl`), and `B09` (clear `requires_replan`). Add unit tests for each.
3. **Documentation & Academic Evidence Collection (Student + Team):**
   - Write genuine 10–15 paper Literature Survey (verify every citation/DOI — especially verify whether `LongHorizon-Harness (2026)` is a real citable paper!).
   - Draft the official 9-chapter Major Project Phase-I Report and 12-slide SEE PPT deck using verified screenshots/diagrams.
   - Document formal Module 1 / Module 2 team split, guide meeting dates/minutes, and publication/patent plan.
4. **Research Experiments & Phase-II Work:**
   - Implement Multi-Domain Contract Registry, DAG Selective Replanning, Crash Resume, Token Accounting, and full Baseline A/B/C vs. Proposed ablation benchmarks in Phase II.

---

## 27. Evidence Index

All fresh audit logs and probe outputs generated during this audit are preserved without modifying any historical artifacts under `artifacts/audit-see-20261204/`:

- `artifacts/audit-see-20261204/pytest_offline.txt` — Exact output of `python -B -m pytest -m "not live_llm" -v --tb=short` (`91 passed, 3 deselected in 4.89s`).
- `artifacts/audit-see-20261204/pytest_live_llm.txt` — Exact output of `python -B -m pytest -m "live_llm" -v --tb=short` (`3 failed, 91 deselected in 0.39s` — HTTP 403 proxy error).
- `artifacts/audit-see-20261204/challenge_probes.json` — Structured results of all 12 controlled probes (precision mismatch, custom columns, `mark_failed` auth, renamed replan subtask, input overwrite, retry traceability, Demo 4 unrecoverable termination, planner validation, offline demo, validators, live demo attempt).
- `artifacts/audit-see-20261204/demo_offline_run/` — Isolated fresh offline Demo 1 & Demo 2 artifacts (`task_state.json`, `events.jsonl`, `sales.csv`, `monthly_revenue.json`).
- `artifacts/audit-see-20261204/validator_validate_demos.py.txt` — Exit 0 output from `scripts/validate_demos.py`.
- `artifacts/audit-see-20261204/validator_validate_outputs.py.txt` — Exit 0 output from `scripts/validate_outputs.py`.
- `artifacts/audit-see-20261204/probes/` — Isolated workspaces for every challenge probe.

---

## 28. Audit Limitations

1. **No Git History:** Absence of `.git` prevented commit-level change auditing and automated individual authorship verification.
2. **Live LLM Inference Blocked by Environment Proxy:** Because `HTTP_PROXY`/`HTTPS_PROXY` are enforced in the shell environment and we strictly did not modify production code or bypass network proxy controls, live `qwen2.5:7b` inference through `OllamaClient` could not be re-executed today (though local Ollama service + `qwen2.5:7b` model presence was confirmed via native PowerShell).
3. **No Code Coverage Tooling Installed:** `coverage`/`pytest-cov` are absent from the Python environment and were not installed per Rule 6.
4. **Unassessable Non-Repository Academic Factors:** Oral viva performance, physical guide meeting logs, university LMS uploads, and unpublished manuscript drafts outside this folder could not be inspected.

---

## 29. Mandatory Executive Dashboard

| Metric | Current Verified Result (2026-12-04) |
|---|---|
| Git branch | Not a Git repository (no `.git` directory) |
| Commit hash | Not verified (no `.git` directory) |
| Total collected tests | **94** (up from historical 81) |
| Tests passed | **91** (offline suite, `4.89s`) |
| Tests failed | **3** (live Ollama tests — HTTP 403 via `HTTP_PROXY` + `httpx` `trust_env=True`) |
| Tests skipped | **0** |
| Live Ollama tests | **0 / 3 passed** in current proxy shell (Ollama + `qwen2.5:7b` confirmed running locally; blocked by `B02`) |
| End-to-end demonstrations passed | **4 / 5** (Demo 1 offline, Demo 2 fault/retry, Demo 3 selective replan test, Demo 4 unrecoverable probe PASS; Demo 5 live BLOCKED by `B02`) |
| Independent verification status | **Implemented & verified for `revenue_v1`** (exact Decimal + SHA-256; minor precision/column findings `B05`, `B07`) |
| Selective replanning status | **Partially implemented & offline-verified** (preserves matching `COMPLETED` `subtask_id`s; no DAG / no renamed-ID dedup) |
| Goal contract enforcement | **Implemented & verified (`revenue_v1`)** (18/18 tests PASS; U01 & U02 blocked; immutable on save & load) |
| Module integration status | **Integrated & offline-verified** (live integration blocked by `B02`; formal Module 1/2 team split undocumented) |
| Overall implementation completion | **~55–60% overall final-year project** (`86.0%` of bounded Phase-I prototype scope) |
| Phase-I completion | **~70% engineering milestone met**; academic deliverables incomplete (`~40%`) |
| Individual module completion | **~85% of Phase-I scope** (Verification ~92%, Selective Replanning ~78%) |
| Research readiness | **30%** (clear problem & hypotheses; no literature survey, baselines, or ablations) |
| Report readiness | **45%** (strong technical Chapters 3–7 evidence; missing Ch. 2 literature survey, Ch. 5 Git link, Ch. 8 guide logs & full draft) |
| Presentation readiness | **55%** (strong diagrams & viva guide; missing 12-slide `.pptx`, stale 81-test screenshot, missing GitHub link) |
| Critical issues (P0) | **1** (`B01`: missing `.git` & core SEE academic deliverables) |
| High-priority issues (P1) | **3** (`B02`: live Ollama proxy bug; `B03`: empty `AUDIT.md` & stale docs; `B04`: fallback blocker can overwrite completed requirement) |
| Estimated SEE readiness score | **61 / 100** (internal readiness estimate; improvable to ~80–85/100 before SEE) |

---

## 30. Explicit Answers to All 20 Required Audit Questions

1. **What exactly is implemented in the project today?** A 3,735-LOC Python orchestration package (`src/aaflht/`, 11 files) plus CLI runner (`demo_run.py`) implementing `PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN` for a bounded `revenue_v1` CSV-to-JSON workflow using local Ollama (`qwen2.5:7b`), 7 sandboxed workspace tools, a read-only deterministic Decimal verifier, an immutable caller-bound goal contract (`RevenueTaskContract`), a single-writer JSON state store with SHA-256 integrity rechecks, deterministic retry/replan policy, execution budgets, and append-only JSONL logging.
2. **What has changed since the previous November review?** On 14 November 2026: `llm_client.py` added malformed-envelope checks, `pyproject.toml` added automatic `pythonpath`/`addopts`, `tests/test_final_audit.py` added 13 tests (raising total tests from 81 to 94), `scripts/validate_*.py` became explicit-argument CLI validators, `DEMO_COMMANDS_NOTES.md` was added, and `README.md` linked to `artifacts/audit-20261114-current/AUDIT.md` (which is currently empty at 3 bytes).
3. **Does the project genuinely work end-to-end?** **Yes in offline/scripted-LLM mode** (real Orchestrator, Planner validation, Executor, 7 tools, IndependentVerifier, TaskStateStore, Policy, EventLogger, and validators all pass end-to-end). **Live Ollama mode is currently blocked** in proxy-configured environments by `B02` (`httpx` `trust_env=True` returning `403 Forbidden`), even though Ollama + `qwen2.5:7b` is installed and running locally.
4. **Is the independent verifier genuinely independent?** **Logically yes** — zero LLM calls, read-only disk inspection, independent `Decimal` CSV parser (never calls `tools.py`'s aggregator), and pre-execution source SHA-256 pinning. It is single-process logical independence, not OS-level isolation.
5. **Does selective replanning preserve verified progress?** **Yes for exact matching `subtask_id`s** (`test_orchestrator_selective_replanning_preserves_verified_subtasks` keeps `subtask_1` at `attempts=1`). However, it lacks a dependency DAG (`depends_on`) and does not prevent re-execution if a replan renames a completed subtask (probe `replan_renamed_completed_subtask_dedup`).
6. **Can the system falsely declare a task successful?** **Not through normal `Orchestrator` execution on `revenue_v1`** — `TaskState` validators, `UNTRUSTED` execution gating, `IndependentVerifier`, and `_finalize_goal()` block false executor claims, omitted outputs (U01), weakened replans (U02), wrong numbers, duplicate JSON keys, and mid-commit tampering. *(Caveat: optional non-contracted fields like `row_count` are not verified, and legacy contractless low-level `TaskStateStore` calls remain permissive for backward test compatibility.)*
7. **Does the original acceptance contract survive replanning?** **Yes.** `RevenueTaskContract` is Pydantic `frozen=True`, persisted at `initialize_task()`, protected against modification in `TaskStateStore._save()`, and verified at `_finalize_goal()` regardless of how many replans occur (`test_u02_replan_cannot_drop_report_obligation`).
8. **Are the academic modules genuinely integrated?** **Yes at the software architecture level** — Verification, Goal Contracts, Task State, and Replanning Policy are tightly wired into `Orchestrator` alongside Planning and Execution. However, no formal academic document in the repository defines a Module 1 / Module 2 team split.
9. **How many automated tests actually pass today?** **91 out of 94 collected tests pass** (`91/91` offline tests in `4.89s`; `3/3` live Ollama tests fail in `0.39s` due to `B02` proxy 403).
10. **Does the live Ollama-based execution work?** **Not in the current proxy-configured audit shell (`0/3` live tests, live `demo_run.py` failed with HTTP 403)** due to `llm_client.py` routing `localhost:11434` through `HTTP_PROXY`. Native PowerShell confirmed Ollama + `qwen2.5:7b` is healthy locally; fixing `B02` is required to confirm live execution cleanly across all environments.
11. **What is the strongest reproducible demonstration?** **Demo 2 (`demo_run.py` controlled fault injection & retry recovery) paired with `test_u02_replan_cannot_drop_report_obligation`:** directly proves an agent claiming success on `99999.0` is recorded `untrusted`, rejected by exact Decimal math against `18250.75`, retried, recovered, verified by SHA-256 + goal contract, and that even a malicious replan dropping the report cannot falsely complete.
12. **What are the most serious technical weaknesses?** (1) `llm_client.py` loopback proxy failure (`B02`), (2) single-domain hardcoding to `revenue_v1` with hardcoded `date`/`revenue` verifier columns (`B07`), (3) `float` vs `Decimal` precision mismatch between official tool and verifier (`B05`), (4) no crash-resume (`Orchestrator` refuses existing state), (5) ID-only selective replanning without a dependency DAG (`B10`), and (6) loss of Attempt-1 tool-call details after retry (`B08`).
13. **Has the project genuinely reached the approximately 70% Phase-I milestone?** **Yes for Phase-I engineering implementation & integration**, which is solid and well-tested on the bounded `revenue_v1` prototype. **No for Phase-I academic/documentation packaging**, which still lacks Git/GitHub, Literature Survey, 9-chapter Report, and 12-slide PPT.
14. **What is the student's defensible individual contribution?** The **Independent Verification & Selective Replanning subsystem** (`verifier.py`, `policy.py`, contract/invariant models in `schemas.py`, evidence-gated preservation in `state_store.py`, and `_finalize_goal` wiring in `orchestrator.py`), backed by U01/U02 regression tests and Demo 2 — subject to formal faculty/team confirmation because Git history is absent.
15. **What research claims can currently be supported?** Only **architectural and deterministic-invariant claims** within the bounded `revenue_v1` workflow: that strict role separation, immutable caller-bound contracts, and read-only deterministic verification prevent false completion claims (including U01/U02) and support bounded retry/replanning with ID-based progress preservation.
16. **What research claims require additional experiments?** Any claim of statistical reliability improvement over baselines, reduced tool/token cost vs. full replanning, generalization across multiple domains or >5-step dependency horizons, or superiority across multiple LLM families.
17. **What must be fixed before SEE?** (1) Fix `B02` (`OllamaClient` loopback proxy handling) and re-run `94/94` tests + live demo; (2) Initialize Git & push to GitHub (`B01`); (3) Repair empty `AUDIT.md` link and stale doc/reference claims (`B03`); (4) Author missing SEE academic deliverables (Literature Survey, 9-chapter Report, 12-slide PPT, guide log); (5) Recommended quick polish: `B04`, `B05`, `B06`, `B08`.
18. **What can safely remain for Phase-II?** Multi-domain contract registry, DAG dependency scheduling & semantic replan deduplication, crash-resume with durable outbox journaling, OS-level isolation, token/LLM-call budgets, and large-scale comparative baseline/ablation benchmarking.
19. **What evidence is required for the report and presentation?** Fresh `94/94` pytest log (including 3/3 live Ollama), fresh live `demo_run.py` terminal capture, verified 10–15 paper bibliography with real DOIs, live GitHub repository URL, formal Module 1/2 team split, guide meeting records, and publication/patent progress notes.
20. **Is the project currently ready for Semester End Evaluation?** **Not unconditionally today — `CONDITIONALLY READY — SPECIFIC FIXES REQUIRED`.** The engineering core is strong and genuinely works offline, but fixing the live Ollama proxy bug (`B02`), cleaning broken documentation (`B03`), setting up Git/GitHub, and completing the missing SEE report/PPT/literature deliverables (`B01`) are essential before facing the examiner panel.

---

## 31. Final Verdict

### Verdict: **`CONDITIONALLY READY — SPECIFIC FIXES REQUIRED`**

AAFLHT is **not** a hollow prototype or documentation-only project: its core Python architecture (`3,735` LOC), deterministic `IndependentVerifier`, immutable `RevenueTaskContract`, and `91/91` passing offline regression tests represent genuine, high-integrity systems engineering for a bounded Phase-I prototype. However, it cannot be declared `READY FOR SEE` today because:

1. Live Ollama execution (`3/3` live tests + live CLI demo) fails in proxy-configured environments due to `OllamaClient` routing `localhost:11434` through `HTTP_PROXY` (`B02`).
2. Essential academic SEE artifacts — Git/GitHub repository history, Literature Survey, 9-chapter SEE Report, 12-slide PPT deck, and guide logs — are absent from the repository (`B01`).
3. Key review docs (`README.md` -> empty `AUDIT.md`, `rio_internship/README.md`, `implementation_reference_map.md`) contain broken links or factual discrepancies against the current source code (`B03`).

**No code, documentation, or repository modifications have been made.** Upon your review and explicit approval of the remediation plan in Section 26, we can execute the mandatory fixes (`B02`, `B03`, `B04–B08`, Git setup) cleanly and re-verify `94/94` tests and live Ollama execution.
