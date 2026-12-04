# Implementation Evidence: Acceptance Contract, Independent Verifier & Persistent Task State

**Project:** AI Agents for Long-Horizon Tasks (AAFLHT) — Phase-I Prototype  
**Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`  
**Student:** Sanjeev Kumar (`R23EA106`), REVA University  

This document maps the exact files, classes, methods, and line numbers in `src/aaflht/` that implement the three core pillars of the Phase-I system.

---

## 1. Goal-Level Acceptance Contract (`src/aaflht/schemas.py` & `src/aaflht/orchestrator.py`)

### Key Classes in `src/aaflht/schemas.py`
- **`RevenueTaskSpec`** (`lines 223–242`):
  - Frozen, extra-fields-forbidden (`ConfigDict(extra="forbid", frozen=True)`) caller request specifying:
    - `kind: Literal["revenue_v1"] = "revenue_v1"`
    - `source_csv: str = "sales.csv"`
    - `output_json: str = "monthly_revenue.json"`
  - Validates that both `source_csv` and `output_json` are safe workspace-relative paths (`_validate_contract_path`).
- **`RevenueTaskContract`** (`lines 245–261`):
  - Inherits from `RevenueTaskSpec` and binds the runtime environment before planning or execution:
    - `workspace_root: str` — Resolved physical path of the workspace directory.
    - `source_sha256: str | None` — Pinned pre-execution SHA-256 hex digest of `source_csv`.
    - `fingerprint() -> str` — Deterministic SHA-256 over the canonical JSON representation of the bound contract.
- **`GoalVerification`** (`lines 264–271`):
  - Immutable record of the final goal-level verification gate:
    - `contract_sha256: str`
    - `source_sha256: str | None`
    - `output_sha256: str | None`
    - `verification: VerificationEvidence` (`subtask_id="__goal_contract__"`)

### Contract Lifecycle in `src/aaflht/orchestrator.py`
- **`Orchestrator.__init__(..., acceptance: RevenueTaskSpec | None = RevenueTaskSpec())`** (`lines 66–88`):
  - Receives the caller's explicit `RevenueTaskSpec` (never inferred from natural-language prompt text or LLM output).
- **`Orchestrator._run_task()`** (`lines 119–162`):
  - Refuses execution (`UNSUPPORTED_GOAL_CONTRACT` -> `TaskOverallStatus.BLOCKED`) if `acceptance is None`.
  - Calls `contract = self.verifier.bind_contract(self.acceptance)` before any LLM call and persists `acceptance_contract=contract` via `self.state_store.initialize_task()`.
  - Blocks immediately (`UNSATISFIED_GOAL_CONTRACT`) if `contract.source_sha256 is None` (missing input file).
- **`Orchestrator._finalize_goal()`** (`lines 324–370`):
  - Executed only after all planned subtasks reach `RequirementStatus.COMPLETED`.
  - Calls `goal = self.verifier.verify_goal_contract(state.acceptance_contract)` and `state = self.state_store.record_goal_verification(goal)`.
  - Emits `goal_verification_completed` followed by `task_completed` (if passed) or `task_blocked` (if failed).

---

## 2. Independent Deterministic Verifier (`src/aaflht/verifier.py`)

### Key Class: `IndependentVerifier` (`lines 112–832`)
- **`__init__(self, workspace_dir: str | Path)`** (`lines 118–126`):
  - Resolves `workspace_dir` and pins SHA-256 digests (`self._sources`) of all existing workspace `.csv` files before the Planner or Executor runs.
- **`bind_contract(self, spec: RevenueTaskSpec) -> RevenueTaskContract`** (`lines 136–151`):
  - Verifies that `spec.source_csv` and `spec.output_json` resolve to distinct paths inside `workspace_dir` and binds the pre-execution `source_sha256`.
- **`verify_subtask(self, subtask: SubtaskSpec) -> VerificationEvidence`** (`lines 285–315`):
  - Evaluates every `VerificationRule` in `subtask.acceptance_criteria` (`file_exists`, `file_contains`, `json_valid`, `json_has_keys`, `json_field_equals`, `command_output_contains`, `file_unchanged`) and also triggers revenue semantic verification (`_should_verify_revenue_semantics`) whenever a subtask or artifact targets the revenue report.
- **`_reference_revenue(self, source: Path) -> dict[str, Any]`** (`lines 502–528`):
  - Re-verifies that `compute_sha256(source) == self._sources[source]` (detecting any mid-run tampering with `sales.csv`).
  - Independently parses `source` using Python's `csv.DictReader` and `decimal.Decimal` (never calling the Executor's `compute_csv_monthly_aggregation` helper) to compute exact `total_revenue` and `monthly_breakdown`.
- **`_values_equal(observed, expected)`** (`lines 67–92`):
  - Compares numerical totals using `Decimal` arithmetic (`DECIMAL_TOLERANCE = Decimal("0.01")`) and rejects `bool`, `str`, `None`, or `NaN`/`Infinity` substitutes.
- **`verify_goal_contract(self, contract: RevenueTaskContract) -> GoalVerification`** (`lines 153–283`):
  - Independently checks:
    1. Workspace root matches `contract.workspace_root`.
    2. Pinned `source_csv` still exists and matches `contract.source_sha256`.
    3. Required `output_json` exists and is a valid JSON object with no duplicate keys (`object_pairs_hook=_reject_duplicates`) and no `NaN`/`Infinity` constants.
    4. Required keys (`source_csv`, `total_revenue`, `monthly_breakdown`) exist and `source_csv` resolves to the exact contracted input file.
    5. `total_revenue` and every month in `monthly_breakdown` match `_reference_revenue(source)` via `Decimal` comparison.
    6. Neither `source_csv` nor `output_json` changed bytes during verification (`output_sha256` pinned from the exact bytes parsed).

---

## 3. Persistent Authoritative Task State (`src/aaflht/state_store.py` & `src/aaflht/schemas.py`)

### Key Model: `TaskState` (`src/aaflht/schemas.py`, `lines 274–361`)
- Stores `task_id`, `user_goal`, `acceptance_contract`, `goal_verification`, `overall_status`, `plan_version`, `replan_count`, `total_rounds`, `total_tool_calls`, `requirements` (`dict[str, RequirementRecord]`), `artifacts` (`dict[str, ArtifactRecord]`), and `verified_facts`.
- **`validate_overall_completion` (`@model_validator(mode="after")`, `lines 317–360`)**:
  - Enforces that `overall_status == TaskOverallStatus.COMPLETED` is **impossible** unless:
    - Every requirement in `requirements` has `status == RequirementStatus.COMPLETED` with passing `verification_evidence`.
    - When `acceptance_contract is not None`: `goal_verification` is present, `goal_verification.verification.passed is True`, `contract_sha256 == acceptance_contract.fingerprint()`, `source_sha256 == acceptance_contract.source_sha256`, and `artifacts[acceptance_contract.output_json]` is marked `verified=True` with matching `output_sha256`.

### Key Class: `TaskStateStore` (`src/aaflht/state_store.py`, `lines 97–543`)
- **Single-Writer Enforcement (`_ensure_orchestrator_caller`, `lines 110–116`)**:
  - Every mutating method requires `caller_role="orchestrator"`, preventing `Planner` or `Executor` from mutating state directly.
- **Immutable Contract Enforcement & Atomic Save (`_save`, `lines 118–159`)**:
  - Uses NTFS hard-link exclusive creation (`os.link`) on initial creation (`creating=True`) so concurrent or duplicate initializations cannot overwrite an existing task state.
  - On every update, checks:
    ```python
    if previous is not None and validated.acceptance_contract != previous.acceptance_contract:
        raise StateStoreError("Task acceptance_contract is immutable and cannot be replaced.")
    ```
  - Writes to a temporary file and atomically replaces `state_file_path` (`os.replace`).
- **Untrusted Execution Recording (`record_execution_report`, `lines 282–329`)**:
  - Regardless of `report.claimed_success`, sets `req.status = RequirementStatus.UNTRUSTED` (or `BLOCKED` if a blocker was reported) and marks reported artifacts `verified=False`.
- **Subtask Verification Outcome (`record_verification_outcome`, `lines 331–388`)**:
  - Sets `req.status = RequirementStatus.COMPLETED` only when `evidence.passed is True`, records SHA-256 hashes for verified target files, and promotes `discovered_facts` into `verified_facts` only after verification passes.
  - Does **not** set `overall_status = COMPLETED` when `state.acceptance_contract is not None`, deferring overall completion to `record_goal_verification()`.
- **Goal-Contract Commit (`record_goal_verification`, `lines 390–433`)**:
  - Re-verifies the contract fingerprint, live `source_csv` SHA-256, and live `output_json` SHA-256 on disk before setting `overall_status = TaskOverallStatus.COMPLETED`.
- **Integrity Recheck on Load (`load`, `lines 161–188` & `_recheck_artifact_integrity`, `lines 46–95`)**:
  - Every `load()` re-computes SHA-256 digests of verified artifacts and contracted source/output files on disk; if any file was modified or deleted after completion, `goal_verification` is invalidated and `overall_status` is downgraded from `COMPLETED` to `IN_PROGRESS`.

