"""
AAFLHT Live Demonstration Runner (`demo_run.py`)
================================================
Project: AI Agents for Long Horizon Tasks (CAIML_Nimrita_Koul_3_PS_212)
Student: Sanjeev Kumar (SRN: R23EA106) | REVA University

What this script demonstrates:
------------------------------
1. Preflight check of local Ollama (`http://localhost:11434`, model `qwen2.5:7b`).
2. DEMO 1 (Live Ollama `qwen2.5:7b` End-to-End Run):
   - Natural-language goal -> `Planner` decomposes into validated subtasks (`PLAN`)
   - `Executor` runs allowlisted tools in a fresh context (`EXECUTE`) -> recorded as `UNTRUSTED`
   - `IndependentVerifier` runs read-only checks + exact `Decimal` cross-check (`VERIFY`)
   - `TaskStateStore` persists verified state, SHA-256 artifact digest, and JSONL logs (`REMEMBER`)
3. DEMO 2 (Zero-Trust Verification Failure & Automatic Retry Recovery):
   - Attempt 1 claims `claimed_success=True` but writes wrong revenue (`99999.0` vs `18250.75`)
   - `IndependentVerifier` rejects the bad output -> requirement stays `UNTRUSTED`
   - `ReplanningPolicy` triggers `RETRY_SUBTASK` with verifier feedback -> Attempt 2 recovers!

Usage:
------
    $env:PYTHONPATH="src;."
    python demo_run.py
    python demo_run.py --offline  # scripted rehearsal without Ollama
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from aaflht.executor import Executor
from aaflht.llm_client import DEFAULT_OLLAMA_MODEL, OllamaClient
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.schemas import TaskOverallStatus, TaskPlan, TaskState, RevenueTaskSpec
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier

T = TypeVar("T", bound=BaseModel)

DEMO_SALES_CSV = """date,region,revenue
2026-01-10,North,3000.00
2026-01-22,South,2000.50
2026-02-05,East,4500.25
2026-02-19,West,2999.25
2026-03-12,North,5750.75
"""


def _banner(title: str) -> None:
    line = "=" * 78
    print(f"\n{line}\n  {title}\n{line}")


def _independent_csv_oracle(csv_path: Path) -> dict[str, Any]:
    """Compute exact ground-truth totals using Python's Decimal module."""
    monthly: dict[str, Decimal] = {}
    row_count = 0
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            ym = row["date"].strip()[:7]
            monthly[ym] = monthly.get(ym, Decimal("0")) + Decimal(row["revenue"].strip())
            row_count += 1
    total = sum(monthly.values(), Decimal("0"))
    return {
        "row_count": row_count,
        "total_revenue": str(total),
        "monthly_breakdown": {k: str(v) for k, v in sorted(monthly.items())},
    }


class FaultInjectingRetryLLM:
    """
    Demonstrates controlled verification failure on Attempt 1 (writing wrong numbers
    while claiming success) followed by recovery on Attempt 2 after receiving
    IndependentVerifier feedback.
    """

    def __init__(self) -> None:
        self.executor_step = 0

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        if response_model is TaskPlan:
            return response_model.model_validate(
                {
                    "plan_version": 1,
                    "goal_summary": "Calculate monthly revenue from sales.csv into monthly_revenue.json.",
                    "reasoning": "Single-subtask demonstration of verification failure and retry recovery.",
                    "subtasks": [
                        {
                            "subtask_id": "subtask_1",
                            "title": "Write monthly revenue report",
                            "description": "Compute monthly and total revenue from sales.csv into monthly_revenue.json.",
                            "acceptance_criteria": [
                                {
                                    "check_type": "file_exists",
                                    "target_path": "monthly_revenue.json",
                                    "expected_value": None,
                                    "description": "monthly_revenue.json must exist",
                                },
                                {
                                    "check_type": "json_valid",
                                    "target_path": "monthly_revenue.json",
                                    "expected_value": None,
                                    "description": "monthly_revenue.json must be valid JSON",
                                },
                                {
                                    "check_type": "json_has_keys",
                                    "target_path": "monthly_revenue.json",
                                    "expected_value": ["total_revenue", "monthly_breakdown"],
                                    "description": "Report must contain accurate total_revenue and monthly_breakdown",
                                },
                            ],
                        }
                    ],
                }
            )

        self.executor_step += 1
        # Attempt 1, Step 1: Executor writes fabricated numbers (99999.0 instead of 18250.75)
        if self.executor_step == 1:
            return response_model.model_validate(
                {
                    "action_type": "call_tool",
                    "thought": "Attempt 1: Write a guessed revenue report without aggregating the CSV.",
                    "tool_name": "write_json_file",
                    "tool_arguments": {
                        "path": "monthly_revenue.json",
                        "data": {
                            "source_csv": "sales.csv",
                            "total_revenue": 99999.0,
                            "monthly_breakdown": {"2026-01": 99999.0},
                        },
                    },
                }
            )
        # Attempt 1, Step 2: Executor claims success (`claimed_success=True`)!
        if self.executor_step == 2:
            return response_model.model_validate(
                {
                    "action_type": "finish_subtask",
                    "thought": "Claim completion even though the numbers were guessed.",
                    "output_summary": "Wrote monthly_revenue.json (claimed success with wrong total=99999.0).",
                    "produced_artifacts": ["monthly_revenue.json"],
                }
            )
        # Attempt 2, Step 1 (after retry triggered by Verifier failure): Use deterministic tool
        if self.executor_step == 3:
            return response_model.model_validate(
                {
                    "action_type": "call_tool",
                    "thought": "Verifier rejected Attempt 1; now call aggregate_csv_by_month on sales.csv.",
                    "tool_name": "aggregate_csv_by_month",
                    "tool_arguments": {
                        "csv_path": "sales.csv",
                        "date_column": "date",
                        "amount_column": "revenue",
                        "output_json_path": "monthly_revenue.json",
                    },
                }
            )
        # Attempt 2, Step 2: Finish subtask
        return response_model.model_validate(
            {
                "action_type": "finish_subtask",
                "thought": "Deterministic aggregation completed.",
                "output_summary": "Re-computed exact revenue totals from sales.csv into monthly_revenue.json.",
                "produced_artifacts": ["monthly_revenue.json"],
            }
        )


def _validate_demo(state: TaskState, workspace: Path) -> None:
    """Fail the demonstration unless persisted evidence and actual output agree."""
    if state.overall_status != TaskOverallStatus.COMPLETED:
        raise RuntimeError(f"Demo ended with status {state.overall_status.value}; inspect task_state.json and events.jsonl.")
    if state.acceptance_contract is None or state.goal_verification is None or not state.goal_verification.verification.passed:
        raise RuntimeError("Demo has no passing original task-contract evidence.")
    report_path = workspace / "monthly_revenue.json"
    report = json.loads(report_path.read_text(encoding="utf-8"), parse_float=Decimal)
    expected = _independent_csv_oracle(workspace / "sales.csv")
    if Decimal(str(report.get("total_revenue"))) != Decimal(str(expected["total_revenue"])):
        raise RuntimeError("Demo report total does not match the independent oracle.")
    monthly = report.get("monthly_breakdown", {})
    if {k: Decimal(str(v)) for k, v in monthly.items()} != {
        k: Decimal(str(v)) for k, v in expected["monthly_breakdown"].items()
    }:
        raise RuntimeError("Demo monthly breakdown does not match the independent oracle.")
    artifact = state.artifacts.get("monthly_revenue.json")
    digest = hashlib.sha256(report_path.read_bytes()).hexdigest()
    if artifact is None or not artifact.verified or artifact.sha256_hash != digest:
        raise RuntimeError("Demo artifact is missing verified evidence or its saved digest does not match.")
    print("  Demo validation: PASS (completed state, oracle totals, verified artifact digest)")
    print(f"  Goal contract: PASS ({state.goal_verification.contract_sha256})")


def run_live_demo(base_run_dir: Path, *, offline: bool = False) -> None:
    # Reserve the run directory before any seeding or state writes.
    base_run_dir.mkdir(parents=True, exist_ok=False)
    if offline:
        _banner("OFFLINE REHEARSAL: Scripted decisions; no live model inference")
        client = FaultInjectingRetryLLM()
        # Start directly with deterministic aggregation for the success scenario.
        client.executor_step = 2
    else:
        _banner("STEP 0: Local Ollama Health & Model Preflight Check")
        client = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
        health = client.check_health(require_model=True)
        print(json.dumps(health, indent=2))

    # -------------------------------------------------------------------------
    # DEMO 1: Live End-to-End Run with Local Ollama qwen2.5:7b
    # -------------------------------------------------------------------------
    _banner("DEMO 1: Scripted Success (Offline)" if offline else "DEMO 1: Live End-to-End Orchestration (Ollama qwen2.5:7b)")
    demo1_dir = base_run_dir / ("demo1_offline_success" if offline else "demo1_live_success")
    ws1 = demo1_dir / "workspace"
    registry1 = WorkspaceToolRegistry(ws1)
    registry1.execute_tool("write_text_file", {"path": "sales.csv", "content": DEMO_SALES_CSV})

    oracle = _independent_csv_oracle(ws1 / "sales.csv")
    print("Input 'sales.csv' created in sandboxed workspace.")
    print(f"Independent Decimal Oracle Ground Truth: {json.dumps(oracle)}")

    store1 = TaskStateStore(demo1_dir / "task_state.json")
    task1_id = "demo1_offline_sales" if offline else "demo1_live_sales"
    logger1 = EventLogger(demo1_dir / "events.jsonl", task_id=task1_id)
    verifier1 = IndependentVerifier(ws1)

    orchestrator1 = Orchestrator(
        planner=Planner(client),
        executor=Executor(client, registry1, max_steps_per_subtask=4),
        verifier=verifier1,
        state_store=store1,
        tool_registry=registry1,
        logger=logger1,
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
    )

    goal = (
        "Read the provided sales.csv file in the workspace, calculate total and monthly "
        "revenue using aggregate_csv_by_month, and write the JSON report to monthly_revenue.json "
        "containing the keys 'total_revenue' and 'monthly_breakdown'."
    )
    print(f"\nUser Goal:\n  {goal}\n\nRunning PLAN -> EXECUTE -> VERIFY -> REMEMBER loop...")
    final_state1 = orchestrator1.run_task(task1_id, goal)
    _validate_demo(final_state1, ws1)

    print(f"\n[DEMO 1 RESULT]")
    print(f"  Overall Task Status : {final_state1.overall_status.value.upper()}")
    print(f"  Plan Version        : {final_state1.plan_version}")
    print(f"  Total Rounds        : {final_state1.total_rounds}")
    print(f"  Agent Tool Calls    : {final_state1.total_tool_calls}")
    print(f"  Replans Triggered   : {final_state1.replan_count}")
    print(f"  Trusted Facts       : {json.dumps(final_state1.verified_facts)}")

    print("\n  Subtask Verification Breakdown:")
    for req_id, req in final_state1.requirements.items():
        ev_summary = req.verification_evidence.summary if req.verification_evidence else "None"
        print(f"    - {req_id} ({req.title}): status={req.status.value}, attempts={req.attempts}")
        print(f"      Verifier Evidence: {ev_summary}")

    report_path1 = ws1 / "monthly_revenue.json"
    report_json1 = json.loads(report_path1.read_text(encoding="utf-8"))
    print("\n  Generated Artifact ('monthly_revenue.json'):")
    print("  " + json.dumps(report_json1, indent=2).replace("\n", "\n  "))

    artifact_rec = final_state1.artifacts.get("monthly_revenue.json")
    if artifact_rec:
        print(f"\n  Persisted Artifact Record in task_state.json:")
        print(f"    verified={artifact_rec.verified}, sha256_hash={artifact_rec.sha256_hash}")

    print("\n  Logged Event Sequence ('events.jsonl'):")
    for idx, ev in enumerate(logger1.read_events(), start=1):
        sub = f" [{ev.subtask_id}]" if ev.subtask_id else ""
        print(f"    {idx:02d}. {ev.event_type}{sub}")

    # -------------------------------------------------------------------------
    # DEMO 2: Controlled Failure, Zero-Trust Rejection & Retry Recovery
    # -------------------------------------------------------------------------
    _banner("DEMO 2: Controlled Failure (Wrong Numbers Claimed) -> Verifier Rejects -> Retry Recovers")
    demo2_dir = base_run_dir / "demo2_controlled_recovery"
    ws2 = demo2_dir / "workspace"
    registry2 = WorkspaceToolRegistry(ws2)
    registry2.execute_tool("write_text_file", {"path": "sales.csv", "content": DEMO_SALES_CSV})

    store2 = TaskStateStore(demo2_dir / "task_state.json")
    logger2 = EventLogger(demo2_dir / "events.jsonl", task_id="demo2_retry_recovery")
    verifier2 = IndependentVerifier(ws2)
    fault_llm = FaultInjectingRetryLLM()

    orchestrator2 = Orchestrator(
        planner=Planner(fault_llm),
        executor=Executor(fault_llm, registry2, max_steps_per_subtask=4),
        verifier=verifier2,
        state_store=store2,
        tool_registry=registry2,
        logger=logger2,
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
    )

    final_state2 = orchestrator2.run_task("demo2_retry_recovery", goal)
    _validate_demo(final_state2, ws2)
    verification_results = [
        ev.payload.get("passed") for ev in logger2.read_events()
        if ev.event_type == "verification_completed"
    ]
    if verification_results != [False, True] or final_state2.requirements["subtask_1"].attempts != 2:
        raise RuntimeError("Recovery demo did not demonstrate rejection followed by verified retry.")
    print(f"  Overall Task Status : {final_state2.overall_status.value.upper()}")
    print(f"  Subtask Attempts    : {final_state2.requirements['subtask_1'].attempts} (Attempt 1 rejected, Attempt 2 verified)")
    print("\n  Event Trace Showing Rejection & Recovery:")
    for idx, ev in enumerate(logger2.read_events(), start=1):
        detail = ""
        if ev.event_type == "execution_reported":
            detail = f" -> claimed_success={ev.payload.get('claimed_success')}, recorded_status={ev.payload.get('recorded_status')}"
        elif ev.event_type == "verification_completed":
            detail = f" -> passed={ev.payload.get('passed')}, status={ev.payload.get('resulting_status')} | {ev.payload.get('summary')}"
        elif ev.event_type == "policy_decision":
            detail = f" -> action={ev.payload.get('action')}"
        print(f"    {idx:02d}. {ev.event_type}{detail}")

    print(f"\nAll demo artifacts saved under: {base_run_dir.resolve()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run AAFLHT success and verification/retry demonstrations.")
    parser.add_argument("--offline", action="store_true", help="Rehearse both scenarios with scripted decisions; no Ollama required.")
    args = parser.parse_args()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_folder = Path("workspace") / "demo_runs" / f"run_{timestamp}"
    try:
        run_live_demo(run_folder, offline=args.offline)
    except Exception as exc:
        print(f"\nDEMO FAILED: {exc}\nRun artifacts (if created): {run_folder.resolve()}", file=sys.stderr)
        sys.exit(1)

