"""
Authoritative JSON Task State Store for AAFLHT.

Why this module exists:
-----------------------
Long-horizon tasks fail when agents rely solely on transient LLM conversation
history ("context drift") or when an Executor's self-reported completion is
accepted without proof ("false completion").

Inspired by LongHorizon-Harness, `TaskStateStore` provides:
  1. Persistent JSON state on disk (`requirements`, `artifacts`, `facts`).
  2. Single-writer authority: ONLY the Orchestrator (`caller_role="orchestrator"`)
     is permitted to mutate authoritative task state.
  3. Zero-trust execution recording: Recording an `ExecutionReport` (even with
     `claimed_success=True`) sets the requirement status to `UNTRUSTED`, never
     `COMPLETED`.
  4. Evidence-backed completion: A requirement can transition to `COMPLETED`
     ONLY when accompanied by a passing `VerificationEvidence` object from the
     Independent Verifier.
  5. Preservation of verified progress across replanning.
"""

from __future__ import annotations

import os
import threading
import time
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

_STATE_PATH_LOCKS_GUARD = threading.Lock()
_STATE_PATH_LOCKS: dict[Path, threading.RLock] = {}
_STATE_LOCK_RETRY_ATTEMPTS = 12
_STATE_LOCK_BASE_DELAY_SECONDS = 0.005


def _get_state_path_lock(path: Path) -> threading.RLock:
    resolved = path.resolve()
    with _STATE_PATH_LOCKS_GUARD:
        lock = _STATE_PATH_LOCKS.get(resolved)
        if lock is None:
            lock = threading.RLock()
            _STATE_PATH_LOCKS[resolved] = lock
        return lock


def _is_transient_windows_lock(exc: OSError) -> bool:
    if isinstance(exc, PermissionError):
        return True
    return getattr(exc, "winerror", None) in (5, 32, 33)

from aaflht.schemas import (
    ArtifactRecord,
    ExecutionReport,
    RequirementRecord,
    RequirementStatus,
    TaskOverallStatus,
    TaskPlan,
    TaskState,
    VerificationEvidence,
    RevenueTaskContract,
    StructuredJsonTaskContract,
    GoalVerification,
    compute_stable_requirement_id,
    utc_now,
)
from aaflht.tools import compute_sha256, resolve_workspace_path


def canonicalize_artifact_path(path_str: str) -> str:
    """Normalize workspace-relative artifact paths (e.g., './report.json' -> 'report.json')."""
    cleaned = path_str.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    pure = PurePosixPath(cleaned)
    return pure.as_posix() if cleaned else path_str.strip()


class StateStoreError(Exception):
    """Base exception for TaskStateStore errors."""


class StateAuthorityError(StateStoreError):
    """Raised when a non-orchestrator component attempts to mutate task state."""


class UnverifiedCompletionError(StateStoreError):
    """Raised when attempting to mark a requirement completed without passing evidence."""


class RequirementNotFoundError(StateStoreError):
    """Raised when referencing a subtask_id that does not exist in TaskState."""


class TaskStateStore:
    """
    Manages persistent JSON storage and state-transition rules for `TaskState`.
    """

    AUTHORIZED_WRITER_ROLE = "orchestrator"

    def __init__(self, state_file_path: str | Path) -> None:
        self.state_file_path = Path(state_file_path)
        self._state: TaskState | None = None
        self._initializing: bool = False

    def _resolve_artifact_on_disk(self, canonical_path: str) -> Path | None:
        if self._state is not None and self._state.acceptance_contract is not None:
            candidate = resolve_workspace_path(
                Path(self._state.acceptance_contract.workspace_root), canonical_path)
            return candidate if candidate.is_file() else None
        base_dir = self.state_file_path.parent.resolve()
        for root in (base_dir, base_dir / "workspace", base_dir / "ws"):
            try:
                candidate = (root / canonical_path).resolve()
            except OSError:
                continue
            if candidate.is_relative_to(base_dir) and candidate.is_file():
                return candidate
        return None

    def _assert_orchestrator_authority(self, caller_role: str) -> None:
        """Enforce Section 4.E: Only the Orchestrator may update authoritative records."""
        if caller_role != self.AUTHORIZED_WRITER_ROLE:
            raise StateAuthorityError(
                f"Role '{caller_role}' is not permitted to mutate authoritative task state. "
                f"Only '{self.AUTHORIZED_WRITER_ROLE}' has write authority."
            )

    def _require_loaded_state(self) -> TaskState:
        """Reload latest persisted state from disk when present to prevent stale cached overwrites."""
        if self.state_file_path.exists():
            return self.load()
        if self._state is not None:
            return self._state
        raise StateStoreError(
            f"TaskState has not been initialized and no state file exists at '{self.state_file_path}'."
        )

    def _get_requirement(self, state: TaskState, subtask_id: str) -> RequirementRecord:
        if subtask_id not in state.requirements:
            raise RequirementNotFoundError(
                f"Requirement '{subtask_id}' not found in TaskState."
            )
        return state.requirements[subtask_id]

    def _save(self, state: TaskState) -> None:
        """
        Validate state invariants and atomically persist `TaskState` as formatted JSON.
        """
        with _get_state_path_lock(self.state_file_path):
            state.updated_at = utc_now()
            # Re-validate the entire model (including all model_validators) before saving
            validated = TaskState.model_validate(state.model_dump())
            if not self._initializing and self.state_file_path.exists():
                previous = TaskState.model_validate_json(self._read_state_text())
                if validated.acceptance_contract != previous.acceptance_contract:
                    raise StateStoreError("The original task acceptance contract is immutable")
            self.state_file_path.parent.mkdir(parents=True, exist_ok=True)
            if self._initializing and self.state_file_path.exists():
                raise StateStoreError(f"Refusing to overwrite existing state: {self.state_file_path}")
            temp_path = self.state_file_path.with_name(
                f"{self.state_file_path.name}.{uuid.uuid4().hex}.tmp"
            )
            try:
                temp_path.write_text(validated.model_dump_json(indent=2), encoding="utf-8")
                if self._initializing and self.state_file_path.exists():
                    raise StateStoreError(f"Refusing to overwrite existing state: {self.state_file_path}")
                if self._initializing:
                    # Publish fully written bytes without replacing a concurrent winner.
                    # Unlike exists()+replace(), hard-link creation is exclusive on NTFS.
                    try:
                        os.link(temp_path, self.state_file_path)
                    except FileExistsError as exc:
                        raise StateStoreError(f"Refusing to overwrite existing state: {self.state_file_path}") from exc
                else:
                    last_exc: OSError | None = None
                    for attempt in range(_STATE_LOCK_RETRY_ATTEMPTS):
                        try:
                            temp_path.replace(self.state_file_path)
                            last_exc = None
                            break
                        except OSError as exc:
                            if not _is_transient_windows_lock(exc):
                                raise
                            last_exc = exc
                            time.sleep(min(0.05, _STATE_LOCK_BASE_DELAY_SECONDS * (attempt + 1)))
                    if last_exc is not None:
                        raise last_exc
            finally:
                temp_path.unlink(missing_ok=True)
            self._state = validated

    def _read_state_text(self) -> str:
        last_exc: OSError | None = None
        for attempt in range(_STATE_LOCK_RETRY_ATTEMPTS):
            try:
                return self.state_file_path.read_text(encoding="utf-8")
            except OSError as exc:
                if not _is_transient_windows_lock(exc):
                    raise
                last_exc = exc
                time.sleep(min(0.05, _STATE_LOCK_BASE_DELAY_SECONDS * (attempt + 1)))
        assert last_exc is not None
        raise last_exc

    def load(self) -> TaskState:
        """Load and validate `TaskState` from the JSON file on disk, revalidating artifact digests."""
        with _get_state_path_lock(self.state_file_path):
            if not self.state_file_path.exists():
                raise StateStoreError(f"State file does not exist at '{self.state_file_path}'.")
            raw_json = self._read_state_text()
            loaded = TaskState.model_validate_json(raw_json)
            self._state = loaded  # Explicit workspace binding for contracted artifact resolution.
            for path, artifact in loaded.artifacts.items():
                if artifact.verified and artifact.sha256_hash:
                    disk_file = self._resolve_artifact_on_disk(canonicalize_artifact_path(path))
                    if disk_file is None or compute_sha256(disk_file) != artifact.sha256_hash:
                        artifact.verified = False
                        req_id = artifact.produced_by_subtask
                        if (
                            req_id in loaded.requirements
                            and loaded.requirements[req_id].status == RequirementStatus.COMPLETED
                        ):
                            loaded.requirements[req_id].status = RequirementStatus.UNTRUSTED
                        if loaded.overall_status == TaskOverallStatus.COMPLETED:
                            loaded.overall_status = TaskOverallStatus.IN_PROGRESS
            # Cascade-invalidate any COMPLETED downstream dependent if an upstream dependency
            # was invalidated on load (Phase 03 dependency-aware integrity check).
            invalidated_ids = {
                req_id
                for req_id, req in loaded.requirements.items()
                if req.status != RequirementStatus.COMPLETED
            }
            changed = True
            while changed:
                changed = False
                for req_id, req in loaded.requirements.items():
                    if req.status == RequirementStatus.COMPLETED and any(
                        dep in invalidated_ids for dep in req.depends_on
                    ):
                        req.status = RequirementStatus.UNTRUSTED
                        invalidated_ids.add(req_id)
                        changed = True
                        if loaded.overall_status == TaskOverallStatus.COMPLETED:
                            loaded.overall_status = TaskOverallStatus.IN_PROGRESS

            if (loaded.acceptance_contract is not None and loaded.goal_verification is not None
                    and loaded.goal_verification.verification.passed):
                contract, goal = loaded.acceptance_contract, loaded.goal_verification
                try:
                    root = Path(contract.workspace_root)
                    intact = (
                        compute_sha256(resolve_workspace_path(root, contract.source_path)) == contract.source_sha256
                        and compute_sha256(resolve_workspace_path(root, contract.output_json)) == goal.output_sha256
                    )
                except (OSError, ValueError):
                    intact = False
                if not intact:
                    loaded.goal_verification = None
                    if loaded.overall_status == TaskOverallStatus.COMPLETED:
                        loaded.overall_status = TaskOverallStatus.IN_PROGRESS
            self._state = loaded
            return self._state.model_copy(deep=True)

    def get_snapshot(self) -> TaskState:
        """Return a deep read-only copy of the current `TaskState`."""
        state = self._require_loaded_state()
        return state.model_copy(deep=True)

    def initialize_task(
        self,
        task_id: str,
        user_goal: str,
        *,
        caller_role: str = "orchestrator",
        acceptance_contract: RevenueTaskContract | StructuredJsonTaskContract | None = None,
    ) -> TaskState:
        """Create and persist a brand-new `TaskState` for `user_goal`."""
        self._assert_orchestrator_authority(caller_role)
        if self.state_file_path.exists():
            raise StateStoreError(f"Refusing to overwrite existing state: {self.state_file_path}")
        state = TaskState(
            task_id=task_id,
            user_goal=user_goal,
            overall_status=TaskOverallStatus.INITIALIZED,
            acceptance_contract=acceptance_contract,
        )
        self._initializing = True
        try:
            self._save(state)
        finally:
            self._initializing = False
        return self.get_snapshot()

    def apply_plan(
        self,
        plan: TaskPlan,
        *,
        is_replan: bool = False,
        caller_role: str = "orchestrator",
    ) -> TaskState:
        """
        Register subtasks from a `TaskPlan` into `TaskState`.

        Preserves verified progress across subtasks:
        If a requirement with the same `subtask_id` was already `COMPLETED`
        with valid `VerificationEvidence`, it is preserved intact during replanning.
        """
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()

        updated_requirements: dict[str, RequirementRecord] = {}
        completed_by_req_id: dict[str, RequirementRecord] = {}

        # First, preserve any already-completed requirements from previous plan versions
        for existing_id, existing_req in state.requirements.items():
            if existing_req.status == RequirementStatus.COMPLETED:
                updated_requirements[existing_id] = existing_req
                if existing_req.requirement_id:
                    completed_by_req_id[existing_req.requirement_id] = existing_req

        # Add or update subtasks from the new plan (never overwriting COMPLETED ones,
        # and deduplicating renamed subtasks that carry an identical verified requirement_id)
        for spec in plan.subtasks:
            stable_req_id = spec.requirement_id or compute_stable_requirement_id(spec)
            if (
                spec.subtask_id in updated_requirements
                and updated_requirements[spec.subtask_id].status == RequirementStatus.COMPLETED
            ):
                continue
            if is_replan and stable_req_id in completed_by_req_id:
                # Renamed subtask targeting an already-verified identical obligation:
                # preserve the verified progress without repeating work.
                continue

            updated_requirements[spec.subtask_id] = RequirementRecord(
                subtask_id=spec.subtask_id,
                requirement_id=stable_req_id,
                depends_on=list(spec.depends_on),
                title=spec.title,
                description=spec.description,
                status=RequirementStatus.PENDING,
                acceptance_criteria=spec.acceptance_criteria,
            )

        state.requirements = updated_requirements
        state.plan_version = plan.plan_version
        if is_replan:
            state.replan_count += 1
            # B09: Consume one-time verified replan trigger after plan transition.
            if state.verified_facts.get("requires_replan") is True:
                state.verified_facts["requires_replan"] = False
                state.facts["requires_replan"] = False

        # Determine overall task status after applying plan
        if state.acceptance_contract is None and all(r.status == RequirementStatus.COMPLETED for r in state.requirements.values()):
            state.overall_status = TaskOverallStatus.COMPLETED
        else:
            state.overall_status = TaskOverallStatus.IN_PROGRESS

        self._save(state)
        return self.get_snapshot()

    def record_execution_report(
        self,
        report: ExecutionReport,
        *,
        caller_role: str = "orchestrator",
    ) -> RequirementRecord:
        """
        Record an Executor's subtask execution report.

        CRITICAL ARCHITECTURAL RULE:
        The Executor's claim of success (`report.claimed_success == True`) is NEVER
        treated as proof of completion. Recording an execution report sets the
        requirement status to `UNTRUSTED` (or `BLOCKED` if the Executor reported a
        blocker), awaiting independent verification.
        """
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        req = self._get_requirement(state, report.subtask_id)

        if req.status == RequirementStatus.COMPLETED:
            raise StateStoreError(
                f"Requirement '{report.subtask_id}' is already COMPLETED and cannot be re-executed."
            )

        req.attempts += 1
        req.last_execution_report = report
        req.attempt_history.append(report)
        req.updated_at = utc_now()

        state.total_rounds += 1
        state.total_tool_calls += len(report.tool_calls)

        # Merge any discovered facts into persistent task state
        if report.discovered_facts:
            state.facts.update(report.discovered_facts)

        # Track any artifacts reported by the Executor as unverified until checked
        for raw_artifact_path in report.produced_artifacts:
            artifact_path = canonicalize_artifact_path(raw_artifact_path)
            state.artifacts[artifact_path] = ArtifactRecord(
                path=artifact_path,
                description=f"Artifact reported by subtask '{report.subtask_id}'",
                produced_by_subtask=report.subtask_id,
                verified=False,
            )

        # Transition requirement status: NEVER directly to COMPLETED!
        if report.blocker_reason and report.blocker_reason.strip():
            req.status = RequirementStatus.BLOCKED
            req.blocker_reason = report.blocker_reason.strip()
        else:
            req.status = RequirementStatus.UNTRUSTED
            req.blocker_reason = None

        self._save(state)
        return self._state.requirements[report.subtask_id].model_copy(deep=True)  # type: ignore[union-attr]

    def record_verification_outcome(
        self,
        evidence: VerificationEvidence,
        *,
        caller_role: str = "orchestrator",
    ) -> RequirementRecord:
        """
        Record the Independent Verifier's outcome (`VerificationEvidence`).

        - If `evidence.passed` is True, transitions the requirement to `COMPLETED`,
          links the evidence, marks associated artifacts as verified, and updates
          `overall_status` to `COMPLETED` if all requirements are now verified.
        - If `evidence.passed` is False, keeps the requirement in `UNTRUSTED` state
          with the failure evidence attached.
        """
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        req = self._get_requirement(state, evidence.subtask_id)

        req.verification_evidence = evidence
        req.verification_history.append(evidence)
        req.updated_at = utc_now()

        if evidence.passed:
            req.status = RequirementStatus.COMPLETED
            req.blocker_reason = None

            # Mark artifacts produced by this subtask or checked by evidence as verified
            checked_paths = {
                canonicalize_artifact_path(res.target_path) for res in evidence.check_results
            }
            # Tracking must not depend on the executor's artifact self-report.
            for canon in checked_paths:
                if canon not in state.artifacts and self._resolve_artifact_on_disk(canon) is not None:
                    state.artifacts[canon] = ArtifactRecord(
                        path=canon, produced_by_subtask=evidence.subtask_id,
                        description="File checked by independent verification",
                    )
            for path, artifact in state.artifacts.items():
                canon = canonicalize_artifact_path(path)
                if canon in checked_paths:
                    artifact.verified = True
                    disk_file = self._resolve_artifact_on_disk(canon)
                    if disk_file is not None:
                        artifact.sha256_hash = compute_sha256(disk_file)
                    artifact.updated_at = utc_now()

            # Check if the entire task is now verified
            if state.acceptance_contract is None and state.requirements and all(
                r.status == RequirementStatus.COMPLETED for r in state.requirements.values()
            ):
                state.overall_status = TaskOverallStatus.COMPLETED
        else:
            # Verification failed -> remains UNTRUSTED
            req.status = RequirementStatus.UNTRUSTED

        self._save(state)
        return self._state.requirements[evidence.subtask_id].model_copy(deep=True)  # type: ignore[union-attr]

    def record_goal_verification(self, goal: GoalVerification, *, caller_role: str = "orchestrator") -> TaskState:
        """Only this gate completes a contracted task; plan updates cannot do so."""
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        contract = state.acceptance_contract
        if contract is None or goal.contract_sha256 != contract.fingerprint():
            raise UnverifiedCompletionError("Goal evidence does not match the original contract")
        state.goal_verification = goal
        if goal.verification.passed:
            if not state.requirements or not all(r.status == RequirementStatus.COMPLETED for r in state.requirements.values()):
                raise UnverifiedCompletionError("Subtasks remain unverified")
            root = Path(contract.workspace_root)
            if (contract.source_sha256 is None or goal.source_sha256 != contract.source_sha256
                    or compute_sha256(resolve_workspace_path(root, contract.source_path)) != goal.source_sha256
                    or not goal.output_sha256
                    or compute_sha256(resolve_workspace_path(root, contract.output_json)) != goal.output_sha256):
                raise UnverifiedCompletionError("Contract files changed before completion commit")
            existing = state.artifacts.get(contract.output_json)
            state.artifacts[contract.output_json] = ArtifactRecord(
                path=contract.output_json,
                produced_by_subtask=existing.produced_by_subtask if existing else "__goal_contract__",
                description="Output verified against original task contract", verified=True,
                sha256_hash=goal.output_sha256,
            )
            state.overall_status = TaskOverallStatus.COMPLETED
        else:
            state.overall_status = TaskOverallStatus.BLOCKED
            state.facts["goal_contract_failure"] = goal.verification.summary
        self._save(state)
        return self.get_snapshot()

    def mark_requirement_completed(
        self,
        subtask_id: str,
        evidence: VerificationEvidence | None,
        *,
        caller_role: str = "orchestrator",
    ) -> RequirementRecord:
        """
        Explicitly attempt to mark `subtask_id` as `COMPLETED`.

        Raises `UnverifiedCompletionError` if `evidence` is None or `evidence.passed` is False.
        """
        self._assert_orchestrator_authority(caller_role)
        if evidence is None:
            raise UnverifiedCompletionError(
                f"Cannot mark requirement '{subtask_id}' as COMPLETED without VerificationEvidence."
            )
        if not evidence.passed:
            raise UnverifiedCompletionError(
                f"Cannot mark requirement '{subtask_id}' as COMPLETED because "
                f"VerificationEvidence.passed is False ({evidence.summary})."
            )
        if evidence.subtask_id != subtask_id:
            raise UnverifiedCompletionError(
                f"Evidence subtask_id '{evidence.subtask_id}' does not match '{subtask_id}'."
            )
        return self.record_verification_outcome(evidence, caller_role=caller_role)

    def queue_for_retry(
        self,
        subtask_id: str,
        *,
        caller_role: str = "orchestrator",
    ) -> RequirementRecord:
        """
        Transition an `UNTRUSTED` requirement back to `PENDING` for retry,
        preserving its `attempts` counter and history.
        """
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        req = self._get_requirement(state, subtask_id)

        if req.status == RequirementStatus.COMPLETED:
            raise StateStoreError(
                f"Requirement '{subtask_id}' is already COMPLETED and cannot be retried."
            )

        req.status = RequirementStatus.PENDING
        req.updated_at = utc_now()
        self._save(state)
        return self._state.requirements[subtask_id].model_copy(deep=True)  # type: ignore[union-attr]

    def mark_requirement_blocked(
        self,
        subtask_id: str,
        reason: str,
        *,
        mark_task_blocked: bool = False,
        caller_role: str = "orchestrator",
    ) -> RequirementRecord:
        """Mark a requirement (and optionally the overall task) as `BLOCKED`."""
        self._assert_orchestrator_authority(caller_role)
        if not reason or not reason.strip():
            raise ValueError("A non-empty blocker reason is required to mark a requirement BLOCKED.")

        state = self._require_loaded_state()
        req = self._get_requirement(state, subtask_id)
        req.status = RequirementStatus.BLOCKED
        req.blocker_reason = reason.strip()
        req.updated_at = utc_now()

        if mark_task_blocked:
            state.overall_status = TaskOverallStatus.BLOCKED

        self._save(state)
        return self._state.requirements[subtask_id].model_copy(deep=True)  # type: ignore[union-attr]

    def record_fact(
        self,
        key: str,
        value: Any,
        *,
        evidence: VerificationEvidence | None = None,
        verified: bool = False,
        caller_role: str = "orchestrator",
    ) -> TaskState:
        """
        Store or update a discovered domain fact in persistent task state.
        Only promotes `key` into `verified_facts` when backed by passing
        `VerificationEvidence` or explicit verifier metadata (`verified=True`).
        """
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        state.facts[key] = value
        if verified or (evidence is not None and evidence.passed):
            state.verified_facts[key] = value
        self._save(state)
        return self.get_snapshot()

    def mark_budget_exceeded(
        self,
        reason: str,
        *,
        caller_role: str = "orchestrator",
    ) -> TaskState:
        """Transition overall task status to `BUDGET_EXCEEDED` and record the reason in `facts`."""
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        state.overall_status = TaskOverallStatus.BUDGET_EXCEEDED
        state.facts["budget_exceeded_reason"] = reason
        self._save(state)
        return self.get_snapshot()


    def mark_failed(
        self,
        reason: str,
        *,
        caller_role: str = "orchestrator",
    ) -> TaskState:
        """Transition overall task status to `BLOCKED` due to an unrecoverable error (B06)."""
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        state.overall_status = TaskOverallStatus.BLOCKED
        state.facts["failure_reason"] = reason
        self._save(state)
        return self.get_snapshot()
