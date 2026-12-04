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


class TaskOverallStatus(str, Enum):
    """High-level lifecycle status of the entire long-horizon task."""

    INITIALIZED = "initialized"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    BUDGET_EXCEEDED = "budget_exceeded"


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


class SubtaskSpec(BaseModel):
    """Specification of a planned subtask produced by the Planner."""

    model_config = ConfigDict(extra="forbid")

    subtask_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    acceptance_criteria: list[VerificationRule] = Field(..., min_length=1)


class TaskPlan(BaseModel):
    """Structured plan decomposed from a natural-language user goal."""

    model_config = ConfigDict(extra="forbid")

    plan_version: int = Field(default=1, ge=1)
    goal_summary: str = Field(..., min_length=1)
    reasoning: str = Field(default="")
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
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    status: RequirementStatus = Field(default=RequirementStatus.PENDING)
    acceptance_criteria: list[VerificationRule] = Field(..., min_length=1)
    attempts: int = Field(default=0, ge=0)
    last_execution_report: ExecutionReport | None = None
    verification_evidence: VerificationEvidence | None = None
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


class RevenueTaskSpec(BaseModel):
    """Trusted application request, never generated by the Planner.

    The default is the application's supported sales.csv -> monthly_revenue.json
    profile. Natural-language goal text does not select or alter this profile.
    """
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["revenue_v1"] = "revenue_v1"
    source_csv: str = "sales.csv"
    output_json: str = "monthly_revenue.json"

    @field_validator("source_csv", "output_json")
    @classmethod
    def relative_file(cls, value: str) -> str:
        value = value.strip().replace("\\", "/")
        path = PurePosixPath(value)
        if (not value or value.startswith(("/", "~")) or ":" in value
                or "\x00" in value or ".." in path.parts or path.as_posix() == "."):
            raise ValueError("Contract paths must be workspace-relative files")
        return path.as_posix()

    @model_validator(mode="after")
    def distinct_paths(self):
        if self.source_csv == self.output_json:
            raise ValueError("Contract input and output must be distinct")
        return self


class RevenueTaskContract(RevenueTaskSpec):
    """Immutable request bound to the actual workspace and pre-execution input."""
    workspace_root: str
    # None explicitly records missing input; it can never satisfy completion.
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode("utf-8")).hexdigest()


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
    acceptance_contract: RevenueTaskContract | None = None
    goal_verification: GoalVerification | None = None
    overall_status: TaskOverallStatus = Field(default=TaskOverallStatus.INITIALIZED)
    plan_version: int = Field(default=0, ge=0)
    replan_count: int = Field(default=0, ge=0)
    total_rounds: int = Field(default=0, ge=0)
    total_tool_calls: int = Field(default=0, ge=0)
    requirements: dict[str, RequirementRecord] = Field(default_factory=dict)
    artifacts: dict[str, ArtifactRecord] = Field(default_factory=dict)
    verified_facts: dict[str, Any] = Field(default_factory=dict)
    facts: dict[str, Any] = Field(default_factory=dict)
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
            unverified = [
                req_id
                for req_id, req in self.requirements.items()
                if req.status != RequirementStatus.COMPLETED
            ]
            if unverified:
                raise ValueError(
                    f"TaskState.overall_status cannot be COMPLETED while requirements "
                    f"remain unverified: {unverified}"
                )
        return self

