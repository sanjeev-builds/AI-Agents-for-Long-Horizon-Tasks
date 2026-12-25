"""
Unit and Integration Tests for Phase 2: Local Ollama Client & Dynamic LLM Planner.

Tests cover:
1. `OllamaClient` structured JSON parsing, markdown-fence stripping, and schema validation
   using mocked HTTP responses.
2. Rejection of unsupported `VerificationCheckType` values (e.g., `"llm_self_grade"`).
3. Rejection of unsafe path traversal (`../`), home-directory (`~`), or absolute paths
   in `VerificationRule.target_path`.
4. Rejection of duplicate `subtask_id`s and malformed `expected_value` parameters.
5. Rejection of superficial plans that only check `file_exists` without any content or
   JSON structure verification check (`CONTENT_VERIFICATION_CHECKS`).
6. `Planner.create_plan` and `Planner.replan` with mocked LLM responses.
7. Live local-model planning test against `http://localhost:11434` (`qwen2.5:7b`).
"""

from __future__ import annotations

import json
from typing import Any, TypeVar
from unittest.mock import patch

import httpx
import pytest
from pydantic import BaseModel

from aaflht.llm_client import (
    DEFAULT_OLLAMA_MODEL,
    LLMOutputValidationError,
    OllamaClient,
    extract_json_payload,
)
from aaflht.planner import CONTENT_VERIFICATION_CHECKS, Planner, PlanValidationError
from aaflht.schemas import (
    TaskPlan,
    VerificationCheckResult,
    VerificationCheckType,
    VerificationEvidence,
)
from aaflht.state_store import TaskStateStore

T = TypeVar("T", bound=BaseModel)


class MockLLMClient:
    """Deterministic in-memory `LLMClientProtocol` implementation for unit testing."""

    def __init__(self, raw_json_response: dict[str, Any]) -> None:
        self.raw_json_response = raw_json_response
        self.last_system_prompt: str | None = None
        self.last_user_prompt: str | None = None

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        self.last_system_prompt = system_prompt
        self.last_user_prompt = user_prompt
        return response_model.model_validate(self.raw_json_response)


def _valid_llm_plan_dict() -> dict[str, Any]:
    """Sample structured JSON payload that a local LLM generates for the sales CSV goal."""
    return {
        "plan_version": 1,
        "goal_summary": "Read sales.csv, calculate monthly revenue, and write monthly_revenue.json.",
        "reasoning": (
            "First verify that the input sales.csv exists and inspect its contents, "
            "then aggregate revenue by month and write a structured JSON report."
        ),
        "subtasks": [
            {
                "subtask_id": "subtask_1",
                "title": "Verify and inspect input sales CSV",
                "description": "Read sales.csv from the workspace and extract monthly sales rows.",
                "acceptance_criteria": [
                    {
                        "check_type": "file_exists",
                        "target_path": "sales.csv",
                        "expected_value": None,
                        "description": "Input sales.csv must exist in the workspace.",
                    }
                ],
            },
            {
                "subtask_id": "subtask_2",
                "title": "Compute monthly revenue and write JSON report",
                "description": (
                    "Aggregate monthly revenue from sales.csv and write monthly_revenue.json "
                    "with keys 'total_revenue' and 'monthly_breakdown'."
                ),
                "acceptance_criteria": [
                    {
                        "check_type": "file_exists",
                        "target_path": "monthly_revenue.json",
                        "expected_value": None,
                        "description": "Output JSON report file must exist.",
                    },
                    {
                        "check_type": "json_valid",
                        "target_path": "monthly_revenue.json",
                        "expected_value": None,
                        "description": "monthly_revenue.json must be valid JSON.",
                    },
                    {
                        "check_type": "json_has_keys",
                        "target_path": "monthly_revenue.json",
                        "expected_value": ["total_revenue", "monthly_breakdown"],
                        "description": "Report must include total_revenue and monthly_breakdown keys.",
                    },
                ],
            },
        ],
    }


def test_extract_json_payload_handles_markdown_fences() -> None:
    """Verify that markdown code blocks around JSON are cleanly stripped."""
    wrapped = 'Here is the plan:\n```json\n{"plan_version": 1}\n```\n'
    assert extract_json_payload(wrapped) == '{"plan_version": 1}'


def test_ollama_client_parses_and_validates_structured_json() -> None:
    """Test `OllamaClient.generate_structured` using a mocked HTTP response."""
    sample_plan = _valid_llm_plan_dict()
    fake_ollama_response = httpx.Response(
        200,
        json={
            "model": DEFAULT_OLLAMA_MODEL,
            "message": {
                "role": "assistant",
                "content": json.dumps(sample_plan),
            },
            "done": True,
        },
        request=httpx.Request("POST", "http://localhost:11434/api/chat"),
    )

    with patch.object(httpx.Client, "post", return_value=fake_ollama_response):
        client = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
        plan = client.generate_structured(
            system_prompt="System prompt",
            user_prompt="Create plan",
            response_model=TaskPlan,
        )

    assert isinstance(plan, TaskPlan)
    assert plan.plan_version == 1
    assert len(plan.subtasks) == 2
    assert plan.subtasks[1].acceptance_criteria[2].check_type == VerificationCheckType.JSON_HAS_KEYS


def test_ollama_client_rejects_unsupported_verification_check_type() -> None:
    """
    Requirement 6: Reject unsupported verification checks.
    If the LLM invents a check type like 'llm_self_grade' or 'run_shell_script',
    `OllamaClient` must raise `LLMOutputValidationError`.
    """
    invalid_plan = _valid_llm_plan_dict()
    invalid_plan["subtasks"][0]["acceptance_criteria"][0]["check_type"] = "llm_self_grade"

    fake_ollama_response = httpx.Response(
        200,
        json={
            "model": DEFAULT_OLLAMA_MODEL,
            "message": {"role": "assistant", "content": json.dumps(invalid_plan)},
            "done": True,
        },
        request=httpx.Request("POST", "http://localhost:11434/api/chat"),
    )

    with patch.object(httpx.Client, "post", return_value=fake_ollama_response):
        client = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
        with pytest.raises(LLMOutputValidationError, match="failed Pydantic validation"):
            client.generate_structured(
                system_prompt="System prompt",
                user_prompt="Create plan",
                response_model=TaskPlan,
            )


def test_planner_create_plan_succeeds_with_valid_mock_llm() -> None:
    """Verify `Planner.create_plan` produces a validated `TaskPlan` from natural language."""
    mock_llm = MockLLMClient(_valid_llm_plan_dict())
    planner = Planner(llm_client=mock_llm)

    plan = planner.create_plan(
        user_goal="Read the provided sales CSV, calculate monthly revenue, and create a JSON report.",
        workspace_files=["sales.csv"],
    )

    assert plan.plan_version == 1
    assert len(plan.subtasks) == 2
    assert plan.subtasks[0].subtask_id == "subtask_1"
    assert plan.subtasks[1].subtask_id == "subtask_2"
    assert mock_llm.last_user_prompt is not None
    assert "sales.csv" in mock_llm.last_user_prompt


def test_planner_rejects_plan_with_only_file_exists_criteria() -> None:
    """
    Requirement 5: Acceptance criteria must be meaningful, not merely checks for file existence.
    """
    weak_plan = {
        "plan_version": 1,
        "goal_summary": "Write report.json",
        "reasoning": "Only check if files exist.",
        "subtasks": [
            {
                "subtask_id": "subtask_1",
                "title": "Read input",
                "description": "Read sales.csv",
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
                "title": "Write output",
                "description": "Write report.json",
                "acceptance_criteria": [
                    {
                        "check_type": "file_exists",
                        "target_path": "report.json",
                        "expected_value": None,
                        "description": "report.json exists",
                    }
                ],
            },
        ],
    }

    planner = Planner(llm_client=MockLLMClient(weak_plan))
    with pytest.raises(
        PlanValidationError,
        match="all criteria only check 'file_exists'",
    ):
        planner.create_plan("Read sales.csv and write report.json")


def test_planner_rejects_path_traversal_and_absolute_paths() -> None:
    """
    Safety constraint (Section 6): Reject any plan whose verification rule attempts
    path traversal (`../`), home directory (`~`), or absolute paths outside the workspace.
    """
    for unsafe_path in ["../secrets.txt", "C:\\Windows\\win.ini", "/etc/passwd", "~/config.json", "."]:
        bad_plan = _valid_llm_plan_dict()
        bad_plan["subtasks"][0]["acceptance_criteria"][0]["target_path"] = unsafe_path

        planner = Planner(llm_client=MockLLMClient(bad_plan))
        with pytest.raises(PlanValidationError, match="unsafe or non-relative target_path"):
            planner.create_plan("Read file")


def test_planner_rejects_duplicate_subtask_ids_and_malformed_rule_params() -> None:
    """
    Verify semantic validation catches duplicate `subtask_id`s and missing
    `expected_value` parameters on `json_has_keys` / `json_field_equals`.
    """
    dup_plan = _valid_llm_plan_dict()
    dup_plan["subtasks"][1]["subtask_id"] = "subtask_1"  # Duplicate!

    planner_dup = Planner(llm_client=MockLLMClient(dup_plan))
    with pytest.raises(PlanValidationError, match="Duplicate subtask_id 'subtask_1'"):
        planner_dup.create_plan("Duplicate test")

    bad_keys_plan = _valid_llm_plan_dict()
    bad_keys_plan["subtasks"][1]["acceptance_criteria"][2]["expected_value"] = []  # Empty list!

    planner_bad_keys = Planner(llm_client=MockLLMClient(bad_keys_plan))
    with pytest.raises(PlanValidationError, match="requires a non-empty list of string key names"):
        planner_bad_keys.create_plan("Empty json_has_keys test")


def test_planner_replan_increments_version_and_includes_state_context(tmp_path) -> None:
    """
    Verify that `Planner.replan` takes a read-only `TaskState` snapshot, includes
    already completed subtasks and failure context in the prompt, and increments `plan_version`.
    """
    store = TaskStateStore(tmp_path / "state.json")
    store.initialize_task("task_replan_01", "Calculate monthly revenue from sales.csv")

    initial_plan = TaskPlan.model_validate(_valid_llm_plan_dict())
    store.apply_plan(initial_plan)

    # Mark subtask_1 completed with valid evidence
    store.mark_requirement_completed(
        "subtask_1",
        VerificationEvidence(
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
            summary="subtask_1 verified",
        ),
    )

    state_snapshot = store.get_snapshot()

    replan_dict = _valid_llm_plan_dict()
    replan_dict["plan_version"] = 2
    mock_llm = MockLLMClient(replan_dict)
    planner = Planner(llm_client=mock_llm)

    updated_plan = planner.replan(
        state_snapshot=state_snapshot,
        trigger_reason="monthly_revenue.json was missing key 'monthly_breakdown' after 2 attempts.",
        workspace_files=["sales.csv", "monthly_revenue.json"],
    )

    assert updated_plan.plan_version == 2
    assert mock_llm.last_user_prompt is not None
    assert "subtask_1" in mock_llm.last_user_prompt
    assert "missing key 'monthly_breakdown'" in mock_llm.last_user_prompt
    # Ensure store on disk was NOT mutated by Planner.replan
    assert store.load().plan_version == 1


@pytest.mark.live_llm
def test_live_ollama_planner_generation() -> None:
    """
    Real local-model planning test against `http://localhost:11434`.

    Note: This test intentionally makes a real HTTP request to the local Ollama
    daemon without mocking, so test outcomes honestly reflect whether Ollama and
    `qwen2.5:7b` are installed and running on the machine.
    """
    client = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
    health = client.check_health(require_model=True)
    assert health["ollama_reachable"] is True
    assert health["model_available"] is True

    planner = Planner(llm_client=client)
    plan = planner.create_plan(
        user_goal=(
            "Read the provided sales.csv file, calculate total and monthly revenue, "
            "and write a valid JSON report to monthly_revenue.json containing "
            "the keys 'total_revenue' and 'monthly_breakdown'."
        ),
        workspace_files=["sales.csv"],
    )

    assert isinstance(plan, TaskPlan)
    assert plan.plan_version == 1
    assert len(plan.subtasks) >= 1

    all_check_types = {
        rule.check_type
        for subtask in plan.subtasks
        for rule in subtask.acceptance_criteria
    }
    assert any(
        ct in CONTENT_VERIFICATION_CHECKS for ct in all_check_types
    ), f"Expected at least one content/structure verification check, got only: {all_check_types}"
