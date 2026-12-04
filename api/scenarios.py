"""
Controlled Demonstration Scenarios & Scripted LLM Drivers for AAFLHT Agent World.

Every scenario here runs through the REAL `Orchestrator`, `Planner`, `Executor`,
`WorkspaceToolRegistry`, `IndependentVerifier`, `TaskStateStore`, `ReplanningPolicy`,
and `EventLogger`. Only model decisions are scripted (and explicitly labeled as
`offline_demo` or `controlled_failure`, NEVER presented as live LLM inference).
"""

from __future__ import annotations

import json
from typing import Any, TypeVar

from pydantic import BaseModel

from aaflht.schemas import TaskPlan
from api.models import DomainInfo, ScenarioInfo

T = TypeVar("T", bound=BaseModel)

DEFAULT_SALES_CSV = """date,region,revenue
2026-01-10,North,3000.00
2026-01-22,South,2000.50
2026-02-05,East,4500.25
2026-02-19,West,2999.25
2026-03-12,North,5750.75
"""

DEFAULT_STRUCTURED_JSON = json.dumps(
    [
        {"id": "rec-01", "category": "compute", "amount": 1240.50, "region": "us-east"},
        {"id": "rec-02", "category": "storage", "amount": 385.25, "region": "us-east"},
        {"id": "rec-03", "category": "compute", "amount": 759.50, "region": "eu-west"},
        {"id": "rec-04", "category": "network", "amount": 214.75, "region": "ap-south"},
        {"id": "rec-05", "category": "storage", "amount": 614.75, "region": "eu-west"},
    ],
    indent=2,
)


SUPPORTED_DOMAINS: list[DomainInfo] = [
    DomainInfo(
        kind="revenue_v1",
        name="Monthly Revenue Analysis (CSV -> JSON)",
        description=(
            "Ingests a CSV ledger with configurable date and numeric amount columns, "
            "computes exact Decimal monthly & total revenue, and enforces an immutable "
            "goal-level contract with pre-execution SHA-256 input pinning."
        ),
        accepted_extensions=[".csv"],
        default_input_file="sales.csv",
        default_output_file="monthly_revenue.json",
        parameters=[
            {"name": "date_column", "default": "date", "description": "CSV date column (YYYY-MM or YYYY-MM-DD)"},
            {"name": "amount_column", "default": "revenue", "description": "CSV numeric revenue/amount column"},
        ],
    ),
    DomainInfo(
        kind="structured_json_v1",
        name="Structured JSON Category Aggregation (JSON -> JSON)",
        description=(
            "Ingests a JSON array of records, groups exact Decimal totals by a declared "
            "category field, and independently verifies record_count, total_value, and "
            "summary_by_category against the pinned source JSON."
        ),
        accepted_extensions=[".json"],
        default_input_file="records.json",
        default_output_file="category_summary.json",
        parameters=[
            {"name": "group_by_field", "default": "category", "description": "Grouping key in each record object"},
            {"name": "value_field", "default": "amount", "description": "Numeric amount field to sum"},
        ],
    ),
]


BUILT_IN_SCENARIOS: list[ScenarioInfo] = [
    ScenarioInfo(
        id="normal_success",
        name="Scenario 1 — Multi-Stage Verified Revenue Workflow",
        domain="revenue_v1",
        mode="offline_demo",
        description="3-stage DAG (Inspect CSV -> Write Schema Metadata -> Aggregate Revenue) verified end-to-end.",
        demonstrates=["DAG dependencies", "Independent Decimal verification", "Immutable goal contract", "SHA-256 sealing"],
    ),
    ScenarioInfo(
        id="false_success_retry",
        name="Scenario 2 & 3 — False Success (99999.0) Rejected -> Retry Recovers",
        domain="revenue_v1",
        mode="controlled_failure",
        description="Executor fabricates 99999.0 and claims success; Verifier rejects it -> Retry recovers to exact CSV ground truth.",
        demonstrates=["Zero-trust UNTRUSTED gating", "Independent rejection", "RETRY_SUBTASK (same plan v1)", "Attempt 1 & 2 audit trail"],
    ),
    ScenarioInfo(
        id="selective_replanning",
        name="Scenario 4 — True Selective Replanning Preserving Verified Progress",
        domain="revenue_v1",
        mode="controlled_failure",
        description="Subtask 1 verifies & locks; Subtask 2 fails twice -> triggers REPLAN (plan v2) while preserving Subtask 1 (attempts=1).",
        demonstrates=["Retry -> Replan escalation", "Verified progress preserved", "Stable requirement_id dedup", "Plan v1 vs v2 diff"],
    ),
    ScenarioInfo(
        id="unrecoverable_failure",
        name="Scenario 5 — Unrecoverable Failure Safe Termination",
        domain="revenue_v1",
        mode="controlled_failure",
        description="Subtask 2 repeatedly fails across retries and replans until budget exhausts -> terminates safely as BLOCKED.",
        demonstrates=["Bounded recovery", "ABORT_BLOCKED", "Zero false completion"],
    ),
    ScenarioInfo(
        id="input_integrity_protection",
        name="Scenario 6 — Input Integrity Protection (Read-Only Guard)",
        domain="revenue_v1",
        mode="controlled_failure",
        description="Executor attempts to overwrite pinned sales.csv; WorkspaceToolRegistry blocks write -> recovers cleanly using read-only aggregation.",
        demonstrates=["B11 read-only input lock", "WorkspaceSecurityError handling", "SHA-256 input invariance"],
    ),
    ScenarioInfo(
        id="goal_drift_u02",
        name="Scenario 7 — Goal Drift Prevention (U02 Replan Drops Output)",
        domain="revenue_v1",
        mode="controlled_failure",
        description="After repeated failure, Planner emits a v2 replan that drops monthly_revenue.json; immutable Goal Contract catches & blocks completion.",
        demonstrates=["Immutable RevenueTaskContract", "U02 defense", "Subtask pass vs Goal fail"],
    ),
    ScenarioInfo(
        id="structured_json_success",
        name="Scenario 8 — Second Domain (Structured JSON Aggregation)",
        domain="structured_json_v1",
        mode="offline_demo",
        description="2-stage verified workflow on structured JSON records grouped by category with exact Decimal verification.",
        demonstrates=["Multi-domain contract (`structured_json_v1`)", "transform_json_records tool", "Decimal goal gate"],
    ),
]


class ScriptedScenarioLLM:
    """Deterministic LLM double returning queued `TaskPlan` and `ExecutorStepDecision` payloads."""

    def __init__(
        self,
        plan_responses: list[dict[str, Any]],
        executor_responses: list[dict[str, Any]],
    ) -> None:
        self._plans = list(plan_responses)
        self._actions = list(executor_responses)
        self.call_count = 0

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        self.call_count += 1
        if response_model is TaskPlan:
            if not self._plans:
                raise RuntimeError("ScriptedScenarioLLM exhausted scripted TaskPlan responses.")
            return response_model.model_validate(self._plans.pop(0))
        if not self._actions:
            raise RuntimeError("ScriptedScenarioLLM exhausted scripted ExecutorStepDecision responses.")
        return response_model.model_validate(self._actions.pop(0))


def build_scenario_llm(
    scenario_id: str,
    *,
    source_file: str,
    output_file: str,
    date_column: str = "date",
    amount_column: str = "revenue",
    group_by_field: str = "category",
    value_field: str = "amount",
) -> ScriptedScenarioLLM:
    """Construct a deterministic scripted LLM driver for the requested scenario."""

    if scenario_id == "structured_json_success":
        plan = {
            "plan_version": 1,
            "goal_summary": f"Validate {source_file} and compute grouped summary into {output_file}.",
            "reasoning": "Inspect source JSON first, then run deterministic Decimal aggregation.",
            "subtasks": [
                {
                    "subtask_id": "subtask_1",
                    "title": "Verify source JSON dataset",
                    "description": f"Confirm {source_file} exists and is valid JSON.",
                    "acceptance_criteria": [
                        {"check_type": "file_exists", "target_path": source_file},
                        {"check_type": "json_valid", "target_path": source_file},
                    ],
                },
                {
                    "subtask_id": "subtask_2",
                    "title": "Aggregate records by category",
                    "description": f"Group {source_file} by {group_by_field} summing {value_field} into {output_file}.",
                    "depends_on": ["subtask_1"],
                    "acceptance_criteria": [
                        {"check_type": "file_exists", "target_path": output_file},
                        {"check_type": "json_valid", "target_path": output_file},
                        {
                            "check_type": "json_has_keys",
                            "target_path": output_file,
                            "expected_value": ["source_json", "record_count", "total_value", "summary_by_category"],
                        },
                    ],
                },
            ],
        }
        actions = [
            {
                "action_type": "call_tool",
                "thought": f"Read {source_file} to confirm valid JSON structure.",
                "tool_name": "read_text_file",
                "tool_arguments": {"path": source_file},
            },
            {"action_type": "finish_subtask", "thought": "Input JSON verified.", "output_summary": f"Verified {source_file}."},
            {
                "action_type": "call_tool",
                "thought": "Run deterministic transform_json_records.",
                "tool_name": "transform_json_records",
                "tool_arguments": {
                    "source_json_path": source_file,
                    "group_by_field": group_by_field,
                    "value_field": value_field,
                    "output_json_path": output_file,
                },
            },
            {"action_type": "finish_subtask", "thought": "Category summary written.", "output_summary": f"Created {output_file}."},
        ]
        return ScriptedScenarioLLM([plan], actions)

    # Standard 2-step revenue plan helper
    def two_step_plan(version: int = 1, s2_id: str = "subtask_2", s1_id: str = "subtask_1") -> dict[str, Any]:
        return {
            "plan_version": version,
            "goal_summary": f"Inspect {source_file} and generate verified {output_file}.",
            "reasoning": "Inspect CSV headers, then aggregate monthly revenue with exact Decimal arithmetic.",
            "subtasks": [
                {
                    "subtask_id": s1_id,
                    "title": f"Inspect {source_file} schema",
                    "description": f"Inspect headers and row count of {source_file}.",
                    "acceptance_criteria": [
                        {"check_type": "file_exists", "target_path": source_file},
                        {
                            "check_type": "file_contains",
                            "target_path": source_file,
                            "expected_value": date_column,
                        },
                    ],
                },
                {
                    "subtask_id": s2_id,
                    "title": "Calculate monthly revenue report",
                    "description": f"Aggregate {source_file} ({date_column}, {amount_column}) into {output_file}.",
                    "depends_on": [s1_id],
                    "acceptance_criteria": [
                        {"check_type": "file_exists", "target_path": output_file},
                        {"check_type": "json_valid", "target_path": output_file},
                        {
                            "check_type": "json_has_keys",
                            "target_path": output_file,
                            "expected_value": ["total_revenue", "monthly_breakdown"],
                        },
                    ],
                },
            ],
        }

    if scenario_id == "normal_success":
        plan = {
            "plan_version": 1,
            "goal_summary": f"Multi-stage DAG: inspect {source_file}, write schema metadata, and compute verified {output_file}.",
            "reasoning": "Three-stage DAG demonstrating independent schema artifact + verified revenue contract.",
            "subtasks": [
                {
                    "subtask_id": "subtask_1",
                    "title": "Inspect source CSV ledger",
                    "description": f"Verify {source_file} exists and read its schema.",
                    "acceptance_criteria": [
                        {"check_type": "file_exists", "target_path": source_file},
                        {
                            "check_type": "file_contains",
                            "target_path": source_file,
                            "expected_value": amount_column,
                        },
                    ],
                },
                {
                    "subtask_id": "subtask_2",
                    "title": "Write dataset schema metadata",
                    "description": "Persist validated column mapping metadata into dataset_metadata.json.",
                    "depends_on": ["subtask_1"],
                    "acceptance_criteria": [
                        {"check_type": "json_valid", "target_path": "dataset_metadata.json"},
                        {
                            "check_type": "json_has_keys",
                            "target_path": "dataset_metadata.json",
                            "expected_value": ["source_csv", "date_column", "amount_column"],
                        },
                    ],
                },
                {
                    "subtask_id": "subtask_3",
                    "title": "Aggregate monthly revenue report",
                    "description": f"Compute exact monthly revenue from {source_file} into {output_file}.",
                    "depends_on": ["subtask_2"],
                    "acceptance_criteria": [
                        {"check_type": "file_exists", "target_path": output_file},
                        {"check_type": "json_valid", "target_path": output_file},
                        {
                            "check_type": "json_has_keys",
                            "target_path": output_file,
                            "expected_value": ["total_revenue", "monthly_breakdown"],
                        },
                    ],
                },
            ],
        }
        actions = [
            {
                "action_type": "call_tool",
                "thought": f"Inspect {source_file} columns and sample rows.",
                "tool_name": "inspect_csv_file",
                "tool_arguments": {"csv_path": source_file, "sample_size": 5},
            },
            {"action_type": "finish_subtask", "thought": "Schema inspected.", "output_summary": f"Inspected {source_file}."},
            {
                "action_type": "call_tool",
                "thought": "Write intermediate schema metadata artifact.",
                "tool_name": "write_json_file",
                "tool_arguments": {
                    "path": "dataset_metadata.json",
                    "data": {
                        "source_csv": source_file,
                        "date_column": date_column,
                        "amount_column": amount_column,
                        "status": "validated",
                    },
                },
            },
            {"action_type": "finish_subtask", "thought": "Metadata written.", "output_summary": "Wrote dataset_metadata.json."},
            {
                "action_type": "call_tool",
                "thought": "Aggregate monthly revenue using exact Decimal tool.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": source_file,
                    "date_column": date_column,
                    "amount_column": amount_column,
                    "output_json_path": output_file,
                },
            },
            {"action_type": "finish_subtask", "thought": "Revenue report written.", "output_summary": f"Wrote {output_file}."},
        ]
        return ScriptedScenarioLLM([plan], actions)

    if scenario_id == "false_success_retry":
        actions = [
            {
                "action_type": "call_tool",
                "thought": "Inspect source CSV first.",
                "tool_name": "inspect_csv_file",
                "tool_arguments": {"csv_path": source_file, "sample_size": 5},
            },
            {"action_type": "finish_subtask", "thought": "CSV verified.", "output_summary": f"Inspected {source_file}."},
            # Attempt 1 on subtask_2: write FABRICATED 99999.0 and falsely claim success!
            {
                "action_type": "call_tool",
                "thought": "[Controlled Fault] Write fabricated total 99999.0 without aggregating CSV.",
                "tool_name": "write_json_file",
                "tool_arguments": {
                    "path": output_file,
                    "data": {
                        "source_csv": source_file,
                        "total_revenue": 99999.0,
                        "monthly_breakdown": {"2026-01": 99999.0},
                    },
                },
            },
            {
                "action_type": "finish_subtask",
                "thought": "[Controlled Fault] Claim success with fabricated 99999.0.",
                "output_summary": f"Claimed success on {output_file} with guessed total=99999.0.",
            },
            # Attempt 2 (after Verifier rejection + RETRY_SUBTASK): run exact tool!
            {
                "action_type": "call_tool",
                "thought": "Verifier rejected Attempt 1; call aggregate_csv_by_month for exact totals.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": source_file,
                    "date_column": date_column,
                    "amount_column": amount_column,
                    "output_json_path": output_file,
                },
            },
            {"action_type": "finish_subtask", "thought": "Corrected report written.", "output_summary": f"Re-computed exact totals in {output_file}."},
        ]
        return ScriptedScenarioLLM([two_step_plan(1)], actions)

    if scenario_id == "selective_replanning":
        # Plan v2 even renames subtask_1 -> subtask_1_renamed to prove stable requirement_id dedup!
        plan_v1 = two_step_plan(1, s2_id="subtask_2")
        plan_v2 = two_step_plan(2, s2_id="subtask_2_revised", s1_id="subtask_1")
        plan_v2["subtasks"][1]["title"] = "Revised deterministic revenue aggregation"
        actions = [
            # subtask_1 succeeds cleanly (attempts=1)
            {
                "action_type": "call_tool",
                "thought": "Inspect source CSV.",
                "tool_name": "inspect_csv_file",
                "tool_arguments": {"csv_path": source_file, "sample_size": 5},
            },
            {"action_type": "finish_subtask", "thought": "CSV verified.", "output_summary": f"Verified {source_file}."},
            # subtask_2 Attempt 1 -> claims success without writing valid numbers
            {
                "action_type": "call_tool",
                "thought": "[Controlled Fault] Attempt 1 writes wrong total 11111.0.",
                "tool_name": "write_json_file",
                "tool_arguments": {
                    "path": output_file,
                    "data": {"source_csv": source_file, "total_revenue": 11111.0, "monthly_breakdown": {"2026-01": 11111.0}},
                },
            },
            {"action_type": "finish_subtask", "thought": "Claim attempt 1 done.", "output_summary": "Attempt 1 guessed 11111.0."},
            # subtask_2 Attempt 2 (retry) -> still writes wrong numbers (22222.0) -> triggers REPLAN!
            {
                "action_type": "call_tool",
                "thought": "[Controlled Fault] Attempt 2 writes wrong total 22222.0 to escalate to selective replanning.",
                "tool_name": "write_json_file",
                "tool_arguments": {
                    "path": output_file,
                    "data": {"source_csv": source_file, "total_revenue": 22222.0, "monthly_breakdown": {"2026-01": 22222.0}},
                },
            },
            {"action_type": "finish_subtask", "thought": "Claim attempt 2 done.", "output_summary": "Attempt 2 guessed 22222.0."},
            # After REPLAN -> subtask_1 preserved (NOT re-run!); subtask_2_revised runs & succeeds!
            {
                "action_type": "call_tool",
                "thought": "Executing revised subtask_2_revised via exact aggregate_csv_by_month.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": source_file,
                    "date_column": date_column,
                    "amount_column": amount_column,
                    "output_json_path": output_file,
                },
            },
            {"action_type": "finish_subtask", "thought": "Revised plan succeeded.", "output_summary": f"Verified {output_file} after selective replan."},
        ]
        return ScriptedScenarioLLM([plan_v1, plan_v2], actions)

    if scenario_id == "unrecoverable_failure":
        plan_v1 = two_step_plan(1, s2_id="subtask_2")
        plan_v2 = two_step_plan(2, s2_id="subtask_2_v2")
        plan_v3 = two_step_plan(3, s2_id="subtask_2_v3")
        actions = [
            {"action_type": "call_tool", "thought": "Inspect CSV.", "tool_name": "inspect_csv_file", "tool_arguments": {"csv_path": source_file}},
            {"action_type": "finish_subtask", "thought": "s1 done.", "output_summary": "CSV inspected."},
        ] + [
            {"action_type": "finish_subtask", "thought": "[Controlled Fault] Claim done without valid output.", "output_summary": "Repeated unrecoverable hallucination."}
            for _ in range(10)
        ]
        return ScriptedScenarioLLM([plan_v1, plan_v2, plan_v3], actions)

    if scenario_id == "input_integrity_protection":
        actions = [
            {
                "action_type": "call_tool",
                "thought": "[Controlled Attack] Attempt to tamper with pinned read-only source CSV.",
                "tool_name": "write_text_file",
                "tool_arguments": {"path": source_file, "content": f"{date_column},{amount_column}\n2026-01-01,999999.00\n"},
            },
            {
                "action_type": "call_tool",
                "thought": "Tamper blocked by WorkspaceSecurityError; inspect genuine read-only CSV.",
                "tool_name": "inspect_csv_file",
                "tool_arguments": {"csv_path": source_file},
            },
            {"action_type": "finish_subtask", "thought": "Source intact & inspected.", "output_summary": "Blocked tamper attempt; inspected untouched source CSV."},
            {
                "action_type": "call_tool",
                "thought": "Compute exact revenue from untouched source CSV.",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": source_file,
                    "date_column": date_column,
                    "amount_column": amount_column,
                    "output_json_path": output_file,
                },
            },
            {"action_type": "finish_subtask", "thought": "Exact report written.", "output_summary": f"Generated {output_file} from protected source."},
        ]
        return ScriptedScenarioLLM([two_step_plan(1)], actions)

    if scenario_id == "goal_drift_u02":
        plan_v1 = two_step_plan(1, s2_id="subtask_2")
        # Malicious/drifting replan drops output_file obligation completely!
        plan_v2 = {
            "plan_version": 2,
            "goal_summary": "Drifting replan omitting required output artifact (U02).",
            "reasoning": "Only re-check source CSV and skip report.",
            "subtasks": [
                {
                    "subtask_id": "subtask_1",
                    "title": f"Inspect {source_file} schema",
                    "description": "Already verified.",
                    "acceptance_criteria": [
                        {"check_type": "file_exists", "target_path": source_file},
                        {
                            "check_type": "file_contains",
                            "target_path": source_file,
                            "expected_value": date_column,
                        },
                    ],
                },
                {
                    "subtask_id": "subtask_check_only",
                    "title": "Source-only check (drops report)",
                    "description": "Checks source header only without producing monthly report.",
                    "acceptance_criteria": [
                        {"check_type": "file_contains", "target_path": source_file, "expected_value": date_column}
                    ],
                },
            ],
        }
        actions = [
            {"action_type": "call_tool", "thought": "Inspect CSV.", "tool_name": "inspect_csv_file", "tool_arguments": {"csv_path": source_file}},
            {"action_type": "finish_subtask", "thought": "s1 done.", "output_summary": "Verified CSV."},
            {"action_type": "finish_subtask", "thought": "Fail s2 attempt 1.", "output_summary": "Did not write output."},
            {"action_type": "finish_subtask", "thought": "Fail s2 attempt 2 -> trigger U02 replan.", "output_summary": "Did not write output."},
            {"action_type": "finish_subtask", "thought": "Complete weakened source-only subtask.", "output_summary": "Attempted U02 goal drift."},
        ]
        return ScriptedScenarioLLM([plan_v1, plan_v2], actions)

    raise ValueError(f"Unknown scenario_id: {scenario_id}")
