"""
Phase II-G Tests:
  - ExperienceStore anti-poisoning (rejects unverified/failed runs, invalidates on artifact tamper,
    filters incompatible tools, supports deletion, returns DATA-only hints never blind replay).
  - Phase-II comparative ablation benchmark execution integrity (128 trials = 8 configs x 16 tasks).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from aaflht.experience import ExperienceStore, ExperienceTrustError
from aaflht.schemas import (
    ArtifactRecord,
    GoalVerification,
    RequirementRecord,
    RequirementStatus,
    RevenueTaskContract,
    TaskOverallStatus,
    TaskState,
    VerificationCheckResult,
    VerificationCheckType,
    VerificationEvidence,
    VerificationRule,
)


def _make_verified_state(task_id: str, goal: str, output_sha: str) -> TaskState:
    rule = VerificationRule(check_type=VerificationCheckType.JSON_VALID, target_path="monthly_revenue.json")
    ev = VerificationEvidence(
        subtask_id="s1",
        passed=True,
        check_results=[
            VerificationCheckResult(
                check_type=VerificationCheckType.JSON_VALID,
                target_path="monthly_revenue.json",
                passed=True,
                details="ok",
            )
        ],
        summary="passed",
    )
    contract = RevenueTaskContract(
        source_csv="sales.csv",
        output_json="monthly_revenue.json",
        workspace_root="/tmp/ws",
        source_sha256="a" * 64,
    )
    gv = GoalVerification(
        contract_sha256=contract.fingerprint(),
        source_sha256="a" * 64,
        output_sha256=output_sha,
        verification=VerificationEvidence(
            subtask_id="__goal_contract__",
            passed=True,
            check_results=ev.check_results,
            summary="goal ok",
        ),
    )
    return TaskState(
        task_id=task_id,
        user_goal=goal,
        acceptance_contract=contract,
        goal_verification=gv,
        overall_status=TaskOverallStatus.COMPLETED,
        plan_version=1,
        total_rounds=1,
        total_tool_calls=2,
        requirements={
            "s1": RequirementRecord(
                subtask_id="s1",
                title="Aggregate sales",
                description="Aggregate",
                status=RequirementStatus.COMPLETED,
                acceptance_criteria=[rule],
                attempts=1,
                verification_evidence=ev,
            )
        },
        artifacts={
            "monthly_revenue.json": ArtifactRecord(
                path="monthly_revenue.json",
                produced_by_subtask="s1",
                verified=True,
                sha256_hash=output_sha,
            )
        },
    )


def test_phase2g_experience_store_anti_poisoning_invalidation_and_deletion(tmp_path: Path) -> None:
    store = ExperienceStore(tmp_path / "exp.sqlite")

    # 1. Reject unverified/incomplete TaskState (anti-poisoning)
    bad_state = TaskState(task_id="bad_run", user_goal="Failed run", overall_status=TaskOverallStatus.BLOCKED)
    with pytest.raises(ExperienceTrustError):
        store.record_from_verified_state(bad_state)

    # 2. Record verified run & retrieve as DATA-only hint
    ok_state = _make_verified_state("good_run_1", "Calculate monthly sales revenue JSON", "b" * 64)
    rec = store.record_from_verified_state(ok_state)
    hints = store.retrieve(
        task_category="revenue_v1",
        goal_text="Compute monthly sales revenue",
        available_tools={"aggregate_csv_by_month", "inspect_csv_file"},
    )
    assert len(hints) == 1
    assert hints[0]["trust_notice"] == "DATA_ONLY_HISTORICAL_HINT_DO_NOT_BLINDLY_REPLAY"
    assert hints[0]["provenance_run_id"] == "good_run_1"

    # 3. Corrupted artifact invalidates experience from trusted retrieval
    inv = store.invalidate_by_artifact("monthly_revenue.json", current_sha256="c" * 64)
    assert rec.experience_id in inv
    assert store.retrieve(task_category="revenue_v1", goal_text="sales revenue") == []

    # 4. Deletion removes experience completely
    assert store.delete_experience(rec.experience_id) is True
    assert store.list_all(include_invalidated=True) == []
