"""
Typed Pydantic Data Schemas for AAFLHT.

Why this module exists:
-----------------------
In long-horizon agent systems (PLAN-AND-ACT, LongHorizon-Harness), hallucinated
state transitions and malformed LLM outputs are major sources of failure.
This module defines strict Pydantic v2 models that act as contracts between:
  1. Planner   -> produces `TaskPlan` containing `SubtaskSpec` & `VerificationRule`s.
  2. Executor  -> produces `ExecutionReport` (whose `claimed_success` is UNTRUSTED).
  3. Verifier  -> produces `VerificationEvidence` from deterministic read-only checks.
  4. StateStore -> persists `TaskState` and enforces that a requirement can ONLY
                   reach `RequirementStatus.COMPLETED` when backed by passing
                   `VerificationEvidence`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
import hashlib
import json
from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class RequirementStatus(str, Enum):
    """
    Lifecycle states for a single subtask/requirement in the Task State Store.

    - PENDING:   Not yet executed, or queued for retry.
    - UNTRUSTED: Executor ran (and may have claimed success), OR verification failed;
                 has NOT passed independent read-only verification.
    - COMPLETED: Independently verified with passing `VerificationEvidence`.
    - BLOCKED:   Cannot proceed due to an environmental blocker or exhausted retries.
    """

    PENDING = "pending"
    UNTRUSTED = "untrusted"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class MilestoneStatus(str, Enum):
    """Lifecycle states for a hierarchical milestone in Phase II-A."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class TaskOverallStatus(str, Enum):
    """High-level lifecycle status of the entire long-horizon task."""

    INITIALIZED = "initialized"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    CLARIFICATION_REQUIRED = "clarification_required"
    APPROVAL_REQUIRED = "approval_required"
    RESUMING = "resuming"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    BUDGET_EXCEEDED = "budget_exceeded"
    CANCELLED = "cancelled"


class VerificationCheckType(str, Enum):
    """
    Supported deterministic, read-only verification check types (Section 4.D).
    """

    FILE_EXISTS = "file_exists"
    FILE_CONTAINS = "file_contains"
    JSON_VALID = "json_valid"
    JSON_HAS_KEYS = "json_has_keys"
    JSON_FIELD_EQUALS = "json_field_equals"
    COMMAND_OUTPUT_CONTAINS = "command_output_contains"
    FILE_UNCHANGED = "file_unchanged"


class VerificationRule(BaseModel):
    """
    A single deterministic acceptance criterion attached to a subtask.

    Examples:
    - check_type=FILE_EXISTS, target_path="monthly_revenue.json"
    - check_type=JSON_HAS_KEYS, target_path="monthly_revenue.json",
      expected_value=["total_revenue", "monthly_breakdown"]
    - check_type=JSON_FIELD_EQUALS, target_path="monthly_revenue.json",
      expected_value={"field": "total_revenue", "value": 12500.0}
    """

    model_config = ConfigDict(extra="forbid")

    check_type: VerificationCheckType
    target_path: str = Field(..., min_length=1, description="Workspace-relative target path or check target")
    expected_value: str | int | float | bool | list[str] | dict[str, Any] | None = Field(
        default=None,
        description="Expected value/keys/substring depending on check_type",
    )
    description: str = Field(default="", description="Human-readable explanation of this criterion")


class VerificationCheckResult(BaseModel):
    """Result of executing a single deterministic `VerificationRule`."""

    model_config = ConfigDict(extra="forbid")

    check_type: VerificationCheckType
    target_path: str = Field(..., min_length=1)
    passed: bool
    observed_value: Any = None
    details: str = Field(..., min_length=1, description="Concrete observation explaining pass/fail")


class VerificationEvidence(BaseModel):
    """
    Independent read-only Verifier report for a single subtask.

    Architectural invariant enforced by `validate_evidence_consistency`:
    - `check_results` must contain at least one check result.
    - `passed` can be True ONLY if every check in `check_results` has `passed=True`.
    """

    model_config = ConfigDict(extra="forbid")

    subtask_id: str = Field(..., min_length=1)
    verified_at: datetime = Field(default_factory=utc_now)
    passed: bool
    check_results: list[VerificationCheckResult] = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_evidence_consistency(self) -> VerificationEvidence:
        all_checks_passed = all(result.passed for result in self.check_results)
        if self.passed and not all_checks_passed:
            raise ValueError(
                "VerificationEvidence.passed cannot be True when one or more check_results failed."
            )
        if not self.passed and all_checks_passed:
            raise ValueError(
                "VerificationEvidence.passed cannot be False when all check_results passed."
            )
        return self


class ToolCallRecord(BaseModel):
    """Record of a single constrained tool invocation by the Executor."""

    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(..., min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    output: str = Field(default="")
    succeeded: bool
    executed_at: datetime = Field(default_factory=utc_now)


class ExecutionReport(BaseModel):
    """
    Structured report returned by the Executor after attempting one subtask.

    IMPORTANT: `claimed_success` is the Executor's self-assessment and is NEVER
    sufficient to mark a requirement as `COMPLETED`.
    """

    model_config = ConfigDict(extra="forbid")

    budget_exceeded_reason: str | None = None
    subtask_id: str = Field(..., min_length=1)
    claimed_success: bool
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    output_summary: str = Field(..., min_length=1)
    blocker_reason: str | None = None
    discovered_facts: dict[str, Any] = Field(default_factory=dict)
    produced_artifacts: list[str] = Field(default_factory=list)
    completed_at: datetime = Field(default_factory=utc_now)


class MilestoneSpec(BaseModel):
    """High-level milestone node in a hierarchical task decomposition (Phase II-A)."""

    model_config = ConfigDict(extra="forbid")

    milestone_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    depends_on: list[str] = Field(
        default_factory=list,
        description="Upstream milestone_ids that must be COMPLETED before this milestone starts",
    )
    required: bool = Field(
        default=True,
        description="Whether this milestone is mandatory for task completion",
    )
    expected_deliverables: list[str] = Field(
        default_factory=list,
        description="Workspace-relative artifact paths produced by this milestone",
    )
    max_subtasks: int = Field(default=8, ge=1, le=30)


class MilestonePlan(BaseModel):
    """Milestone-level plan produced during progressive hierarchical planning."""

    model_config = ConfigDict(extra="forbid")

    plan_version: int = Field(default=1, ge=1)
    goal_summary: str = Field(..., min_length=1)
    reasoning: str = Field(default="")
    milestones: list[MilestoneSpec] = Field(..., min_length=1)


class MilestoneRecord(BaseModel):
    """Authoritative state of a hierarchical milestone in TaskState."""

    model_config = ConfigDict(extra="forbid")

    milestone_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    depends_on: list[str] = Field(default_factory=list)
    required: bool = Field(default=True)
    expected_deliverables: list[str] = Field(default_factory=list)
    status: MilestoneStatus = Field(default=MilestoneStatus.PENDING)
    subtask_ids: list[str] = Field(default_factory=list)
    refined: bool = Field(default=False)
    plan_version: int = Field(default=1, ge=1)
    updated_at: datetime = Field(default_factory=utc_now)


class SubtaskSpec(BaseModel):
    """Specification of a planned subtask produced by the Planner."""

    model_config = ConfigDict(extra="forbid")

    subtask_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    acceptance_criteria: list[VerificationRule] = Field(..., min_length=1)
    requirement_id: str | None = Field(
        default=None,
        description="Optional stable requirement identity decoupled from LLM subtask_id",
    )
    depends_on: list[str] = Field(
        default_factory=list,
        description="Optional list of upstream subtask_ids that must be COMPLETED first",
    )
    milestone_id: str | None = Field(
        default=None,
        description="Optional parent milestone_id in hierarchical plans",
    )
    required: bool = Field(
        default=True,
        description="Whether this subtask is required or optional",
    )
    artifact_dependencies: list[str] = Field(
        default_factory=list,
        description="Workspace-relative artifact paths that must be verified/pinned before execution",
    )
    max_attempts: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="Optional per-subtask execution attempt cap",
    )


class MilestoneRefinement(BaseModel):
    """Bounded subtask expansion for a single milestone during progressive planning."""

    model_config = ConfigDict(extra="forbid")

    milestone_id: str = Field(..., min_length=1)
    reasoning: str = Field(default="")
    subtasks: list[SubtaskSpec] = Field(..., min_length=1)


def compute_stable_requirement_id(spec: SubtaskSpec) -> str:
    """
    Derive a deterministic, stable requirement identity from the subtask's
    machine-checkable acceptance criteria (target paths, check types, expected values).

    Renaming `subtask_id` or prose wording while preserving identical verifiable
    obligations yields the same `requirement_id`; changing target obligations
    yields a distinct `requirement_id`.
    """
    normalized_rules = sorted(
        (
            rule.check_type.value,
            PurePosixPath(rule.target_path.strip().replace("\\", "/")).as_posix(),
            json.dumps(rule.expected_value, sort_keys=True, separators=(",", ":")),
        )
        for rule in spec.acceptance_criteria
    )
    digest = hashlib.sha256(
        json.dumps(normalized_rules, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"req_{digest[:16]}"


class TaskPlan(BaseModel):
    """Structured plan decomposed from a natural-language user goal (flat or hierarchical)."""

    model_config = ConfigDict(extra="forbid")

    plan_version: int = Field(default=1, ge=1)
    goal_summary: str = Field(..., min_length=1)
    reasoning: str = Field(default="")
    milestones: list[MilestoneSpec] = Field(default_factory=list)
    subtasks: list[SubtaskSpec] = Field(..., min_length=1)


class RequirementRecord(BaseModel):
    """
    Authoritative state of a single requirement/subtask in the Task State Store.

    Architectural invariants enforced by `validate_status_invariants`:
    1. `status == COMPLETED` requires non-null `verification_evidence` with
       `verification_evidence.passed == True` and matching `subtask_id`.
    2. `status == BLOCKED` requires a non-empty `blocker_reason`.
    """

    model_config = ConfigDict(extra="forbid")

    subtask_id: str = Field(..., min_length=1)
    requirement_id: str | None = None
    milestone_id: str | None = None
    depends_on: list[str] = Field(default_factory=list)
    artifact_dependencies: list[str] = Field(default_factory=list)
    required: bool = Field(default=True)
    max_attempts: int | None = Field(default=None, ge=1, le=10)
    plan_version: int = Field(default=1, ge=1)
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    status: RequirementStatus = Field(default=RequirementStatus.PENDING)
    acceptance_criteria: list[VerificationRule] = Field(..., min_length=1)
    attempts: int = Field(default=0, ge=0)
    last_execution_report: ExecutionReport | None = None
    attempt_history: list[ExecutionReport] = Field(default_factory=list)
    verification_evidence: VerificationEvidence | None = None
    verification_history: list[VerificationEvidence] = Field(default_factory=list)
    blocker_reason: str | None = None
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_status_invariants(self) -> RequirementRecord:
        if self.status == RequirementStatus.COMPLETED:
            if self.verification_evidence is None:
                raise ValueError(
                    f"Requirement '{self.subtask_id}' cannot be marked COMPLETED "
                    "without independent VerificationEvidence."
                )
            if not self.verification_evidence.passed:
                raise ValueError(
                    f"Requirement '{self.subtask_id}' cannot be marked COMPLETED "
                    "because VerificationEvidence.passed is False."
                )
            if self.verification_evidence.subtask_id != self.subtask_id:
                raise ValueError(
                    f"VerificationEvidence subtask_id '{self.verification_evidence.subtask_id}' "
                    f"does not match requirement subtask_id '{self.subtask_id}'."
                )

        if self.status == RequirementStatus.BLOCKED:
            if not self.blocker_reason or not self.blocker_reason.strip():
                raise ValueError(
                    f"Requirement '{self.subtask_id}' cannot be marked BLOCKED "
                    "without a non-empty blocker_reason."
                )
        return self


class ArtifactRecord(BaseModel):
    """Metadata record for an output file or artifact tracked in task state."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(..., min_length=1, description="Workspace-relative file path")
    description: str = Field(default="")
    produced_by_subtask: str = Field(..., min_length=1)
    verified: bool = Field(default=False)
    sha256_hash: str | None = None
    updated_at: datetime = Field(default_factory=utc_now)


def _validate_relative_contract_path(value: str) -> str:
    value = value.strip().replace("\\", "/")
    path = PurePosixPath(value)
    if (
        not value
        or value.startswith(("/", "~"))
        or ":" in value
        or "\x00" in value
        or ".." in path.parts
        or path.as_posix() == "."
    ):
        raise ValueError("Contract paths must be workspace-relative files")
    return path.as_posix()


class RevenueTaskSpec(BaseModel):
    """Trusted application request, never generated by the Planner.

    The default is the application's supported sales.csv -> monthly_revenue.json
    profile with configurable CSV column mappings (`date_column`, `amount_column`).
    Natural-language goal text does not select or alter this profile.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["revenue_v1"] = "revenue_v1"
    source_csv: str = "sales.csv"
    output_json: str = "monthly_revenue.json"
    date_column: str = Field(default="date", min_length=1)
    amount_column: str = Field(default="revenue", min_length=1)

    @field_validator("source_csv", "output_json")
    @classmethod
    def relative_file(cls, value: str) -> str:
        return _validate_relative_contract_path(value)

    @field_validator("date_column", "amount_column")
    @classmethod
    def clean_column_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "\x00" in cleaned:
            raise ValueError("Column name must be a non-empty string")
        return cleaned

    @model_validator(mode="after")
    def distinct_paths_and_columns(self):
        if self.source_csv == self.output_json:
            raise ValueError("Contract input and output must be distinct")
        if self.date_column == self.amount_column:
            raise ValueError("Contract date_column and amount_column must be distinct")
        return self


class RevenueTaskContract(RevenueTaskSpec):
    """Immutable request bound to the actual workspace and pre-execution input."""

    workspace_root: str
    # None explicitly records missing input; it can never satisfy completion.
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @property
    def source_path(self) -> str:
        return self.source_csv

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode("utf-8")).hexdigest()


class StructuredJsonTaskSpec(BaseModel):
    """Second explicitly supported, deterministically verifiable task domain (`structured_json_v1`).

    Reads a JSON array of objects (`source_json`), groups numeric `value_field` totals
    by `group_by_field` using exact Decimal arithmetic, and writes a verified summary
    JSON report (`output_json`).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["structured_json_v1"] = "structured_json_v1"
    source_json: str = "records.json"
    output_json: str = "category_summary.json"
    group_by_field: str = Field(default="category", min_length=1)
    value_field: str = Field(default="amount", min_length=1)

    @field_validator("source_json", "output_json")
    @classmethod
    def relative_file(cls, value: str) -> str:
        return _validate_relative_contract_path(value)

    @field_validator("group_by_field", "value_field")
    @classmethod
    def clean_field_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "\x00" in cleaned:
            raise ValueError("Field name must be a non-empty string")
        return cleaned

    @model_validator(mode="after")
    def distinct_paths_and_fields(self):
        if self.source_json == self.output_json:
            raise ValueError("Contract input and output must be distinct")
        if self.group_by_field == self.value_field:
            raise ValueError("Contract group_by_field and value_field must be distinct")
        return self


class StructuredJsonTaskContract(StructuredJsonTaskSpec):
    """Immutable bound contract for `structured_json_v1`."""

    workspace_root: str
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @property
    def source_path(self) -> str:
        return self.source_json

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode("utf-8")).hexdigest()


class StructuredDocTaskSpec(BaseModel):
    """Domain 3 (`structured_doc_v1`): Multi-document structured extraction & consolidation.

    Extracts declared `KEY: VALUE` fields from multiple pinned text/markdown source
    documents into a consolidated JSON report with verifiable source filename & verbatim
    evidence traceability. Subjective prose quality is NOT claimed as deterministically verifiable.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["structured_doc_v1"] = "structured_doc_v1"
    source_docs: list[str] = Field(..., min_length=1)
    output_json: str = "consolidated_report.json"
    required_fields: list[str] = Field(..., min_length=1)

    @field_validator("output_json")
    @classmethod
    def relative_output(cls, value: str) -> str:
        return _validate_relative_contract_path(value)

    @field_validator("source_docs")
    @classmethod
    def relative_sources(cls, values: list[str]) -> list[str]:
        cleaned = [_validate_relative_contract_path(v) for v in values]
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("source_docs must not contain duplicates")
        return cleaned

    @model_validator(mode="after")
    def distinct_output(self):
        if self.output_json in self.source_docs:
            raise ValueError("output_json must be distinct from source_docs")
        return self


class StructuredDocTaskContract(StructuredDocTaskSpec):
    """Immutable bound contract for `structured_doc_v1` pinning every source document's SHA-256."""

    workspace_root: str
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_doc_hashes: dict[str, str] = Field(default_factory=dict)

    @property
    def source_path(self) -> str:
        return self.source_docs[0]

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode("utf-8")).hexdigest()


class ControlledCodeTaskSpec(BaseModel):
    """Domain 4 (`controlled_code_v1`): Isolated Python module repair verified by external trusted tests.

    Security invariant (Priority 1):
    - Untrusted model-generated code (`execution_trust='untrusted_generated'`, the default)
      ALWAYS requires OS container isolation (`require_container=True`) and fails closed when
      Docker is unavailable.
    - Host-subprocess fallback is permitted ONLY when the caller explicitly declares
      `execution_trust='trusted_fixture'` AND `require_container=False` for trusted local
      demonstration/test fixtures — never for untrusted model-generated code.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["controlled_code_v1"] = "controlled_code_v1"
    target_module: str = "math_utils.py"
    output_json: str = "code_verification_report.json"
    trusted_test_path: str = Field(..., min_length=1)
    require_container: bool = True
    execution_trust: Literal["untrusted_generated", "trusted_fixture"] = "untrusted_generated"

    @field_validator("target_module", "output_json")
    @classmethod
    def relative_ws_files(cls, value: str) -> str:
        return _validate_relative_contract_path(value)

    @model_validator(mode="after")
    def enforce_container_for_untrusted_code(self):
        if self.execution_trust == "untrusted_generated" and not self.require_container:
            raise ValueError(
                "Untrusted model-generated code (execution_trust='untrusted_generated') "
                "must require OS container isolation (require_container=True). Host execution "
                "is prohibited for untrusted code; use execution_trust='trusted_fixture' only "
                "for vetted local test/demonstration fixtures."
            )
        return self

    @model_validator(mode="after")
    def distinct_files(self):
        if self.target_module == self.output_json:
            raise ValueError("target_module and output_json must be distinct")
        return self


class ControlledCodeTaskContract(ControlledCodeTaskSpec):
    """Immutable bound contract for `controlled_code_v1` pinning external hidden test SHA-256."""

    workspace_root: str
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    trusted_test_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @property
    def source_path(self) -> str:
        return self.target_module

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode("utf-8")).hexdigest()


class RepositorySpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["repository_maintenance_v1"] = "repository_maintenance_v1"
    issue: str = Field(min_length=5, max_length=1200)
    allowed: tuple[str, ...] = Field(min_length=1, max_length=32)
    target: str
    acceptance: Literal["reproduce+target+regression+private"] = "reproduce+target+regression+private"
    image: str = Field(pattern=r"^sha256:[a-f0-9]{64}$")
    suite: str = Field(pattern=r"^[a-f0-9]{64}$")
    max_seconds: int = Field(default=300, ge=30, le=900)
    max_tools: int = Field(default=40, ge=6, le=80)
    output_json: Literal["candidate.json"] = "candidate.json"


class RepositoryContract(RepositorySpec):
    workspace_root: str
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_path: Literal["baseline.json"] = "baseline.json"

    def fingerprint(self):
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()


TaskSpecUnion = (
    RepositorySpec
    | RevenueTaskSpec
    | StructuredJsonTaskSpec
    | StructuredDocTaskSpec
    | ControlledCodeTaskSpec
)
TaskContractUnion = (
    RepositoryContract
    | RevenueTaskContract
    | StructuredJsonTaskContract
    | StructuredDocTaskContract
    | ControlledCodeTaskContract
)


class InterventionKind(str, Enum):
    """Category of human-in-the-loop oversight request (Phase II-F)."""

    CLARIFICATION = "clarification"
    APPROVAL = "approval"
    CONTRACT_REVISION = "contract_revision"
    BUDGET_EXTENSION = "budget_extension"
    UNKNOWN_SIDE_EFFECT = "unknown_side_effect"


class InterventionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intervention_id: str = Field(..., min_length=1)
    kind: InterventionKind
    subtask_id: str | None = None
    prompt: str = Field(..., min_length=1)
    proposed_action: str = Field(default="")
    status: Literal["pending", "approved", "rejected", "answered", "cancelled"] = "pending"
    created_at: datetime = Field(default_factory=utc_now)


class HumanDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intervention_id: str = Field(..., min_length=1)
    decision: Literal["approve", "reject", "clarify", "cancel", "revise_contract"]
    response_text: str = Field(default="")
    actor: str = Field(default="user", min_length=1)
    decided_at: datetime = Field(default_factory=utc_now)


class ContractRevisionRecord(BaseModel):
    """Explicit audited revision when a human authorizes a goal/contract update."""

    model_config = ConfigDict(extra="forbid")

    version: int = Field(..., ge=2)
    previous_contract_sha256: str
    new_contract_sha256: str
    reason: str = Field(..., min_length=1)
    actor: str = Field(default="user", min_length=1)
    revised_at: datetime = Field(default_factory=utc_now)


class GoalVerification(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    contract_sha256: str
    source_sha256: str | None = None
    output_sha256: str | None = None
    verification: VerificationEvidence


class TaskState(BaseModel):
    """
    Root persistent state model stored as JSON by `TaskStateStore`.

    Architectural invariant enforced by `validate_overall_completion`:
    - `overall_status == COMPLETED` is permitted ONLY if `requirements` is non-empty
      and every single requirement in `requirements` has `status == COMPLETED`.
    """

    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(..., min_length=1)
    user_goal: str = Field(..., min_length=1)
    acceptance_contract: (
        RepositoryContract
        | RevenueTaskContract
        | StructuredJsonTaskContract
        | StructuredDocTaskContract
        | ControlledCodeTaskContract
        | None
    ) = None
    goal_verification: GoalVerification | None = None
    overall_status: TaskOverallStatus = Field(default=TaskOverallStatus.INITIALIZED)
    plan_version: int = Field(default=0, ge=0)
    replan_count: int = Field(default=0, ge=0)
    total_rounds: int = Field(default=0, ge=0)
    total_tool_calls: int = Field(default=0, ge=0)
    milestones: dict[str, MilestoneRecord] = Field(default_factory=dict)
    requirements: dict[str, RequirementRecord] = Field(default_factory=dict)
    artifacts: dict[str, ArtifactRecord] = Field(default_factory=dict)
    verified_facts: dict[str, Any] = Field(default_factory=dict)
    facts: dict[str, Any] = Field(default_factory=dict)
    contract_version: int = Field(default=1, ge=1)
    contract_revisions: list[ContractRevisionRecord] = Field(default_factory=list)
    pending_intervention: InterventionRequest | None = None
    human_decisions: list[HumanDecision] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_overall_completion(self) -> TaskState:
        if self.overall_status == TaskOverallStatus.COMPLETED:
            if self.acceptance_contract is not None:
                contract = self.acceptance_contract
                goal = self.goal_verification
                artifact = self.artifacts.get(contract.output_json)
                if (goal is None or not goal.verification.passed
                        or goal.contract_sha256 != contract.fingerprint()
                        or contract.source_sha256 is None
                        or goal.source_sha256 != contract.source_sha256
                        or not goal.output_sha256 or artifact is None
                        or not artifact.verified or artifact.sha256_hash != goal.output_sha256):
                    raise ValueError("Task completion requires passing original goal-contract evidence and artifact digest")
            if not self.requirements:
                raise ValueError(
                    "TaskState.overall_status cannot be COMPLETED when there are no requirements."
                )
            required_reqs = [
                (req_id, req)
                for req_id, req in self.requirements.items()
                if req.required
            ]
            if not required_reqs:
                raise ValueError(
                    "TaskState.overall_status cannot be COMPLETED when there are no required requirements."
                )
            unverified = [
                req_id
                for req_id, req in required_reqs
                if req.status != RequirementStatus.COMPLETED
            ]
            if unverified:
                raise ValueError(
                    f"TaskState.overall_status cannot be COMPLETED while required requirements "
                    f"remain unverified: {unverified}"
                )
            unverified_milestones = [
                mid
                for mid, m in self.milestones.items()
                if m.required and m.status != MilestoneStatus.COMPLETED
            ]
            if unverified_milestones:
                raise ValueError(
                    f"TaskState.overall_status cannot be COMPLETED while required milestones "
                    f"remain unverified: {unverified_milestones}"
                )
        return self

