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
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from aaflht.llm_client import LLMError, RUN_DEADLINE, RuntimeBudgetExceeded
from aaflht.planner import PlanValidationError
from aaflht.tools import WorkspaceToolError
from pydantic import ValidationError
from aaflht.checkpoint import (
    CheckpointManager,
    JournalStatus,
    SideEffectKind,
)
from aaflht.executor import Executor
from aaflht.experience import ExperienceStore
from aaflht.logger import EventLogger
from aaflht.memory import (
    ContextBuilder,
    MemoryCategory,
    MemoryStore,
    MemoryTrustLevel,
)
from aaflht.planner import Planner
from aaflht.policy import BudgetController, ExecutionBudget, PolicyAction, ReplanningPolicy
from aaflht.domains import DomainRegistry
from aaflht.schemas import (
    ControlledCodeTaskContract,
    ControlledCodeTaskSpec,
    HumanDecision,
    InterventionKind,
    InterventionRequest,
    MilestoneRecord,
    MilestoneStatus,
    RequirementRecord,
    RequirementStatus,
    StructuredDocTaskContract,
    StructuredDocTaskSpec,
    SubtaskSpec,
    TaskOverallStatus,
    TaskSpecUnion,
    TaskState,
    RevenueTaskSpec,
    StructuredJsonTaskSpec,
)
from aaflht.state_store import StateStoreError, TaskStateStore, _all_required_work_completed, canonicalize_artifact_path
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
        acceptance: TaskSpecUnion | None = RevenueTaskSpec(),
        use_progressive_planning: bool = False,
        memory_store: MemoryStore | None = None,
        context_builder: ContextBuilder | None = None,
        checkpoint_manager: CheckpointManager | None = None,
        experience_store: ExperienceStore | None = None,
        use_adaptive_recovery: bool = False,
        max_concurrency: int = 1,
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
        self.use_progressive_planning = use_progressive_planning
        self.memory_store = memory_store
        self.context_builder = context_builder or ContextBuilder(max_chars=4000)
        self.checkpoint_manager = checkpoint_manager
        self.experience_store = experience_store
        self.use_adaptive_recovery = use_adaptive_recovery
        self.max_concurrency = max(1, int(max_concurrency))
        if acceptance is not None and not DomainRegistry.is_supported_spec(acceptance):
            raise ValueError(
                "Unsupported acceptance request; supply a registered domain TaskSpec"
            )
        self.acceptance = acceptance

    def _finalize_goal(self) -> TaskState:
        state = self.state_store.get_snapshot()
        if state.acceptance_contract is None:
            raise ValueError("No supported task-level acceptance contract was supplied")
        self.logger.log_event(
            "goal_verification_started",
            {
                "contract_kind": state.acceptance_contract.kind,
                "output_json": state.acceptance_contract.output_json,
            },
            component="verifier",
            plan_version=state.plan_version,
        )
        goal = self.verifier.verify_goal_contract(state.acceptance_contract)
        deadline = RUN_DEADLINE.get()
        if deadline is not None and time.monotonic() >= deadline:
            raise RuntimeBudgetExceeded("Runtime limit exceeded during goal verification")
        state = self.state_store.record_goal_verification(goal, caller_role=self.ROLE)
        if goal.verification.passed and state.acceptance_contract.kind == "repository_maintenance_v1":
            from pathlib import Path
            from aaflht.repository import Repository, atomic
            root = Path(state.acceptance_contract.workspace_root)
            _, _, patch = Repository(root).validate(state.acceptance_contract)
            atomic(root.parent / "verified.patch", patch)
        self.logger.log_event(
            "goal_verification_completed",
            {
                "passed": goal.verification.passed,
                "summary": goal.verification.summary,
                "contract_sha256": goal.contract_sha256,
                "output_sha256": goal.output_sha256,
            },
            component="verifier",
            plan_version=state.plan_version,
        )
        self.logger.log_event(
            "task_completed" if state.overall_status == TaskOverallStatus.COMPLETED else "task_blocked",
            {
                "overall_status": state.overall_status.value,
                "total_rounds": state.total_rounds,
                "total_tool_calls": state.total_tool_calls,
                "replan_count": state.replan_count,
            },
            component="orchestrator",
            plan_version=state.plan_version,
        )
        if self.checkpoint_manager is not None:
            self.checkpoint_manager.save_checkpoint(
                run_id=state.task_id,
                state=state,
                active_subtask_id=None,
            )
        if self.memory_store is not None:
            # Clear ephemeral WORKING scratchpad memories when task finishes
            self.memory_store.clear_working_memory(state.task_id)
            if state.overall_status == TaskOverallStatus.COMPLETED:
                # Promote verified PROCEDURAL workflow pattern into MemoryStore
                tool_seq: list[str] = []
                for req in state.requirements.values():
                    if req.last_execution_report:
                        tool_seq.extend(
                            tc.tool_name for tc in req.last_execution_report.tool_calls if tc.succeeded
                        )
                linked_hashes = {
                    p: a.sha256_hash
                    for p, a in state.artifacts.items()
                    if a.verified and a.sha256_hash
                }
                domain_kind = state.acceptance_contract.kind if state.acceptance_contract else "generic"
                self.memory_store.store(
                    run_id=state.task_id,
                    task_id=state.task_id,
                    category=MemoryCategory.PROCEDURAL,
                    trust_level=MemoryTrustLevel.VERIFIED_FACT,
                    content=(
                        f"Verified procedural pattern for {domain_kind}: "
                        f"tools={tool_seq} -> output={state.acceptance_contract.output_json if state.acceptance_contract else 'n/a'}"
                    ),
                    provenance=f"goal_verified:{state.task_id}:v{state.plan_version}",
                    verified=True,
                    artifact_hashes=linked_hashes,
                    tags=[domain_kind, "procedural", "verified_workflow"],
                )
        if self.experience_store is not None and state.overall_status == TaskOverallStatus.COMPLETED:
            exp_rec = self.experience_store.record_from_verified_state(state)
            self.logger.log_event(
                "experience_recorded",
                {
                    "experience_id": exp_rec.experience_id,
                    "task_category": exp_rec.task_category,
                    "tool_sequence": exp_rec.tool_sequence,
                },
                component="state_store",
                plan_version=state.plan_version,
            )
        return state

    def _current_workspace_files(self) -> list[str]:
        res = self.tool_registry.execute_tool("list_workspace_files", {})
        return list(res.get("files", []))

    @staticmethod
    def _to_subtask_spec(req: RequirementRecord) -> SubtaskSpec:
        return SubtaskSpec(
            subtask_id=req.subtask_id,
            requirement_id=req.requirement_id,
            milestone_id=req.milestone_id,
            depends_on=list(req.depends_on),
            artifact_dependencies=list(req.artifact_dependencies),
            required=req.required,
            max_attempts=req.max_attempts,
            title=req.title,
            description=req.description,
            acceptance_criteria=req.acceptance_criteria,
        )

    @staticmethod
    def _next_unrefined_milestone(state: TaskState) -> MilestoneRecord | None:
        """Select the first unrefined milestone whose upstream milestone `depends_on` are COMPLETED."""
        for mrec in state.milestones.values():
            if mrec.refined or mrec.status == MilestoneStatus.BLOCKED:
                continue
            deps_ok = all(
                dep in state.milestones
                and state.milestones[dep].status == MilestoneStatus.COMPLETED
                for dep in mrec.depends_on
            )
            if deps_ok:
                return mrec
        return None

    @staticmethod
    def _next_pending_requirement(state: TaskState) -> RequirementRecord | None:
        """Select the first PENDING requirement whose subtask, milestone, and artifact dependencies are satisfied."""
        pinned_source = (
            canonicalize_artifact_path(state.acceptance_contract.source_path)
            if state.acceptance_contract is not None
            else None
        )
        for req in state.requirements.values():
            if req.status != RequirementStatus.PENDING:
                continue
            deps_satisfied = all(
                dep in state.requirements
                and state.requirements[dep].status == RequirementStatus.COMPLETED
                for dep in req.depends_on
            )
            if not deps_satisfied:
                continue
            if req.milestone_id and req.milestone_id in state.milestones:
                parent_m = state.milestones[req.milestone_id]
                m_deps_ok = all(
                    mdep in state.milestones
                    and state.milestones[mdep].status == MilestoneStatus.COMPLETED
                    for mdep in parent_m.depends_on
                )
                if not m_deps_ok:
                    continue
            art_deps_ok = True
            for art_dep in req.artifact_dependencies:
                canon = canonicalize_artifact_path(art_dep)
                if pinned_source and canon == pinned_source:
                    continue
                art_rec = state.artifacts.get(canon)
                if art_rec is None or not art_rec.verified:
                    art_deps_ok = False
                    break
            if art_deps_ok:
                return req
        return None

    @staticmethod
    def _ready_requirements_disjoint_batch(
        state: TaskState, max_concurrency: int
    ) -> list[RequirementRecord]:
        """
        Phase II-F: Select up to `max_concurrency` dependency-ready PENDING subtasks
        whose target artifact paths are strictly disjoint (conflicting tasks remain serialized).
        """
        pinned_source = (
            canonicalize_artifact_path(state.acceptance_contract.source_path)
            if state.acceptance_contract is not None
            else None
        )
        candidates: list[RequirementRecord] = []
        for req in state.requirements.values():
            if req.status != RequirementStatus.PENDING:
                continue
            if not all(
                dep in state.requirements
                and state.requirements[dep].status == RequirementStatus.COMPLETED
                for dep in req.depends_on
            ):
                continue
            if req.milestone_id and req.milestone_id in state.milestones:
                parent_m = state.milestones[req.milestone_id]
                if not all(
                    mdep in state.milestones
                    and state.milestones[mdep].status == MilestoneStatus.COMPLETED
                    for mdep in parent_m.depends_on
                ):
                    continue
            art_ok = True
            for art_dep in req.artifact_dependencies:
                canon = canonicalize_artifact_path(art_dep)
                if pinned_source and canon == pinned_source:
                    continue
                art_rec = state.artifacts.get(canon)
                if art_rec is None or not art_rec.verified:
                    art_ok = False
                    break
            if art_ok:
                candidates.append(req)

        if max_concurrency <= 1 or len(candidates) <= 1:
            return candidates[:1]

        batch: list[RequirementRecord] = []
        claimed_targets: set[str] = set()
        for req in candidates:
            # Exclude read-only pinned source from false write conflict while checking writable outputs + artifact_deps
            targets = {
                canonicalize_artifact_path(rule.target_path)
                for rule in req.acceptance_criteria
                if not (pinned_source and canonicalize_artifact_path(rule.target_path) == pinned_source)
            }
            art_deps = {canonicalize_artifact_path(d) for d in req.artifact_dependencies}
            if (targets & claimed_targets) or (art_deps & claimed_targets):
                # Write/target or artifact-dependency conflict detected -> keep serialized
                continue
            claimed_targets |= targets
            batch.append(req)
            if len(batch) >= max_concurrency:
                break
        return batch

    def request_human_intervention(
        self,
        *,
        kind: InterventionKind,
        prompt: str,
        subtask_id: str | None = None,
        proposed_action: str = "",
    ) -> InterventionRequest:
        """Pause active execution and persist a traceable human intervention request."""
        req = InterventionRequest(
            intervention_id=f"hitl_{uuid.uuid4().hex[:12]}",
            kind=kind,
            subtask_id=subtask_id,
            prompt=prompt,
            proposed_action=proposed_action,
        )
        pause_status = (
            TaskOverallStatus.CLARIFICATION_REQUIRED
            if kind == InterventionKind.CLARIFICATION
            else TaskOverallStatus.APPROVAL_REQUIRED
        )
        state = self.state_store.record_intervention_request(
            req,
            overall_status=pause_status,
            caller_role=self.ROLE,
        )
        self.logger.log_event(
            "human_intervention_requested",
            req.model_dump(mode="json"),
            subtask_id=subtask_id,
            component="orchestrator",
            plan_version=state.plan_version,
        )
        return req

    def submit_human_decision(
        self,
        decision: HumanDecision,
        *,
        revised_spec: TaskSpecUnion | None = None,
        resume_immediately: bool = True,
    ) -> TaskState:
        """Apply human approval/clarification/rejection/cancellation/contract revision and optionally resume."""
        bound_revised = (
            self.verifier.bind_contract(revised_spec)
            if (decision.decision == "revise_contract" and revised_spec is not None)
            else None
        )
        state = self.state_store.apply_human_decision(
            decision,
            revised_contract=bound_revised,
            caller_role=self.ROLE,
        )
        self.logger.log_event(
            "human_decision_recorded",
            {
                **decision.model_dump(mode="json"),
                "resulting_status": state.overall_status.value,
                "contract_version": state.contract_version,
            },
            component="orchestrator",
            plan_version=state.plan_version,
        )
        if resume_immediately and state.overall_status == TaskOverallStatus.IN_PROGRESS:
            token = RUN_DEADLINE.set(time.monotonic() + self.budget.max_runtime_seconds)
            try:
                return self._execute_loop(state, time.monotonic())
            finally:
                RUN_DEADLINE.reset(token)
        return state

    def cancel_task(self, reason: str = "Cancelled by user") -> TaskState:
        """Safely cancel an active or paused task without declaring completion."""
        state = self.state_store.set_overall_status(
            TaskOverallStatus.CANCELLED,
            reason=reason,
            fact_key="cancelled_reason",
            caller_role=self.ROLE,
        )
        self.logger.log_event(
            "task_cancelled",
            {"reason": reason},
            component="orchestrator",
            plan_version=state.plan_version,
        )
        return state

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
            state = self.state_store.mark_failed(reason, caller_role=self.ROLE)
            self.logger.log_event(
                "task_failed",
                {"reason": reason, "exception_type": type(exc).__name__},
                component="orchestrator",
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
        # B11: Protect pinned immutable contract input(s) from agent write tools.
        if isinstance(state.acceptance_contract, StructuredDocTaskContract):
            for doc in state.acceptance_contract.source_docs:
                self.tool_registry.protect_read_only_path(doc)
        elif not isinstance(state.acceptance_contract, ControlledCodeTaskContract):
            self.tool_registry.protect_read_only_path(state.acceptance_contract.source_path)

        # 2. PLAN: Generate initial structured plan from user goal
        workspace_files = self._current_workspace_files()
        metadata = self.verifier.input_metadata()
        metadata["task_acceptance_contract"] = state.acceptance_contract.model_dump()
        for key, value in metadata.items():
            self.state_store.record_fact(key, value, verified=True, caller_role=self.ROLE)
        planner_metadata = dict(metadata)
        if self.experience_store is not None:
            hints = self.experience_store.retrieve(
                task_category=state.acceptance_contract.kind,
                goal_text=user_goal,
                available_tools=set(self.tool_registry._tools.keys()),
                limit=3,
            )
            if hints:
                planner_metadata["verified_experience_hints_data_only"] = hints
                self.state_store.record_fact(
                    "verified_experience_hints_data_only",
                    hints,
                    verified=False,
                    caller_role=self.ROLE,
                )
        self.logger.log_event(
            "planning_started",
            {"user_goal": user_goal, "workspace_files": workspace_files},
            component="planner",
            plan_version=1,
        )
        if self.use_progressive_planning:
            mplan = self.planner.create_milestone_plan(
                user_goal=user_goal,
                workspace_files=workspace_files,
                known_facts=planner_metadata,
                required_deliverables=[state.acceptance_contract.output_json],
            )
            state = self.state_store.register_milestones(mplan, caller_role=self.ROLE)
            self.logger.log_event(
                "milestone_plan_created",
                {
                    "plan_version": mplan.plan_version,
                    "goal_summary": mplan.goal_summary,
                    "milestone_ids": [m.milestone_id for m in mplan.milestones],
                },
                component="planner",
                plan_version=mplan.plan_version,
            )
        else:
            initial_plan = self.planner.create_plan(
                user_goal=user_goal,
                workspace_files=workspace_files,
                known_facts=planner_metadata,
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
                    "milestone_ids": [m.milestone_id for m in initial_plan.milestones],
                    "subtask_ids": [s.subtask_id for s in initial_plan.subtasks],
                    "subtasks": [
                        {
                            "subtask_id": s.subtask_id,
                            "requirement_id": state.requirements[s.subtask_id].requirement_id,
                            "milestone_id": s.milestone_id,
                            "required": s.required,
                            "title": s.title,
                            "depends_on": s.depends_on,
                            "artifact_dependencies": s.artifact_dependencies,
                        }
                        for s in initial_plan.subtasks
                    ],
                },
                component="planner",
                plan_version=initial_plan.plan_version,
            )

        if self.checkpoint_manager is not None:
            self.checkpoint_manager.save_checkpoint(
                run_id=task_id,
                state=state,
                active_subtask_id=None,
            )

        return self._execute_loop(state, start_time)

    def resume_task(
        self,
        task_id: str,
        *,
        confirm_unknown_action: str | None = None,
    ) -> TaskState:
        """
        Phase II-C durable crash recovery algorithm:
        1. Acquire exclusive resume lease (rejects duplicate concurrent resume).
        2. Load TaskState (or restore from verified SQLite checkpoint if corrupted/truncated).
        3. Revalidate immutable contract & pinned source SHA-256 on disk.
        4. Revalidate completed artifacts & invalidate affected memories/dependents.
        5. Reconcile unfinished journal entries (read-only re-verify or pause on unknown/irreversible).
        6. Check restored budgets; resume canonical execution loop preserving verified work.
        """
        if self.checkpoint_manager is None:
            raise ValueError("resume_task() requires a CheckpointManager.")
        lease_token = self.checkpoint_manager.acquire_resume_lease(task_id)
        token = RUN_DEADLINE.set(time.monotonic() + self.budget.max_runtime_seconds)
        start_time = time.monotonic()
        try:
            # 1-2. Load state or fall back to SHA-256-verified SQLite checkpoint
            state: TaskState
            restored_from_cp = False
            try:
                state = self.state_store.load()
            except Exception:
                cp = self.checkpoint_manager.load_latest_checkpoint(task_id)
                if cp is None:
                    raise StateStoreError(
                        f"Cannot resume '{task_id}': state file corrupt/missing and no durable checkpoint exists."
                    )
                cp_state = TaskState.model_validate_json(cp.state_json)
                state = self.state_store.restore_from_checkpoint(cp_state, caller_role=self.ROLE)
                restored_from_cp = True

            if state.task_id != task_id:
                raise StateStoreError(
                    f"Resume task_id '{task_id}' does not match stored state task_id '{state.task_id}'."
                )

            # 3. Validate immutable goal contract, restore onto verifier & protect pinned input
            if state.acceptance_contract is None or state.acceptance_contract.source_sha256 is None:
                raise StateStoreError("Cannot resume without a valid pinned acceptance contract.")
            self.verifier.restore_contract(state.acceptance_contract)
            if isinstance(state.acceptance_contract, StructuredDocTaskContract):
                for doc in state.acceptance_contract.source_docs:
                    self.tool_registry.protect_read_only_path(doc)
            elif not isinstance(state.acceptance_contract, ControlledCodeTaskContract):
                self.tool_registry.protect_read_only_path(state.acceptance_contract.source_path)

            # 4. Sync any disk-invalidated artifacts with MemoryStore
            if self.memory_store is not None:
                for apath, art in state.artifacts.items():
                    if not art.verified:
                        self.memory_store.invalidate_by_artifact(
                            apath,
                            current_sha256=None,
                            reason="Artifact missing or modified during restart recovery",
                            run_id=task_id,
                        )

            self.logger.log_event(
                "task_resuming",
                {
                    "restored_from_checkpoint": restored_from_cp,
                    "plan_version": state.plan_version,
                    "completed_subtasks": [
                        rid for rid, r in state.requirements.items() if r.status == RequirementStatus.COMPLETED
                    ],
                },
                component="recovery",
                plan_version=state.plan_version,
            )

            # 5. Reconcile unfinished journal entries before re-executing anything
            unfinished = self.checkpoint_manager.find_unfinished_entries(task_id)
            for entry in unfinished:
                if entry.side_effect_kind == SideEffectKind.IRREVERSIBLE or entry.status == JournalStatus.UNKNOWN_OUTCOME:
                    if confirm_unknown_action is None:
                        state = self.state_store.set_overall_status(
                            TaskOverallStatus.APPROVAL_REQUIRED,
                            reason=(
                                f"Interrupted operation '{entry.subtask_id}' (journal {entry.journal_id}) "
                                "has unknown/irreversible side effects; explicit human confirmation required before resuming."
                            ),
                            fact_key="pending_intervention_reason",
                            caller_role=self.ROLE,
                        )
                        self.logger.log_event(
                            "human_approval_required",
                            {
                                "journal_id": entry.journal_id,
                                "subtask_id": entry.subtask_id,
                                "status": entry.status.value,
                                "side_effect_kind": entry.side_effect_kind.value,
                            },
                            subtask_id=entry.subtask_id,
                            component="recovery",
                            plan_version=state.plan_version,
                        )
                        return state
                    if confirm_unknown_action == "abort":
                        self.checkpoint_manager.transition_journal(
                            entry.journal_id,
                            JournalStatus.FAILED,
                            details_update={"reconciliation": "human_aborted"},
                        )
                        state = self.state_store.mark_failed(
                            f"Human aborted interrupted operation '{entry.subtask_id}'.",
                            caller_role=self.ROLE,
                        )
                        self.logger.log_event(
                            "task_blocked",
                            {"reason": f"Human aborted interrupted operation '{entry.subtask_id}'."},
                            subtask_id=entry.subtask_id,
                            component="recovery",
                            plan_version=state.plan_version,
                        )
                        return state
                    # confirm_unknown_action == "retry"
                    self.checkpoint_manager.transition_journal(
                        entry.journal_id,
                        JournalStatus.FAILED,
                        details_update={"reconciliation": "human_approved_retry"},
                    )
                    if entry.subtask_id in state.requirements and state.requirements[entry.subtask_id].status != RequirementStatus.COMPLETED:
                        self.state_store.queue_for_retry(entry.subtask_id, caller_role=self.ROLE)
                    continue

                # Idempotent operation crashed after execution or verification -> read-only verify first!
                published = (state.acceptance_contract.kind == "repository_maintenance_v1"
                             and entry.subtask_id == "repair" and entry.status == JournalStatus.STARTED)
                if (published or entry.status in (JournalStatus.EXECUTED, JournalStatus.VERIFIED)) and entry.subtask_id in state.requirements:
                    req = state.requirements[entry.subtask_id]
                    if req.status != RequirementStatus.COMPLETED:
                        if (state.acceptance_contract.kind == "repository_maintenance_v1"
                                and entry.subtask_id == "repair" and req.attempts < entry.attempt):
                            # The worker may exit after atomic publication and before report persistence.
                            # Count only completed calls recorded within this journal attempt.
                            from aaflht.schemas import ExecutionReport, ToolCallRecord
                            calls = [
                                ToolCallRecord(tool_name=e.payload["tool_name"], arguments=e.payload["arguments"],
                                               succeeded=e.payload["succeeded"], executed_at=e.timestamp,
                                               output=e.payload.get("output_preview", ""))
                                for e in self.logger.read_events()
                                if e.event_type == "tool_call_completed" and e.run_id == task_id
                                and e.subtask_id == "repair" and e.attempt == entry.attempt
                                and e.plan_version == state.plan_version and e.timestamp >= entry.created_at
                            ]
                            if calls:
                                self.state_store.record_execution_report(ExecutionReport(
                                    subtask_id="repair", claimed_success=False, tool_calls=calls,
                                    output_summary="Interrupted worker. Recovered calls from the journal event window."
                                ), caller_role=self.ROLE)
                                self.logger.log_event("interrupted_calls_recovered", {"count": len(calls)},
                                                      subtask_id="repair", component="recovery")
                        evidence = self.verifier.verify_subtask(self._to_subtask_spec(req))
                        if evidence.passed:
                            self.state_store.record_verification_outcome(evidence, caller_role=self.ROLE)
                            self.checkpoint_manager.transition_journal(
                                entry.journal_id,
                                JournalStatus.COMMITTED,
                                details_update={"reconciliation": "verified_on_restart_without_reexecution"},
                            )
                            self.logger.log_event(
                                "journal_reconciled_verified",
                                {"journal_id": entry.journal_id, "subtask_id": entry.subtask_id},
                                subtask_id=entry.subtask_id,
                                component="recovery",
                                plan_version=state.plan_version,
                            )
                            continue
                # Crashed before execution or disk artifact did not pass -> safe retry
                self.checkpoint_manager.transition_journal(
                    entry.journal_id,
                    JournalStatus.FAILED,
                    details_update={"reconciliation": "requeued_after_crash"},
                )
                if entry.subtask_id in state.requirements and state.requirements[entry.subtask_id].status != RequirementStatus.COMPLETED:
                    self.state_store.queue_for_retry(entry.subtask_id, caller_role=self.ROLE)

            state = self.state_store.get_snapshot()

            # 6. Check remaining budget before executing further work
            budget_check = self.budget_controller.check_budget(state, 0.0)
            if not budget_check.within_budget:
                reason = budget_check.exceeded_reason or "Execution budget already exhausted on restart."
                state = self.state_store.mark_budget_exceeded(reason, caller_role=self.ROLE)
                self.logger.log_event("budget_exceeded", {"reason": reason}, component="budget")
                return state

            # 7. Re-queue any UNTRUSTED requirements invalidated by missing/corrupted artifacts on restart
            for rid, req in list(state.requirements.items()):
                if req.status == RequirementStatus.UNTRUSTED:
                    self.state_store.queue_for_retry(rid, caller_role=self.ROLE)

            if state.overall_status != TaskOverallStatus.COMPLETED:
                state = self.state_store.set_overall_status(
                    TaskOverallStatus.IN_PROGRESS,
                    reason="Resumed from durable checkpoint",
                    fact_key="resume_note",
                    caller_role=self.ROLE,
                )
            else:
                return state

            return self._execute_loop(state, start_time)
        except RuntimeBudgetExceeded as exc:
            state = self.state_store.mark_budget_exceeded(str(exc), caller_role=self.ROLE)
            self.logger.log_event("budget_exceeded", {"reason": str(exc)}, component="budget")
            return state
        finally:
            RUN_DEADLINE.reset(token)
            self.checkpoint_manager.release_resume_lease(task_id, lease_token)

    def _execute_loop(self, state: TaskState, start_time: float) -> TaskState:
        # 3. Main Orchestration Loop
        while state.overall_status == TaskOverallStatus.IN_PROGRESS:
            # Re-check external cancellation on disk before starting next step/batch
            latest_on_disk = self.state_store.get_snapshot()
            if latest_on_disk.overall_status == TaskOverallStatus.CANCELLED:
                return latest_on_disk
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

            ready_batch = self._ready_requirements_disjoint_batch(state, self.max_concurrency)
            if len(ready_batch) > 1:
                batch_started = time.monotonic()
                self.logger.log_event(
                    "parallel_batch_started",
                    {
                        "subtask_ids": [r.subtask_id for r in ready_batch],
                        "concurrency": len(ready_batch),
                    },
                    component="orchestrator",
                    plan_version=state.plan_version,
                )
                remaining_tools = max(0, self.budget.max_tool_calls - state.total_tool_calls)
                per_worker_tools = max(1, remaining_tools // len(ready_batch)) if remaining_tools else 0

                # Prepare per-subtask context, WORKING memory, and execution journal BEFORE spawning threads
                batch_prep: list[tuple[RequirementRecord, SubtaskSpec, dict[str, Any], Any]] = []
                for req_item in ready_batch:
                    spec_item = self._to_subtask_spec(req_item)
                    attempt_num = req_item.attempts + 1
                    ctx_item = dict(state.verified_facts)
                    if req_item.verification_evidence and not req_item.verification_evidence.passed:
                        ctx_item["previous_attempt_verification_failure"] = req_item.verification_evidence.summary
                    if self.memory_store is not None:
                        self.memory_store.store(
                            run_id=state.task_id,
                            task_id=state.task_id,
                            requirement_id=req_item.requirement_id,
                            category=MemoryCategory.WORKING,
                            trust_level=MemoryTrustLevel.RAW_OBSERVATION,
                            content=f"Active parallel subtask '{spec_item.subtask_id}' attempt {attempt_num}: {spec_item.title}",
                            provenance=f"working:{spec_item.subtask_id}:attempt_{attempt_num}",
                            verified=False,
                            tags=[spec_item.subtask_id, "working"],
                        )
                        bctx = self.context_builder.build(
                            state=state,
                            active_req=req_item,
                            memory_store=self.memory_store,
                            run_id=state.task_id,
                            include_unverified_memories=False,
                            include_shared_procedural=True,
                        )
                        ctx_item["bounded_context_memories_data_only"] = [
                            item.model_dump() for item in bctx.retrieved_memories_data_only
                        ]
                    j_entry = None
                    if self.checkpoint_manager is not None:
                        j_entry = self.checkpoint_manager.record_intent(
                            run_id=state.task_id,
                            plan_version=state.plan_version,
                            subtask_id=spec_item.subtask_id,
                            attempt=attempt_num,
                            operation_type="subtask_execution",
                            side_effect_kind=SideEffectKind.IDEMPOTENT,
                        )
                        self.checkpoint_manager.transition_journal(j_entry.journal_id, JournalStatus.STARTED)
                    self.logger.log_event(
                        "subtask_started",
                        {"title": spec_item.title, "attempt": attempt_num, "parallel_batch": True},
                        subtask_id=spec_item.subtask_id,
                        component="executor",
                        requirement_id=req_item.requirement_id,
                        attempt=attempt_num,
                        plan_version=state.plan_version,
                    )
                    batch_prep.append((req_item, spec_item, ctx_item, j_entry))

                def _run_one(item_tuple: tuple[RequirementRecord, SubtaskSpec, dict[str, Any], Any]):
                    req_item, spec_item, ctx_item, j_entry = item_tuple
                    try:
                        rep = self.executor.execute_subtask(
                            subtask=spec_item,
                            known_facts=ctx_item,
                            max_tool_calls=per_worker_tools,
                            deadline=start_time + self.budget.max_runtime_seconds,
                        )
                    except Exception as exc:
                        from aaflht.schemas import ExecutionReport

                        rep = ExecutionReport(
                            subtask_id=spec_item.subtask_id,
                            claimed_success=False,
                            tool_calls=[],
                            output_summary=f"Parallel worker error: {exc}",
                            blocker_reason=f"Parallel worker exception ({type(exc).__name__}): {exc}",
                            produced_artifacts=[],
                        )
                    return req_item, spec_item, rep, j_entry

                with ThreadPoolExecutor(max_workers=len(batch_prep)) as pool:
                    batch_results = list(pool.map(_run_one, batch_prep))

                # Serially commit reports, verify, journal, update memory & apply recovery policy on Orchestrator thread
                trigger_replan_reason: str | None = None
                trigger_replan_req: RequirementRecord | None = None
                for req_item, spec_item, rep_item, j_entry in batch_results:
                    if self.checkpoint_manager is not None and j_entry is not None:
                        self.checkpoint_manager.transition_journal(
                            j_entry.journal_id,
                            JournalStatus.EXECUTED,
                            details_update={
                                "claimed_success": rep_item.claimed_success,
                                "produced_artifacts": rep_item.produced_artifacts,
                            },
                        )
                    upd_req = self.state_store.record_execution_report(rep_item, caller_role=self.ROLE)
                    self.logger.log_event(
                        "execution_reported",
                        {
                            "claimed_success": rep_item.claimed_success,
                            "recorded_status": upd_req.status.value,
                            "tool_calls_count": len(rep_item.tool_calls),
                            "produced_artifacts": rep_item.produced_artifacts,
                            "blocker_reason": rep_item.blocker_reason,
                            "parallel_batch": True,
                        },
                        subtask_id=spec_item.subtask_id,
                        component="state_store",
                        requirement_id=upd_req.requirement_id,
                        attempt=upd_req.attempts,
                        plan_version=state.plan_version,
                    )
                    if upd_req.status != RequirementStatus.BLOCKED:
                        ev_item = self.verifier.verify_subtask(spec_item)
                        if self.checkpoint_manager is not None and j_entry is not None:
                            self.checkpoint_manager.transition_journal(
                                j_entry.journal_id, JournalStatus.VERIFIED, details_update={"passed": ev_item.passed}
                            )
                        upd_req = self.state_store.record_verification_outcome(ev_item, caller_role=self.ROLE)
                        if self.checkpoint_manager is not None and j_entry is not None:
                            self.checkpoint_manager.transition_journal(
                                j_entry.journal_id,
                                JournalStatus.COMMITTED if ev_item.passed else JournalStatus.FAILED,
                            )
                        if self.memory_store is not None:
                            self.memory_store.clear_working_memory(state.task_id, requirement_id=upd_req.requirement_id)
                            snap_now = self.state_store.get_snapshot()
                            linked_h = {
                                p: a.sha256_hash for p, a in snap_now.artifacts.items() if a.verified and a.sha256_hash
                            }
                            if ev_item.passed:
                                self.memory_store.store(
                                    run_id=state.task_id,
                                    task_id=state.task_id,
                                    requirement_id=upd_req.requirement_id,
                                    category=MemoryCategory.SEMANTIC,
                                    trust_level=MemoryTrustLevel.VERIFIED_FACT,
                                    content=f"Subtask '{spec_item.subtask_id}' ({spec_item.title}) verified: {ev_item.summary}",
                                    provenance=f"verifier:{spec_item.subtask_id}:attempt_{upd_req.attempts}",
                                    verified=True,
                                    artifact_hashes=linked_h,
                                    tags=[spec_item.subtask_id, "verified", "parallel"],
                                )
                            else:
                                self.memory_store.store(
                                    run_id=state.task_id,
                                    task_id=state.task_id,
                                    requirement_id=upd_req.requirement_id,
                                    category=MemoryCategory.EPISODIC,
                                    trust_level=MemoryTrustLevel.RAW_OBSERVATION,
                                    content=f"Subtask '{spec_item.subtask_id}' attempt {upd_req.attempts} failed verification: {ev_item.summary}",
                                    provenance=f"verifier_fail:{spec_item.subtask_id}:attempt_{upd_req.attempts}",
                                    verified=False,
                                    tags=[spec_item.subtask_id, "failure", "parallel"],
                                )
                        self.logger.log_event(
                            "verification_completed",
                            {
                                "passed": ev_item.passed,
                                "resulting_status": upd_req.status.value,
                                "summary": ev_item.summary,
                                "parallel_batch": True,
                            },
                            subtask_id=spec_item.subtask_id,
                            component="verifier",
                            requirement_id=upd_req.requirement_id,
                            attempt=upd_req.attempts,
                            plan_version=state.plan_version,
                        )
                    else:
                        if self.checkpoint_manager is not None and j_entry is not None:
                            self.checkpoint_manager.transition_journal(j_entry.journal_id, JournalStatus.FAILED)
                        if self.memory_store is not None:
                            self.memory_store.clear_working_memory(state.task_id, requirement_id=upd_req.requirement_id)

                    # Evaluate recovery policy for any failed/blocked parallel subtask
                    if upd_req.status != RequirementStatus.COMPLETED:
                        cur_snap = self.state_store.get_snapshot()
                        dec = (
                            self.policy.evaluate_adaptive(
                                cur_snap, upd_req, rep_item, has_checkpoint=(self.checkpoint_manager is not None)
                            )
                            if self.use_adaptive_recovery
                            else self.policy.evaluate_post_subtask(cur_snap, upd_req, rep_item)
                        )
                        self.logger.log_event(
                            "policy_decision",
                            {
                                "action": dec.action.value,
                                "reason": dec.reason,
                                "parallel_batch": True,
                                **(
                                    {"failure_record": dec.failure_record.model_dump(mode="json")}
                                    if dec.failure_record
                                    else {}
                                ),
                            },
                            subtask_id=upd_req.subtask_id,
                            component="policy",
                            requirement_id=upd_req.requirement_id,
                            attempt=upd_req.attempts,
                            plan_version=cur_snap.plan_version,
                        )
                        if dec.action in (
                            PolicyAction.RETRY_SUBTASK,
                            PolicyAction.RETRY_SAME_ACTION,
                            PolicyAction.REPAIR_TOOL_ARGUMENTS,
                        ):
                            self.state_store.queue_for_retry(upd_req.subtask_id, caller_role=self.ROLE)
                            self.logger.log_event(
                                "subtask_queued_for_retry",
                                {"attempts_so_far": upd_req.attempts, "parallel_batch": True},
                                subtask_id=upd_req.subtask_id,
                                component="recovery",
                                requirement_id=upd_req.requirement_id,
                                attempt=upd_req.attempts,
                                plan_version=cur_snap.plan_version,
                            )
                        elif dec.action in (PolicyAction.REPLAN, PolicyAction.SELECTIVE_REPLAN):
                            if trigger_replan_reason is None:
                                trigger_replan_reason = dec.reason
                                trigger_replan_req = upd_req
                        elif dec.action == PolicyAction.ABORT_BLOCKED:
                            is_opt = not upd_req.required
                            self.state_store.mark_requirement_blocked(
                                upd_req.subtask_id,
                                dec.reason,
                                mark_task_blocked=(not is_opt),
                                caller_role=self.ROLE,
                            )
                            if is_opt:
                                self.logger.log_event(
                                    "optional_subtask_skipped",
                                    {"reason": dec.reason, "parallel_batch": True},
                                    subtask_id=upd_req.subtask_id,
                                    component="recovery",
                                    plan_version=cur_snap.plan_version,
                                )

                self.logger.log_event(
                    "parallel_batch_completed",
                    {
                        "subtask_ids": [r.subtask_id for r in ready_batch],
                        "duration_ms": round((time.monotonic() - batch_started) * 1000.0, 2),
                    },
                    component="orchestrator",
                    plan_version=state.plan_version,
                )
                state = self.state_store.get_snapshot()
                if self.checkpoint_manager is not None:
                    self.checkpoint_manager.save_checkpoint(run_id=state.task_id, state=state)
                if state.overall_status in (
                    TaskOverallStatus.BLOCKED,
                    TaskOverallStatus.CANCELLED,
                    TaskOverallStatus.BUDGET_EXCEEDED,
                ):
                    return state
                if trigger_replan_reason is not None and trigger_replan_req is not None:
                    new_plan = self.planner.replan(
                        state_snapshot=state,
                        trigger_reason=trigger_replan_reason,
                        workspace_files=self._current_workspace_files(),
                    )
                    state = self.state_store.apply_plan(new_plan, is_replan=True, caller_role=self.ROLE)
                    self.logger.log_event(
                        "replan_applied",
                        {"plan_version": new_plan.plan_version, "subtask_ids": [s.subtask_id for s in new_plan.subtasks]},
                        component="recovery",
                        plan_version=new_plan.plan_version,
                    )
                    continue
                if _all_required_work_completed(state) and not any(
                    r.status == RequirementStatus.PENDING for r in state.requirements.values()
                ):
                    return self._finalize_goal()
                continue

            next_req = ready_batch[0] if ready_batch else None
            if next_req is None:
                # Progressive hierarchical refinement: expand next ready unrefined milestone
                ready_milestone = self._next_unrefined_milestone(state)
                if ready_milestone is not None:
                    refined_subtasks = self.planner.refine_milestone(
                        milestone=ready_milestone,
                        state_snapshot=state,
                        workspace_files=self._current_workspace_files(),
                    )
                    state = self.state_store.apply_milestone_refinement(
                        ready_milestone.milestone_id,
                        refined_subtasks,
                        caller_role=self.ROLE,
                    )
                    self.logger.log_event(
                        "milestone_refined",
                        {
                            "milestone_id": ready_milestone.milestone_id,
                            "subtask_ids": [s.subtask_id for s in refined_subtasks],
                        },
                        component="planner",
                        plan_version=state.plan_version,
                    )
                    continue

                # No pending requirements or unrefined milestones remain; check required work
                if _all_required_work_completed(state):
                    return self._finalize_goal()
                # B04: Never overwrite a COMPLETED requirement in the fallback blocker path.
                incomplete_ids = [
                    req_id
                    for req_id, r in state.requirements.items()
                    if r.status != RequirementStatus.COMPLETED
                ]
                if incomplete_ids:
                    target_id = incomplete_ids[0]
                    self.state_store.mark_requirement_blocked(
                        target_id,
                        "No runnable pending subtasks remain, but task is not fully verified.",
                        mark_task_blocked=True,
                        caller_role=self.ROLE,
                    )
                    self.logger.log_event(
                        "task_blocked",
                        {
                            "overall_status": TaskOverallStatus.BLOCKED.value,
                            "reason": "No runnable pending subtasks remain, but task is not fully verified.",
                        },
                        subtask_id=target_id,
                        component="orchestrator",
                        plan_version=state.plan_version,
                    )
                else:
                    self.state_store.mark_failed(
                        "No requirements exist to satisfy the task.",
                        caller_role=self.ROLE,
                    )
                    self.logger.log_event(
                        "task_blocked",
                        {
                            "overall_status": TaskOverallStatus.BLOCKED.value,
                            "reason": "No requirements exist to satisfy the task.",
                        },
                        component="orchestrator",
                        plan_version=state.plan_version,
                    )
                return self.state_store.get_snapshot()

            subtask_spec = self._to_subtask_spec(next_req)
            attempt_number = next_req.attempts + 1

            # Prepare fresh-context facts (including bounded ContextBuilder memories when memory_store is attached)
            context_facts: dict[str, Any] = dict(state.verified_facts)
            if next_req.verification_evidence and not next_req.verification_evidence.passed:
                context_facts["previous_attempt_verification_failure"] = (
                    next_req.verification_evidence.summary
                )
            if self.memory_store is not None:
                # Record ephemeral WORKING memory for active subtask scratchpad
                self.memory_store.store(
                    run_id=state.task_id,
                    task_id=state.task_id,
                    requirement_id=next_req.requirement_id,
                    category=MemoryCategory.WORKING,
                    trust_level=MemoryTrustLevel.RAW_OBSERVATION,
                    content=f"Active subtask '{subtask_spec.subtask_id}' attempt {attempt_number}: {subtask_spec.title}",
                    provenance=f"working:{subtask_spec.subtask_id}:attempt_{attempt_number}",
                    verified=False,
                    tags=[subtask_spec.subtask_id, "working"],
                )
                built_ctx = self.context_builder.build(
                    state=state,
                    active_req=next_req,
                    memory_store=self.memory_store,
                    run_id=state.task_id,
                    include_unverified_memories=False,
                    include_shared_procedural=True,
                )
                context_facts["bounded_context_memories_data_only"] = [
                    item.model_dump() for item in built_ctx.retrieved_memories_data_only
                ]
                context_facts["context_budget_telemetry"] = {
                    "char_budget": built_ctx.char_budget,
                    "used_chars": built_ctx.used_chars,
                    "estimated_tokens": built_ctx.estimated_tokens,
                    "excluded_count": built_ctx.excluded_count,
                }

            self.logger.log_event(
                "subtask_started",
                {
                    "title": subtask_spec.title,
                    "attempt": attempt_number,
                },
                subtask_id=subtask_spec.subtask_id,
                component="executor",
                requirement_id=next_req.requirement_id,
                attempt=attempt_number,
                plan_version=state.plan_version,
            )

            # 4. EXECUTE: Journal INTENDED -> STARTED and run subtask in fresh Executor context
            journal_entry = None
            if self.checkpoint_manager is not None:
                journal_entry = self.checkpoint_manager.record_intent(
                    run_id=state.task_id,
                    plan_version=state.plan_version,
                    subtask_id=subtask_spec.subtask_id,
                    attempt=attempt_number,
                    operation_type="subtask_execution",
                    side_effect_kind=SideEffectKind.IDEMPOTENT,
                )
                self.checkpoint_manager.transition_journal(
                    journal_entry.journal_id,
                    JournalStatus.STARTED,
                )

            def _on_tool_event(ev_type: str, ev_payload: dict[str, Any]) -> None:
                self.logger.log_event(
                    ev_type,
                    ev_payload,
                    subtask_id=subtask_spec.subtask_id,
                    component="executor",
                    requirement_id=next_req.requirement_id,
                    attempt=attempt_number,
                    plan_version=state.plan_version,
                )

            report = self.executor.execute_subtask(
                subtask=subtask_spec,
                known_facts=context_facts,
                max_tool_calls=self.budget.max_tool_calls - state.total_tool_calls,
                deadline=start_time + self.budget.max_runtime_seconds,
                on_tool_event=_on_tool_event,
            )
            if self.checkpoint_manager is not None and journal_entry is not None:
                self.checkpoint_manager.transition_journal(
                    journal_entry.journal_id,
                    JournalStatus.EXECUTED,
                    details_update={
                        "claimed_success": report.claimed_success,
                        "produced_artifacts": report.produced_artifacts,
                    },
                )

            # 5. REMEMBER (Untrusted): Record Executor's claim in TaskStateStore
            updated_req = self.state_store.record_execution_report(
                report,
                caller_role=self.ROLE,
            )
            # B08: Retain sanitized tool-call details in audit log across retries.
            sanitized_calls = [
                {
                    "tool_name": tc.tool_name,
                    "arguments": tc.arguments,
                    "succeeded": tc.succeeded,
                    "output_preview": tc.output[:240],
                }
                for tc in report.tool_calls
            ]
            self.logger.log_event(
                "execution_reported",
                {
                    "claimed_success": report.claimed_success,
                    "recorded_status": updated_req.status.value,
                    "tool_calls_count": len(report.tool_calls),
                    "tool_calls": sanitized_calls,
                    "produced_artifacts": report.produced_artifacts,
                    "blocker_reason": report.blocker_reason,
                    "output_summary": report.output_summary,
                },
                subtask_id=subtask_spec.subtask_id,
                component="state_store",
                requirement_id=updated_req.requirement_id,
                attempt=updated_req.attempts,
                plan_version=state.plan_version,
            )

            if report.budget_exceeded_reason or time.monotonic() - start_time >= self.budget.max_runtime_seconds:
                reason = report.budget_exceeded_reason or "Runtime limit exceeded"
                state = self.state_store.mark_budget_exceeded(reason, caller_role=self.ROLE)
                self.logger.log_event(
                    "budget_exceeded",
                    {"reason": reason},
                    component="budget",
                    plan_version=state.plan_version,
                )
                return state

            # 6. VERIFY & REMEMBER (Authoritative): Run Independent Verifier if not blocked
            if updated_req.status != RequirementStatus.BLOCKED:
                self.logger.log_event(
                    "verification_started",
                    {"criteria_count": len(subtask_spec.acceptance_criteria)},
                    subtask_id=subtask_spec.subtask_id,
                    component="verifier",
                    requirement_id=updated_req.requirement_id,
                    attempt=updated_req.attempts,
                    plan_version=state.plan_version,
                )
                evidence = self.verifier.verify_subtask(subtask_spec)
                if self.checkpoint_manager is not None and journal_entry is not None:
                    self.checkpoint_manager.transition_journal(
                        journal_entry.journal_id,
                        JournalStatus.VERIFIED,
                        details_update={"passed": evidence.passed},
                    )
                if time.monotonic() - start_time >= self.budget.max_runtime_seconds:
                    raise RuntimeBudgetExceeded("Runtime limit exceeded during verification")
                updated_req = self.state_store.record_verification_outcome(
                    evidence,
                    caller_role=self.ROLE,
                )
                if self.checkpoint_manager is not None and journal_entry is not None:
                    self.checkpoint_manager.transition_journal(
                        journal_entry.journal_id,
                        JournalStatus.COMMITTED if evidence.passed else JournalStatus.FAILED,
                    )
                    self.checkpoint_manager.save_checkpoint(
                        run_id=state.task_id,
                        state=self.state_store.get_snapshot(),
                        active_subtask_id=subtask_spec.subtask_id,
                    )
                if self.memory_store is not None:
                    self.memory_store.clear_working_memory(
                        state.task_id, requirement_id=updated_req.requirement_id
                    )
                    snap_after_ver = self.state_store.get_snapshot()
                    linked_hashes = {
                        p: a.sha256_hash
                        for p, a in snap_after_ver.artifacts.items()
                        if a.verified and a.sha256_hash
                    }
                    if evidence.passed:
                        self.memory_store.store(
                            run_id=state.task_id,
                            task_id=state.task_id,
                            requirement_id=updated_req.requirement_id,
                            category=MemoryCategory.SEMANTIC,
                            trust_level=MemoryTrustLevel.VERIFIED_FACT,
                            content=f"Subtask '{subtask_spec.subtask_id}' ({subtask_spec.title}) verified: {evidence.summary}",
                            provenance=f"verifier:{subtask_spec.subtask_id}:attempt_{updated_req.attempts}",
                            verified=True,
                            artifact_hashes=linked_hashes,
                            tags=[subtask_spec.subtask_id, "verified"],
                        )
                    else:
                        self.memory_store.store(
                            run_id=state.task_id,
                            task_id=state.task_id,
                            requirement_id=updated_req.requirement_id,
                            category=MemoryCategory.EPISODIC,
                            trust_level=MemoryTrustLevel.RAW_OBSERVATION,
                            content=f"Subtask '{subtask_spec.subtask_id}' attempt {updated_req.attempts} failed verification: {evidence.summary}",
                            provenance=f"verifier_fail:{subtask_spec.subtask_id}:attempt_{updated_req.attempts}",
                            verified=False,
                            tags=[subtask_spec.subtask_id, "failure"],
                        )
                self.logger.log_event(
                    "verification_completed",
                    {
                        "passed": evidence.passed,
                        "resulting_status": updated_req.status.value,
                        "summary": evidence.summary,
                        "checks": [
                            {
                                "check_type": c.check_type.value,
                                "target_path": c.target_path,
                                "passed": c.passed,
                                "details": c.details,
                            }
                            for c in evidence.check_results
                        ],
                    },
                    subtask_id=subtask_spec.subtask_id,
                    component="verifier",
                    requirement_id=updated_req.requirement_id,
                    attempt=updated_req.attempts,
                    plan_version=state.plan_version,
                )

            state = self.state_store.get_snapshot()
            if _all_required_work_completed(state) and not any(
                r.status == RequirementStatus.PENDING for r in state.requirements.values()
            ):
                return self._finalize_goal()

            if self.checkpoint_manager is not None and state.acceptance_contract.kind == "repository_maintenance_v1":
                self.checkpoint_manager.save_checkpoint(run_id=state.task_id, state=state)
            # 7. POLICY & REPLAN: Decide next recovery action (Phase I or Phase II-D Adaptive)
            if self.use_adaptive_recovery:
                decision = self.policy.evaluate_adaptive(
                    state,
                    updated_req,
                    report,
                    has_checkpoint=(self.checkpoint_manager is not None),
                )
            else:
                decision = self.policy.evaluate_post_subtask(state, updated_req, report)

            policy_payload: dict[str, Any] = {
                "action": decision.action.value,
                "reason": decision.reason,
            }
            if decision.failure_record is not None:
                policy_payload["failure_record"] = decision.failure_record.model_dump(mode="json")
            if decision.backoff_seconds > 0:
                policy_payload["backoff_seconds"] = decision.backoff_seconds
            if decision.repair_hint:
                policy_payload["repair_hint"] = decision.repair_hint

            self.logger.log_event(
                "policy_decision",
                policy_payload,
                subtask_id=subtask_spec.subtask_id,
                component="policy",
                requirement_id=updated_req.requirement_id,
                attempt=updated_req.attempts,
                plan_version=state.plan_version,
            )

            if decision.action == PolicyAction.PROCEED_NEXT_SUBTASK:
                continue

            if decision.action in (
                PolicyAction.RETRY_SUBTASK,
                PolicyAction.RETRY_SAME_ACTION,
                PolicyAction.REPAIR_TOOL_ARGUMENTS,
            ):
                if decision.backoff_seconds > 0:
                    time.sleep(min(decision.backoff_seconds, 0.5))
                if decision.repair_hint:
                    self.state_store.record_fact(
                        f"repair_hint_{updated_req.subtask_id}",
                        decision.repair_hint,
                        verified=False,
                        caller_role=self.ROLE,
                    )
                self.state_store.queue_for_retry(
                    updated_req.subtask_id,
                    caller_role=self.ROLE,
                )
                self.logger.log_event(
                    "subtask_queued_for_retry",
                    {
                        "attempts_so_far": updated_req.attempts,
                        "recovery_action": decision.action.value,
                        "backoff_seconds": decision.backoff_seconds,
                    },
                    subtask_id=updated_req.subtask_id,
                    component="recovery",
                    requirement_id=updated_req.requirement_id,
                    attempt=updated_req.attempts,
                    plan_version=state.plan_version,
                )
                state = self.state_store.get_snapshot()
                continue

            if decision.action in (PolicyAction.ASK_USER, PolicyAction.PAUSE):
                target_status = (
                    TaskOverallStatus.CLARIFICATION_REQUIRED
                    if decision.action == PolicyAction.ASK_USER
                    else TaskOverallStatus.APPROVAL_REQUIRED
                )
                state = self.state_store.set_overall_status(
                    target_status,
                    reason=decision.reason,
                    fact_key="pending_intervention_reason",
                    caller_role=self.ROLE,
                )
                self.logger.log_event(
                    "human_intervention_requested",
                    {"action": decision.action.value, "reason": decision.reason},
                    subtask_id=updated_req.subtask_id,
                    component="recovery",
                    plan_version=state.plan_version,
                )
                return state

            if decision.action == PolicyAction.BUDGET_EXCEEDED:
                state = self.state_store.mark_budget_exceeded(decision.reason, caller_role=self.ROLE)
                self.logger.log_event("budget_exceeded", {"reason": decision.reason}, component="budget")
                return state

            if decision.action in (PolicyAction.REPLAN, PolicyAction.SELECTIVE_REPLAN):
                preserved_before = [
                    rid
                    for rid, r in state.requirements.items()
                    if r.status == RequirementStatus.COMPLETED
                ]
                self.logger.log_event(
                    "replanning_started",
                    {
                        "trigger_reason": decision.reason,
                        "current_plan_version": state.plan_version,
                        "preserved_subtask_ids": preserved_before,
                    },
                    subtask_id=updated_req.subtask_id,
                    component="recovery",
                    requirement_id=updated_req.requirement_id,
                    attempt=updated_req.attempts,
                    plan_version=state.plan_version,
                )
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
                preserved_after = [
                    rid
                    for rid, r in state.requirements.items()
                    if r.status == RequirementStatus.COMPLETED
                ]
                if preserved_after:
                    self.logger.log_event(
                        "verified_progress_preserved",
                        {
                            "preserved_subtask_ids": preserved_after,
                            "plan_version": new_plan.plan_version,
                        },
                        component="state_store",
                        plan_version=new_plan.plan_version,
                    )
                self.logger.log_event(
                    "replan_applied",
                    {
                        "plan_version": new_plan.plan_version,
                        "replan_count": state.replan_count,
                        "subtask_ids": [s.subtask_id for s in new_plan.subtasks],
                        "preserved_subtask_ids": preserved_after,
                    },
                    component="recovery",
                    plan_version=new_plan.plan_version,
                )
                continue

            if decision.action == PolicyAction.ABORT_BLOCKED:
                is_optional_only = not updated_req.required
                self.state_store.mark_requirement_blocked(
                    updated_req.subtask_id,
                    decision.reason,
                    mark_task_blocked=(not is_optional_only),
                    caller_role=self.ROLE,
                )
                state = self.state_store.get_snapshot()
                if is_optional_only:
                    self.logger.log_event(
                        "optional_subtask_skipped",
                        {"reason": decision.reason},
                        subtask_id=updated_req.subtask_id,
                        component="recovery",
                        requirement_id=updated_req.requirement_id,
                        attempt=updated_req.attempts,
                        plan_version=state.plan_version,
                    )
                    continue
                self.logger.log_event(
                    "task_blocked",
                    {
                        "overall_status": state.overall_status.value,
                        "reason": decision.reason,
                    },
                    subtask_id=updated_req.subtask_id,
                    component="recovery",
                    requirement_id=updated_req.requirement_id,
                    attempt=updated_req.attempts,
                    plan_version=state.plan_version,
                )
                return state

        return self.state_store.get_snapshot()

