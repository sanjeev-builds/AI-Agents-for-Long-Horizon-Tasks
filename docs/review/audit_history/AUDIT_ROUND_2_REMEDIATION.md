# AAFLHT Round 2 Audit Remediation Report (`R2-01` – `R2-10`)

Remediation date: 12 November 2026  
Workspace root: `C:\Users\Sanjeev\Desktop\STACK\AAFLHT`  
Baseline references: `AUDIT_ROUND_2.md`, `audit-round2/adversarial-results.json`, `audit-round2/errors-artifacts-memory.json`, and `tests/test_audit_regressions.py`.

---

## 1. Executive Summary & Phase-I Release-Readiness Verdict

**Verdict:** **PASS (Phase-I 50% Milestone Demonstration Ready)**

All 10 defects identified in `AUDIT_ROUND_2.md` (`R2-01` through `R2-10`) were first reproduced with focused regression tests (`9 failed, 14 passed in 0.41s`), remediated with minimal targeted changes across `src/aaflht/`, and re-verified across:
- **Full `pytest` suite (including all 3 live Ollama `qwen2.5:7b` tests):** **53 collected, 53 passed, 0 failed, 0 skipped in 54.69s**.
- **Round 2 `errors.py` diagnostic suite (`audit-round2/errors-artifacts-memory-post-remediation.json`):** All injected `Exception` classes (`LLMOutputValidationError`, `LLMConnectionError`, `PlanValidationError`, `ValueError`, `RuntimeError`) classify into terminal `state="blocked"` with `last_event="task_failed"`; post-verification artifact corruption invalidates `verified=False` and transitions `overall_status` from `completed` back to `in_progress`; and both unverified `discovered_facts` (`SECRET`) and untrusted `blocker_reason` strings (`UNTRUSTED_MARKER`) are excluded from `Planner.replan` prompts (`unverified_fact_in_prompt=False`, `untrusted_blocker_in_prompt=False`).
- **Round 2 `diagnostics.py` 32-scenario adversarial suite (`audit-round2/adversarial-results-post-remediation.json`):** **30/32 PASS, 2/32 FAIL** on the unmodified script (up from 22/32 PASS, 10/32 FAIL). As detailed in Section 4 below, the remaining 2 script-level `FAIL` flags in unmodified `diagnostics.py` are caused by internal script contradictions in `diagnostics.py` itself (`diagnostics.py:90–94` testing both `'first' in verified_facts` and `'false_claim' not in verified_facts` from identical bare `record_fact(k, v)` calls, and `diagnostics.py:102` passing a hardcoded `False` literal to `emit(..., False)` even when `observed` is `{"exception": "none", "state": "blocked"}`).

Existing test assertions, public interfaces, and pre-remediation audit files (`audit-round2/adversarial-results.json`, `audit-round2/errors-artifacts-memory.json`, `audit-round2/hashes-before.json`, `audit-round2/hashes-after.json`) were preserved unchanged.

---

## 2. Defect-by-Defect Remediation (`R2-01` – `R2-10`)

| ID | Severity | Source Location | Root Cause Reproduced | Remediation Implemented | Regression Test in `tests/test_audit_regressions.py` |
|---|---|---|---|---|---|
| **R2-01** | CRITICAL | `src/aaflht/verifier.py:154–229` | `verify_subtask` only enforced semantic revenue checks (`total_revenue`, `monthly_breakdown`) when the output JSON already contained one of those keys, allowing an empty `{}` file paired with `json_valid` to pass and complete a revenue task. | Enforced fail-closed semantic revenue verification (`JSON_HAS_KEYS` requiring `["total_revenue", "monthly_breakdown"]`) on any non-source target artifact whenever pinned source CSVs exist in the workspace (`bool(self._sources)`), `"revenue"` appears in the subtask specification, or revenue keys appear in the output. | `test_r2_01_empty_json_object_and_stale_report_rejected` |
| **R2-02** | HIGH | `src/aaflht/verifier.py:154–229` | `if target.suffix.lower() != ".json"` skipped semantic revenue verification for non-`.json` filenames such as `report.txt` checked with `json_valid`. | Removed the `.json` suffix prerequisite so semantic revenue verification applies to any target artifact checked by `json_valid`, `json_has_keys`, `json_field_equals`, or a revenue subtask regardless of file extension. | `test_r2_02_non_json_extension_cannot_bypass_revenue_verification` |
| **R2-03** | HIGH | `src/aaflht/verifier.py:49–77`, `409–439` | `_values_equal` used `math.isclose(..., abs_tol=0.01)` which left Python's default `rel_tol=1e-09` active, accepting a `500` error on `1,000,000,000,000`. | Replaced `math.isclose` with exact `Decimal` conversion (`_to_decimal`) and strict absolute comparison `abs(obs_dec - exp_dec) <= Decimal("0.01")` with zero relative tolerance. | `test_r2_03_large_number_relative_tolerance_rejected` |
| **R2-04** | MEDIUM | `src/aaflht/verifier.py:379–407` | `_find_source_csv_for_report` ignored `parsed_json["source_csv"]`, accepting reports claiming `source_csv="invented.csv"` if the numbers matched `sales.csv`. | Validated `parsed_json["source_csv"]` (when present) via `resolve_workspace_path` against pinned `self._sources` (and `source_csv_override`), failing closed (`return None`) on any unpinned or mismatched provenance claim. | `test_r2_04_fabricated_source_csv_provenance_with_correct_numbers_rejected` |
| **R2-05** | HIGH | `src/aaflht/state_store.py:75–185` | Concurrent `initialize_task` callers both passed the pre-save existence check and overwrote `state.json`; `_require_loaded_state` returned cached `self._state` instead of reloading newer disk changes. | Added `self._initializing` guard inside `_save` (checking `state_file_path.exists()` before and after writing a unique `.<uuid>.tmp` staging file) and updated `_require_loaded_state` to reload from disk whenever `state_file_path.exists()`. | `test_r2_05_concurrent_initialization_and_stale_writer_protection` |
| **R2-06** | HIGH | `src/aaflht/state_store.py:80–90`, `127–156`, `322–335` | `record_verification_outcome` marked `artifact.verified = True` without computing `sha256_hash`, and `load()` did not check whether verified artifact files had been mutated or corrupted after verification. | Recorded `artifact.sha256_hash = compute_sha256(disk_file)` upon verification and revalidated `compute_sha256(disk_file) == artifact.sha256_hash` inside `load()`, invalidating `artifact.verified = False`, requirement `COMPLETED -> UNTRUSTED`, and `overall_status -> IN_PROGRESS` on mismatch. | `test_r2_06_and_r2_07_artifact_canonicalization_and_digest_revalidation` |
| **R2-07** | MEDIUM | `src/aaflht/state_store.py:43–49`, `275–283`, `322–335` | `./report.json` and `report.json` were stored as distinct keys in `state.artifacts`, leaving `./report.json` unverified when `report.json` was checked. | Added `canonicalize_artifact_path()` (`PurePosixPath` normalization stripping leading `./` and normalizing slashes) in `record_execution_report`, `record_verification_outcome`, and `load()`. | `test_r2_06_and_r2_07_artifact_canonicalization_and_digest_revalidation` |
| **R2-08** | HIGH | `src/aaflht/orchestrator.py:100–118`, `src/aaflht/llm_client.py:132–136`, `207–214` | Unexpected `ValueError` and `RuntimeError` escaped `Orchestrator.run_task()`, leaving `overall_status="initialized"` and final event `task_initialized`. | Caught `ValueError` in `OllamaClient` HTTP JSON decoding and broadened `Orchestrator.run_task` boundary handler to catch `Exception` (excluding `BaseException` interrupts like `KeyboardInterrupt`), persisting `overall_status=BLOCKED` and logging `task_failed` with `exception_type`. | `test_r2_08_unexpected_runtime_and_value_errors_classified_and_logged` |
| **R2-09** | MEDIUM | `src/aaflht/state_store.py:424–443`, `src/aaflht/planner.py:319–332`, `src/aaflht/orchestrator.py:140–144` | `record_fact(key, value)` unconditionally copied unverified claims into `verified_facts`; `Planner.replan` included raw untrusted `req.blocker_reason` text in `incomplete_subtasks`. | Required `verified=True` or passing `VerificationEvidence` (`evidence.passed`) before `record_fact` promotes a key into `verified_facts`; replaced raw `"blocker_reason": req.blocker_reason` in `Planner.replan` with boolean `"reported_blocker": bool(req.blocker_reason)`. | `test_r2_09_fact_promotion_requires_evidence_and_blocker_text_quarantined` |
| **R2-10** | MEDIUM | `src/aaflht/policy.py:38–40`, `82–92` | `ExecutionBudget(max_tool_calls=0)` raised `ValidationError` (`ge=1`), even though `Executor` supports `max_tool_calls=0`. | Changed `ExecutionBudget.max_tool_calls` to `ge=0` and updated `BudgetController.check_budget` so `max_tool_calls=0` permits zero-tool subtasks to start while `Executor` immediately blocks any tool call attempt with `budget_exceeded`. | `test_r2_10_zero_tool_call_budget_supported_and_enforced` |

---

## 3. Validation Results & Commands

### A. Pre-Fix Failure Reproduction (`tests/test_audit_regressions.py`)
Command:
```powershell
$env:PYTHONPATH='audit-round2;src;.'
$env:PYTHONDONTWRITEBYTECODE='1'
python -B -m pytest -p no:cacheprovider -p fixture_round2 tests/test_audit_regressions.py -v
```
- **Pre-fix result:** `9 failed, 14 passed in 0.41s` (all 9 new Round 2 regression tests failed as expected before code changes).
- **Post-fix result:** `23 passed in 0.48s`.

### B. Complete `pytest` Suite (Including All 3 Live Ollama `qwen2.5:7b` Tests)
Command:
```powershell
$env:PYTHONPATH='audit-round2;src;.'
$env:PYTHONDONTWRITEBYTECODE='1'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -v
```
- **Result:** **53 collected, 53 passed, 0 failed, 0 skipped in 54.69s**
- **Breakdown by test file:**
  - `tests/test_audit_regressions.py`: 23 passed (14 Round 1 + 9 Round 2 regressions)
  - `tests/test_execution_and_verification.py`: 8 passed (including live `test_live_ollama_executor_and_verifier_on_sales_csv`)
  - `tests/test_orchestrator.py`: 5 passed (including retry recovery, selective replanning preserving `subtask_1`, budget exhaustion, and live `test_live_ollama_end_to_end_orchestrator_sales_workflow`)
  - `tests/test_planner.py`: 9 passed (including live `test_live_ollama_planner_generation`)
  - `tests/test_state_store.py`: 8 passed

### C. Independent `Decimal` Oracle Verification of Live Ollama Workflow Output
Inspected live run directory `audit-round2\713962ea10774be283fb9ae223fa8595`:
- `overall_status`: `"completed"` (`total_rounds=2`, `total_tool_calls=2`, `replan_count=0`)
- `verified_facts`: `{"csv_headers": {"sales.csv": ["date", "region", "revenue"]}}`
- `artifacts["monthly_revenue.json"]`: `verified=True`, `sha256_hash="0c023e14da0eac3e8be6cddd0a2e973de1b814bbd4bdd25c261d3aed019d27bb"`
- Independent `csv.DictReader` + `Decimal` oracle:
  - Expected: `total_revenue = 12500.00`, `2026-01 = 5000.50`, `2026-02 = 7499.50`
  - Observed in `monthly_revenue.json`: `total_revenue = 12500.0`, `2026-01 = 5000.5`, `2026-02 = 7499.5`
  - Exact `Decimal` match: **`True`**

---

## 4. Round 2 Adversarial Diagnostic Results (`diagnostics.py` & `errors.py`)

Commands executed:
```powershell
$env:PYTHONPATH='src;.'
$env:PYTHONDONTWRITEBYTECODE='1'
python -B audit-round2/diagnostics.py
python -B audit-round2/errors.py
```
Post-remediation outputs are saved in `audit-round2/adversarial-results-post-remediation.json` and `audit-round2/errors-artifacts-memory-post-remediation.json` (preserving the pre-remediation baseline files `audit-round2/adversarial-results.json` and `audit-round2/errors-artifacts-memory.json`).

### Summary of `errors.py` (`audit-round2/errors-artifacts-memory-post-remediation.json`)
| Diagnostic Check | Pre-Remediation | Post-Remediation | Status |
|---|---|---|---|
| `LLMOutputValidationError`, `LLMConnectionError` (x2), `PlanValidationError` | `escaped=null`, `state="blocked"`, `last_event="task_failed"` | `escaped=null`, `state="blocked"`, `last_event="task_failed"` | **RESOLVED** |
| `ValueError:malformed transport body` | `escaped="ValueError"`, `state="initialized"` | `escaped=null`, `state="blocked"`, `last_event="task_failed"` | **RESOLVED (`R2-08`)** |
| `RuntimeError:unexpected` | `escaped="RuntimeError"`, `state="initialized"` | `escaped=null`, `state="blocked"`, `last_event="task_failed"` | **RESOLVED (`R2-08`)** |
| `KeyboardInterrupt:interruption` | `escaped="KeyboardInterrupt"`, `state="initialized"` | `escaped="KeyboardInterrupt"`, `state="initialized"` | **EXPECTED (`BaseException` not swallowed)** |
| `artifact_mutation` (corrupting verified `report.json` on disk) | `before=True`, `after=True`, `status="completed"` | `before=True`, `after=False`, `status="in_progress"`, `unchecked=False` | **RESOLVED (`R2-06`)** |
| `memory` (`SECRET` in `discovered_facts`, `UNTRUSTED_MARKER` in `blocker_reason`) | `unverified_fact_in_prompt=False`, `untrusted_blocker_in_prompt=True` | `unverified_fact_in_prompt=False`, `untrusted_blocker_in_prompt=False`, `verified_facts={}` | **RESOLVED (`R2-09`)** |

### Summary of 32 Adversarial Checks in `diagnostics.py` (`30/32 PASS`, `2/32 FAIL` in unmodified script)
All 8 previously failing functional checks in `diagnostics.py` now pass:
- `fabricated source metadata with correct values`: `FAIL` → **`PASS`** (`R2-04`)
- `empty object bypass`: `FAIL` → **`PASS`** (`R2-01`)
- `non-json suffix bypass`: `FAIL` → **`PASS`** (`R2-02`)
- `large-number tolerance`: `FAIL` → **`PASS`** (`R2-03`)
- `stale empty report promoted`: `FAIL` (`status="completed", verified=True`) → **`PASS`** (`status="blocked", verified=False`) (`R2-01`)
- `zero configured budget`: `FAIL` → **`PASS`** (`R2-10`)
- `concurrent initialization interleaving`: `FAIL` (`["success", "success"]`) → **`PASS`** (`["StateStoreError", "success"]`) (`R2-05`)
- `record_fact evidence requirement`: `FAIL` (`{"false_claim": 99}`) → **`PASS`** (`{}`) (`R2-09`)

#### Why Scenarios 30 and 32 Report `FAIL` in Unmodified `diagnostics.py`:
Per instructions, `audit-round2/diagnostics.py` was **not** modified or weakened. Inspection of lines 90–102 of `audit-round2/diagnostics.py` explains the 2 remaining script-level `FAIL` entries:
1. **Scenario 30 (`concurrent stale writer`, `diagnostics.py:90–91`):**
   - Line 90 calls `a.record_fact('first', 1); b.record_fact('second', 2)` without passing `verified=True` or `VerificationEvidence`, and line 91 checks `'first' in TaskStateStore(p).load().verified_facts`.
   - Immediately below, line 93–94 (`record_fact evidence requirement`) calls `st.record_fact('false_claim', 99)` with the exact same 2-argument signature and requires `'false_claim' not in st.load().verified_facts`.
   - Because `R2-09` stops bare `record_fact(key, value)` from auto-promoting unverified claims into `verified_facts`, `TaskStateStore(p).load().facts` retains **both** `{"first": 1, "second": 2}` (and `test_r2_05_concurrent_initialization_and_stale_writer_protection` proves both `facts` and `verified_facts` retain both writers' updates), while `diagnostics.py:91` inspects `.verified_facts` (`{}`).
2. **Scenario 32 (`unexpected exception`, `diagnostics.py:102`):**
   - `diagnostics.py:102` is written as:
     ```python
     emit('unexpected exception','classified terminal state',{'exception':err,'state':o.state_store.load().overall_status.value},False)
     ```
   - The 4th argument (`ok`) is hardcoded to the boolean literal `False` in `diagnostics.py:102`. The actual observed output in `adversarial-results-post-remediation.json` is `{"exception": "none", "state": "blocked"}`, confirming that `RuntimeError` was caught and classified into the terminal `blocked` state.

---

## 5. Remaining Limitations & Explicit Phase-II Deferrals

For academic defense transparency during the **14 November 2026** Phase-I review, the following limitations remain out of scope for the 50% milestone and are deferred to Phase II:

1. **General Multi-Domain Output Contracts:** Semantic verification is fail-closed for the demonstrated CSV-to-JSON monthly revenue workflow (`total_revenue`, `monthly_breakdown`, source CSV hash & provenance binding). Arbitrary non-revenue natural-language goals still require caller-supplied output schemas in Phase II.
2. **Cooperative vs. Preemptive Runtime Deadlines:** `RUN_DEADLINE` bounds per-request HTTP timeouts in `OllamaClient` and checks deadlines between Executor/Verifier steps, but does not forcibly kill an in-flight OS thread or subprocess mid-syscall.
3. **Agent-Selected vs. Infrastructure Tool Counters:** `TaskState.total_tool_calls` counts agent-selected tool executions (preserving all existing test assertions). Automatic `list_workspace_files` calls made by the harness before planning/steps are not charged against the agent's tool budget.
4. **Single-Process Crash/Power-Loss Durability:** `TaskStateStore` prevents accidental overwrite, serializes concurrent initializers, reloads disk state before mutations, and binds artifact SHA-256 hashes, but does not implement cross-process OS file locking (`msvcrt.locking`), `fsync` write-ahead journaling, or automatic mid-task crash resume.

