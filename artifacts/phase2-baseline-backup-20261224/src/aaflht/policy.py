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

from pydantic import BaseModel, ConfigDict, Field

from aaflht.schemas import ExecutionReport, RequirementRecord, RequirementStatus, TaskState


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
    RETRY_SUBTASK = "retry_subtask"
    REPLAN = "replan"
    ABORT_BLOCKED = "abort_blocked"


class PolicyDecision(BaseModel):
    """Structured explanation of the Orchestrator's next control action."""

    model_config = ConfigDict(extra="forbid")

    action: PolicyAction
    reason: str = Field(..., min_length=1)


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

        # First ordinary failure -> retry locally up to max_retries_per_subtask
        # Note: attempts == 1 after the first execution attempt.
        if requirement.attempts <= self.budget.max_retries_per_subtask:
            return PolicyDecision(
                action=PolicyAction.RETRY_SUBTASK,
                reason=(
                    f"Subtask '{requirement.subtask_id}' failed verification on attempt "
                    f"{requirement.attempts} ({failure_summary}). Retrying subtask once."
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

