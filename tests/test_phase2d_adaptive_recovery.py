"""
Phase II-D Tests:
16-Category Failure Taxonomy, Deterministic FailureClassifier, Adaptive Recovery
Decision Model (11 actions), Permanent-Failure Fast-Fail, Bounded Transient Backoff,
and Controlled Comparison vs. Phase-I Simplistic Retry Policy.
"""

from __future__ import annotations

import pytest

from aaflht.policy import (
    ExecutionBudget,
    FailureCategory,
    FailureClassifier,
    PolicyAction,
    ReplanningPolicy,
)
from aaflht.schemas import (
    ExecutionReport,
    RequirementRecord,
    RequirementStatus,
    RevenueTaskContract,
    TaskState,
    ToolCallRecord,
    VerificationCheckResult,
    VerificationCheckType,
    VerificationEvidence,
    VerificationRule,
)


def _base_state_and_req(
    *,
    attempts: int = 1,
    status: RequirementStatus = RequirementStatus.UNTRUSTED,
    blocker_reason: str | None = None,
    ver_summary: str | None = None,
) -> tuple[TaskState, RequirementRecord]:
    rule = VerificationRule(check_type=VerificationCheckType.JSON_VALID, target_path="monthly_revenue.json")
    ev = (
        VerificationEvidence(
            subtask_id="s1",
            passed=False,
            check_results=[
                VerificationCheckResult(
                    check_type=VerificationCheckType.JSON_VALID,
                    target_path="monthly_revenue.json",
                    passed=False,
                    details=ver_summary,
                )
            ],
            summary=ver_summary,
        )
        if ver_summary
        else None
    )
    req1 = RequirementRecord(
        subtask_id="s1",
        title="Aggregate revenue",
        description="Compute monthly_revenue.json",
        status=status,
        acceptance_criteria=[rule],
        attempts=attempts,
        verification_evidence=ev,
        blocker_reason=blocker_reason,
    )
    req2 = RequirementRecord(
        subtask_id="s2",
        title="Downstream digest",
        description="Summarize output",
        depends_on=["s1"],
        status=RequirementStatus.PENDING,
        acceptance_criteria=[rule],
    )
    state = TaskState(
        task_id="t_adapt",
        user_goal="Compute verified monthly revenue",
        acceptance_contract=RevenueTaskContract(
            source_csv="sales.csv",
            output_json="monthly_revenue.json",
            workspace_root="/tmp/ws",
            source_sha256="a" * 64,
        ),
        requirements={"s1": req1, "s2": req2},
    )
    return state, req1


def test_phase2d_all_16_failure_categories_exist_and_classify_cleanly() -> None:
    assert len(list(FailureCategory)) == 16

    # Invalid tool arguments -> REPAIR_TOOL_ARGUMENTS (not replan!)
    state, req = _base_state_and_req(attempts=1, ver_summary="Verification failed")
    rep = ExecutionReport(
        subtask_id="s1",
        claimed_success=False,
        tool_calls=[
            ToolCallRecord(
                tool_name="aggregate_csv_by_month",
                arguments={},
                output="Invalid arguments for aggregate_csv_by_month: missing required argument csv_path",
                succeeded=False,
            )
        ],
        output_summary="Bad args",
    )
    policy = ReplanningPolicy(ExecutionBudget(max_retries_per_subtask=2, max_replans=2))
    dec = policy.evaluate_adaptive(state, req, rep)
    assert dec.failure_record is not None
    assert dec.failure_record.category == FailureCategory.INVALID_TOOL_ARGUMENTS
    assert dec.action == PolicyAction.REPAIR_TOOL_ARGUMENTS
    assert dec.repair_hint is not None

    # Transient service failure -> RETRY_SAME_ACTION with bounded backoff, then SWITCH_APPROVED_MODEL
    dec_t1 = policy.evaluate_adaptive(
        state, req, error_text="HTTP 503 Service Unavailable from local Ollama", has_fallback_model=True
    )
    assert dec_t1.failure_record is not None
    assert dec_t1.failure_record.category == FailureCategory.TEMPORARY_SERVICE_FAILURE
    assert dec_t1.action == PolicyAction.RETRY_SAME_ACTION
    assert 0.0 < dec_t1.backoff_seconds <= 2.0

    state_ex, req_ex = _base_state_and_req(attempts=3)
    dec_t2 = policy.evaluate_adaptive(
        state_ex, req_ex, error_text="Model timeout waiting for Ollama", has_fallback_model=True
    )
    assert dec_t2.failure_record is not None
    assert dec_t2.failure_record.category == FailureCategory.MODEL_TIMEOUT
    assert dec_t2.action == PolicyAction.SWITCH_APPROVED_MODEL

    # Artifact corruption -> RESTORE_CHECKPOINT or INVALIDATE_DEPENDENTS
    dec_corrupt_cp = policy.evaluate_adaptive(
        state, req, error_text="SHA-256 digest mismatch: artifact corrupted", has_checkpoint=True
    )
    assert dec_corrupt_cp.action == PolicyAction.RESTORE_CHECKPOINT
    dec_corrupt_dep = policy.evaluate_adaptive(
        state, req, error_text="SHA-256 digest mismatch: artifact corrupted", has_checkpoint=False
    )
    assert dec_corrupt_dep.action == PolicyAction.INVALIDATE_DEPENDENTS
    assert dec_corrupt_dep.failure_record is not None
    assert dec_corrupt_dep.failure_record.affected_requirements == ["s1", "s2"]

    # Ambiguous requirements -> ASK_USER; Unknown side effect -> PAUSE
    dec_amb = policy.evaluate_adaptive(state, req, error_text="Ambiguous requirement: two conflicting columns")
    assert dec_amb.action == PolicyAction.ASK_USER
    dec_unk = policy.evaluate_adaptive(state, req, error_text="UNKNOWN_OUTCOME on irreversible action")
    assert dec_unk.action == PolicyAction.PAUSE


def test_phase2d_controlled_comparison_adaptive_avoids_wasted_retries_on_permanent_failures() -> None:
    """
    Controlled comparison vs Phase-I simplistic policy:
    On permanent failures (unsafe operation / missing pinned source / contract violation),
    Phase-I `evaluate_post_subtask` would waste retries (`RETRY_SUBTASK`), whereas
    Phase II-D `evaluate_adaptive` fast-fails cleanly (`ABORT_BLOCKED`, 0 wasted retries).
    """
    policy = ReplanningPolicy(ExecutionBudget(max_retries_per_subtask=2, max_replans=2))
    permanent_cases = [
        "Path traversal blocked: '../secret.txt' resolves outside workspace",
        "Write denied: 'sales.csv' is a protected read-only contract input",
        "Required input 'sales.csv' does not exist in workspace",
        "The original task acceptance contract is immutable (contract violation)",
    ]

    phase1_wasted_retries = 0
    phase2_wasted_retries = 0
    for err in permanent_cases:
        state, req = _base_state_and_req(attempts=1, ver_summary=err)
        rep = ExecutionReport(subtask_id="s1", claimed_success=False, output_summary=err)
        d1 = policy.evaluate_post_subtask(state, req, rep)
        d2 = policy.evaluate_adaptive(state, req, rep, error_text=err)
        if d1.action in (PolicyAction.RETRY_SUBTASK, PolicyAction.REPLAN):
            phase1_wasted_retries += 1
        if d2.action in (PolicyAction.RETRY_SUBTASK, PolicyAction.RETRY_SAME_ACTION, PolicyAction.REPLAN, PolicyAction.SELECTIVE_REPLAN):
            phase2_wasted_retries += 1
        assert d2.action == PolicyAction.ABORT_BLOCKED

    assert phase1_wasted_retries == 4
    assert phase2_wasted_retries == 0
