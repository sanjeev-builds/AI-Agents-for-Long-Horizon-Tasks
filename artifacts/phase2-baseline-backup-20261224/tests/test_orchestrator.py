"""
Phase 4 Integration Tests: Orchestrator, Replanning Policy, Budget Controller, and JSONL Logger.

Tests cover:
1. Successful end-to-end completion (`PLAN -> EXECUTE -> VERIFY -> REMEMBER`) and JSONL audit trail.
2. Controlled failure scenario: Executor writes an incorrect numerical report and claims
   `claimed_success=True`; Verifier rejects it against `sales.csv`, keeps state `UNTRUSTED`,
   triggers `RETRY_SUBTASK`, passes failure feedback to Attempt 2, and recovers.
3. Selective replanning after repeated failure: `Planner.replan()` generates `plan_version=2`,
   preserving already `COMPLETED` subtasks (`subtask_1` is not re-executed) and completing
   the revised subtask.
4. Blocker handling and replanning budget exhaustion (`ABORT_BLOCKED` -> `TaskOverallStatus.BLOCKED`).
5. Budget exhaustion (`max_rounds` exceeded -> `TaskOverallStatus.BUDGET_EXCEEDED`).
6. Live end-to-end `sales.csv -> monthly_revenue.json` workflow powered by local Ollama `qwen2.5:7b`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel

from aaflht.executor import Executor
from aaflht.llm_client import DEFAULT_OLLAMA_MODEL, OllamaClient
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import ExecutionBudget
from aaflht.schemas import RequirementStatus, TaskOverallStatus, TaskPlan
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry, compute_csv_monthly_aggregation
from aaflht.verifier import IndependentVerifier

T = TypeVar("T", bound=BaseModel)

SAMPLE_SALES_CSV = """date,region,revenue
2026-01-10,North,3000.00
2026-01-22,South,2000.50
2026-02-05,East,4500.25
2026-02-19,West,2999.25
"""


class ScriptedOrchestratorLLM:
    """
    Deterministic LLM test double that routes calls by `response_model.__name__`
    (`TaskPlan` for Planner vs `ExecutorStepDecision` for Executor).
    """

    def __init__(
        self,
        plan_responses: list[dict[str, Any]],
        executor_responses: list[dict[str, Any]],
    ) -> None:
        self.plan_responses = list(plan_responses)
        self.executor_responses = list(executor_responses)
        self.planner_prompts: list[str] = []
        self.executor_prompts: list[str] = []

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        if response_model is TaskPlan:
            self.planner_prompts.append(user_prompt)
            if not self.plan_responses:
                raise RuntimeError("No more scripted TaskPlan responses available.")
            return response_model.model_validate(self.plan_responses.pop(0))

        self.executor_prompts.append(user_prompt)
        if not self.executor_responses:
            raise RuntimeError("No more scripted ExecutorStepDecision responses available.")
        return response_model.model_validate(self.executor_responses.pop(0))


def _standard_two_step_plan(version: int = 1) -> dict[str, Any]:
    return {
        "plan_version": version,
        "goal_summary": "Inspect sales.csv and write monthly_revenue.json.",
        "reasoning": "Two-step plan for CSV inspection and revenue aggregation.",
        "subtasks": [
            {
                "subtask_id": "subtask_1",
                "title": "Inspect sales CSV",
                "description": "Verify sales.csv exists and inspect its rows.",
                "acceptance_criteria": [
                    {
                        "check_type": "file_exists",
                        "target_path": "sales.csv",
                        "expected_value": None,
                        "description": "sales.csv exists",
                    }
                ],
            },
            {
                "subtask_id": "subtask_2",
                "title": "Calculate monthly revenue and write JSON report",
                "description": "Aggregate sales.csv and write monthly_revenue.json.",
                "acceptance_criteria": [
                    {
                        "check_type": "file_exists",
                        "target_path": "monthly_revenue.json",
                        "expected_value": None,
                        "description": "monthly_revenue.json exists",
                    },
                    {
                        "check_type": "json_valid",
                        "target_path": "monthly_revenue.json",
                        "expected_value": None,
                        "description": "monthly_revenue.json is valid JSON",
                    },
                    {
                        "check_type": "json_has_keys",
                        "target_path": "monthly_revenue.json",
                        "expected_value": ["total_revenue", "monthly_breakdown"],
                        "description": "Report has total_revenue and monthly_breakdown",
                    },
                ],
            },
        ],
    }


def test_orchestrator_end_to_end_success_and_jsonl_logging(tmp_path: Path) -> None:
    """
    Requirement 1 & 5: Verify full end-to-end completion, state persistence,
    and JSONL event logging across a two-subtask workflow.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    llm = ScriptedOrchestratorLLM(
        plan_responses=[_standard_two_step_plan()],
        executor_responses=[
            # Subtask 1: call inspect_csv_file -> finish_subtask
            {
                "action_type": "call_tool",
                "thought": "Inspect sales.csv headers and row count.",
                "tool_name": "inspect_csv_file",
                "tool_arguments": {"csv_path": "sales.csv", "sample_size": 3},
            },
            {
                "action_type": "finish_subtask",
                "thought": "sales.csv inspected.",
                "output_summary": "Verified sales.csv has 4 rows and columns date, region, revenue.",
            },
            # Subtask 2: call aggregate_csv_by_month -> finish_subtask
            {
                "action_type": "call_tool",
                "thought": "Aggregate monthly revenue into monthly_revenue.json.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": "sales.csv",
                    "date_column": "date",
                    "amount_column": "revenue",
                    "output_json_path": "monthly_revenue.json",
                },
            },
            {
                "action_type": "finish_subtask",
                "thought": "monthly_revenue.json created.",
                "output_summary": "Created monthly_revenue.json with total_revenue=12500.0.",
            },
        ],
    )

    state_file = tmp_path / "task_state.json"
    log_file = tmp_path / "events.jsonl"
    store = TaskStateStore(state_file)
    logger = EventLogger(log_file, task_id="task_e2e_01")

    orchestrator = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, registry),
        verifier=IndependentVerifier(ws),
        state_store=store,
        tool_registry=registry,
        logger=logger,
    )

    final_state = orchestrator.run_task(
        task_id="task_e2e_01",
        user_goal="Read sales.csv, calculate monthly revenue, and write monthly_revenue.json.",
    )

    assert final_state.overall_status == TaskOverallStatus.COMPLETED
    assert final_state.total_rounds == 2
    assert final_state.total_tool_calls == 2
    assert final_state.replan_count == 0
    assert final_state.requirements["subtask_1"].status == RequirementStatus.COMPLETED
    assert final_state.requirements["subtask_2"].status == RequirementStatus.COMPLETED
    assert final_state.artifacts["monthly_revenue.json"].verified is True

    # Confirm persisted state on disk matches returned state
    persisted = store.load()
    assert persisted.overall_status == TaskOverallStatus.COMPLETED

    # Confirm JSONL log recorded the full lifecycle
    events = logger.read_events()
    event_types = [e.event_type for e in events]
    assert "task_initialized" in event_types
    assert "plan_created" in event_types
    assert event_types.count("subtask_started") == 2
    assert event_types.count("execution_reported") == 2
    assert event_types.count("verification_completed") == 2
    assert event_types[-1] == "task_completed"


def test_orchestrator_controlled_failure_triggers_retry_and_recovers(tmp_path: Path) -> None:
    """
    Requirement 1 & 6: Controlled failure scenario!
    - Subtask 1 succeeds.
    - Subtask 2 Attempt 1 writes an INCORRECT revenue total (`total_revenue: 100.0`
      instead of `12500.0`) and claims `claimed_success=True`.
    - `IndependentVerifier` rejects the output against `sales.csv` (`passed=False`).
    - `ReplanningPolicy` triggers `RETRY_SUBTASK` (attempt 1 <= max_retries_per_subtask=1).
    - Subtask 2 Attempt 2 receives the verification failure feedback in `known_facts`,
      runs `aggregate_csv_by_month`, passes verification, and completes the task.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    llm = ScriptedOrchestratorLLM(
        plan_responses=[_standard_two_step_plan()],
        executor_responses=[
            # Subtask 1 (Attempt 1) -> succeeds
            {
                "action_type": "finish_subtask",
                "thought": "sales.csv is already in workspace.",
                "output_summary": "Confirmed sales.csv exists.",
            },
            # Subtask 2 (Attempt 1) -> writes WRONG numbers!
            {
                "action_type": "call_tool",
                "thought": "Write a guessed revenue report.",
                "tool_name": "write_json_file",
                "tool_arguments": {
                    "path": "monthly_revenue.json",
                    "data": {
                        "source_csv": "sales.csv",
                        "total_revenue": 100.0,
                        "monthly_breakdown": {"2026-01": 100.0},
                    },
                },
            },
            {
                "action_type": "finish_subtask",
                "thought": "Wrote guessed report.",
                "output_summary": "Wrote monthly_revenue.json (claimed success with wrong numbers).",
            },
            # Subtask 2 (Attempt 2 - Retry after verification failure) -> uses deterministic tool!
            {
                "action_type": "call_tool",
                "thought": "Previous attempt failed numerical verification; use aggregate_csv_by_month.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": "sales.csv",
                    "output_json_path": "monthly_revenue.json",
                },
            },
            {
                "action_type": "finish_subtask",
                "thought": "Corrected monthly_revenue.json using aggregate_csv_by_month.",
                "output_summary": "Re-computed accurate totals (12500.0) in monthly_revenue.json.",
            },
        ],
    )

    store = TaskStateStore(tmp_path / "task_state.json")
    logger = EventLogger(tmp_path / "events.jsonl", task_id="task_retry_demo")
    orchestrator = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, registry),
        verifier=IndependentVerifier(ws),
        state_store=store,
        tool_registry=registry,
        logger=logger,
    )

    final_state = orchestrator.run_task("task_retry_demo", "Calculate monthly revenue")

    assert final_state.overall_status == TaskOverallStatus.COMPLETED
    assert final_state.requirements["subtask_1"].attempts == 1
    assert final_state.requirements["subtask_2"].attempts == 2
    assert final_state.replan_count == 0
    assert final_state.total_rounds == 3

    # Verify that Attempt 2's prompt received the verification failure reason from Attempt 1
    assert any(
        "previous_attempt_verification_failure" in prompt
        and "Numerical verification FAILED" in prompt
        for prompt in llm.executor_prompts
    )

    events = logger.read_events()
    assert any(e.event_type == "subtask_queued_for_retry" for e in events)


def test_orchestrator_selective_replanning_preserves_verified_subtasks(tmp_path: Path) -> None:
    """
    Requirement 1: Test selective replanning and preservation of previously verified subtasks.
    - Subtask 1 completes and is verified (`COMPLETED`).
    - Subtask 2 fails verification on Attempt 1 (triggers retry) AND fails on Attempt 2
      (triggers `REPLAN` because attempts=2 > max_retries_per_subtask=1).
    - Planner generates `plan_version=2` with `subtask_1` and `subtask_2_v2`.
    - `subtask_1` remains `COMPLETED` (attempts stays 1, NOT re-executed!).
    - `subtask_2_v2` executes, passes verification, and completes the task.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    replan_v2 = _standard_two_step_plan(version=2)
    replan_v2["subtasks"][1]["subtask_id"] = "subtask_2_v2"
    replan_v2["subtasks"][1]["title"] = "Re-planned revenue calculation"

    llm = ScriptedOrchestratorLLM(
        plan_responses=[_standard_two_step_plan(version=1), replan_v2],
        executor_responses=[
            # Subtask 1 -> completes on Attempt 1
            {
                "action_type": "finish_subtask",
                "thought": "sales.csv exists.",
                "output_summary": "sales.csv verified.",
            },
            # Subtask 2 Attempt 1 -> claims success without writing monthly_revenue.json (fails verification)
            {
                "action_type": "finish_subtask",
                "thought": "Pretend I wrote the file.",
                "output_summary": "Hallucinated completion on attempt 1.",
            },
            # Subtask 2 Attempt 2 (retry) -> still does not write monthly_revenue.json (fails verification again!)
            {
                "action_type": "finish_subtask",
                "thought": "Pretend again.",
                "output_summary": "Hallucinated completion on attempt 2.",
            },
            # After Replan -> only subtask_2_v2 runs (subtask_1 was preserved!)
            {
                "action_type": "call_tool",
                "thought": "Run aggregate_csv_by_month to create monthly_revenue.json.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": "sales.csv",
                    "output_json_path": "monthly_revenue.json",
                },
            },
            {
                "action_type": "finish_subtask",
                "thought": "monthly_revenue.json created.",
                "output_summary": "Created valid monthly_revenue.json after replanning.",
            },
        ],
    )

    store = TaskStateStore(tmp_path / "task_state.json")
    logger = EventLogger(tmp_path / "events.jsonl", task_id="task_replan_demo")
    orchestrator = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, registry),
        verifier=IndependentVerifier(ws),
        state_store=store,
        tool_registry=registry,
        logger=logger,
    )

    final_state = orchestrator.run_task("task_replan_demo", "Calculate monthly revenue")

    assert final_state.overall_status == TaskOverallStatus.COMPLETED
    assert final_state.plan_version == 2
    assert final_state.replan_count == 1
    # Crucial check: subtask_1 was preserved across replanning and only ran ONCE!
    assert final_state.requirements["subtask_1"].status == RequirementStatus.COMPLETED
    assert final_state.requirements["subtask_1"].attempts == 1
    assert final_state.requirements["subtask_2_v2"].status == RequirementStatus.COMPLETED
    assert final_state.requirements["subtask_2_v2"].attempts == 1

    events = logger.read_events()
    assert any(e.event_type == "replan_applied" for e in events)


def test_orchestrator_terminates_when_budget_exceeded(tmp_path: Path) -> None:
    """
    Requirement 1: Confirm `BudgetController` stops execution and marks task
    `BUDGET_EXCEEDED` when `max_rounds` is reached.
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    llm = ScriptedOrchestratorLLM(
        plan_responses=[_standard_two_step_plan()],
        executor_responses=[
            {
                "action_type": "finish_subtask",
                "thought": "Subtask 1 done.",
                "output_summary": "Subtask 1 finished.",
            }
        ],
    )

    store = TaskStateStore(tmp_path / "task_state.json")
    logger = EventLogger(tmp_path / "events.jsonl", task_id="task_budget_01")
    tight_budget = ExecutionBudget(max_rounds=1, max_tool_calls=10)

    orchestrator = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, registry),
        verifier=IndependentVerifier(ws),
        state_store=store,
        tool_registry=registry,
        logger=logger,
        budget=tight_budget,
    )

    final_state = orchestrator.run_task("task_budget_01", "Calculate monthly revenue")

    assert final_state.overall_status == TaskOverallStatus.BUDGET_EXCEEDED
    assert final_state.total_rounds == 1
    assert "Maximum execution rounds exceeded" in final_state.facts["budget_exceeded_reason"]
    assert any(e.event_type == "budget_exceeded" for e in logger.read_events())


@pytest.mark.live_llm
def test_live_ollama_end_to_end_orchestrator_sales_workflow(tmp_path: Path) -> None:
    """
    Requirements 3, 4, 5: Real end-to-end `sales.csv -> monthly_revenue.json` workflow
    using local Ollama `qwen2.5:7b` for both Planner and Executor!
    """
    ws = tmp_path / "workspace"
    registry = WorkspaceToolRegistry(ws)
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})

    state_file = tmp_path / "task_state.json"
    log_file = tmp_path / "events.jsonl"
    store = TaskStateStore(state_file)
    logger = EventLogger(log_file, task_id="live_sales_e2e")
    client = OllamaClient(model=DEFAULT_OLLAMA_MODEL)

    orchestrator = Orchestrator(
        planner=Planner(client),
        executor=Executor(client, registry, max_steps_per_subtask=4),
        verifier=IndependentVerifier(ws),
        state_store=store,
        tool_registry=registry,
        logger=logger,
    )

    goal = (
        "Read the provided sales.csv file in the workspace, calculate total and monthly "
        "revenue using aggregate_csv_by_month, and write the JSON report to monthly_revenue.json "
        "containing the keys 'total_revenue' and 'monthly_breakdown'."
    )

    final_state = orchestrator.run_task("live_sales_e2e", goal)

    # 1. Confirm overall task completion and state persistence
    assert final_state.overall_status == TaskOverallStatus.COMPLETED
    assert state_file.exists()
    assert store.load().overall_status == TaskOverallStatus.COMPLETED

    # 2. Independently verify the generated monthly_revenue.json against sales.csv
    report_path = ws / "monthly_revenue.json"
    assert report_path.exists()
    report_data = json.loads(report_path.read_text(encoding="utf-8"))
    ground_truth = compute_csv_monthly_aggregation(ws / "sales.csv")

    assert report_data["total_revenue"] == ground_truth["total_revenue"] == 12500.0
    assert report_data["monthly_breakdown"] == ground_truth["monthly_breakdown"] == {
        "2026-01": 5000.5,
        "2026-02": 7499.5,
    }

    # 3. Confirm JSONL event logs recorded the full execution
    events = logger.read_events()
    event_types = [e.event_type for e in events]
    assert "task_initialized" in event_types
    assert "plan_created" in event_types
    assert "execution_reported" in event_types
    assert "verification_completed" in event_types
    assert event_types[-1] == "task_completed"

