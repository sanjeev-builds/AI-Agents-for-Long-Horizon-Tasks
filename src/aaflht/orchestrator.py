"""
Central Orchestrator for AAFLHT (Phase 4).

Why this module exists:
-----------------------
The Orchestrator is the single authoritative coordinator (`Manager` in
LongHorizon-Harness) that connects:
  - `Planner`             (PLAN / REPLAN)
  - `Executor`            (EXECUTE in fresh subtask context)
  - `IndependentVerifier` (VERIFY via deterministic read-only checks)
  - `TaskStateStore`      (REMEMBER with single-writer authority)
  - `ReplanningPolicy` & `BudgetController` (retry, replan, and budget bounds)
  - `EventLogger`         (append-only JSONL audit trail)

Core Invariant:
---------------
Only the Orchestrator calls mutating methods on `TaskStateStore`
(`caller_role="orchestrator"`). An Executor's `ExecutionReport` always places
a requirement into `UNTRUSTED` status first; only passing `VerificationEvidence`
from `IndependentVerifier` can transition a requirement to `COMPLETED`.
"""

from __future__ import annotations

import time
from typing import Any

from aaflht.llm_client import LLMError, RUN_DEADLINE, RuntimeBudgetExceeded
from aaflht.planner import PlanValidationError
from aaflht.tools import WorkspaceToolError
from pydantic import ValidationError
from aaflht.executor import Executor
from aaflht.logger import EventLogger
from aaflht.planner import Planner
from aaflht.policy import BudgetController, ExecutionBudget, PolicyAction, ReplanningPolicy
from aaflht.schemas import (
    RequirementRecord,
    RequirementStatus,
    SubtaskSpec,
    TaskOverallStatus,
    TaskState,
    RevenueTaskSpec,
)
from aaflht.state_store import StateStoreError, TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier


class Orchestrator:
    """
    Coordinates the complete `PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN` lifecycle.
    """

    ROLE = "orchestrator"

    def __init__(
        self,
        *,
        planner: Planner,
        executor: Executor,
        verifier: IndependentVerifier,
        state_store: TaskStateStore,
        tool_registry: WorkspaceToolRegistry,
        logger: EventLogger,
        budget: ExecutionBudget | None = None,
        acceptance: RevenueTaskSpec | None = RevenueTaskSpec(),
    ) -> None:
        self.planner = planner
        self.executor = executor
        self.verifier = verifier
        self.state_store = state_store
        self.tool_registry = tool_registry
        self.logger = logger
        self.budget = budget or ExecutionBudget()
        self.budget_controller = BudgetController(self.budget)
        self.policy = ReplanningPolicy(self.budget)
        if acceptance is not None and type(acceptance) is not RevenueTaskSpec:
            raise ValueError("Unsupported acceptance request; supply RevenueTaskSpec")
        self.acceptance = acceptance

    def _finalize_goal(self) -> TaskState:
        state = self.state_store.get_snapshot()
        if state.acceptance_contract is None:
            raise ValueError("No supported task-level acceptance contract was supplied")
        goal = self.verifier.verify_goal_contract(state.acceptance_contract)
        deadline = RUN_DEADLINE.get()
        if deadline is not None and time.monotonic() >= deadline:
            raise RuntimeBudgetExceeded("Runtime limit exceeded during goal verification")
        state = self.state_store.record_goal_verification(goal, caller_role=self.ROLE)
        self.logger.log_event("goal_verification_completed", {
            "passed": goal.verification.passed, "summary": goal.verification.summary,
            "contract_sha256": goal.contract_sha256, "output_sha256": goal.output_sha256,
        })
        self.logger.log_event(
            "task_completed" if state.overall_status == TaskOverallStatus.COMPLETED else "task_blocked",
            {"overall_status": state.overall_status.value, "total_rounds": state.total_rounds,
             "total_tool_calls": state.total_tool_calls, "replan_count": state.replan_count},
        )
        return state

    def _current_workspace_files(self) -> list[str]:
        res = self.tool_registry.execute_tool("list_workspace_files", {})
        return list(res.get("files", []))

    @staticmethod
    def _to_subtask_spec(req: RequirementRecord) -> SubtaskSpec:
        return SubtaskSpec(
            subtask_id=req.subtask_id,
            title=req.title,
            description=req.description,
            acceptance_criteria=req.acceptance_criteria,
        )

    @staticmethod
    def _next_pending_requirement(state: TaskState) -> RequirementRecord | None:
        for req in state.requirements.values():
            if req.status == RequirementStatus.PENDING:
                return req
        return None

    def run_task(self, task_id: str, user_goal: str) -> TaskState:
        # Initialization rejection must not be classified as failure of an old task.
        if self.state_store.state_file_path.exists():
            raise StateStoreError(f"Refusing to overwrite existing state: {self.state_store.state_file_path}")
        self._initialized_this_run = False
        token = RUN_DEADLINE.set(time.monotonic() + self.budget.max_runtime_seconds)
        try:
            return self._run_task(task_id, user_goal)
        except RuntimeBudgetExceeded as exc:
            state = self.state_store.mark_budget_exceeded(str(exc))
            self.logger.log_event("budget_exceeded", {"reason": str(exc)})
            return state
        except Exception as exc:
            # A competing initializer may have won after the preflight check.
            # Only classify errors after this invocation successfully initialized.
            if not getattr(self, "_initialized_this_run", False):
                raise
            try:
                state = self.state_store.get_snapshot()
            except Exception:
                raise exc
            if state.task_id != task_id:
                raise
            reason = f"{type(exc).__name__}: {exc}"
            state = self.state_store.mark_failed(reason)
            self.logger.log_event(
                "task_failed",
                {"reason": reason, "exception_type": type(exc).__name__},
            )
            return state
        finally:
            self._initialized_this_run = False
            RUN_DEADLINE.reset(token)

    def _run_task(self, task_id: str, user_goal: str) -> TaskState:
        """
        Execute a natural-language `user_goal` end-to-end through the
        `PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN` loop and return the
        final authoritative `TaskState`.
        """
        start_time = time.monotonic()

        # 1. Initialize persistent task state
        state = self.state_store.initialize_task(
            task_id=task_id,
            user_goal=user_goal,
            caller_role=self.ROLE,
            acceptance_contract=self.verifier.bind_contract(self.acceptance) if self.acceptance is not None else None,
        )
        self._initialized_this_run = True
        self.logger.log_event(
            "task_initialized",
            {"user_goal": user_goal, "overall_status": state.overall_status.value,
             "acceptance_contract": state.acceptance_contract.model_dump() if state.acceptance_contract else None},
        )
        if self.acceptance is None:
            raise ValueError("No supported task-level acceptance contract supplied; execution refused")
        if state.acceptance_contract.source_sha256 is None:
            raise ValueError("Required contract source was not pinned before execution")

        # 2. PLAN: Generate initial structured plan from user goal
        workspace_files = self._current_workspace_files()
        metadata = self.verifier.input_metadata()
        metadata["task_acceptance_contract"] = state.acceptance_contract.model_dump()
        for key, value in metadata.items():
            self.state_store.record_fact(key, value, verified=True, caller_role=self.ROLE)
        initial_plan = self.planner.create_plan(
            user_goal=user_goal,
            workspace_files=workspace_files,
            known_facts=metadata,
        )
        state = self.state_store.apply_plan(
            initial_plan,
            is_replan=False,
            caller_role=self.ROLE,
        )
        self.logger.log_event(
            "plan_created",
            {
                "plan_version": initial_plan.plan_version,
                "goal_summary": initial_plan.goal_summary,
                "subtask_ids": [s.subtask_id for s in initial_plan.subtasks],
            },
        )

        # 3. Main Orchestration Loop
        while state.overall_status == TaskOverallStatus.IN_PROGRESS:
            elapsed = time.monotonic() - start_time
            budget_check = self.budget_controller.check_budget(state, elapsed)
            if not budget_check.within_budget:
                reason = budget_check.exceeded_reason or "Execution budget exceeded."
                state = self.state_store.mark_budget_exceeded(reason, caller_role=self.ROLE)
                self.logger.log_event(
                    "budget_exceeded",
                    {
                        "reason": reason,
                        "total_rounds": state.total_rounds,
                        "total_tool_calls": state.total_tool_calls,
                        "elapsed_seconds": round(elapsed, 3),
                    },
                )
                return state

            next_req = self._next_pending_requirement(state)
            if next_req is None:
                # No pending requirements remain; check if all are completed
                if state.requirements and all(
                    r.status == RequirementStatus.COMPLETED for r in state.requirements.values()
                ):
                    return self._finalize_goal()
                # Otherwise, remaining requirements are unverified/blocked
                state = self.state_store.mark_requirement_blocked(
                    next(iter(state.requirements.keys())),
                    "No pending subtasks remain, but task is not fully verified.",
                    mark_task_blocked=True,
                    caller_role=self.ROLE,
                )
                return self.state_store.get_snapshot()

            subtask_spec = self._to_subtask_spec(next_req)
            attempt_number = next_req.attempts + 1

            # Prepare fresh-context facts (including previous verification feedback if retrying)
            context_facts: dict[str, Any] = dict(state.verified_facts)
            if next_req.verification_evidence and not next_req.verification_evidence.passed:
                context_facts["previous_attempt_verification_failure"] = (
                    next_req.verification_evidence.summary
                )

            self.logger.log_event(
                "subtask_started",
                {
                    "title": subtask_spec.title,
                    "attempt": attempt_number,
                },
                subtask_id=subtask_spec.subtask_id,
            )

            # 4. EXECUTE: Run subtask in a fresh Executor context
            report = self.executor.execute_subtask(
                subtask=subtask_spec,
                known_facts=context_facts,
                max_tool_calls=self.budget.max_tool_calls - state.total_tool_calls,
                deadline=start_time + self.budget.max_runtime_seconds,
            )

            # 5. REMEMBER (Untrusted): Record Executor's claim in TaskStateStore
            updated_req = self.state_store.record_execution_report(
                report,
                caller_role=self.ROLE,
            )
            self.logger.log_event(
                "execution_reported",
                {
                    "claimed_success": report.claimed_success,
                    "recorded_status": updated_req.status.value,
                    "tool_calls_count": len(report.tool_calls),
                    "produced_artifacts": report.produced_artifacts,
                    "blocker_reason": report.blocker_reason,
                    "output_summary": report.output_summary,
                },
                subtask_id=subtask_spec.subtask_id,
            )

            if report.budget_exceeded_reason or time.monotonic() - start_time >= self.budget.max_runtime_seconds:
                reason = report.budget_exceeded_reason or "Runtime limit exceeded"
                state = self.state_store.mark_budget_exceeded(reason, caller_role=self.ROLE)
                self.logger.log_event("budget_exceeded", {"reason": reason})
                return state

            # 6. VERIFY & REMEMBER (Authoritative): Run Independent Verifier if not blocked
            if updated_req.status != RequirementStatus.BLOCKED:
                evidence = self.verifier.verify_subtask(subtask_spec)
                if time.monotonic() - start_time >= self.budget.max_runtime_seconds:
                    raise RuntimeBudgetExceeded("Runtime limit exceeded during verification")
                updated_req = self.state_store.record_verification_outcome(
                    evidence,
                    caller_role=self.ROLE,
                )
                self.logger.log_event(
                    "verification_completed",
                    {
                        "passed": evidence.passed,
                        "resulting_status": updated_req.status.value,
                        "summary": evidence.summary,
                    },
                    subtask_id=subtask_spec.subtask_id,
                )

            state = self.state_store.get_snapshot()
            if state.requirements and all(r.status == RequirementStatus.COMPLETED for r in state.requirements.values()):
                return self._finalize_goal()

            # 7. POLICY & REPLAN: Decide whether to proceed, retry once, replan, or abort
            decision = self.policy.evaluate_post_subtask(state, updated_req, report)
            self.logger.log_event(
                "policy_decision",
                {
                    "action": decision.action.value,
                    "reason": decision.reason,
                },
                subtask_id=subtask_spec.subtask_id,
            )

            if decision.action == PolicyAction.PROCEED_NEXT_SUBTASK:
                continue

            if decision.action == PolicyAction.RETRY_SUBTASK:
                self.state_store.queue_for_retry(
                    updated_req.subtask_id,
                    caller_role=self.ROLE,
                )
                self.logger.log_event(
                    "subtask_queued_for_retry",
                    {"attempts_so_far": updated_req.attempts},
                    subtask_id=updated_req.subtask_id,
                )
                state = self.state_store.get_snapshot()
                continue

            if decision.action == PolicyAction.REPLAN:
                new_plan = self.planner.replan(
                    state_snapshot=state,
                    trigger_reason=decision.reason,
                    workspace_files=self._current_workspace_files(),
                )
                state = self.state_store.apply_plan(
                    new_plan,
                    is_replan=True,
                    caller_role=self.ROLE,
                )
                self.logger.log_event(
                    "replan_applied",
                    {
                        "plan_version": new_plan.plan_version,
                        "replan_count": state.replan_count,
                        "subtask_ids": [s.subtask_id for s in new_plan.subtasks],
                    },
                )
                continue

            if decision.action == PolicyAction.ABORT_BLOCKED:
                self.state_store.mark_requirement_blocked(
                    updated_req.subtask_id,
                    decision.reason,
                    mark_task_blocked=True,
                    caller_role=self.ROLE,
                )
                state = self.state_store.get_snapshot()
                self.logger.log_event(
                    "task_blocked",
                    {
                        "overall_status": state.overall_status.value,
                        "reason": decision.reason,
                    },
                    subtask_id=updated_req.subtask_id,
                )
                return state

        return self.state_store.get_snapshot()

