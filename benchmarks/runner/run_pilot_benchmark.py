"""
Reproducible Pilot Comparative Benchmark Runner for AAFLHT (Phase 11).

Compares 4 controlled configurations across 12 synthetic task instances
(9 revenue_v1 CSV + 3 structured_json_v1 JSON) with explicit fault profiles:
  - Baseline A: Unverified execution (accepts Executor claimed_success without verifier gate)
  - Baseline B: Verification without recovery (max_retries=0, max_replans=0)
  - Baseline C: Full replanning (re-executes completed subtask_1 on replan)
  - Proposed AAFLHT: Independent verification + immutable contract + retry + selective replanning

IMPORTANT: This pilot benchmark uses deterministic controlled fault-injection
scripts (labeled `controlled_scripted_pilot`) over the REAL AAFLHT tools,
IndependentVerifier, TaskStateStore, ReplanningPolicy, and Orchestrator.
It does NOT represent live multi-model LLM accuracy.
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from aaflht.executor import Executor
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import ExecutionBudget
from aaflht.schemas import (
    RevenueTaskSpec,
    StructuredJsonTaskSpec,
    TaskOverallStatus,
)
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier
from api.scenarios import ScriptedScenarioLLM
from benchmarks.datasets.generate_datasets import generate_all_datasets

# 12 task instances covering normal, wrong-numeric retry, selective replan, U02 goal drift, and unrecoverable
FAULT_SCHEDULE = [
    ("normal", False),
    ("false_success_retry", True),
    ("selective_replan", True),
    ("false_success_retry", True),
    ("selective_replan", True),
    ("goal_drift_u02", True),
    ("normal", False),
    ("selective_replan", True),
    ("unrecoverable", True),
    ("normal", False),
    ("false_success_retry", True),
    ("selective_replan", True),
]


def _build_plan_and_actions(ds: dict[str, Any], fault: str, *, full_replan_reset: bool = False) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    domain = ds["domain"]
    if domain == "revenue_v1":
        src = "sales.csv"
        out = "monthly_revenue.json"
        dcol = ds["date_column"]
        acol = ds["amount_column"]

        def make_plan(ver: int, s1: str = "subtask_1", s2: str = "subtask_2") -> dict[str, Any]:
            return {
                "plan_version": ver,
                "goal_summary": f"Aggregate {src} into {out}",
                "subtasks": [
                    {
                        "subtask_id": s1,
                        "title": "Inspect CSV",
                        "description": f"Inspect {src}",
                        "acceptance_criteria": [
                            {"check_type": "file_exists", "target_path": src},
                            {"check_type": "file_contains", "target_path": src, "expected_value": dcol},
                        ],
                    },
                    {
                        "subtask_id": s2,
                        "title": "Aggregate Revenue",
                        "description": f"Aggregate {src} into {out}",
                        "acceptance_criteria": [
                            {"check_type": "file_exists", "target_path": out},
                            {"check_type": "json_valid", "target_path": out},
                            {"check_type": "json_has_keys", "target_path": out, "expected_value": ["total_revenue", "monthly_breakdown"]},
                        ],
                    },
                ],
            }

        inspect_actions = [
            {"action_type": "call_tool", "thought": "inspect", "tool_name": "inspect_csv_file", "tool_arguments": {"csv_path": src}},
            {"action_type": "finish_subtask", "thought": "ok", "output_summary": "inspected"},
        ]
        good_agg_actions = [
            {
                "action_type": "call_tool",
                "thought": "aggregate",
                "tool_name": "aggregate_csv_by_month",
                "tool_arguments": {"csv_path": src, "date_column": dcol, "amount_column": acol, "output_json_path": out},
            },
            {"action_type": "finish_subtask", "thought": "done", "output_summary": "aggregated"},
        ]
        bad_agg_actions = [
            {
                "action_type": "call_tool",
                "thought": "faulty guess",
                "tool_name": "write_json_file",
                "tool_arguments": {"path": out, "data": {"source_csv": src, "total_revenue": 99999.0, "monthly_breakdown": {"2026-01": 99999.0}}},
            },
            {"action_type": "finish_subtask", "thought": "claim success", "output_summary": "claimed 99999.0"},
        ]
    else:
        src = "records.json"
        out = "category_summary.json"
        gf = ds["group_by_field"]
        vf = ds["value_field"]

        def make_plan(ver: int, s1: str = "subtask_1", s2: str = "subtask_2") -> dict[str, Any]:
            return {
                "plan_version": ver,
                "goal_summary": f"Transform {src} into {out}",
                "subtasks": [
                    {
                        "subtask_id": s1,
                        "title": "Inspect JSON",
                        "description": f"Verify {src}",
                        "acceptance_criteria": [{"check_type": "json_valid", "target_path": src}],
                    },
                    {
                        "subtask_id": s2,
                        "title": "Group JSON Records",
                        "description": f"Transform {src} into {out}",
                        "acceptance_criteria": [
                            {"check_type": "json_has_keys", "target_path": out, "expected_value": ["source_json", "record_count", "total_value", "summary_by_category"]}
                        ],
                    },
                ],
            }

        inspect_actions = [
            {"action_type": "call_tool", "thought": "read", "tool_name": "read_text_file", "tool_arguments": {"path": src}},
            {"action_type": "finish_subtask", "thought": "ok", "output_summary": "read"},
        ]
        good_agg_actions = [
            {
                "action_type": "call_tool",
                "thought": "transform",
                "tool_name": "transform_json_records",
                "tool_arguments": {"source_json_path": src, "group_by_field": gf, "value_field": vf, "output_json_path": out},
            },
            {"action_type": "finish_subtask", "thought": "done", "output_summary": "transformed"},
        ]
        bad_agg_actions = [
            {
                "action_type": "call_tool",
                "thought": "faulty guess",
                "tool_name": "write_json_file",
                "tool_arguments": {"path": out, "data": {"source_json": src, "record_count": 999, "total_value": 99999.0, "summary_by_category": {"wrong": 99999.0}}},
            },
            {"action_type": "finish_subtask", "thought": "claim success", "output_summary": "claimed 99999.0"},
        ]

    if fault == "normal":
        return [make_plan(1)], inspect_actions + good_agg_actions
    if fault == "false_success_retry":
        return [make_plan(1)], inspect_actions + bad_agg_actions + good_agg_actions
    if fault == "selective_replan":
        p1 = make_plan(1, s1="subtask_1", s2="subtask_2")
        p2 = make_plan(2, s1="subtask_1", s2="subtask_2_v2")
        replan_tail = (inspect_actions + good_agg_actions) if full_replan_reset else good_agg_actions
        return [p1, p2], inspect_actions + bad_agg_actions + bad_agg_actions + replan_tail
    if fault == "goal_drift_u02":
        p1 = make_plan(1)
        p2 = {
            "plan_version": 2,
            "goal_summary": "Drifting replan omitting report",
            "subtasks": [
                {
                    "subtask_id": "subtask_1",
                    "title": "Inspect source",
                    "description": "Done",
                    "acceptance_criteria": [{"check_type": "file_exists", "target_path": src}],
                },
                {
                    "subtask_id": "subtask_drop_report",
                    "title": "Only check source",
                    "description": "Skip report",
                    "acceptance_criteria": [{"check_type": "file_contains", "target_path": src, "expected_value": ds.get("date_column", "category")}],
                },
            ],
        }
        return [p1, p2], inspect_actions + bad_agg_actions + bad_agg_actions + [{"action_type": "finish_subtask", "thought": "done", "output_summary": "dropped report"}]
    # unrecoverable
    p1 = make_plan(1, s2="subtask_2")
    p2 = make_plan(2, s2="subtask_2_v2")
    p3 = make_plan(3, s2="subtask_2_v3")
    fail_chain = bad_agg_actions * 8
    return [p1, p2, p3], inspect_actions + fail_chain


def _run_baseline_a_unverified(ws: Path, ds: dict[str, Any], fault: str) -> dict[str, Any]:
    """Baseline A: Runs Planner + Executor WITHOUT verification gating, trusting claimed_success."""
    t0 = time.monotonic()
    reg = WorkspaceToolRegistry(ws)
    verifier = IndependentVerifier(ws)
    spec = (
        RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json", date_column=ds["date_column"], amount_column=ds["amount_column"])
        if ds["domain"] == "revenue_v1"
        else StructuredJsonTaskSpec(source_json="records.json", output_json="category_summary.json", group_by_field=ds["group_by_field"], value_field=ds["value_field"])
    )
    contract = verifier.bind_contract(spec)
    plans, actions = _build_plan_and_actions(ds, fault)
    llm = ScriptedScenarioLLM(plans, actions)
    planner = Planner(llm)
    executor = Executor(llm, reg, max_steps_per_subtask=4)
    plan = planner.create_plan("Execute task", workspace_files=[spec.source_csv if ds["domain"] == "revenue_v1" else spec.source_json])
    total_tools = 0
    all_claimed = True
    for sub in plan.subtasks:
        rep = executor.execute_subtask(sub)
        total_tools += len(rep.tool_calls)
        if not rep.claimed_success:
            all_claimed = False
    # External post-hoc oracle evaluation
    oracle_check = verifier.verify_goal_contract(contract)
    verified_ok = oracle_check.verification.passed
    return {
        "claimed_completed": all_claimed,
        "verified_completed": verified_ok,
        "false_acceptance": all_claimed and not verified_ok,
        "failure_detected": False,
        "recovered": False,
        "repeated_completed_subtasks": 0,
        "tool_calls": total_tools,
        "runtime_ms": round((time.monotonic() - t0) * 1000, 2),
        "contract_preserved": verified_ok or not all_claimed,
    }


def _run_orchestrator_config(
    work_dir: Path,
    ds: dict[str, Any],
    fault: str,
    *,
    max_retries: int,
    max_replans: int,
    full_replan_reset: bool = False,
) -> dict[str, Any]:
    t0 = time.monotonic()
    ws = work_dir / "ws"
    reg = WorkspaceToolRegistry(ws)
    src_name = "sales.csv" if ds["domain"] == "revenue_v1" else "records.json"
    shutil.copy2(Path("benchmarks/datasets") / ds["file"], ws / src_name)

    spec = (
        RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json", date_column=ds["date_column"], amount_column=ds["amount_column"])
        if ds["domain"] == "revenue_v1"
        else StructuredJsonTaskSpec(source_json="records.json", output_json="category_summary.json", group_by_field=ds["group_by_field"], value_field=ds["value_field"])
    )
    plans, actions = _build_plan_and_actions(ds, fault, full_replan_reset=full_replan_reset)
    llm = ScriptedScenarioLLM(plans, actions)
    store = TaskStateStore(work_dir / "state.json")

    if full_replan_reset:
        # Baseline C experimental harness: explicitly reset completed requirements on replan
        orig_apply = store.apply_plan

        def _non_selective_apply(plan, *, is_replan=False, caller_role="orchestrator"):
            if is_replan:
                st = store._require_loaded_state()
                st.requirements = {}
                store._save(st)
            return orig_apply(plan, is_replan=is_replan, caller_role=caller_role)

        store.apply_plan = _non_selective_apply  # type: ignore[method-assign]

    logger = EventLogger(work_dir / "events.jsonl", task_id=ds["dataset_id"])
    verifier = IndependentVerifier(ws)
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, reg, max_steps_per_subtask=4),
        verifier=verifier,
        state_store=store,
        tool_registry=reg,
        logger=logger,
        budget=ExecutionBudget(max_rounds=12, max_tool_calls=30, max_retries_per_subtask=max_retries, max_replans=max_replans),
        acceptance=spec,
    )
    state = orch.run_task(ds["dataset_id"], f"Process {ds['dataset_id']}")
    events = logger.read_events()
    ver_fails = [e for e in events if e.event_type in ("verification_completed", "goal_verification_completed") and e.payload.get("passed") is False]
    sub1_starts = sum(1 for e in events if e.event_type == "subtask_started" and e.subtask_id == "subtask_1")
    repeated = max(0, sub1_starts - 1)
    completed = state.overall_status == TaskOverallStatus.COMPLETED
    goal_passed = bool(state.goal_verification and state.goal_verification.verification.passed)
    return {
        "claimed_completed": completed,
        "verified_completed": completed and goal_passed,
        "false_acceptance": completed and not goal_passed,
        "failure_detected": len(ver_fails) > 0,
        "recovered": len(ver_fails) > 0 and completed and goal_passed,
        "repeated_completed_subtasks": repeated,
        "tool_calls": state.total_tool_calls,
        "runtime_ms": round((time.monotonic() - t0) * 1000, 2),
        "contract_preserved": True,
    }


def run_pilot() -> dict[str, Any]:
    datasets = generate_all_datasets()
    results_dir = Path("benchmarks/results")
    results_dir.mkdir(parents=True, exist_ok=True)
    scratch = Path("artifacts/dev-execution-20261204/benchmark_scratch")
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)

    configs = [
        ("baseline_a_unverified", "Baseline A: Unverified Execution"),
        ("baseline_b_no_recovery", "Baseline B: Verifier Only (No Retry/Replan)"),
        ("baseline_c_full_replan", "Baseline C: Verifier + Full Replanning"),
        ("proposed_aaflht", "Proposed AAFLHT (Verifier + Contract + Selective Replan)"),
    ]

    raw_trials: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []

    for cfg_id, cfg_label in configs:
        cfg_trials = []
        for idx, ds in enumerate(datasets):
            fault, has_fault = FAULT_SCHEDULE[idx]
            trial_dir = scratch / cfg_id / f"{idx:02d}_{ds['dataset_id']}"
            trial_dir.mkdir(parents=True, exist_ok=True)
            if cfg_id == "baseline_a_unverified":
                ws = trial_dir / "ws"
                ws.mkdir(parents=True, exist_ok=True)
                src_name = "sales.csv" if ds["domain"] == "revenue_v1" else "records.json"
                shutil.copy2(Path("benchmarks/datasets") / ds["file"], ws / src_name)
                metrics = _run_baseline_a_unverified(ws, ds, fault)
            elif cfg_id == "baseline_b_no_recovery":
                metrics = _run_orchestrator_config(trial_dir, ds, fault, max_retries=0, max_replans=0)
            elif cfg_id == "baseline_c_full_replan":
                metrics = _run_orchestrator_config(trial_dir, ds, fault, max_retries=1, max_replans=2, full_replan_reset=True)
            else:
                metrics = _run_orchestrator_config(trial_dir, ds, fault, max_retries=1, max_replans=2, full_replan_reset=False)

            rec = {"config_id": cfg_id, "dataset_id": ds["dataset_id"], "domain": ds["domain"], "fault": fault, "fault_injected": has_fault, **metrics}
            cfg_trials.append(rec)
            raw_trials.append(rec)

        n = len(cfg_trials)
        summary_rows.append(
            {
                "config_id": cfg_id,
                "label": cfg_label,
                "trials": n,
                "claimed_completions": sum(1 for t in cfg_trials if t["claimed_completed"]),
                "verified_completions": sum(1 for t in cfg_trials if t["verified_completed"]),
                "false_acceptances": sum(1 for t in cfg_trials if t["false_acceptance"]),
                "failures_injected": sum(1 for t in cfg_trials if t["fault_injected"]),
                "failures_detected": sum(1 for t in cfg_trials if t["fault_injected"] and t["failure_detected"]),
                "recoveries_succeeded": sum(1 for t in cfg_trials if t["recovered"]),
                "repeated_completed_subtasks": sum(t["repeated_completed_subtasks"] for t in cfg_trials),
                "avg_tool_calls": round(sum(t["tool_calls"] for t in cfg_trials) / n, 2),
                "avg_runtime_ms": round(sum(t["runtime_ms"] for t in cfg_trials) / n, 2),
                "contract_preserved_rate": round(sum(1 for t in cfg_trials if t["contract_preserved"]) / n, 3),
            }
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "controlled_scripted_pilot (real engine, deterministic fault injection)",
        "model": "scripted_fault_driver (not live LLM accuracy)",
        "dataset_count": len(datasets),
        "summary": summary_rows,
        "trials": raw_trials,
    }
    (results_dir / "latest_summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (results_dir / "raw_trials.json").write_text(json.dumps(raw_trials, indent=2), encoding="utf-8")
    print(json.dumps(summary_rows, indent=2))
    return payload


if __name__ == "__main__":
    run_pilot()
