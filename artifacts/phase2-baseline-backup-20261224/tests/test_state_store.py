"""
Unit Tests for Phase 1: Typed Schemas & Persistent JSON Task State Store.

Tests cover:
1. TaskState creation and JSON disk persistence.
2. Plan application and initial `PENDING` requirement status.
3. Zero-trust Executor claim handling (`claimed_success=True` -> `UNTRUSTED`).
4. Rejection of unverified completion (both at Schema level and Store level).
5. Rejection of completion when VerificationEvidence has `passed=False`.
6. Successful transition to `COMPLETED` only when backed by passing `VerificationEvidence`.
7. Single-writer authority enforcement (only `caller_role="orchestrator"` can mutate state).
8. Retry queuing and blocker transitions.
9. Preservation of verified progress (`COMPLETED` requirements) across replanning.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from aaflht.schemas import (
    ExecutionReport,
    RequirementRecord,
    RequirementStatus,
    SubtaskSpec,
    TaskOverallStatus,
    TaskPlan,
    ToolCallRecord,
    VerificationCheckResult,
    VerificationCheckType,
    VerificationEvidence,
    VerificationRule,
)
from aaflht.state_store import (
    StateAuthorityError,
    TaskStateStore,
    UnverifiedCompletionError,
)


def _build_sample_plan() -> TaskPlan:
    """Create a realistic two-step plan for the sales CSV -> JSON report task."""
    return TaskPlan(
        plan_version=1,
        goal_summary="Calculate monthly revenue from sales.csv and write report.json",
        reasoning="First inspect the CSV and compute totals, then write and verify report.json.",
        subtasks=[
            SubtaskSpec(
                subtask_id="subtask_1",
                title="Inspect sales CSV and compute monthly revenue",
                description="Read sales.csv and extract monthly totals.",
                acceptance_criteria=[
                    VerificationRule(
                        check_type=VerificationCheckType.FILE_EXISTS,
                        target_path="sales.csv",
                        description="Input CSV must exist in workspace",
                    )
                ],
            ),
            SubtaskSpec(
                subtask_id="subtask_2",
                title="Write monthly revenue JSON report",
                description="Create report.json with total_revenue and monthly_breakdown.",
                acceptance_criteria=[
                    VerificationRule(
                        check_type=VerificationCheckType.JSON_VALID,
                        target_path="report.json",
                        description="Output must be valid JSON",
                    ),
                    VerificationRule(
                        check_type=VerificationCheckType.JSON_HAS_KEYS,
                        target_path="report.json",
                        expected_value=["total_revenue", "monthly_breakdown"],
                        description="Output JSON must contain required keys",
                    ),
                ],
            ),
        ],
    )


def test_task_initialization_and_json_persistence(tmp_path: Path) -> None:
    """Verify that TaskStateStore creates a valid JSON file and reloads it identically."""
    state_file = tmp_path / "task_state.json"
    store = TaskStateStore(state_file)

    initial_state = store.initialize_task(
        task_id="task_001",
        user_goal="Read sales.csv and generate monthly revenue JSON report.",
    )

    assert state_file.exists()
    assert initial_state.task_id == "task_001"
    assert initial_state.overall_status == TaskOverallStatus.INITIALIZED
    assert initial_state.requirements == {}

    # Reload from disk into a fresh store instance
    reloaded_store = TaskStateStore(state_file)
    reloaded_state = reloaded_store.load()
    assert reloaded_state.task_id == "task_001"
    assert reloaded_state.user_goal == initial_state.user_goal


def test_executor_claim_is_marked_untrusted_never_completed(tmp_path: Path) -> None:
    """
    Prove the core architectural principle:
    Even when the Executor reports `claimed_success=True`, the requirement status
    becomes `UNTRUSTED`, never `COMPLETED`.
    """
    store = TaskStateStore(tmp_path / "task_state.json")
    store.initialize_task("task_002", "Generate revenue report")
    store.apply_plan(_build_sample_plan())

    report = ExecutionReport(
        subtask_id="subtask_1",
        claimed_success=True,
        tool_calls=[
            ToolCallRecord(
                tool_name="read_csv_summary",
                arguments={"path": "sales.csv"},
                output="3 rows read",
                succeeded=True,
            )
        ],
        output_summary="Successfully read sales.csv and computed monthly totals.",
        discovered_facts={"january_revenue": 5000.0},
        produced_artifacts=["intermediate_summary.txt"],
    )

    updated_req = store.record_execution_report(report)

    assert updated_req.status == RequirementStatus.UNTRUSTED
    assert updated_req.status != RequirementStatus.COMPLETED
    assert updated_req.attempts == 1
    assert updated_req.verification_evidence is None

    state = store.load()
    assert state.facts["january_revenue"] == 5000.0
    assert state.artifacts["intermediate_summary.txt"].verified is False
    assert state.overall_status == TaskOverallStatus.IN_PROGRESS


def test_cannot_mark_completed_without_verification_evidence(tmp_path: Path) -> None:
    """
    Prove that neither the Store nor the Pydantic Schema allows `COMPLETED` status
    without passing `VerificationEvidence`.
    """
    store = TaskStateStore(tmp_path / "task_state.json")
    store.initialize_task("task_003", "Generate revenue report")
    store.apply_plan(_build_sample_plan())

    # 1. Store-level rejection when evidence is None
    with pytest.raises(UnverifiedCompletionError, match="without VerificationEvidence"):
        store.mark_requirement_completed("subtask_1", evidence=None)

    # 2. Schema-level rejection if someone tries to construct RequirementRecord(status=COMPLETED) directly
    with pytest.raises(ValidationError, match="cannot be marked COMPLETED without independent VerificationEvidence"):
        RequirementRecord(
            subtask_id="subtask_1",
            title="Test",
            description="Test",
            status=RequirementStatus.COMPLETED,
            acceptance_criteria=[
                VerificationRule(
                    check_type=VerificationCheckType.FILE_EXISTS,
                    target_path="sales.csv",
                )
            ],
            verification_evidence=None,
        )


def test_failed_verification_prevents_completion(tmp_path: Path) -> None:
    """
    Prove that when the Independent Verifier detects a failure (`passed=False`),
    the requirement remains `UNTRUSTED` and cannot be marked `COMPLETED`.
    """
    store = TaskStateStore(tmp_path / "task_state.json")
    store.initialize_task("task_004", "Generate revenue report")
    store.apply_plan(_build_sample_plan())

    failed_evidence = VerificationEvidence(
        subtask_id="subtask_2",
        passed=False,
        check_results=[
            VerificationCheckResult(
                check_type=VerificationCheckType.JSON_VALID,
                target_path="report.json",
                passed=True,
                details="report.json is valid JSON",
            ),
            VerificationCheckResult(
                check_type=VerificationCheckType.JSON_HAS_KEYS,
                target_path="report.json",
                passed=False,
                observed_value=["total_revenue"],
                details="Missing required key: 'monthly_breakdown'",
            ),
        ],
        summary="1 of 2 verification checks failed.",
    )

    # Attempting to force completion with failed evidence raises UnverifiedCompletionError
    with pytest.raises(UnverifiedCompletionError, match="VerificationEvidence.passed is False"):
        store.mark_requirement_completed("subtask_2", evidence=failed_evidence)

    # Recording the verification outcome keeps the requirement UNTRUSTED
    req = store.record_verification_outcome(failed_evidence)
    assert req.status == RequirementStatus.UNTRUSTED
    assert req.verification_evidence is not None
    assert req.verification_evidence.passed is False


def test_evidence_schema_rejects_contradictory_pass_flag() -> None:
    """
    Prove that `VerificationEvidence` cannot claim `passed=True` if any individual
    check in `check_results` failed.
    """
    with pytest.raises(ValidationError, match="cannot be True when one or more check_results failed"):
        VerificationEvidence(
            subtask_id="subtask_1",
            passed=True,
            check_results=[
                VerificationCheckResult(
                    check_type=VerificationCheckType.FILE_EXISTS,
                    target_path="sales.csv",
                    passed=False,
                    details="File sales.csv does not exist",
                )
            ],
            summary="Contradictory evidence",
        )


def test_evidence_backed_completion_and_overall_task_completion(tmp_path: Path) -> None:
    """
    Verify that when all subtasks receive passing `VerificationEvidence`,
    each transitions to `COMPLETED` and `TaskState.overall_status` becomes `COMPLETED`.
    """
    store = TaskStateStore(tmp_path / "task_state.json")
    store.initialize_task("task_005", "Generate revenue report")
    store.apply_plan(_build_sample_plan())

    # Complete subtask_1 with valid evidence
    evidence_1 = VerificationEvidence(
        subtask_id="subtask_1",
        passed=True,
        check_results=[
            VerificationCheckResult(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path="sales.csv",
                passed=True,
                details="sales.csv exists (245 bytes)",
            )
        ],
        summary="All checks passed for subtask_1.",
    )
    req_1 = store.mark_requirement_completed("subtask_1", evidence_1)
    assert req_1.status == RequirementStatus.COMPLETED
    assert store.load().overall_status == TaskOverallStatus.IN_PROGRESS

    # Complete subtask_2 with valid evidence
    evidence_2 = VerificationEvidence(
        subtask_id="subtask_2",
        passed=True,
        check_results=[
            VerificationCheckResult(
                check_type=VerificationCheckType.JSON_VALID,
                target_path="report.json",
                passed=True,
                details="Valid JSON",
            ),
            VerificationCheckResult(
                check_type=VerificationCheckType.JSON_HAS_KEYS,
                target_path="report.json",
                passed=True,
                observed_value=["total_revenue", "monthly_breakdown"],
                details="All required keys present",
            ),
        ],
        summary="All checks passed for subtask_2.",
    )
    req_2 = store.mark_requirement_completed("subtask_2", evidence_2)
    assert req_2.status == RequirementStatus.COMPLETED

    final_state = store.load()
    assert final_state.overall_status == TaskOverallStatus.COMPLETED


def test_only_orchestrator_may_mutate_state(tmp_path: Path) -> None:
    """
    Enforce Section 4.E: Only the Orchestrator may update authoritative task-state records.
    """
    store = TaskStateStore(tmp_path / "task_state.json")
    store.initialize_task("task_006", "Generate revenue report", caller_role="orchestrator")
    store.apply_plan(_build_sample_plan(), caller_role="orchestrator")

    with pytest.raises(StateAuthorityError, match="Role 'executor' is not permitted"):
        store.record_fact("hacked", True, caller_role="executor")

    with pytest.raises(StateAuthorityError, match="Role 'planner' is not permitted"):
        store.queue_for_retry("subtask_1", caller_role="planner")


def test_replanning_preserves_verified_completed_requirements(tmp_path: Path) -> None:
    """
    Verify that when selective replanning (`apply_plan(..., is_replan=True)`) occurs,
    already `COMPLETED` subtasks and their `VerificationEvidence` are preserved intact.
    """
    store = TaskStateStore(tmp_path / "task_state.json")
    store.initialize_task("task_007", "Generate revenue report")
    store.apply_plan(_build_sample_plan())

    # Verify subtask_1
    evidence_1 = VerificationEvidence(
        subtask_id="subtask_1",
        passed=True,
        check_results=[
            VerificationCheckResult(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path="sales.csv",
                passed=True,
                details="sales.csv exists",
            )
        ],
        summary="Verified subtask_1",
    )
    store.mark_requirement_completed("subtask_1", evidence_1)

    # Now replan: subtask_1 is still listed, subtask_2 is replaced by subtask_2b
    new_plan = TaskPlan(
        plan_version=2,
        goal_summary="Updated plan after discovering missing column",
        subtasks=[
            SubtaskSpec(
                subtask_id="subtask_1",
                title="Inspect sales CSV",
                description="Already done",
                acceptance_criteria=[
                    VerificationRule(
                        check_type=VerificationCheckType.FILE_EXISTS,
                        target_path="sales.csv",
                    )
                ],
            ),
            SubtaskSpec(
                subtask_id="subtask_2b",
                title="Write normalized JSON report",
                description="Create report.json with normalized revenue fields.",
                acceptance_criteria=[
                    VerificationRule(
                        check_type=VerificationCheckType.FILE_EXISTS,
                        target_path="report.json",
                    )
                ],
            ),
        ],
    )

    updated_state = store.apply_plan(new_plan, is_replan=True)
    assert updated_state.plan_version == 2
    assert updated_state.replan_count == 1
    assert updated_state.requirements["subtask_1"].status == RequirementStatus.COMPLETED
    assert updated_state.requirements["subtask_1"].verification_evidence is not None
    assert updated_state.requirements["subtask_2b"].status == RequirementStatus.PENDING

