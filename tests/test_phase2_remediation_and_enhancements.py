"""
Comprehensive Regression Tests for December 2026 Audit Remediation & Core Enhancements:
- B02: OllamaClient loopback proxy handling vs remote endpoints
- B04: Completed requirement preserved when fallback blocker runs
- B05: Exact Decimal numerical parity between producer tool and IndependentVerifier
- B06: TaskStateStore.mark_failed() enforces orchestrator caller_role authority
- B07: Custom CSV column mappings (date_column, amount_column) in RevenueTaskSpec
- B08: Retry traceability (attempt_history, verification_history, tool calls in events.jsonl)
- B09: One-time verified requires_replan trigger consumed cleanly on replan
- B11: Pinned source input & internal metadata read/write protection
- B12: Contract-scoped verification avoids false revenue checks on unrelated intermediate JSON
- Phase 03: Stable requirement_id deduplication across renamed replans & depends_on DAG validation/invalidation
- Phase 04: Second verifiable domain (`structured_json_v1`) end-to-end with Decimal verification
- Phase 05: Versioned event envelope (`schema_version="1.0"`) & live `on_event` streaming callback
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from aaflht.executor import Executor
from aaflht.llm_client import (
    LLMConnectionError,
    OllamaClient,
    is_loopback_url,
)
from aaflht.logger import EVENT_SCHEMA_VERSION, EventLogger, LogEntry
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner, PlanValidationError, validate_plan
from aaflht.policy import ExecutionBudget
from aaflht.schemas import (
    RequirementStatus,
    RevenueTaskSpec,
    StructuredJsonTaskSpec,
    SubtaskSpec,
    TaskOverallStatus,
    TaskPlan,
    VerificationCheckType,
    VerificationRule,
    compute_stable_requirement_id,
)
from aaflht.state_store import StateAuthorityError, TaskStateStore
from aaflht.tools import (
    WorkspaceSecurityError,
    WorkspaceToolError,
    WorkspaceToolRegistry,
    compute_csv_monthly_aggregation,
)
from aaflht.verifier import IndependentVerifier
from tests.test_orchestrator import ScriptedOrchestratorLLM, _standard_two_step_plan


# ---------------------------------------------------------------------------
# B02: Loopback vs Remote Proxy Handling
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url,expected",
    [
        ("http://localhost:11434", True),
        ("http://127.0.0.1:11434", True),
        ("http://[::1]:11434", True),
        ("https://localhost:8443", True),
        ("http://ollama.internal:11434", False),
        ("https://api.example.com", False),
        ("ftp://localhost:21", False),
    ],
)
def test_b02_is_loopback_url_classification(url: str, expected: bool) -> None:
    assert is_loopback_url(url) is expected


def test_b02_ollama_client_disables_proxy_only_for_loopback() -> None:
    local_client = OllamaClient(base_url="http://localhost:11434")
    ip_client = OllamaClient(base_url="http://127.0.0.1:11434")
    remote_client = OllamaClient(base_url="https://remote-llm.example.com")

    assert local_client._trust_env_for_base_url() is False
    assert ip_client._trust_env_for_base_url() is False
    assert remote_client._trust_env_for_base_url() is True


def test_b02_ollama_client_captures_usage_and_classifies_proxy_403() -> None:
    forbidden = httpx.Response(
        403,
        text="Port 11434 not allowed",
        request=httpx.Request("GET", "http://localhost:11434/api/tags"),
    )
    with patch.object(httpx.Client, "get", return_value=forbidden):
        with pytest.raises(LLMConnectionError, match="403"):
            OllamaClient().list_local_models()


# ---------------------------------------------------------------------------
# B04: Completed Requirement Not Overwritten in Fallback Blocker Path
# ---------------------------------------------------------------------------


def test_b04_fallback_blocker_preserves_completed_first_requirement(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    registry = WorkspaceToolRegistry(ws)
    (ws / "sales.csv").write_text("date,revenue\n2026-01-01,100.00\n", encoding="utf-8")

    # Plan where subtask_2 depends on a subtask that never becomes PENDING/COMPLETED after
    # subtask_1 completes and subtask_2 fails/blocks without remaining runnable tasks.
    plan = {
        "plan_version": 1,
        "goal_summary": "Two-step plan with dependency.",
        "subtasks": [
            {
                "subtask_id": "subtask_1",
                "title": "Inspect CSV",
                "description": "Check sales.csv",
                "acceptance_criteria": [
                    {"check_type": "file_exists", "target_path": "sales.csv"}
                ],
            },
            {
                "subtask_id": "subtask_2",
                "title": "Write report",
                "description": "Write monthly_revenue.json",
                "depends_on": ["subtask_1"],
                "acceptance_criteria": [
                    {
                        "check_type": "json_has_keys",
                        "target_path": "monthly_revenue.json",
                        "expected_value": ["total_revenue", "monthly_breakdown"],
                    }
                ],
            },
            {
                "subtask_id": "subtask_3",
                "title": "Final check",
                "description": "Depends on subtask_2",
                "depends_on": ["subtask_2"],
                "acceptance_criteria": [
                    {"check_type": "file_exists", "target_path": "monthly_revenue.json"}
                ],
            },
        ],
    }

    # Subtask 1 completes; subtask 2 reports blocker with max_replans=0 -> ABORT_BLOCKED
    llm = ScriptedOrchestratorLLM(
        [plan],
        [
            {"action_type": "finish_subtask", "thought": "s1 ok"},
            {"action_type": "report_blocker", "thought": "blocked", "blocker_reason": "missing rate"},
        ],
    )
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, registry),
        verifier=IndependentVerifier(ws),
        state_store=TaskStateStore(tmp_path / "state.json"),
        tool_registry=registry,
        logger=EventLogger(tmp_path / "events.jsonl", "t_b04"),
        budget=ExecutionBudget(max_replans=0),
    )
    state = orch.run_task("t_b04", "Revenue")
    assert state.overall_status == TaskOverallStatus.BLOCKED
    assert state.requirements["subtask_1"].status == RequirementStatus.COMPLETED
    assert state.requirements["subtask_2"].status == RequirementStatus.BLOCKED


# ---------------------------------------------------------------------------
# B05: Exact Decimal Parity Between Producer Tool & Independent Verifier
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "csv_body,expected_total,expected_jan",
    [
        ("date,revenue\n2026-01-01,0.004\n2026-01-02,0.004\n2026-01-03,0.004\n", 0.012, 0.012),
        ("date,revenue\n2026-01-01,0.10\n2026-01-02,0.20\n", 0.3, 0.3),
        ("date,revenue\n2026-01-01,-50.25\n2026-01-02,150.75\n", 100.5, 100.5),
        ("date,revenue\n2026-01-01,0.00\n", 0.0, 0.0),
        ("date,revenue\n2026-01-01,1000000000.01\n2026-01-02,0.02\n", 1000000000.03, 1000000000.03),
    ],
)
def test_b05_decimal_parity_between_tool_and_verifier(
    tmp_path: Path, csv_body: str, expected_total: float, expected_jan: float
) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    reg.execute_tool("write_text_file", {"path": "sales.csv", "content": csv_body})
    verifier = IndependentVerifier(ws)
    contract = verifier.bind_contract(RevenueTaskSpec())

    agg = reg.execute_tool(
        "aggregate_csv_by_month",
        {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"},
    )
    assert agg["total_revenue"] == expected_total
    assert agg["monthly_breakdown"]["2026-01"] == expected_jan

    goal_ver = verifier.verify_goal_contract(contract)
    assert goal_ver.verification.passed is True, goal_ver.verification.summary


# ---------------------------------------------------------------------------
# B06: TaskStateStore.mark_failed() Authority Enforcement
# ---------------------------------------------------------------------------


def test_b06_mark_failed_enforces_orchestrator_authority(tmp_path: Path) -> None:
    store = TaskStateStore(tmp_path / "state.json")
    store.initialize_task("t_b06", "Goal")
    with pytest.raises(StateAuthorityError, match="not permitted"):
        store.mark_failed("hijack", caller_role="executor")
    # Authorized orchestrator call still works
    state = store.mark_failed("real failure", caller_role="orchestrator")
    assert state.overall_status == TaskOverallStatus.BLOCKED
    assert state.facts["failure_reason"] == "real failure"


# ---------------------------------------------------------------------------
# B07: Custom CSV Column Mappings End-to-End
# ---------------------------------------------------------------------------


def test_b07_custom_csv_columns_supported_end_to_end(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    reg.execute_tool(
        "write_text_file",
        {
            "path": "ledger.csv",
            "content": "tx_date,dept,amount\n2026-01-01,Ops,500.25\n2026-01-12,Ops,499.75\n2026-02-04,Eng,250.50\n",
        },
    )
    spec = RevenueTaskSpec(
        source_csv="ledger.csv",
        output_json="ledger_summary.json",
        date_column="tx_date",
        amount_column="amount",
    )
    plan = {
        "plan_version": 1,
        "goal_summary": "Aggregate ledger.csv by tx_date and amount.",
        "subtasks": [
            {
                "subtask_id": "s1",
                "title": "Aggregate ledger",
                "description": "Compute monthly totals from ledger.csv",
                "acceptance_criteria": [
                    {
                        "check_type": "json_has_keys",
                        "target_path": "ledger_summary.json",
                        "expected_value": ["total_revenue", "monthly_breakdown"],
                    }
                ],
            }
        ],
    }
    llm = ScriptedOrchestratorLLM(
        [plan],
        [
            {
                "action_type": "call_tool",
                "thought": "Aggregate using custom columns",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {
                    "csv_path": "ledger.csv",
                    "date_column": "tx_date",
                    "amount_column": "amount",
                    "output_json_path": "ledger_summary.json",
                },
            },
            {"action_type": "finish_subtask", "thought": "done"},
        ],
    )
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg),
        verifier=IndependentVerifier(ws),
        state_store=TaskStateStore(tmp_path / "state.json"),
        tool_registry=reg,
        logger=EventLogger(tmp_path / "events.jsonl", "t_b07"),
        acceptance=spec,
    )
    state = orch.run_task("t_b07", "Aggregate ledger.csv")
    assert state.overall_status == TaskOverallStatus.COMPLETED
    assert state.goal_verification is not None and state.goal_verification.verification.passed
    report = json.loads((ws / "ledger_summary.json").read_text(encoding="utf-8"))
    assert report["total_revenue"] == 1250.5
    assert report["monthly_breakdown"] == {"2026-01": 1000.0, "2026-02": 250.5}


# ---------------------------------------------------------------------------
# B08: Retry Attempt History & Tool Call Audit Trail
# ---------------------------------------------------------------------------


def test_b08_retry_preserves_attempt1_tool_calls_in_state_and_events(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    reg.execute_tool("write_text_file", {"path": "sales.csv", "content": "date,revenue\n2026-01-01,100.00\n"})
    llm = ScriptedOrchestratorLLM(
        [_standard_two_step_plan(1)],
        [
            {"action_type": "finish_subtask", "thought": "s1"},
            {
                "action_type": "call_tool",
                "thought": "write wrong report",
                "tool_name": "write_json_file",
                "tool_arguments": {
                    "path": "monthly_revenue.json",
                    "data": {"source_csv": "sales.csv", "total_revenue": 99999.0, "monthly_breakdown": {"2026-01": 99999.0}},
                },
            },
            {"action_type": "finish_subtask", "thought": "claim"},
            {
                "action_type": "call_tool",
                "thought": "fix report",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"},
            },
            {"action_type": "finish_subtask", "thought": "fixed"},
        ],
    )
    logger = EventLogger(tmp_path / "events.jsonl", "t_b08")
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg),
        verifier=IndependentVerifier(ws),
        state_store=TaskStateStore(tmp_path / "state.json"),
        tool_registry=reg,
        logger=logger,
    )
    state = orch.run_task("t_b08", "Revenue")
    assert state.overall_status == TaskOverallStatus.COMPLETED
    req2 = state.requirements["subtask_2"]
    assert len(req2.attempt_history) == 2
    assert req2.attempt_history[0].tool_calls[0].tool_name == "write_json_file"
    assert req2.attempt_history[1].tool_calls[0].tool_name == "aggregate_csv_by_month"
    assert len(req2.verification_history) == 2
    assert req2.verification_history[0].passed is False
    assert req2.verification_history[1].passed is True

    events = logger.read_events()
    assert all(e.schema_version == EVENT_SCHEMA_VERSION for e in events)
    exec_events = [e for e in events if e.event_type == "execution_reported" and e.subtask_id == "subtask_2"]
    assert len(exec_events) == 2
    assert exec_events[0].payload["tool_calls"][0]["tool_name"] == "write_json_file"
    assert exec_events[1].payload["tool_calls"][0]["tool_name"] == "aggregate_csv_by_month"


# ---------------------------------------------------------------------------
# B09: Verified Replan Trigger Consumed Once
# ---------------------------------------------------------------------------


def test_b09_requires_replan_trigger_is_consumed_on_apply_plan(tmp_path: Path) -> None:
    store = TaskStateStore(tmp_path / "state.json")
    store.initialize_task("t_b09", "Goal")
    p1 = TaskPlan.model_validate(_standard_two_step_plan(1))
    store.apply_plan(p1, is_replan=False)
    store.record_fact("requires_replan", True, verified=True)
    assert store.load().verified_facts["requires_replan"] is True

    p2 = TaskPlan.model_validate(_standard_two_step_plan(2))
    updated = store.apply_plan(p2, is_replan=True)
    assert updated.replan_count == 1
    assert updated.verified_facts["requires_replan"] is False


# ---------------------------------------------------------------------------
# B11: Pinned Source Input & Internal System File Protection
# ---------------------------------------------------------------------------


def test_b11_pinned_source_and_internal_files_cannot_be_overwritten(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    reg.execute_tool("write_text_file", {"path": "sales.csv", "content": "date,revenue\n2026-01-01,10\n"})
    reg.protect_read_only_path("sales.csv")

    with pytest.raises(WorkspaceSecurityError, match="protected read-only"):
        reg.execute_tool("write_text_file", {"path": "sales.csv", "content": "tampered"})
    with pytest.raises(WorkspaceSecurityError, match="protected read-only"):
        reg.execute_tool("write_json_file", {"path": "sales.csv", "data": {"x": 1}})
    with pytest.raises(WorkspaceSecurityError, match="protected internal"):
        reg.execute_tool("write_text_file", {"path": "task_state.json", "content": "{}"})
    with pytest.raises(WorkspaceSecurityError, match="protected internal"):
        reg.execute_tool("write_text_file", {"path": "events.jsonl", "content": "{}"})
    with pytest.raises(WorkspaceSecurityError, match="protected internal"):
        reg.execute_tool("read_text_file", {"path": "task_state.json"})


# ---------------------------------------------------------------------------
# B12: Contract-Scoped Verification Allows Unrelated Intermediate JSON
# ---------------------------------------------------------------------------


def test_b12_intermediate_metadata_json_passes_under_revenue_contract(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    reg.execute_tool("write_text_file", {"path": "sales.csv", "content": "date,revenue\n2026-01-01,100\n"})
    reg.execute_tool("write_json_file", {"path": "metadata.json", "data": {"columns": ["date", "revenue"], "rows": 1}})

    verifier = IndependentVerifier(ws)
    verifier.bind_contract(RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"))
    subtask = SubtaskSpec(
        subtask_id="s_meta",
        title="Write schema metadata",
        description="Write intermediate metadata.json",
        acceptance_criteria=[
            VerificationRule(check_type=VerificationCheckType.JSON_VALID, target_path="metadata.json"),
            VerificationRule(
                check_type=VerificationCheckType.JSON_HAS_KEYS,
                target_path="metadata.json",
                expected_value=["columns", "rows"],
            ),
        ],
    )
    ev = verifier.verify_subtask(subtask)
    assert ev.passed is True, ev.summary


# ---------------------------------------------------------------------------
# Phase 03: Stable Requirement ID Deduplication & DAG Validation/Invalidation
# ---------------------------------------------------------------------------


def test_phase03_stable_requirement_id_deduplicates_renamed_completed_subtask(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    reg.execute_tool("write_text_file", {"path": "sales.csv", "content": "date,revenue\n2026-01-01,100.00\n"})

    p1 = _standard_two_step_plan(1)
    p2 = _standard_two_step_plan(2)
    # Planner renames subtask_1 -> subtask_1_renamed with identical acceptance_criteria
    p2["subtasks"][0]["subtask_id"] = "subtask_1_renamed"
    p2["subtasks"][1]["subtask_id"] = "subtask_2_v2"

    llm = ScriptedOrchestratorLLM(
        [p1, p2],
        [
            {"action_type": "finish_subtask", "thought": "s1 ok"},
            {"action_type": "finish_subtask", "thought": "s2 fail 1"},
            {"action_type": "finish_subtask", "thought": "s2 fail 2"},
            # If deduplication works, subtask_1_renamed is SKIPPED and executor goes straight to subtask_2_v2!
            {
                "action_type": "call_tool",
                "thought": "agg",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"},
            },
            {"action_type": "finish_subtask", "thought": "s2_v2 ok"},
        ],
    )
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg),
        verifier=IndependentVerifier(ws),
        state_store=TaskStateStore(tmp_path / "state.json"),
        tool_registry=reg,
        logger=EventLogger(tmp_path / "events.jsonl", "t_p3_dedup"),
    )
    state = orch.run_task("t_p3_dedup", "Revenue")
    assert state.overall_status == TaskOverallStatus.COMPLETED
    assert "subtask_1_renamed" not in state.requirements
    assert state.requirements["subtask_1"].attempts == 1
    assert state.requirements["subtask_2_v2"].attempts == 1


def test_phase03_dag_validation_rejects_cycles_and_unknown_deps() -> None:
    cyclic = TaskPlan.model_validate(
        {
            "plan_version": 1,
            "goal_summary": "Cyclic plan",
            "subtasks": [
                {
                    "subtask_id": "a",
                    "title": "A",
                    "description": "A",
                    "depends_on": ["b"],
                    "acceptance_criteria": [{"check_type": "json_valid", "target_path": "a.json"}],
                },
                {
                    "subtask_id": "b",
                    "title": "B",
                    "description": "B",
                    "depends_on": ["a"],
                    "acceptance_criteria": [{"check_type": "json_valid", "target_path": "b.json"}],
                },
            ],
        }
    )
    with pytest.raises(PlanValidationError, match="Circular dependency"):
        validate_plan(cyclic)

    unknown = TaskPlan.model_validate(
        {
            "plan_version": 1,
            "goal_summary": "Unknown dep",
            "subtasks": [
                {
                    "subtask_id": "a",
                    "title": "A",
                    "description": "A",
                    "depends_on": ["ghost"],
                    "acceptance_criteria": [{"check_type": "json_valid", "target_path": "a.json"}],
                }
            ],
        }
    )
    with pytest.raises(PlanValidationError, match="unknown dependency"):
        validate_plan(unknown)


def test_phase03_downstream_invalidation_preserves_unrelated_work(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    reg.execute_tool("write_json_file", {"path": "a.json", "data": {"ok": 1}})
    reg.execute_tool("write_json_file", {"path": "b.json", "data": {"ok": 2}})
    reg.execute_tool("write_json_file", {"path": "c.json", "data": {"ok": 3}})

    plan = TaskPlan.model_validate(
        {
            "plan_version": 1,
            "goal_summary": "A -> B and independent C",
            "subtasks": [
                {
                    "subtask_id": "req_a",
                    "title": "A",
                    "description": "A",
                    "acceptance_criteria": [{"check_type": "json_valid", "target_path": "a.json"}],
                },
                {
                    "subtask_id": "req_b",
                    "title": "B",
                    "description": "Depends on A",
                    "depends_on": ["req_a"],
                    "acceptance_criteria": [{"check_type": "json_valid", "target_path": "b.json"}],
                },
                {
                    "subtask_id": "req_c",
                    "title": "C",
                    "description": "Independent",
                    "acceptance_criteria": [{"check_type": "json_valid", "target_path": "c.json"}],
                },
            ],
        }
    )
    store = TaskStateStore(tmp_path / "state.json")
    store.initialize_task("t_dag", "DAG")
    store.apply_plan(plan)
    verifier = IndependentVerifier(ws)
    for sub in plan.subtasks:
        store.record_verification_outcome(verifier.verify_subtask(sub))
    assert store.load().overall_status == TaskOverallStatus.COMPLETED

    # Mutate a.json on disk -> req_a AND dependent req_b must become UNTRUSTED,
    # while independent req_c MUST stay COMPLETED!
    (ws / "a.json").write_text('{"tampered": true}', encoding="utf-8")
    reloaded = store.load()
    assert reloaded.requirements["req_a"].status == RequirementStatus.UNTRUSTED
    assert reloaded.requirements["req_b"].status == RequirementStatus.UNTRUSTED
    assert reloaded.requirements["req_c"].status == RequirementStatus.COMPLETED
    assert reloaded.overall_status != TaskOverallStatus.COMPLETED


# ---------------------------------------------------------------------------
# Phase 04: Second Verifiable Domain (`structured_json_v1`)
# ---------------------------------------------------------------------------


def test_phase04_structured_json_v1_domain_end_to_end(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    reg = WorkspaceToolRegistry(ws)
    records = [
        {"id": 1, "category": "compute", "amount": 120.50},
        {"id": 2, "category": "storage", "amount": 45.25},
        {"id": 3, "category": "compute", "amount": 79.50},
    ]
    (ws / "records.json").write_text(json.dumps(records), encoding="utf-8")

    spec = StructuredJsonTaskSpec(
        source_json="records.json",
        output_json="category_summary.json",
        group_by_field="category",
        value_field="amount",
    )
    plan = {
        "plan_version": 1,
        "goal_summary": "Transform records.json into category_summary.json",
        "subtasks": [
            {
                "subtask_id": "s1",
                "title": "Summarize JSON records",
                "description": "Group by category and sum amount",
                "acceptance_criteria": [
                    {
                        "check_type": "json_has_keys",
                        "target_path": "category_summary.json",
                        "expected_value": ["source_json", "record_count", "total_value", "summary_by_category"],
                    }
                ],
            }
        ],
    }
    llm = ScriptedOrchestratorLLM(
        [plan],
        [
            {
                "action_type": "call_tool",
                "thought": "Run transform_json_records",
                "tool_name": "transform_json_records",
                "tool_arguments": {
                    "source_json_path": "records.json",
                    "group_by_field": "category",
                    "value_field": "amount",
                    "output_json_path": "category_summary.json",
                },
            },
            {"action_type": "finish_subtask", "thought": "Done"},
        ],
    )
    streamed: list[LogEntry] = []
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg),
        verifier=IndependentVerifier(ws),
        state_store=TaskStateStore(tmp_path / "state.json"),
        tool_registry=reg,
        logger=EventLogger(tmp_path / "events.jsonl", "t_json_v1", on_event=streamed.append),
        acceptance=spec,
    )
    state = orch.run_task("t_json_v1", "Group records by category")
    assert state.overall_status == TaskOverallStatus.COMPLETED
    assert state.goal_verification is not None and state.goal_verification.verification.passed
    out = json.loads((ws / "category_summary.json").read_text(encoding="utf-8"))
    assert out["record_count"] == 3
    assert out["total_value"] == 245.25
    assert out["summary_by_category"] == {"compute": 200.0, "storage": 45.25}
    # Phase 05: Live callback received every event in sequence
    assert len(streamed) >= 8
    assert [e.seq for e in streamed] == list(range(1, len(streamed) + 1))
    assert any(e.event_type == "tool_call_completed" for e in streamed)
    assert any(e.event_type == "artifact_created" for e in streamed)
