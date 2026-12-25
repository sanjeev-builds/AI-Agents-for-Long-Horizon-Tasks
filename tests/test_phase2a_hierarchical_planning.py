"""
Phase II-A Regression & Integration Tests:
Hierarchical Planning, Progressive Milestone Refinement, Advanced DAG Validation,
Artifact Dependencies, Optional vs. Required Invariants, and 20+ Operation Workflow.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel

from aaflht.executor import Executor
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import PlanValidationError, Planner, validate_milestone_plan, validate_plan
from aaflht.policy import ExecutionBudget
from aaflht.schemas import (
    MilestonePlan,
    MilestoneRefinement,
    MilestoneSpec,
    MilestoneStatus,
    RequirementStatus,
    RevenueTaskSpec,
    SubtaskSpec,
    TaskOverallStatus,
    TaskPlan,
    VerificationCheckType,
    VerificationRule,
)
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier

T = TypeVar("T", bound=BaseModel)


class _ScriptedHierarchicalLLM:
    """Deterministic LLM stub supporting MilestonePlan, MilestoneRefinement, TaskPlan, and Executor steps."""

    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = list(responses)
        self.recorded_prompts: list[tuple[str, str]] = []

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        self.recorded_prompts.append((response_model.__name__, user_prompt))
        if not self._responses:
            raise AssertionError(f"Unexpected LLM call for {response_model.__name__}")
        raw = self._responses.pop(0)
        return response_model.model_validate(raw)


def _rule(ctype: VerificationCheckType, target: str, expected: Any = None) -> VerificationRule:
    return VerificationRule(check_type=ctype, target_path=target, expected_value=expected)


def test_phase2a_rejects_invalid_hierarchical_dags_and_conflicts() -> None:
    # 1. Milestone cycle
    with pytest.raises(PlanValidationError, match="Circular dependency"):
        validate_milestone_plan(
            MilestonePlan(
                goal_summary="Cycle",
                milestones=[
                    MilestoneSpec(milestone_id="m1", title="M1", description="d", depends_on=["m2"]),
                    MilestoneSpec(milestone_id="m2", title="M2", description="d", depends_on=["m1"]),
                ],
            )
        )

    # 2. Invalid parent milestone reference
    with pytest.raises(PlanValidationError, match="unknown parent milestone_id"):
        validate_plan(
            TaskPlan(
                goal_summary="Bad parent",
                milestones=[MilestoneSpec(milestone_id="m1", title="M1", description="d")],
                subtasks=[
                    SubtaskSpec(
                        subtask_id="s1",
                        milestone_id="m_missing",
                        title="S1",
                        description="d",
                        acceptance_criteria=[_rule(VerificationCheckType.JSON_VALID, "a.json")],
                    )
                ],
            )
        )

    # 3. Required subtask depending on optional subtask
    with pytest.raises(PlanValidationError, match="cannot depend on optional subtask"):
        validate_plan(
            TaskPlan(
                goal_summary="Unsatisfiable",
                subtasks=[
                    SubtaskSpec(
                        subtask_id="s_opt",
                        title="Opt",
                        description="d",
                        required=False,
                        acceptance_criteria=[_rule(VerificationCheckType.FILE_EXISTS, "sales.csv")],
                    ),
                    SubtaskSpec(
                        subtask_id="s_req",
                        title="Req",
                        description="d",
                        required=True,
                        depends_on=["s_opt"],
                        acceptance_criteria=[_rule(VerificationCheckType.JSON_VALID, "monthly_revenue.json")],
                    ),
                ],
            )
        )

    # 4. Optional subtask cannot substitute for required deliverable
    with pytest.raises(PlanValidationError, match="Goal omission"):
        validate_plan(
            TaskPlan(
                goal_summary="Optional substitution",
                subtasks=[
                    SubtaskSpec(
                        subtask_id="s1",
                        title="Check input",
                        description="d",
                        required=True,
                        acceptance_criteria=[_rule(VerificationCheckType.FILE_CONTAINS, "sales.csv", "revenue")],
                    ),
                    SubtaskSpec(
                        subtask_id="s_opt_report",
                        title="Optional report",
                        description="d",
                        required=False,
                        acceptance_criteria=[_rule(VerificationCheckType.JSON_VALID, "monthly_revenue.json")],
                    ),
                ],
            ),
            required_deliverables=["monthly_revenue.json"],
        )

    # 5. Conflicting acceptance criteria on same file+field
    with pytest.raises(PlanValidationError, match="Conflicting acceptance criteria"):
        validate_plan(
            TaskPlan(
                goal_summary="Conflicting criteria",
                subtasks=[
                    SubtaskSpec(
                        subtask_id="s1",
                        title="S1",
                        description="d",
                        acceptance_criteria=[
                            _rule(
                                VerificationCheckType.JSON_FIELD_EQUALS,
                                "meta.json",
                                {"field": "status", "value": "ok"},
                            )
                        ],
                    ),
                    SubtaskSpec(
                        subtask_id="s2",
                        title="S2",
                        description="d",
                        acceptance_criteria=[
                            _rule(
                                VerificationCheckType.JSON_FIELD_EQUALS,
                                "meta.json",
                                {"field": "status", "value": "failed"},
                            )
                        ],
                    ),
                ],
            )
        )

    # 6. Cross-milestone inverted dependency cycle
    with pytest.raises(PlanValidationError, match="Cross-milestone dependency cycle"):
        validate_plan(
            TaskPlan(
                goal_summary="Inverted hierarchy",
                milestones=[
                    MilestoneSpec(milestone_id="m1", title="M1", description="d"),
                    MilestoneSpec(milestone_id="m2", title="M2", description="d", depends_on=["m1"]),
                ],
                subtasks=[
                    SubtaskSpec(
                        subtask_id="s1",
                        milestone_id="m1",
                        title="S1",
                        description="d",
                        depends_on=["s2"],
                        acceptance_criteria=[_rule(VerificationCheckType.FILE_CONTAINS, "sales.csv", "date")],
                    ),
                    SubtaskSpec(
                        subtask_id="s2",
                        milestone_id="m2",
                        title="S2",
                        description="d",
                        acceptance_criteria=[_rule(VerificationCheckType.JSON_VALID, "monthly_revenue.json")],
                    ),
                ],
            )
        )


def test_phase2a_progressive_multi_milestone_20plus_operations_and_cascade_invalidation(tmp_path: Path) -> None:
    """
    Genuine multi-milestone progressive workflow with 4 dependent milestones, 12 subtasks,
    and 24 real sandboxed tool operations (audit, digests, staged metadata, optional note,
    and final exact-Decimal revenue report), followed by artifact-dependency tamper invalidation.
    """
    ws = tmp_path / "ws"
    ws.mkdir()
    csv_text = (
        "date,region,revenue\n"
        "2026-01-10,North,1000.50\n"
        "2026-02-15,South,2500.25\n"
        "2026-03-20,East,1500.00\n"
        "2026-04-05,West,3000.75\n"
    )
    (ws / "sales.csv").write_text(csv_text, encoding="utf-8")

    # Progressive planning sequence:
    # 1. MilestonePlan (4 milestones: M1 -> M2 -> M3 -> M4)
    # 2. Refine M1 (3 subtasks, 6 tool calls)
    # 3. Refine M2 (3 subtasks, 6 tool calls)
    # 4. Refine M3 (3 subtasks incl. 1 optional subtask that fails safely, 6 tool calls)
    # 5. Refine M4 (3 subtasks incl. final monthly_revenue.json, 6 tool calls)
    # Total genuine tool calls: >= 22 across 4 milestones and 12 subtasks!
    responses: list[dict[str, Any]] = [
        {
            "plan_version": 1,
            "goal_summary": "Execute 4-milestone progressive revenue audit and verified report generation.",
            "reasoning": "Decompose into ingestion, staging, QA checks, and final verified aggregation.",
            "milestones": [
                {"milestone_id": "m1_ingest", "title": "M1 Ingest & Fingerprint", "description": "Inspect sales.csv and capture integrity metadata", "depends_on": [], "required": True, "expected_deliverables": ["m1_manifest.json"]},
                {"milestone_id": "m2_stage", "title": "M2 Stage Regional Summaries", "description": "Produce intermediate staging artifacts", "depends_on": ["m1_ingest"], "required": True, "expected_deliverables": ["m2_stage_a.json", "m2_stage_b.json"]},
                {"milestone_id": "m3_audit", "title": "M3 Cross-Check & Optional Note", "description": "Verify intermediate staging consistency", "depends_on": ["m2_stage"], "required": True, "expected_deliverables": ["m3_audit.json"]},
                {"milestone_id": "m4_publish", "title": "M4 Final Revenue Contract", "description": "Compute exact monthly_revenue.json and publish digest", "depends_on": ["m3_audit"], "required": True, "expected_deliverables": ["monthly_revenue.json", "m4_release.json"]},
            ],
        },
        # --- Refine M1 ---
        {
            "milestone_id": "m1_ingest",
            "subtasks": [
                {
                    "subtask_id": "m1_s1",
                    "title": "List & inspect sales.csv",
                    "description": "List files and inspect sales.csv headers.",
                    "artifact_dependencies": ["sales.csv"],
                    "acceptance_criteria": [{"check_type": "file_contains", "target_path": "sales.csv", "expected_value": "revenue"}],
                },
                {
                    "subtask_id": "m1_s2",
                    "title": "Compute source digest & read text",
                    "description": "Hash sales.csv and verify header text.",
                    "depends_on": ["m1_s1"],
                    "acceptance_criteria": [{"check_type": "file_contains", "target_path": "sales.csv", "expected_value": "2026-01-10"}],
                },
                {
                    "subtask_id": "m1_s3",
                    "title": "Write M1 manifest",
                    "description": "Write m1_manifest.json recording source check.",
                    "depends_on": ["m1_s2"],
                    "acceptance_criteria": [
                        {"check_type": "json_valid", "target_path": "m1_manifest.json"},
                        {"check_type": "json_has_keys", "target_path": "m1_manifest.json", "expected_value": ["stage", "source"]},
                    ],
                },
            ],
        },
        # Exec m1_s1 (2 tools)
        {"action_type": "call_tool", "thought": "list", "tool_name": "list_workspace_files", "tool_arguments": {}},
        {"action_type": "call_tool", "thought": "inspect", "tool_name": "inspect_csv_file", "tool_arguments": {"csv_path": "sales.csv"}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Inspected sales.csv"},
        # Exec m1_s2 (2 tools)
        {"action_type": "call_tool", "thought": "hash", "tool_name": "compute_file_sha256", "tool_arguments": {"path": "sales.csv"}},
        {"action_type": "call_tool", "thought": "read", "tool_name": "read_text_file", "tool_arguments": {"path": "sales.csv"}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Computed SHA-256"},
        # Exec m1_s3 (2 tools)
        {"action_type": "call_tool", "thought": "write m1", "tool_name": "write_json_file", "tool_arguments": {"path": "m1_manifest.json", "data": {"stage": "m1", "source": "sales.csv", "rows": 4}}},
        {"action_type": "call_tool", "thought": "hash m1", "tool_name": "compute_file_sha256", "tool_arguments": {"path": "m1_manifest.json"}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Wrote m1_manifest.json"},
        # --- Refine M2 ---
        {
            "milestone_id": "m2_stage",
            "subtasks": [
                {
                    "subtask_id": "m2_s1",
                    "title": "Write stage A artifact",
                    "description": "Read m1_manifest.json and write m2_stage_a.json.",
                    "artifact_dependencies": ["m1_manifest.json"],
                    "acceptance_criteria": [{"check_type": "json_field_equals", "target_path": "m2_stage_a.json", "expected_value": {"field": "part", "value": "A"}}],
                },
                {
                    "subtask_id": "m2_s2",
                    "title": "Write stage B artifact",
                    "description": "Write m2_stage_b.json after stage A.",
                    "depends_on": ["m2_s1"],
                    "artifact_dependencies": ["m2_stage_a.json"],
                    "acceptance_criteria": [{"check_type": "json_field_equals", "target_path": "m2_stage_b.json", "expected_value": {"field": "part", "value": "B"}}],
                },
                {
                    "subtask_id": "m2_s3",
                    "title": "Write stage index",
                    "description": "Write m2_index.json referencing both staging files.",
                    "depends_on": ["m2_s2"],
                    "artifact_dependencies": ["m2_stage_a.json", "m2_stage_b.json"],
                    "acceptance_criteria": [{"check_type": "json_has_keys", "target_path": "m2_index.json", "expected_value": ["parts"]}],
                },
            ],
        },
        # Exec m2_s1 (2 tools)
        {"action_type": "call_tool", "thought": "read m1", "tool_name": "read_text_file", "tool_arguments": {"path": "m1_manifest.json"}},
        {"action_type": "call_tool", "thought": "write a", "tool_name": "write_json_file", "tool_arguments": {"path": "m2_stage_a.json", "data": {"part": "A", "months": ["2026-01", "2026-02"]}}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Wrote stage A"},
        # Exec m2_s2 (2 tools)
        {"action_type": "call_tool", "thought": "read a", "tool_name": "read_text_file", "tool_arguments": {"path": "m2_stage_a.json"}},
        {"action_type": "call_tool", "thought": "write b", "tool_name": "write_json_file", "tool_arguments": {"path": "m2_stage_b.json", "data": {"part": "B", "months": ["2026-03", "2026-04"]}}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Wrote stage B"},
        # Exec m2_s3 (2 tools)
        {"action_type": "call_tool", "thought": "hash b", "tool_name": "compute_file_sha256", "tool_arguments": {"path": "m2_stage_b.json"}},
        {"action_type": "call_tool", "thought": "write idx", "tool_name": "write_json_file", "tool_arguments": {"path": "m2_index.json", "data": {"parts": ["m2_stage_a.json", "m2_stage_b.json"]}}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Wrote stage index"},
        # --- Refine M3 ---
        {
            "milestone_id": "m3_audit",
            "subtasks": [
                {
                    "subtask_id": "m3_s1",
                    "title": "Audit stage index",
                    "description": "Read m2_index.json and write m3_audit.json.",
                    "artifact_dependencies": ["m2_index.json"],
                    "acceptance_criteria": [{"check_type": "json_field_equals", "target_path": "m3_audit.json", "expected_value": {"field": "audit", "value": "passed"}}],
                },
                {
                    "subtask_id": "m3_s2_optional",
                    "title": "Optional decorative notes",
                    "description": "Optional non-blocking note that fails verification once.",
                    "depends_on": ["m3_s1"],
                    "required": False,
                    "max_attempts": 1,
                    "acceptance_criteria": [{"check_type": "file_contains", "target_path": "optional_note.txt", "expected_value": "NEVER_MATCH"}],
                },
                {
                    "subtask_id": "m3_s3",
                    "title": "Write M3 checksum summary",
                    "description": "Compute hash of m3_audit.json and record m3_checksum.json.",
                    "depends_on": ["m3_s1"],
                    "artifact_dependencies": ["m3_audit.json"],
                    "acceptance_criteria": [{"check_type": "json_has_keys", "target_path": "m3_checksum.json", "expected_value": ["audit_sha256"]}],
                },
            ],
        },
        # Exec m3_s1 (2 tools)
        {"action_type": "call_tool", "thought": "read idx", "tool_name": "read_text_file", "tool_arguments": {"path": "m2_index.json"}},
        {"action_type": "call_tool", "thought": "write audit", "tool_name": "write_json_file", "tool_arguments": {"path": "m3_audit.json", "data": {"audit": "passed"}}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Wrote m3_audit.json"},
        # Exec m3_s2_optional (1 tool -> fails verification, max_attempts=1 -> skipped safely!)
        {"action_type": "call_tool", "thought": "write opt", "tool_name": "write_text_file", "tool_arguments": {"path": "optional_note.txt", "content": "plain note"}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Wrote optional note"},
        # Exec m3_s3 (2 tools)
        {"action_type": "call_tool", "thought": "hash audit", "tool_name": "compute_file_sha256", "tool_arguments": {"path": "m3_audit.json"}},
        {"action_type": "call_tool", "thought": "write chk", "tool_name": "write_json_file", "tool_arguments": {"path": "m3_checksum.json", "data": {"audit_sha256": "recorded"}}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Recorded audit checksum"},
        # --- Refine M4 ---
        {
            "milestone_id": "m4_publish",
            "subtasks": [
                {
                    "subtask_id": "m4_s1",
                    "title": "Compute exact monthly_revenue.json",
                    "description": "Aggregate sales.csv using aggregate_csv_by_month.",
                    "artifact_dependencies": ["m3_checksum.json"],
                    "acceptance_criteria": [
                        {"check_type": "json_valid", "target_path": "monthly_revenue.json"},
                        {"check_type": "json_has_keys", "target_path": "monthly_revenue.json", "expected_value": ["total_revenue", "monthly_breakdown"]},
                    ],
                },
                {
                    "subtask_id": "m4_s2",
                    "title": "Write release manifest",
                    "description": "Compute digest of final report and write m4_release.json.",
                    "depends_on": ["m4_s1"],
                    "artifact_dependencies": ["monthly_revenue.json"],
                    "acceptance_criteria": [{"check_type": "json_field_equals", "target_path": "m4_release.json", "expected_value": {"field": "ready", "value": True}}],
                },
                {
                    "subtask_id": "m4_s3",
                    "title": "Verify workspace inventory",
                    "description": "List final files and confirm m4_release.json.",
                    "depends_on": ["m4_s2"],
                    "artifact_dependencies": ["m4_release.json"],
                    "acceptance_criteria": [{"check_type": "file_contains", "target_path": "m4_release.json", "expected_value": "m4_complete"}],
                },
            ],
        },
        # Exec m4_s1 (2 tools)
        {"action_type": "call_tool", "thought": "agg", "tool_name": "aggregate_csv_by_month", "tool_arguments": {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"}},
        {"action_type": "call_tool", "thought": "hash out", "tool_name": "compute_file_sha256", "tool_arguments": {"path": "monthly_revenue.json"}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Computed monthly_revenue.json"},
        # Exec m4_s2 (2 tools)
        {"action_type": "call_tool", "thought": "read out", "tool_name": "read_text_file", "tool_arguments": {"path": "monthly_revenue.json"}},
        {"action_type": "call_tool", "thought": "write rel", "tool_name": "write_json_file", "tool_arguments": {"path": "m4_release.json", "data": {"ready": True, "marker": "m4_complete"}}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Wrote m4_release.json"},
        # Exec m4_s3 (2 tools)
        {"action_type": "call_tool", "thought": "list", "tool_name": "list_workspace_files", "tool_arguments": {}},
        {"action_type": "call_tool", "thought": "read rel", "tool_name": "read_text_file", "tool_arguments": {"path": "m4_release.json"}},
        {"action_type": "finish_subtask", "thought": "done", "output_summary": "Verified final release"},
    ]

    llm = _ScriptedHierarchicalLLM(responses)
    reg = WorkspaceToolRegistry(ws)
    store = TaskStateStore(tmp_path / "task_state.json")
    logger = EventLogger(tmp_path / "events.jsonl", task_id="phase2a_long_horizon")
    verifier = IndependentVerifier(ws)
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg, max_steps_per_subtask=5),
        verifier=verifier,
        state_store=store,
        tool_registry=reg,
        logger=logger,
        budget=ExecutionBudget(max_rounds=25, max_tool_calls=40, max_retries_per_subtask=1, max_replans=0, max_runtime_seconds=60.0),
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        use_progressive_planning=True,
    )

    final_state = orch.run_task("phase2a_long_horizon", "Run 4-milestone progressive revenue workflow")

    assert final_state.overall_status == TaskOverallStatus.COMPLETED
    assert final_state.total_tool_calls >= 23
    assert len(final_state.milestones) == 4
    assert all(m.status == MilestoneStatus.COMPLETED for m in final_state.milestones.values())
    assert final_state.requirements["m3_s2_optional"].status == RequirementStatus.BLOCKED
    assert all(
        r.status == RequirementStatus.COMPLETED
        for r in final_state.requirements.values()
        if r.required
    )
    # Confirm progressive refinement occurred lazily (1 MilestonePlan + 4 MilestoneRefinement calls)
    refinement_prompts = [p for name, p in llm.recorded_prompts if name == "MilestoneRefinement"]
    assert len(refinement_prompts) == 4
    assert "m4_s1" not in refinement_prompts[0]  # Future milestones not loaded into M1 prompt

    # Verify exact monthly revenue output
    rev_data = json.loads((ws / "monthly_revenue.json").read_text(encoding="utf-8"))
    assert rev_data["total_revenue"] == 8001.5

    # Verify exact artifact-dependency cascade invalidation on disk tamper!
    (ws / "m1_manifest.json").write_text('{"stage": "tampered"}', encoding="utf-8")
    reloaded = store.load()
    assert reloaded.overall_status == TaskOverallStatus.IN_PROGRESS
    assert reloaded.requirements["m1_s3"].status == RequirementStatus.UNTRUSTED
    assert reloaded.requirements["m2_s1"].status == RequirementStatus.UNTRUSTED  # via artifact_dependencies!
    assert reloaded.requirements["m2_s2"].status == RequirementStatus.UNTRUSTED
    assert reloaded.requirements["m4_s1"].status == RequirementStatus.UNTRUSTED
    assert reloaded.milestones["m1_ingest"].status != MilestoneStatus.COMPLETED
    assert reloaded.milestones["m2_stage"].status != MilestoneStatus.COMPLETED
    # Independent earlier subtasks before m1_manifest.json remain COMPLETED!
    assert reloaded.requirements["m1_s1"].status == RequirementStatus.COMPLETED
    assert reloaded.requirements["m1_s2"].status == RequirementStatus.COMPLETED
