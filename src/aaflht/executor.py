"""
Bounded, Fresh-Context Tool-Enabled Executor for AAFLHT (Phase 3).

Why this module exists:
-----------------------
Following LongHorizon-Harness (2026) and PLAN-AND-ACT (ICML 2025):
  1. Fresh Subtask Context: `execute_subtask()` starts every subtask with a clean
     context containing ONLY the current `SubtaskSpec`, verified `known_facts`
     from `TaskState`, current workspace filenames, and local tool history within
     this single subtask. This prevents long-horizon context drift.
  2. Restricted Tool Selection: The Executor cannot execute arbitrary Python code
     or shell commands. It can only select tools registered in `WorkspaceToolRegistry`.
  3. Bounded Step Loop: Each subtask is capped at `max_steps_per_subtask` steps
     so the Executor cannot enter an infinite tool-calling loop.
  4. Zero Self-Verification Authority: The Executor returns an `ExecutionReport`
     whose `claimed_success` flag is merely a self-report. The Executor has no
     reference to `TaskStateStore` or `IndependentVerifier` and cannot mark a
     requirement `COMPLETED`.
"""

from __future__ import annotations

import json
import time
from enum import Enum
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aaflht.llm_client import LLMClientProtocol
from aaflht.schemas import ExecutionReport, SubtaskSpec, ToolCallRecord
from aaflht.tools import WorkspaceToolError, WorkspaceToolRegistry

DEFAULT_MAX_STEPS_PER_SUBTASK = 5


class ExecutorActionType(str, Enum):
    """Permitted step decisions for the Executor LLM."""

    CALL_TOOL = "call_tool"
    FINISH_SUBTASK = "finish_subtask"
    REPORT_BLOCKER = "report_blocker"


class ExecutorStepDecision(BaseModel):
    """
    Validated structured decision returned by the Executor LLM at each step.
    """

    model_config = ConfigDict(extra="forbid")

    action_type: ExecutorActionType
    thought: str = Field(..., min_length=1, description="Brief reasoning for choosing this action")
    tool_name: str | None = Field(
        default=None,
        description="Name of the permitted tool to invoke when action_type is 'call_tool'",
    )
    tool_arguments: dict[str, Any] = Field(
        default_factory=dict,
        description="Arguments dictionary for the selected tool",
    )
    output_summary: str = Field(
        default="",
        description="Summary of work accomplished when finishing or reporting a blocker",
    )
    blocker_reason: str | None = Field(
        default=None,
        description="Explanation of why the subtask is blocked when action_type is 'report_blocker'",
    )
    discovered_facts: dict[str, Any] = Field(
        default_factory=dict,
        description="Key facts discovered during this subtask (e.g. row counts, totals)",
    )
    produced_artifacts: list[str] = Field(
        default_factory=list,
        description="Workspace-relative file paths created or updated during this subtask",
    )

    @model_validator(mode="after")
    def validate_decision_fields(self) -> ExecutorStepDecision:
        if self.action_type == ExecutorActionType.CALL_TOOL:
            if not self.tool_name or not self.tool_name.strip():
                raise ValueError("tool_name must be a non-empty string when action_type is 'call_tool'.")
        elif self.action_type == ExecutorActionType.REPORT_BLOCKER:
            if not self.blocker_reason or not self.blocker_reason.strip():
                raise ValueError(
                    "blocker_reason must be a non-empty string when action_type is 'report_blocker'."
                )
        return self


def _build_executor_system_prompt(tool_Registry: WorkspaceToolRegistry) -> str:
    return f"""You are the Subtask Executor in a modular Long-Horizon AI Agent system (PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN).

You execute ONE subtask at a time using ONLY the permitted workspace tools listed below.

PERMITTED WORKSPACE TOOLS:
{tool_Registry.get_tool_descriptions_for_prompt()}

CRITICAL EXECUTION RULES:
1. You may ONLY call tools from the PERMITTED WORKSPACE TOOLS list above.
2. Always use safe, workspace-relative paths (e.g. "sales.csv", "monthly_revenue.json"). Never use "../" or absolute paths.
3. Prefer deterministic tools and NEVER overwrite pinned read-only input files (`sales.csv`, `records.json`, or source documents):
   - For a read-only verification/inspection subtask (checking an input CSV or JSON exists/is valid), call `inspect_csv_file` or `read_text_file` ONLY, then immediately return `action_type: "finish_subtask"`. NEVER call `write_json_file` or `write_text_file` on an input file.
   - To inspect a CSV file, call "inspect_csv_file" with {{"csv_path": "sales.csv"}}.
   - To calculate monthly and total revenue from a CSV and write a JSON report, call "aggregate_csv_by_month" with {{"csv_path": "sales.csv", "date_column": "date", "amount_column": "revenue", "output_json_path": "monthly_revenue.json"}} (use exact column names from `task_acceptance_contract` in KNOWN FACTS).
   - To group records in a JSON array by a category/group field summing a numeric value field, call "transform_json_records" with {{"source_json_path": "records.json", "group_by_field": "category", "value_field": "amount", "output_json_path": "category_summary.json"}} (use exact `group_by_field` and `value_field` from `task_acceptance_contract` in KNOWN FACTS).
   - To write a custom JSON object to a NEW output file, call "write_json_file" with {{"path": "<output.json>", "data": {{...}}}} (note: the payload key is "data", NOT "content").
4. At each step, return a JSON object matching `ExecutorStepDecision`:
   - Choose `action_type: "call_tool"` to run a tool.
   - Once the tool output in STEP HISTORY confirms the subtask's goal and acceptance criteria are satisfied, choose `action_type: "finish_subtask"` and provide a clear `output_summary`.
   - If a required input file does not exist or an unrecoverable error blocks progress, choose `action_type: "report_blocker"` and explain why in `blocker_reason`.
"""


class Executor:
    """
    Bounded, fresh-context subtask Executor.

    Architectural Isolation:
    - Holds references ONLY to `llm_client` and `tool_registry`.
    - Has NO reference to `TaskStateStore` or `IndependentVerifier`.
    """

    def __init__(
        self,
        llm_client: LLMClientProtocol,
        tool_registry: WorkspaceToolRegistry,
        max_steps_per_subtask: int = DEFAULT_MAX_STEPS_PER_SUBTASK,
    ) -> None:
        if max_steps_per_subtask < 1:
            raise ValueError("max_steps_per_subtask must be >= 1.")
        self.llm_client = llm_client
        self.tool_registry = tool_registry
        self.max_steps_per_subtask = max_steps_per_subtask

    def execute_subtask(
        self,
        subtask: SubtaskSpec,
        known_facts: dict[str, Any] | None = None,
        *,
        max_tool_calls: int | None = None,
        deadline: float | None = None,
        on_tool_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> ExecutionReport:
        """
        Execute a single `SubtaskSpec` in a fresh context and return a structured
        `ExecutionReport` (whose `claimed_success` is untrusted until verified).
        """
        system_prompt = _build_executor_system_prompt(self.tool_registry)
        tool_calls: list[ToolCallRecord] = []
        step_history: list[dict[str, Any]] = []
        accumulated_facts: dict[str, Any] = dict(known_facts or {})
        produced_artifacts: set[str] = set()

        criteria_summary = [
            {
                "check_type": rule.check_type.value,
                "target_path": rule.target_path,
                "expected_value": rule.expected_value,
                "description": rule.description,
            }
            for rule in subtask.acceptance_criteria
        ]

        def budget_report(reason: str) -> ExecutionReport:
            return ExecutionReport(subtask_id=subtask.subtask_id, claimed_success=False,
                tool_calls=tool_calls, output_summary=reason, budget_exceeded_reason=reason,
                produced_artifacts=sorted(produced_artifacts))

        for step_num in range(1, self.max_steps_per_subtask + 1):
            if deadline is not None and time.monotonic() >= deadline:
                return budget_report("Runtime limit exceeded")
            workspace_listing = self.tool_registry.execute_tool("list_workspace_files", {})
            current_files = workspace_listing.get("files", [])

            user_prompt = (
                f"CURRENT SUBTASK (Step {step_num} of {self.max_steps_per_subtask}):\n"
                f"- subtask_id: {subtask.subtask_id}\n"
                f"- title: {subtask.title}\n"
                f"- description: {subtask.description}\n\n"
                f"ACCEPTANCE CRITERIA TO SATISFY:\n"
                f"{json.dumps(criteria_summary, indent=2)}\n\n"
                f"KNOWN FACTS:\n"
                f"{json.dumps(accumulated_facts, indent=2)}\n\n"
                f"CURRENT WORKSPACE FILES:\n"
                f"{json.dumps(current_files)}\n\n"
                f"STEP HISTORY IN THIS SUBTASK SO FAR:\n"
                f"{json.dumps(step_history, indent=2)}\n\n"
                "Select the next action (`call_tool`, `finish_subtask`, or `report_blocker`)."
            )

            decision = self.llm_client.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=ExecutorStepDecision,
                temperature=0.0,
            )

            if deadline is not None and time.monotonic() >= deadline:
                return budget_report("Runtime limit exceeded")
            if decision.discovered_facts:
                accumulated_facts.update(decision.discovered_facts)
            for art in decision.produced_artifacts:
                if art and art.strip():
                    produced_artifacts.add(art.strip())

            if decision.action_type == ExecutorActionType.FINISH_SUBTASK:
                summary = (
                    decision.output_summary.strip()
                    if decision.output_summary and decision.output_summary.strip()
                    else decision.thought.strip()
                )
                return ExecutionReport(
                    subtask_id=subtask.subtask_id,
                    claimed_success=True,
                    tool_calls=tool_calls,
                    output_summary=summary,
                    blocker_reason=None,
                    discovered_facts=accumulated_facts,
                    produced_artifacts=sorted(produced_artifacts),
                )

            if decision.action_type == ExecutorActionType.REPORT_BLOCKER:
                blocker = (
                    decision.blocker_reason.strip()
                    if decision.blocker_reason and decision.blocker_reason.strip()
                    else "Executor reported a blocker."
                )
                summary = (
                    decision.output_summary.strip()
                    if decision.output_summary and decision.output_summary.strip()
                    else f"Blocked: {blocker}"
                )
                return ExecutionReport(
                    subtask_id=subtask.subtask_id,
                    claimed_success=False,
                    tool_calls=tool_calls,
                    output_summary=summary,
                    blocker_reason=blocker,
                    discovered_facts=accumulated_facts,
                    produced_artifacts=sorted(produced_artifacts),
                )

            # Otherwise: CALL_TOOL
            tool_name = (decision.tool_name or "").strip()
            tool_args = decision.tool_arguments or {}

            if max_tool_calls is not None and len(tool_calls) >= max_tool_calls:
                return budget_report("Maximum tool calls exceeded")
            if on_tool_event is not None:
                on_tool_event(
                    "tool_call_started",
                    {"tool_name": tool_name, "arguments": tool_args, "step": step_num},
                )
            try:
                result = self.tool_registry.execute_tool(tool_name, tool_args)
                output_str = json.dumps(result)
                succeeded = True

                # Automatically capture produced artifacts & facts from deterministic tools
                if tool_name in ("write_text_file", "write_json_file") and "path" in result:
                    art_path = str(result["path"])
                    produced_artifacts.add(art_path)
                    if on_tool_event is not None:
                        on_tool_event(
                            "artifact_created",
                            {"path": art_path, "tool_name": tool_name, "verified": False},
                        )
                elif tool_name == "aggregate_csv_by_month":
                    if "output_json_path" in result and result["output_json_path"]:
                        art_path = str(result["output_json_path"])
                        produced_artifacts.add(art_path)
                        if on_tool_event is not None:
                            on_tool_event(
                                "artifact_created",
                                {"path": art_path, "tool_name": tool_name, "verified": False},
                            )
                    accumulated_facts["total_revenue"] = result.get("total_revenue")
                    accumulated_facts["monthly_breakdown"] = result.get("monthly_breakdown")
                    accumulated_facts["row_count"] = result.get("row_count")
                elif tool_name == "transform_json_records":
                    if "output_json_path" in result and result["output_json_path"]:
                        art_path = str(result["output_json_path"])
                        produced_artifacts.add(art_path)
                        if on_tool_event is not None:
                            on_tool_event(
                                "artifact_created",
                                {"path": art_path, "tool_name": tool_name, "verified": False},
                            )
                    accumulated_facts["record_count"] = result.get("record_count")
                    accumulated_facts["total_value"] = result.get("total_value")
                    accumulated_facts["summary_by_category"] = result.get("summary_by_category")
                elif tool_name == "inspect_csv_file":
                    accumulated_facts["csv_columns"] = result.get("columns")
                    accumulated_facts["csv_row_count"] = result.get("row_count")

            except WorkspaceToolError as exc:
                output_str = json.dumps({"error": type(exc).__name__, "message": str(exc)})
                succeeded = False

            if on_tool_event is not None:
                on_tool_event(
                    "tool_call_completed",
                    {
                        "tool_name": tool_name,
                        "arguments": tool_args,
                        "succeeded": succeeded,
                        "output_preview": output_str[:300],
                        "step": step_num,
                    },
                )

            record = ToolCallRecord(
                tool_name=tool_name,
                arguments=tool_args,
                output=output_str,
                succeeded=succeeded,
            )
            tool_calls.append(record)
            step_history.append(
                {
                    "step": step_num,
                    "thought": decision.thought,
                    "tool_name": tool_name,
                    "arguments": tool_args,
                    "succeeded": succeeded,
                    "output": output_str,
                }
            )

        # If max_steps_per_subtask was exhausted without finish_subtask
        return ExecutionReport(
            subtask_id=subtask.subtask_id,
            claimed_success=False,
            tool_calls=tool_calls,
            output_summary=(
                f"Subtask '{subtask.subtask_id}' exhausted maximum step budget "
                f"({self.max_steps_per_subtask} steps) without completing."
            ),
            blocker_reason=None,
            discovered_facts=accumulated_facts,
            produced_artifacts=sorted(produced_artifacts),
        )

