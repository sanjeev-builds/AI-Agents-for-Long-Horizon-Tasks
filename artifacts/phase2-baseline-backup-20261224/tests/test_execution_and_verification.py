"""
Unit and Live-Model Integration Tests for Phase 3:
Restricted Tool Execution and Independent Verification.

Tests cover:
1. Resolved-path workspace boundary checks (blocking `../`, absolute paths, drive letters).
2. Disallowing unlisted tools (`exec_python`, `run_shell`) and invalid tool arguments.
3. Reusable CSV inspection (`inspect_csv_file`) and aggregation (`aggregate_csv_by_month`).
4. All 7 deterministic verification checks in `IndependentVerifier` (`file_exists`,
   `file_contains`, `json_valid`, `json_has_keys`, `json_field_equals`, `file_unchanged`,
   and safe `command_output_contains`).
5. Deterministic numerical verification against source CSV data: catching an intentionally
   incorrect `total_revenue` or `monthly_breakdown` even when JSON syntax and keys are valid!
6. Bounded `Executor` loop, fresh context per subtask, and step-budget exhaustion.
7. Live `qwen2.5:7b` Executor + Verifier + TaskStateStore integration on a real `sales.csv`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel

from aaflht.executor import Executor, ExecutorActionType, ExecutorStepDecision
from aaflht.llm_client import DEFAULT_OLLAMA_MODEL, OllamaClient
from aaflht.schemas import (
    RequirementStatus,
    SubtaskSpec,
    TaskPlan,
    VerificationCheckType,
    VerificationRule,
)
from aaflht.state_store import TaskStateStore, UnverifiedCompletionError
from aaflht.tools import (
    ToolArgumentValidationError,
    UnknownToolError,
    WorkspaceSecurityError,
    WorkspaceToolRegistry,
    compute_sha256,
)
from aaflht.verifier import IndependentVerifier

T = TypeVar("T", bound=BaseModel)

SAMPLE_SALES_CSV = """date,region,revenue
2026-01-10,North,3000.00
2026-01-22,South,2000.50
2026-02-05,East,4500.25
2026-02-19,West,2999.25
"""
# Expected ground truth from SAMPLE_SALES_CSV:
# 2026-01: 5000.50
# 2026-02: 7499.50
# total_revenue: 12500.00


class SequenceMockLLMClient:
    """Mock LLM client that returns a sequence of pre-configured structured responses."""

    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self.responses = list(responses)
        self.prompts_received: list[str] = []

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        self.prompts_received.append(user_prompt)
        if not self.responses:
            raise RuntimeError("SequenceMockLLMClient ran out of configured responses.")
        next_payload = self.responses.pop(0)
        return response_model.model_validate(next_payload)


def test_workspace_boundary_blocks_path_traversal_and_absolute_paths(tmp_path: Path) -> None:
    """
    Requirement 2 & 8: Strict workspace-relative file operations and resolved-path
    boundary checks.
    """
    registry = WorkspaceToolRegistry(tmp_path / "workspace")

    for bad_path in [
        "../outside.txt",
        "subdir/../../outside.txt",
        "C:\\Windows\\System32\\cmd.exe",
        "/etc/passwd",
        "~/secret.txt",
        ".",
    ]:
        with pytest.raises(WorkspaceSecurityError):
            registry.execute_tool("read_text_file", {"path": bad_path})

        with pytest.raises(WorkspaceSecurityError):
            registry.execute_tool("write_text_file", {"path": bad_path, "content": "x"})


def test_tool_registry_rejects_unpermitted_tools_and_invalid_arguments(tmp_path: Path) -> None:
    """
    Verify that unlisted tools (like shell/python execution) and malformed arguments
    are deterministically rejected.
    """
    registry = WorkspaceToolRegistry(tmp_path / "workspace")

    with pytest.raises(UnknownToolError, match="not permitted"):
        registry.execute_tool("run_arbitrary_shell", {"command": "dir"})

    with pytest.raises(UnknownToolError, match="not permitted"):
        registry.execute_tool("exec_python", {"code": "import os"})

    with pytest.raises(ToolArgumentValidationError, match="Invalid arguments"):
        registry.execute_tool("write_json_file", {"path": "out.json", "data": "not_a_dict"})


def test_csv_inspection_and_monthly_aggregation_tools(tmp_path: Path) -> None:
    """
    Requirement 3 & 4: Reusable CSV inspection, deterministic monthly aggregation,
    and validated JSON output creation.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    # 1. Inspect CSV
    inspected = registry.execute_tool("inspect_csv_file", {"csv_path": "sales.csv", "sample_size": 2})
    assert inspected["columns"] == ["date", "region", "revenue"]
    assert inspected["row_count"] == 4
    assert len(inspected["sample_rows"]) == 2

    # 2. Aggregate CSV by month and write JSON output
    agg = registry.execute_tool(
        "aggregate_csv_by_month",
        {
            "csv_path": "sales.csv",
            "date_column": "date",
            "amount_column": "revenue",
            "output_json_path": "monthly_revenue.json",
        },
    )
    assert agg["total_revenue"] == 12500.0
    assert agg["monthly_breakdown"] == {"2026-01": 5000.5, "2026-02": 7499.5}
    assert (ws / "monthly_revenue.json").exists()


def test_independent_verifier_all_seven_check_types(tmp_path: Path) -> None:
    """
    Requirement 5: Test all 7 deterministic read-only checks in `IndependentVerifier`.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})
    registry.execute_tool(
        "aggregate_csv_by_month",
        {
            "csv_path": "sales.csv",
            "output_json_path": "monthly_revenue.json",
        },
    )
    csv_hash = compute_sha256(ws / "sales.csv")

    subtask = SubtaskSpec(
        subtask_id="subtask_verify_all",
        title="Verify all 7 check types",
        description="Run every supported deterministic check type.",
        acceptance_criteria=[
            VerificationRule(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path="monthly_revenue.json",
            ),
            VerificationRule(
                check_type=VerificationCheckType.FILE_CONTAINS,
                target_path="monthly_revenue.json",
                expected_value="2026-01",
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_VALID,
                target_path="monthly_revenue.json",
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_HAS_KEYS,
                target_path="monthly_revenue.json",
                expected_value=["total_revenue", "monthly_breakdown"],
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_FIELD_EQUALS,
                target_path="monthly_revenue.json",
                expected_value={"field": "monthly_breakdown.2026-01", "value": 5000.5},
            ),
            VerificationRule(
                check_type=VerificationCheckType.FILE_UNCHANGED,
                target_path="sales.csv",
                expected_value=csv_hash,
            ),
            VerificationRule(
                check_type=VerificationCheckType.COMMAND_OUTPUT_CONTAINS,
                target_path="csv_headers:sales.csv",
                expected_value="date, region, revenue",
            ),
        ],
    )

    verifier = IndependentVerifier(ws)
    evidence = verifier.verify_subtask(subtask)

    assert evidence.passed is True
    assert len(evidence.check_results) == 7
    assert all(r.passed for r in evidence.check_results)


def test_verifier_detects_incorrect_numerical_values_against_source_csv(tmp_path: Path) -> None:
    """
    Requirement 6 & 8: Controlled failure demonstration!
    Suppose the Executor writes valid JSON with the required keys ('total_revenue'
    and 'monthly_breakdown') and claims `claimed_success=True`, BUT the numbers are
    wrong compared to `sales.csv`.
    The Verifier MUST detect the numerical discrepancy and prevent false completion.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    # Write an intentionally INCORRECT revenue report (total_revenue=99999.0 instead of 12500.0)
    registry.execute_tool(
        "write_json_file",
        {
            "path": "monthly_revenue.json",
            "data": {
                "source_csv": "sales.csv",
                "total_revenue": 99999.0,
                "monthly_breakdown": {"2026-01": 5000.5, "2026-02": 100.0},
            },
        },
    )

    subtask = SubtaskSpec(
        subtask_id="subtask_2",
        title="Calculate monthly revenue and write JSON report",
        description="Write monthly_revenue.json from sales.csv",
        acceptance_criteria=[
            VerificationRule(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path="monthly_revenue.json",
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_VALID,
                target_path="monthly_revenue.json",
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_HAS_KEYS,
                target_path="monthly_revenue.json",
                expected_value=["total_revenue", "monthly_breakdown"],
            ),
        ],
    )

    # Set up TaskStateStore to prove false completion is blocked end-to-end
    store = TaskStateStore(tmp_path / "state.json")
    store.initialize_task("task_fail_demo", "Calculate monthly revenue")
    store.apply_plan(
        TaskPlan(
            plan_version=1,
            goal_summary="Calculate monthly revenue",
            subtasks=[subtask],
        )
    )

    verifier = IndependentVerifier(ws)
    evidence = verifier.verify_subtask(subtask)

    assert evidence.passed is False
    assert "Numerical verification FAILED" in evidence.summary
    assert "99999.0" in evidence.summary
    assert "12500.0" in evidence.summary

    # Recording this verification outcome keeps the requirement UNTRUSTED
    req = store.record_verification_outcome(evidence)
    assert req.status == RequirementStatus.UNTRUSTED

    # Attempting to force completion raises UnverifiedCompletionError
    with pytest.raises(UnverifiedCompletionError):
        store.mark_requirement_completed("subtask_2", evidence)


def test_executor_fresh_context_and_bounded_steps(tmp_path: Path) -> None:
    """
    Requirement 1 & 7: Verify that `Executor` runs tools in a fresh context,
    captures `ToolCallRecord`s, and respects `max_steps_per_subtask`.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    subtask = SubtaskSpec(
        subtask_id="subtask_exec_1",
        title="Aggregate sales CSV",
        description="Aggregate sales.csv into monthly_revenue.json",
        acceptance_criteria=[
            VerificationRule(
                check_type=VerificationCheckType.JSON_HAS_KEYS,
                target_path="monthly_revenue.json",
                expected_value=["total_revenue", "monthly_breakdown"],
            )
        ],
    )

    mock_llm = SequenceMockLLMClient(
        [
            {
                "action_type": "call_tool",
                "thought": "Run aggregate_csv_by_month on sales.csv to produce monthly_revenue.json.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": "sales.csv",
                    "date_column": "date",
                    "amount_column": "revenue",
                    "output_json_path": "monthly_revenue.json",
                },
                "output_summary": "",
                "blocker_reason": None,
                "discovered_facts": {},
                "produced_artifacts": ["monthly_revenue.json"],
            },
            {
                "action_type": "finish_subtask",
                "thought": "The aggregation tool succeeded and created monthly_revenue.json.",
                "tool_name": None,
                "tool_arguments": {},
                "output_summary": "Aggregated sales.csv and wrote monthly_revenue.json (total_revenue=12500.0).",
                "blocker_reason": None,
                "discovered_facts": {"total_revenue": 12500.0},
                "produced_artifacts": ["monthly_revenue.json"],
            },
        ]
    )

    executor = Executor(llm_client=mock_llm, tool_registry=registry, max_steps_per_subtask=4)
    report = executor.execute_subtask(subtask)

    assert report.subtask_id == "subtask_exec_1"
    assert report.claimed_success is True
    assert len(report.tool_calls) == 1
    assert report.tool_calls[0].tool_name == "aggregate_csv_by_month"
    assert report.tool_calls[0].succeeded is True
    assert report.discovered_facts["total_revenue"] == 12500.0
    assert "monthly_revenue.json" in report.produced_artifacts


def test_executor_exhausts_step_budget_safely(tmp_path: Path) -> None:
    """Verify that if the LLM keeps calling tools without finishing, the loop stops at `max_steps_per_subtask`."""
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)

    subtask = SubtaskSpec(
        subtask_id="subtask_loop",
        title="Loop test",
        description="Test max step budget",
        acceptance_criteria=[
            VerificationRule(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path="out.txt",
            )
        ],
    )

    infinite_Listing = [
        {
            "action_type": "call_tool",
            "thought": "List files again",
            "tool_name": "list_workspace_files",
            "tool_arguments": {},
        }
        for _ in range(5)
    ]

    executor = Executor(
        llm_client=SequenceMockLLMClient(infinite_Listing),
        tool_registry=registry,
        max_steps_per_subtask=2,
    )
    report = executor.execute_subtask(subtask)

    assert report.claimed_success is False
    assert len(report.tool_calls) == 2
    assert "exhausted maximum step budget" in report.output_summary


@pytest.mark.live_llm
def test_live_ollama_executor_and_verifier_on_sales_csv(tmp_path: Path) -> None:
    """
    Real local-model (`qwen2.5:7b`) integration test for Phase 3:
    1. Creates a real `sales.csv` in a sandboxed workspace.
    2. Uses the real `Executor` with `OllamaClient(model="qwen2.5:7b")` to execute
       the subtask of calculating monthly revenue and writing `monthly_revenue.json`.
    3. Records the `ExecutionReport` in `TaskStateStore` (status -> `UNTRUSTED`).
    4. Runs `IndependentVerifier` to verify file existence, JSON validity, required keys,
       and exact numerical accuracy against `sales.csv`.
    5. Records the passing `VerificationEvidence` in `TaskStateStore` (status -> `COMPLETED`).
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    subtask = SubtaskSpec(
        subtask_id="subtask_live_exec",
        title="Calculate monthly revenue and write JSON report",
        description=(
            "Use aggregate_csv_by_month on 'sales.csv' (date_column='date', amount_column='revenue') "
            "and write the output JSON report to 'monthly_revenue.json'."
        ),
        acceptance_criteria=[
            VerificationRule(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path="monthly_revenue.json",
                description="monthly_revenue.json must exist",
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_VALID,
                target_path="monthly_revenue.json",
                description="monthly_revenue.json must be valid JSON",
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_HAS_KEYS,
                target_path="monthly_revenue.json",
                expected_value=["total_revenue", "monthly_breakdown"],
                description="Report must have total_revenue and monthly_breakdown matching sales.csv",
            ),
            VerificationRule(
                check_type=VerificationCheckType.JSON_FIELD_EQUALS,
                target_path="monthly_revenue.json",
                expected_value={"field": "total_revenue", "value": 12500.0},
                description="Total revenue must equal 12500.0",
            ),
        ],
    )

    store = TaskStateStore(tmp_path / "task_state.json")
    store.initialize_task("task_live_phase3", "Calculate monthly revenue from sales.csv")
    store.apply_plan(
        TaskPlan(
            plan_version=1,
            goal_summary="Calculate monthly revenue from sales.csv",
            subtasks=[subtask],
        )
    )

    client = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
    executor = Executor(llm_client=client, tool_registry=registry, max_steps_per_subtask=4)

    # Step 1: Execute subtask using live qwen2.5:7b
    report = executor.execute_subtask(subtask)
    assert len(report.tool_calls) >= 1

    # Step 2: Record execution report -> status MUST be UNTRUSTED even though Executor ran
    req_after_exec = store.record_execution_report(report)
    assert req_after_exec.status == RequirementStatus.UNTRUSTED

    # Step 3: Independently verify actual workspace artifacts and numerical accuracy
    verifier = IndependentVerifier(ws)
    evidence = verifier.verify_subtask(subtask)
    assert evidence.passed is True

    # Step 4: Record verification outcome -> status transitions to COMPLETED
    req_after_verify = store.record_verification_outcome(evidence)
    assert req_after_verify.status == RequirementStatus.COMPLETED
    assert store.load().overall_status.value == "completed"

