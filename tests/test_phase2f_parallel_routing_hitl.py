"""
Phase II-F Regression & Integration Tests:
  - Part A: Dependency-aware safe bounded parallel execution (disjoint tasks run concurrently;
            conflicting tasks sharing a target artifact stay serialized).
  - Part B: Configurable ModelRouter (tiers, availability check, bounded fallback, token/request budgets).
  - Part C: Human-in-the-loop oversight (pause for clarification/approval, approve resumes,
            reject prevents execution, cancel terminates cleanly, versioned contract revision).
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel

from aaflht.executor import Executor
from aaflht.llm_client import LLMError, RuntimeBudgetExceeded
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import ExecutionBudget
from aaflht.router import ModelRouter, RoutingTier
from aaflht.schemas import (
    HumanDecision,
    InterventionKind,
    RequirementStatus,
    RevenueTaskSpec,
    TaskOverallStatus,
)
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier

T = TypeVar("T", bound=BaseModel)

SALES_CSV = "date,region,revenue\n2026-01-10,North,100.00\n2026-02-15,South,200.00\n"


class _ConcurrentScriptLLM:
    """Thread-safe scripted LLM routing responses by subtask_id inside user_prompt."""

    def __init__(self, plan_dict: dict[str, Any], actions_by_subtask: dict[str, list[dict[str, Any]]], *, delay: float = 0.0) -> None:
        self.plan_dict = plan_dict
        self.actions = {k: list(v) for k, v in actions_by_subtask.items()}
        self.delay = delay
        self._lock = threading.Lock()
        self.active_now = 0
        self.peak_concurrent = 0

    def generate_structured(self, *, system_prompt: str, user_prompt: str, response_model: type[T], temperature: float = 0.0) -> T:
        if response_model.__name__ == "TaskPlan":
            return response_model.model_validate(self.plan_dict)
        with self._lock:
            self.active_now += 1
            self.peak_concurrent = max(self.peak_concurrent, self.active_now)
        try:
            if self.delay > 0:
                time.sleep(self.delay)
            with self._lock:
                for sid, queue in self.actions.items():
                    if sid in user_prompt and queue:
                        return response_model.model_validate(queue.pop(0))
            raise AssertionError(f"No matching scripted action for prompt: {user_prompt[:120]}")
        finally:
            with self._lock:
                self.active_now -= 1


def test_phase2f_parallel_disjoint_tasks_execute_concurrently_and_conflicting_tasks_serialize(tmp_path: Path) -> None:
    ws = tmp_path / "ws_par"
    ws.mkdir()
    (ws / "sales.csv").write_text(SALES_CSV, encoding="utf-8")

    # s_a and s_b are disjoint (part_a.json vs part_b.json); s_c depends on both and writes monthly_revenue.json
    plan = {
        "plan_version": 1,
        "goal_summary": "Run parallel disjoint staging then aggregate revenue",
        "subtasks": [
            {
                "subtask_id": "s_a",
                "title": "Write part A",
                "description": "Write part_a.json",
                "acceptance_criteria": [{"check_type": "json_field_equals", "target_path": "part_a.json", "expected_value": {"field": "p", "value": "A"}}],
            },
            {
                "subtask_id": "s_b",
                "title": "Write part B",
                "description": "Write part_b.json",
                "acceptance_criteria": [{"check_type": "json_field_equals", "target_path": "part_b.json", "expected_value": {"field": "p", "value": "B"}}],
            },
            {
                "subtask_id": "s_c",
                "title": "Aggregate revenue",
                "description": "Compute monthly_revenue.json after s_a and s_b",
                "depends_on": ["s_a", "s_b"],
                "acceptance_criteria": [
                    {"check_type": "json_valid", "target_path": "monthly_revenue.json"},
                    {"check_type": "json_has_keys", "target_path": "monthly_revenue.json", "expected_value": ["total_revenue", "monthly_breakdown"]},
                ],
            },
        ],
    }
    actions = {
        "s_a": [
            {"action_type": "call_tool", "thought": "a", "tool_name": "write_json_file", "tool_arguments": {"path": "part_a.json", "data": {"p": "A"}}},
            {"action_type": "finish_subtask", "thought": "done", "output_summary": "A done"},
        ],
        "s_b": [
            {"action_type": "call_tool", "thought": "b", "tool_name": "write_json_file", "tool_arguments": {"path": "part_b.json", "data": {"p": "B"}}},
            {"action_type": "finish_subtask", "thought": "done", "output_summary": "B done"},
        ],
        "s_c": [
            {"action_type": "call_tool", "thought": "c", "tool_name": "aggregate_csv_by_month", "tool_arguments": {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"}},
            {"action_type": "finish_subtask", "thought": "done", "output_summary": "C done"},
        ],
    }

    llm = _ConcurrentScriptLLM(plan, actions, delay=0.08)
    reg = WorkspaceToolRegistry(ws)
    store = TaskStateStore(tmp_path / "task_state.json")
    logger = EventLogger(tmp_path / "events.jsonl", task_id="par_run")
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg),
        verifier=IndependentVerifier(ws),
        state_store=store,
        tool_registry=reg,
        logger=logger,
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        max_concurrency=2,
    )
    final = orch.run_task("par_run", "Run parallel disjoint subtasks")
    assert final.overall_status == TaskOverallStatus.COMPLETED
    assert llm.peak_concurrent == 2  # Genuinely ran concurrently!
    ev_types = [e.event_type for e in logger.read_events()]
    assert "parallel_batch_started" in ev_types
    assert "parallel_batch_completed" in ev_types

    # Conflicting subtasks sharing the SAME target_path MUST remain serialized (batch size == 1)
    conflict_state = store.get_snapshot()
    conflict_state.requirements["s_a"].status = RequirementStatus.PENDING
    conflict_state.requirements["s_b"].status = RequirementStatus.PENDING
    conflict_state.requirements["s_b"].acceptance_criteria = conflict_state.requirements["s_a"].acceptance_criteria
    batch = Orchestrator._ready_requirements_disjoint_batch(conflict_state, max_concurrency=2)
    assert len(batch) == 1


def test_phase2f_model_router_fallback_telemetry_and_budgets() -> None:
    class _DummyResp(BaseModel):
        ok: bool

    class _FailingClient:
        last_usage = None
        def generate_structured(self, **kwargs):
            raise LLMError("primary unavailable")

    class _HealthyClient:
        def __init__(self) -> None:
            self.last_usage = {"prompt_eval_count": 40, "eval_count": 20}
        def generate_structured(self, *, response_model, **kwargs):
            return response_model.model_validate({"ok": True})

    router = ModelRouter(
        clients={"fast_small": _FailingClient(), "qwen2.5:7b": _HealthyClient()},
        default_model="qwen2.5:7b",
        tier_preferences={RoutingTier.BASIC_CLASSIFICATION: ["fast_small", "qwen2.5:7b"]},
        max_llm_requests=3,
        max_total_tokens=100,
    )
    res = router.generate_structured(
        system_prompt="s",
        user_prompt="u",
        response_model=_DummyResp,
        tier=RoutingTier.BASIC_CLASSIFICATION,
    )
    assert res.ok is True
    hist = router.get_history()
    assert len(hist) == 2
    assert hist[0].succeeded is False and hist[0].selected_model == "fast_small"
    assert hist[1].succeeded is True and hist[1].fallback_used is True and hist[1].selected_model == "qwen2.5:7b"
    assert router.get_stats()["total_tokens"] == 60

    # Exceeding request budget stops cleanly
    router.generate_structured(system_prompt="s", user_prompt="u", response_model=_DummyResp, tier=RoutingTier.STANDARD_PLANNING)
    with pytest.raises(RuntimeBudgetExceeded):
        router.generate_structured(system_prompt="s", user_prompt="u", response_model=_DummyResp, tier=RoutingTier.STANDARD_PLANNING)


def test_phase2f_human_in_the_loop_approval_rejection_cancel_and_versioned_contract_revision(tmp_path: Path) -> None:
    ws = tmp_path / "ws_hitl"
    ws.mkdir()
    (ws / "sales.csv").write_text(SALES_CSV, encoding="utf-8")
    (ws / "sales_v2.csv").write_text("date,region,revenue\n2026-03-01,East,500.00\n", encoding="utf-8")

    plan = {
        "plan_version": 1,
        "goal_summary": "Aggregate sales",
        "subtasks": [
            {
                "subtask_id": "s1",
                "title": "Aggregate",
                "description": "Compute monthly_revenue.json",
                "acceptance_criteria": [
                    {"check_type": "json_valid", "target_path": "monthly_revenue.json"},
                    {"check_type": "json_has_keys", "target_path": "monthly_revenue.json", "expected_value": ["total_revenue", "monthly_breakdown"]},
                ],
            }
        ],
    }
    actions = {
        "s1": [
            {"action_type": "call_tool", "thought": "agg v2", "tool_name": "aggregate_csv_by_month", "tool_arguments": {"csv_path": "sales_v2.csv", "output_json_path": "monthly_revenue.json"}},
            {"action_type": "finish_subtask", "thought": "done", "output_summary": "aggregated v2"},
        ]
    }
    llm = _ConcurrentScriptLLM(plan, actions)
    reg = WorkspaceToolRegistry(ws)
    store = TaskStateStore(tmp_path / "task_state.json")
    logger = EventLogger(tmp_path / "events.jsonl", task_id="hitl_run")
    ver = IndependentVerifier(ws)
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg),
        verifier=ver,
        state_store=store,
        tool_registry=reg,
        logger=logger,
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
    )
    # Initialize task & apply plan directly to test HITL pause/revision/resume flow
    contract_v1 = ver.bind_contract(RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"))
    store.initialize_task("hitl_run", "Compute revenue", acceptance_contract=contract_v1, caller_role="orchestrator")
    store.apply_plan(Planner(llm).create_plan("Compute revenue"), caller_role="orchestrator")

    # 1. Request approval -> pauses cleanly in APPROVAL_REQUIRED
    inter = orch.request_human_intervention(
        kind=InterventionKind.CONTRACT_REVISION,
        subtask_id="s1",
        prompt="Switch source dataset from sales.csv to sales_v2.csv?",
        proposed_action="revise_contract",
    )
    assert store.get_snapshot().overall_status == TaskOverallStatus.APPROVAL_REQUIRED

    # 2. Human authorizes explicit versioned contract revision -> contract_version=2, resumes & completes!
    resumed = orch.submit_human_decision(
        HumanDecision(
            intervention_id=inter.intervention_id,
            decision="revise_contract",
            response_text="Approved switching to sales_v2.csv",
            actor="sanjeev",
        ),
        revised_spec=RevenueTaskSpec(source_csv="sales_v2.csv", output_json="monthly_revenue.json"),
        resume_immediately=True,
    )
    assert resumed.overall_status == TaskOverallStatus.COMPLETED
    assert resumed.contract_version == 2
    assert len(resumed.contract_revisions) == 1
    assert resumed.contract_revisions[0].previous_contract_sha256 == contract_v1.fingerprint()
    assert json.loads((ws / "monthly_revenue.json").read_text())["total_revenue"] == 500.0

    # 3. Separate task testing rejection & cancellation (denied action never executes!)
    store2 = TaskStateStore(tmp_path / "task_state_rej.json")
    orch2 = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg),
        verifier=ver,
        state_store=store2,
        tool_registry=reg,
        logger=EventLogger(tmp_path / "events_rej.jsonl", task_id="hitl_rej"),
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
    )
    store2.initialize_task("hitl_rej", "Risky step", acceptance_contract=contract_v1, caller_role="orchestrator")
    store2.apply_plan(Planner(llm).create_plan("Risky step"), caller_role="orchestrator")
    inter_rej = orch2.request_human_intervention(
        kind=InterventionKind.APPROVAL,
        subtask_id="s1",
        prompt="Approve external export?",
        proposed_action="export",
    )
    rej_state = orch2.submit_human_decision(
        HumanDecision(intervention_id=inter_rej.intervention_id, decision="reject", response_text="Denied"),
        resume_immediately=True,
    )
    assert rej_state.overall_status == TaskOverallStatus.BLOCKED
    assert rej_state.requirements["s1"].attempts == 0  # Denied operation NEVER executed!

    cancelled = orch2.cancel_task("User stopped task")
    assert cancelled.overall_status == TaskOverallStatus.CANCELLED
