"""
Budget Controller and Replanning Policy for AAFLHT (Phase 4).

Why this module exists:
-----------------------
Long-horizon agents can easily fall into infinite retry loops or exhaust compute
when a subtask repeatedly fails verification. Following Sections 4.F and 4.G of
our architecture:
  1. `BudgetController` enforces hard upper bounds on total execution rounds,
     cumulative tool calls, replanning count, and wall-clock runtime.
  2. `ReplanningPolicy` implements deterministic post-subtask control decisions:
     - When a subtask is `COMPLETED`: proceed to the next subtask (unless new
       discovered facts explicitly request a replan).
     - On a FIRST ordinary verification failure (`attempts <= max_retries_per_subtask`):
       retry the subtask once (`RETRY_SUBTASK`).
     - On REPEATED verification failure (`attempts > max_retries_per_subtask`):
       trigger selective replanning (`REPLAN`) if within `max_replans`, otherwise
       abort (`ABORT_BLOCKED`).
     - When the Executor reports a blocker (`status == BLOCKED`):
       trigger selective replanning (`REPLAN`) if within `max_replans`, otherwise
       abort (`ABORT_BLOCKED`).
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from aaflht.schemas import ExecutionReport, RequirementRecord, RequirementStatus, TaskState


class FailureCategory(str, Enum):
    """Structured 16-category failure taxonomy (Phase II-D)."""

    INVALID_TOOL_ARGUMENTS = "invalid_tool_arguments"
    TEMPORARY_SERVICE_FAILURE = "temporary_service_failure"
    MODEL_TIMEOUT = "model_timeout"
    MALFORMED_LLM_RESPONSE = "malformed_llm_response"
    VERIFICATION_MISMATCH = "verification_mismatch"
    MISSING_INPUT = "missing_input"
    ARTIFACT_CORRUPTION = "artifact_corruption"
    DEPENDENCY_INVALIDATION = "dependency_invalidation"
    INVALID_PLAN = "invalid_plan"
    CONTRACT_VIOLATION = "contract_violation"
    UNSAFE_OPERATION = "unsafe_operation"
    EXECUTION_TIMEOUT = "execution_timeout"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    AMBIGUOUS_REQUIREMENTS = "ambiguous_requirements"
    PERMANENT_FAILURE = "permanent_failure"
    UNKNOWN_SIDE_EFFECT_OUTCOME = "unknown_side_effect_outcome"


PERMANENT_FAILURE_CATEGORIES: frozenset[FailureCategory] = frozenset(
    {
        FailureCategory.MISSING_INPUT,
        FailureCategory.CONTRACT_VIOLATION,
        FailureCategory.UNSAFE_OPERATION,
        FailureCategory.PERMANENT_FAILURE,
    }
)

TRANSIENT_FAILURE_CATEGORIES: frozenset[FailureCategory] = frozenset(
    {
        FailureCategory.TEMPORARY_SERVICE_FAILURE,
        FailureCategory.MODEL_TIMEOUT,
        FailureCategory.MALFORMED_LLM_RESPONSE,
    }
)


class FailureRecord(BaseModel):
    """Structured diagnostic emitted by `FailureClassifier`."""

    model_config = ConfigDict(extra="forbid")

    category: FailureCategory
    severity: Literal["low", "medium", "high", "critical"]
    origin: str = Field(..., min_length=1)
    affected_requirements: list[str] = Field(default_factory=list)
    evidence_summary: str = Field(..., min_length=1)
    recoverable: bool
    suggested_backoff_seconds: float = Field(default=0.0, ge=0.0, le=30.0)


class ExecutionBudget(BaseModel):
    """Configurable resource and retry bounds for a long-horizon task run."""

    model_config = ConfigDict(extra="forbid")

    max_rounds: int = Field(default=10, ge=1, description="Maximum subtask execution rounds")
    max_tool_calls: int = Field(default=25, ge=0, description="Maximum cumulative tool calls")
    max_retries_per_subtask: int = Field(
        default=1, ge=0, description="Number of local retries before triggering replanning"
    )
    max_replans: int = Field(default=2, ge=0, description="Maximum number of replanning cycles")
    max_runtime_seconds: float = Field(
        default=300.0, gt=0.0, description="Maximum wall-clock runtime in seconds"
    )


class BudgetCheckResult(BaseModel):
    """Result of checking whether current task execution is within `ExecutionBudget`."""

    model_config = ConfigDict(extra="forbid")

    within_budget: bool
    exceeded_reason: str | None = None


class BudgetController:
    """Evaluates whether `TaskState` and elapsed runtime remain within `ExecutionBudget`."""

    def __init__(self, budget: ExecutionBudget | None = None) -> None:
        self.budget = budget or ExecutionBudget()

    def check_budget(self, state: TaskState, elapsed_seconds: float) -> BudgetCheckResult:
        """Check rounds, tool calls, and runtime against configured limits."""
        if elapsed_seconds > self.budget.max_runtime_seconds:
            return BudgetCheckResult(
                within_budget=False,
                exceeded_reason=(
                    f"Runtime limit exceeded: {elapsed_seconds:.2f}s > "
                    f"{self.budget.max_runtime_seconds:.2f}s."
                ),
            )
        if state.total_rounds >= self.budget.max_rounds:
            return BudgetCheckResult(
                within_budget=False,
                exceeded_reason=(
                    f"Maximum execution rounds exceeded: {state.total_rounds} >= "
                    f"{self.budget.max_rounds}."
                ),
            )
        if state.total_tool_calls > self.budget.max_tool_calls or (
            self.budget.max_tool_calls > 0
            and state.total_tool_calls >= self.budget.max_tool_calls
        ):
            return BudgetCheckResult(
                within_budget=False,
                exceeded_reason=(
                    f"Maximum tool calls exceeded: {state.total_tool_calls} >= "
                    f"{self.budget.max_tool_calls}."
                ),
            )
        return BudgetCheckResult(within_budget=True, exceeded_reason=None)


class PolicyAction(str, Enum):
    """Control-flow decision returned by `ReplanningPolicy` after a subtask attempt."""

    PROCEED_NEXT_SUBTASK = "proceed_next_subtask"
    RETRY_SAME_ACTION = "retry_same_action"
    RETRY_SUBTASK = "retry_subtask"
    REPAIR_TOOL_ARGUMENTS = "repair_tool_arguments"
    RESTORE_CHECKPOINT = "restore_checkpoint"
    REPLAN = "replan"
    SELECTIVE_REPLAN = "selective_replan"
    INVALIDATE_DEPENDENTS = "invalidate_dependents"
    SWITCH_APPROVED_MODEL = "switch_approved_model"
    ASK_USER = "ask_user"
    PAUSE = "pause"
    ABORT_BLOCKED = "abort_blocked"
    BUDGET_EXCEEDED = "budget_exceeded"


class PolicyDecision(BaseModel):
    """Structured explanation of the Orchestrator's next control action."""

    model_config = ConfigDict(extra="forbid")

    action: PolicyAction
    reason: str = Field(..., min_length=1)
    failure_record: FailureRecord | None = None
    backoff_seconds: float = Field(default=0.0, ge=0.0, le=30.0)
    repair_hint: str | None = None


class FailureClassifier:
    """Deterministic failure classifier mapping execution/verification evidence to `FailureCategory`."""

    @staticmethod
    def _downstream_dependents(state: TaskState, subtask_id: str) -> list[str]:
        affected = [subtask_id]
        changed = True
        while changed:
            changed = False
            for rid, req in state.requirements.items():
                if rid not in affected and any(d in affected for d in req.depends_on):
                    affected.append(rid)
                    changed = True
        return affected

    @classmethod
    def classify(
        cls,
        *,
        state: TaskState,
        requirement: RequirementRecord,
        last_report: ExecutionReport | None = None,
        error_text: str | None = None,
    ) -> FailureRecord:
        affected = cls._downstream_dependents(state, requirement.subtask_id)
        ver_summary = (
            requirement.verification_evidence.summary
            if requirement.verification_evidence
            else ""
        )
        blocker = requirement.blocker_reason or (last_report.blocker_reason if last_report else "") or ""
        budget_reason = (last_report.budget_exceeded_reason if last_report else "") or ""
        tool_errors = " ".join(
            tc.output for tc in (last_report.tool_calls if last_report else []) if not tc.succeeded
        )
        combined = f"{error_text or ''} {budget_reason} {blocker} {ver_summary} {tool_errors}".strip()
        lower = combined.lower()

        def _make(
            cat: FailureCategory,
            sev: Literal["low", "medium", "high", "critical"],
            origin: str,
            recoverable: bool,
            backoff: float = 0.0,
        ) -> FailureRecord:
            return FailureRecord(
                category=cat,
                severity=sev,
                origin=origin,
                affected_requirements=affected,
                evidence_summary=(combined[:360] or f"{cat.value} on {requirement.subtask_id}"),
                recoverable=recoverable,
                suggested_backoff_seconds=backoff,
            )

        if "write denied" in lower:
            return _make(FailureCategory.UNSAFE_OPERATION, "critical", "sandbox", False)
        if "invalid patch" in lower:
            return _make(FailureCategory.VERIFICATION_MISMATCH, "medium", "patch", True)
        if budget_reason or "budget" in lower or "limit exceeded" in lower:
            return _make(FailureCategory.RESOURCE_EXHAUSTION, "high", "budget", False)
        if "unknown_outcome" in lower or "unknown side effect" in lower or "irreversible" in lower:
            return _make(FailureCategory.UNKNOWN_SIDE_EFFECT_OUTCOME, "critical", "checkpoint", False)
        if "ambiguous" in lower or "clarification" in lower or "conflicting requirement" in lower:
            return _make(FailureCategory.AMBIGUOUS_REQUIREMENTS, "medium", "requirements", False)
        if (
            "toolargumentvalidationerror" in lower
            or "invalid arguments" in lower
            or "missing required argument" in lower
            or "extra inputs are not permitted" in lower
            or "validation error for" in lower
        ):
            return _make(FailureCategory.INVALID_TOOL_ARGUMENTS, "low", "executor", True)
        if (
            "workspacesecurityerror" in lower
            or "sandboxsecurityerror" in lower
            or "path traversal" in lower
            or "protected read-only" in lower
            or ("tool" in lower and "not permitted" in lower)
            or "disallowed tool" in lower
            or "forbidden import" in lower
            or "forbidden call" in lower
            or "os container isolation required" in lower
            or "write denied" in lower
        ):
            return _make(FailureCategory.UNSAFE_OPERATION, "critical", "sandbox", False)
        if "acceptance contract" in lower or "contract" in lower and ("violat" in lower or "immutable" in lower):
            return _make(FailureCategory.CONTRACT_VIOLATION, "critical", "verifier", False)
        if "sha-256" in lower or "sha256" in lower or "digest mismatch" in lower or "corrupt" in lower or "tamper" in lower:
            return _make(FailureCategory.ARTIFACT_CORRUPTION, "high", "verifier", True)
        if "dependency" in lower and "invalidat" in lower:
            return _make(FailureCategory.DEPENDENCY_INVALIDATION, "high", "state_store", True)
        if "invalid plan" in lower or "circular dependency" in lower or "planvalidationerror" in lower:
            return _make(FailureCategory.INVALID_PLAN, "high", "planner", True)
        if "timeout" in lower or "timed out" in lower:
            cat = FailureCategory.MODEL_TIMEOUT if ("ollama" in lower or "model" in lower or "llm" in lower) else FailureCategory.EXECUTION_TIMEOUT
            backoff = min(2.0, 0.25 * (2 ** max(0, requirement.attempts - 1)))
            return _make(cat, "medium", "runtime", True, backoff=backoff)
        if "connection refused" in lower or "503" in lower or "temporarily unavailable" in lower or "service unavailable" in lower:
            backoff = min(2.0, 0.25 * (2 ** max(0, requirement.attempts - 1)))
            return _make(FailureCategory.TEMPORARY_SERVICE_FAILURE, "medium", "service", True, backoff=backoff)
        if "malformed" in lower or "invalid json from model" in lower or "validation error" in lower and "llm" in lower:
            return _make(FailureCategory.MALFORMED_LLM_RESPONSE, "medium", "llm", True, backoff=0.1)
        if "permanent" in lower or "unsupported domain" in lower or "fatal" in lower:
            return _make(FailureCategory.PERMANENT_FAILURE, "critical", "executor", False)
        if ("does not exist" in lower or "missing input" in lower or "no such file" in lower) and (
            state.acceptance_contract is not None
            and state.acceptance_contract.source_path.lower() in lower
        ):
            return _make(FailureCategory.MISSING_INPUT, "critical", "workspace", False)
        if requirement.verification_evidence is not None and not requirement.verification_evidence.passed:
            return _make(FailureCategory.VERIFICATION_MISMATCH, "medium", "verifier", True)
        return _make(FailureCategory.PERMANENT_FAILURE, "high", "executor", False)


class ReplanningPolicy:
    """
    Deterministic policy deciding whether to proceed, retry, replan, or abort
    after each subtask execution and verification step.
    """

    def __init__(self, budget: ExecutionBudget | None = None) -> None:
        self.budget = budget or ExecutionBudget()

    def evaluate_post_subtask(
        self,
        state: TaskState,
        requirement: RequirementRecord,
        last_report: ExecutionReport,
    ) -> PolicyDecision:
        """
        Determine the next orchestration action based on `requirement.status`,
        `requirement.attempts`, `last_report.discovered_facts`, and `state.replan_count`.
        """
        can_replan = state.replan_count < self.budget.max_replans

        # Case 1: Executor reported an explicit blocker
        if requirement.status == RequirementStatus.BLOCKED:
            blocker_msg = requirement.blocker_reason or "Executor reported a blocker."
            if can_replan:
                return PolicyDecision(
                    action=PolicyAction.REPLAN,
                    reason=(
                        f"Subtask '{requirement.subtask_id}' reported blocker: {blocker_msg}. "
                        f"Triggering replan ({state.replan_count + 1}/{self.budget.max_replans})."
                    ),
                )
            return PolicyDecision(
                action=PolicyAction.ABORT_BLOCKED,
                reason=(
                    f"Subtask '{requirement.subtask_id}' blocked ({blocker_msg}) and "
                    f"replanning budget ({self.budget.max_replans}) is exhausted."
                ),
            )

        # Case 2: Requirement passed independent verification (COMPLETED)
        if requirement.status == RequirementStatus.COMPLETED:
            # Check if relevant new information requires replanning remaining subtasks
            if state.verified_facts.get("requires_replan") is True and can_replan:
                replan_note = str(
                    state.verified_facts.get(
                        "replan_reason", "New information discovered during execution."
                    )
                )
                return PolicyDecision(
                    action=PolicyAction.REPLAN,
                    reason=(
                        f"Subtask '{requirement.subtask_id}' completed, but discovered facts "
                        f"requested replanning: {replan_note}"
                    ),
                )
            return PolicyDecision(
                action=PolicyAction.PROCEED_NEXT_SUBTASK,
                reason=f"Subtask '{requirement.subtask_id}' verified and completed.",
            )

        # Case 3: Requirement is UNTRUSTED (failed independent verification)
        failure_summary = (
            requirement.verification_evidence.summary
            if requirement.verification_evidence
            else "Verification failed."
        )

        # First ordinary failure -> retry locally up to effective retry cap
        # Note: attempts == 1 after the first execution attempt.
        effective_max_attempts = (
            min(requirement.max_attempts, self.budget.max_retries_per_subtask + 1)
            if requirement.max_attempts is not None
            else self.budget.max_retries_per_subtask + 1
        )
        if requirement.attempts < effective_max_attempts:
            return PolicyDecision(
                action=PolicyAction.RETRY_SUBTASK,
                reason=(
                    f"Subtask '{requirement.subtask_id}' failed verification on attempt "
                    f"{requirement.attempts} ({failure_summary}). Retrying subtask."
                ),
            )

        # Repeated failure -> replan if budget permits, otherwise abort as blocked
        if can_replan:
            return PolicyDecision(
                action=PolicyAction.REPLAN,
                reason=(
                    f"Subtask '{requirement.subtask_id}' failed verification repeatedly "
                    f"({requirement.attempts} attempts: {failure_summary}). "
                    f"Triggering replan ({state.replan_count + 1}/{self.budget.max_replans})."
                ),
            )

        return PolicyDecision(
            action=PolicyAction.ABORT_BLOCKED,
            reason=(
                f"Subtask '{requirement.subtask_id}' failed verification after "
                f"{requirement.attempts} attempts ({failure_summary}) and replanning "
                f"budget ({self.budget.max_replans}) is exhausted."
            ),
        )

    def evaluate_adaptive(
        self,
        state: TaskState,
        requirement: RequirementRecord,
        last_report: ExecutionReport | None = None,
        *,
        error_text: str | None = None,
        has_fallback_model: bool = False,
        has_checkpoint: bool = False,
        past_recovery_hints: list[str] | None = None,
    ) -> PolicyDecision:
        """
        Phase II-D evidence-aware adaptive recovery decision model.
        Deterministic safety rules remain authoritative: permanent failures never waste
        retries, invalid tool arguments repair locally before replanning, transient faults
        use bounded backoff/model switch, and ambiguous/unknown outcomes escalate to user.
        """
        can_replan = state.replan_count < self.budget.max_replans
        effective_max_attempts = (
            min(requirement.max_attempts, self.budget.max_retries_per_subtask + 1)
            if requirement.max_attempts is not None
            else self.budget.max_retries_per_subtask + 1
        )
        can_retry = requirement.attempts < effective_max_attempts

        if requirement.status == RequirementStatus.COMPLETED:
            if state.verified_facts.get("requires_replan") is True and can_replan:
                return PolicyDecision(
                    action=PolicyAction.SELECTIVE_REPLAN,
                    reason="Verified facts explicitly requested selective replanning.",
                )
            return PolicyDecision(
                action=PolicyAction.PROCEED_NEXT_SUBTASK,
                reason=f"Subtask '{requirement.subtask_id}' verified and completed.",
            )

        failure = FailureClassifier.classify(
            state=state,
            requirement=requirement,
            last_report=last_report,
            error_text=error_text,
        )
        hint_note = f" Past recovery hint: {past_recovery_hints[0]}" if past_recovery_hints else ""

        if failure.category == FailureCategory.RESOURCE_EXHAUSTION:
            return PolicyDecision(
                action=PolicyAction.BUDGET_EXCEEDED,
                reason=f"Resource budget exhausted: {failure.evidence_summary}",
                failure_record=failure,
            )

        if failure.category == FailureCategory.UNKNOWN_SIDE_EFFECT_OUTCOME:
            return PolicyDecision(
                action=PolicyAction.PAUSE,
                reason=f"Unknown/irreversible side effect requires human verification: {failure.evidence_summary}",
                failure_record=failure,
            )

        if failure.category == FailureCategory.AMBIGUOUS_REQUIREMENTS:
            return PolicyDecision(
                action=PolicyAction.ASK_USER,
                reason=f"Ambiguous requirements cannot be resolved autonomously: {failure.evidence_summary}",
                failure_record=failure,
            )

        if failure.category in PERMANENT_FAILURE_CATEGORIES:
            return PolicyDecision(
                action=PolicyAction.ABORT_BLOCKED,
                reason=(
                    f"Permanent/non-recoverable failure ({failure.category.value}) on "
                    f"'{requirement.subtask_id}': skipping futile retries. {failure.evidence_summary}"
                ),
                failure_record=failure,
            )

        if failure.category == FailureCategory.ARTIFACT_CORRUPTION:
            if has_checkpoint:
                return PolicyDecision(
                    action=PolicyAction.RESTORE_CHECKPOINT,
                    reason=f"Artifact corruption detected ({failure.evidence_summary}); restoring durable checkpoint.",
                    failure_record=failure,
                )
            if len(failure.affected_requirements) > 1:
                return PolicyDecision(
                    action=PolicyAction.INVALIDATE_DEPENDENTS,
                    reason=(
                        f"Artifact corruption affects downstream requirements {failure.affected_requirements}; "
                        "invalidating affected dependents before recovery."
                    ),
                    failure_record=failure,
                )

        if failure.category == FailureCategory.DEPENDENCY_INVALIDATION:
            return PolicyDecision(
                action=PolicyAction.INVALIDATE_DEPENDENTS,
                reason=f"Upstream dependency invalidated; cascading to {failure.affected_requirements}.",
                failure_record=failure,
            )

        if failure.category == FailureCategory.INVALID_TOOL_ARGUMENTS and can_retry:
            return PolicyDecision(
                action=PolicyAction.REPAIR_TOOL_ARGUMENTS,
                reason=(
                    f"Invalid tool arguments on '{requirement.subtask_id}' (attempt {requirement.attempts}); "
                    f"repairing locally without unnecessary replan.{hint_note}"
                ),
                failure_record=failure,
                repair_hint=f"Fix tool arguments according to error: {failure.evidence_summary}",
            )

        if failure.category in TRANSIENT_FAILURE_CATEGORIES:
            if can_retry:
                return PolicyDecision(
                    action=PolicyAction.RETRY_SAME_ACTION,
                    reason=(
                        f"Transient {failure.category.value} on '{requirement.subtask_id}'; "
                        f"retrying with {failure.suggested_backoff_seconds:.2f}s backoff."
                    ),
                    failure_record=failure,
                    backoff_seconds=failure.suggested_backoff_seconds,
                )
            if has_fallback_model:
                return PolicyDecision(
                    action=PolicyAction.SWITCH_APPROVED_MODEL,
                    reason=(
                        f"Transient {failure.category.value} persisted after {requirement.attempts} attempts; "
                        "switching to approved fallback model."
                    ),
                    failure_record=failure,
                )

        if failure.category == FailureCategory.INVALID_PLAN and can_replan:
            return PolicyDecision(
                action=PolicyAction.SELECTIVE_REPLAN,
                reason=f"Invalid plan structure ({failure.evidence_summary}); requesting selective replan.",
                failure_record=failure,
            )

        if can_retry:
            return PolicyDecision(
                action=PolicyAction.RETRY_SUBTASK,
                reason=(
                    f"Recoverable {failure.category.value} on '{requirement.subtask_id}' "
                    f"(attempt {requirement.attempts}). Retrying locally.{hint_note}"
                ),
                failure_record=failure,
                repair_hint=failure.evidence_summary,
            )

        if can_replan:
            return PolicyDecision(
                action=PolicyAction.SELECTIVE_REPLAN,
                reason=(
                    f"Retries exhausted on '{requirement.subtask_id}' ({failure.category.value}); "
                    f"triggering selective replan preserving completed work.{hint_note}"
                ),
                failure_record=failure,
            )

        return PolicyDecision(
            action=PolicyAction.ABORT_BLOCKED,
            reason=(
                f"Recovery budgets exhausted for '{requirement.subtask_id}' "
                f"({failure.category.value}: {failure.evidence_summary})."
            ),
            failure_record=failure,
        )

