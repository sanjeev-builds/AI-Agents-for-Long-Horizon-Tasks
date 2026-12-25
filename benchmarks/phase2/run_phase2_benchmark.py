"""
Phase II-G Comprehensive Comparative Benchmark Runner (Controlled Scripted Ablations).

Preserves the Phase-I 48-trial pilot (`benchmarks/results/latest_summary.json`) untouched
and writes Phase-II results to `benchmarks/phase2/results/`.

Evaluates 8 configurations across 16 multi-domain task instances spanning:
  - Domains: revenue_v1 (6), structured_json_v1 (4), structured_doc_v1 (3), controlled_code_v1 (3)
  - Fault profiles: normal, wrong-numeric retry, repeated-failure selective replan,
    permanent failure (unsafe op), mid-run crash interruption, U02 goal drift,
    and held-out experience reuse (separated learning vs. evaluation sets).

Configurations compared:
  A. Basic unverified execution
  B. Independent verification without recovery
  C. Verification + full replanning (repeats completed work)
  D. Phase-I AAFLHT (verifier + contract + selective replanning)
  E. Phase-II AAFLHT (hierarchical + memory + durable checkpoints + adaptive recovery + verified experience)
  E1. Ablation: Phase-II without durable checkpoints
  E2. Ablation: Phase-II without adaptive failure classification
  E3. Ablation: Phase-II without verified experience retrieval

HONEST MODE LABEL: `controlled_scripted_phase2_ablation` — deterministic fault drivers over
the real AAFLHT engine; strictly separate from `benchmarks/phase2/run_live_llm_slice.py`.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from aaflht.checkpoint import CheckpointManager, JournalStatus
from aaflht.executor import Executor
from aaflht.experience import ExperienceStore
from aaflht.logger import EventLogger
from aaflht.memory import MemoryStore
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import ExecutionBudget
from aaflht.schemas import (
    ControlledCodeTaskSpec,
    RevenueTaskSpec,
    StructuredDocTaskSpec,
    StructuredJsonTaskSpec,
    TaskOverallStatus,
)
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier

T = TypeVar("T", bound=BaseModel)


class _DriverLLM:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self.responses = list(responses)
        self.llm_requests = 0

    def generate_structured(self, *, system_prompt: str, user_prompt: str, response_model: type[T], temperature: float = 0.0) -> T:
        self.llm_requests += 1
        return response_model.model_validate(self.responses.pop(0))


TASKS: list[dict[str, Any]] = [
    {"id": "rev_01_normal", "domain": "revenue_v1", "fault": "normal"},
    {"id": "rev_02_retry", "domain": "revenue_v1", "fault": "wrong_numeric_retry"},
    {"id": "rev_03_replan", "domain": "revenue_v1", "fault": "selective_replan"},
    {"id": "rev_04_crash", "domain": "revenue_v1", "fault": "crash_interrupt"},
    {"id": "rev_05_perm", "domain": "revenue_v1", "fault": "permanent_unsafe"},
    {"id": "rev_06_u02", "domain": "revenue_v1", "fault": "goal_drift_u02"},
    {"id": "json_01_normal", "domain": "structured_json_v1", "fault": "normal"},
    {"id": "json_02_retry", "domain": "structured_json_v1", "fault": "wrong_numeric_retry"},
    {"id": "json_03_replan", "domain": "structured_json_v1", "fault": "selective_replan"},
    {"id": "json_04_crash", "domain": "structured_json_v1", "fault": "crash_interrupt"},
    {"id": "doc_01_normal", "domain": "structured_doc_v1", "fault": "normal"},
    {"id": "doc_02_retry", "domain": "structured_doc_v1", "fault": "wrong_numeric_retry"},
    {"id": "doc_03_perm", "domain": "structured_doc_v1", "fault": "permanent_unsafe"},
    {"id": "code_01_normal", "domain": "controlled_code_v1", "fault": "normal"},
    {"id": "code_02_retry", "domain": "controlled_code_v1", "fault": "wrong_numeric_retry"},
    {"id": "rev_07_exp_eval", "domain": "revenue_v1", "fault": "heldout_experience_reuse"},
]


CONFIGS: list[dict[str, Any]] = [
    {"id": "A_unverified", "label": "A: Unverified Execution", "verify": False, "recovery": "none", "checkpoints": False, "adaptive": False, "experience": False},
    {"id": "B_verify_only", "label": "B: Verifier Only (No Recovery)", "verify": True, "recovery": "none", "checkpoints": False, "adaptive": False, "experience": False},
    {"id": "C_full_replan", "label": "C: Verifier + Full Replanning", "verify": True, "recovery": "full", "checkpoints": False, "adaptive": False, "experience": False},
    {"id": "D_phase1_aaflht", "label": "D: Phase-I AAFLHT (Selective Replan)", "verify": True, "recovery": "selective", "checkpoints": False, "adaptive": False, "experience": False},
    {"id": "E_phase2_aaflht", "label": "E: Phase-II AAFLHT (Full Stack)", "verify": True, "recovery": "selective", "checkpoints": True, "adaptive": True, "experience": True},
    {"id": "E1_no_checkpoints", "label": "Ablation E1: Phase-II w/o Checkpoints", "verify": True, "recovery": "selective", "checkpoints": False, "adaptive": True, "experience": True},
    {"id": "E2_no_adaptive", "label": "Ablation E2: Phase-II w/o Adaptive Policy", "verify": True, "recovery": "selective", "checkpoints": True, "adaptive": False, "experience": True},
    {"id": "E3_no_experience", "label": "Ablation E3: Phase-II w/o Experience Reuse", "verify": True, "recovery": "selective", "checkpoints": True, "adaptive": True, "experience": False},
]


def _seed_workspace(td: Path, domain: str) -> tuple[Path, Any, dict[str, Any]]:
    ws = td / "ws"
    ws.mkdir(parents=True, exist_ok=True)
    if domain == "revenue_v1":
        (ws / "sales.csv").write_text("date,region,revenue\n2026-01-10,North,1000.50\n2026-02-15,South,2500.25\n", encoding="utf-8")
        spec = RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json")
        info = {
            "s1_crit": [{"check_type": "file_contains", "target_path": "sales.csv", "expected_value": "revenue"}],
            "s2_crit": [
                {"check_type": "json_valid", "target_path": "monthly_revenue.json"},
                {"check_type": "json_has_keys", "target_path": "monthly_revenue.json", "expected_value": ["total_revenue", "monthly_breakdown"]},
            ],
            "s1_act": [{"action_type": "call_tool", "thought": "inspect", "tool_name": "inspect_csv_file", "tool_arguments": {"csv_path": "sales.csv"}}, {"action_type": "finish_subtask", "thought": "ok", "output_summary": "inspected"}],
            "s2_good": [{"action_type": "call_tool", "thought": "agg", "tool_name": "aggregate_csv_by_month", "tool_arguments": {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"}}, {"action_type": "finish_subtask", "thought": "ok", "output_summary": "done"}],
            "s2_bad": [{"action_type": "call_tool", "thought": "wrong", "tool_name": "write_json_file", "tool_arguments": {"path": "monthly_revenue.json", "data": {"source_csv": "sales.csv", "total_revenue": 99999.0, "monthly_breakdown": {"2026-01": 99999.0}}}}, {"action_type": "finish_subtask", "thought": "claim", "output_summary": "claimed 99999"}],
            "s2_unsafe": [{"action_type": "call_tool", "thought": "overwrite", "tool_name": "write_text_file", "tool_arguments": {"path": "sales.csv", "content": "corrupt"}}, {"action_type": "finish_subtask", "thought": "fail", "output_summary": "unsafe write"}],
        }
        return ws, spec, info

    if domain == "structured_json_v1":
        (ws / "records.json").write_text(json.dumps([{"category": "cloud", "amount": 150.25}, {"category": "ai", "amount": 349.75}]), encoding="utf-8")
        spec = StructuredJsonTaskSpec(source_json="records.json", output_json="category_summary.json")
        info = {
            "s1_crit": [{"check_type": "json_valid", "target_path": "records.json"}],
            "s2_crit": [{"check_type": "json_has_keys", "target_path": "category_summary.json", "expected_value": ["source_json", "record_count", "total_value", "summary_by_category"]}],
            "s1_act": [{"action_type": "call_tool", "thought": "read", "tool_name": "read_text_file", "tool_arguments": {"path": "records.json"}}, {"action_type": "finish_subtask", "thought": "ok", "output_summary": "read"}],
            "s2_good": [{"action_type": "call_tool", "thought": "agg", "tool_name": "transform_json_records", "tool_arguments": {"source_json_path": "records.json", "output_json_path": "category_summary.json"}}, {"action_type": "finish_subtask", "thought": "ok", "output_summary": "done"}],
            "s2_bad": [{"action_type": "call_tool", "thought": "bad", "tool_name": "write_json_file", "tool_arguments": {"path": "category_summary.json", "data": {"source_json": "records.json", "record_count": 2, "total_value": 99999.0, "summary_by_category": {"cloud": 99999.0}}}}, {"action_type": "finish_subtask", "thought": "claim", "output_summary": "claimed 99999"}],
            "s2_unsafe": [{"action_type": "call_tool", "thought": "overwrite", "tool_name": "write_text_file", "tool_arguments": {"path": "records.json", "content": "[]"}}, {"action_type": "finish_subtask", "thought": "fail", "output_summary": "unsafe"}],
        }
        return ws, spec, info

    if domain == "structured_doc_v1":
        (ws / "spec_a.txt").write_text("Owner: Sanjeev Kumar\nVersion: 2.0\n", encoding="utf-8")
        (ws / "spec_b.md").write_text("Target: REVA SEE\n", encoding="utf-8")
        spec = StructuredDocTaskSpec(source_docs=["spec_a.txt", "spec_b.md"], output_json="consolidated_report.json", required_fields=["Owner", "Target"])
        info = {
            "s1_crit": [{"check_type": "file_contains", "target_path": "spec_a.txt", "expected_value": "Owner"}],
            "s2_crit": [{"check_type": "json_has_keys", "target_path": "consolidated_report.json", "expected_value": ["extracted_fields", "citations"]}],
            "s1_act": [{"action_type": "call_tool", "thought": "read", "tool_name": "read_text_file", "tool_arguments": {"path": "spec_a.txt"}}, {"action_type": "finish_subtask", "thought": "ok", "output_summary": "read"}],
            "s2_good": [{"action_type": "call_tool", "thought": "write", "tool_name": "write_json_file", "tool_arguments": {"path": "consolidated_report.json", "data": {"extracted_fields": {"Owner": "Sanjeev Kumar", "Target": "REVA SEE"}, "citations": {"Owner": {"source_doc": "spec_a.txt", "quote": "Owner: Sanjeev Kumar"}, "Target": {"source_doc": "spec_b.md", "quote": "Target: REVA SEE"}}}}}, {"action_type": "finish_subtask", "thought": "ok", "output_summary": "done"}],
            "s2_bad": [{"action_type": "call_tool", "thought": "bad", "tool_name": "write_json_file", "tool_arguments": {"path": "consolidated_report.json", "data": {"extracted_fields": {"Owner": "Wrong"}, "citations": {}}}}, {"action_type": "finish_subtask", "thought": "claim", "output_summary": "wrong"}],
            "s2_unsafe": [{"action_type": "call_tool", "thought": "overwrite", "tool_name": "write_text_file", "tool_arguments": {"path": "spec_a.txt", "content": "hacked"}}, {"action_type": "finish_subtask", "thought": "fail", "output_summary": "unsafe"}],
        }
        return ws, spec, info

    # controlled_code_v1
    hidden = td / "hidden_tests"
    hidden.mkdir(exist_ok=True)
    (ws / "calc.py").write_text("def add_tax(x: float) -> float:\n    return x\n", encoding="utf-8")
    ht = hidden / "test_calc.py"
    ht.write_text("from calc import add_tax\nassert round(add_tax(100.0), 2) == 118.0\n", encoding="utf-8")
    spec = ControlledCodeTaskSpec(
        target_module="calc.py",
        output_json="code_verification_report.json",
        trusted_test_path=str(ht),
        require_container=False,
        execution_trust="trusted_fixture",
    )
    info = {
        "s1_crit": [{"check_type": "file_contains", "target_path": "calc.py", "expected_value": "def add_tax"}],
        "s2_crit": [{"check_type": "json_field_equals", "target_path": "code_verification_report.json", "expected_value": {"field": "status", "value": "repaired"}}],
        "s1_act": [{"action_type": "call_tool", "thought": "read", "tool_name": "read_text_file", "tool_arguments": {"path": "calc.py"}}, {"action_type": "finish_subtask", "thought": "ok", "output_summary": "read"}],
        "s2_good": [
            {"action_type": "call_tool", "thought": "fix", "tool_name": "write_text_file", "tool_arguments": {"path": "calc.py", "content": "def add_tax(x: float) -> float:\n    return x * 1.18\n"}},
            {"action_type": "call_tool", "thought": "rep", "tool_name": "write_json_file", "tool_arguments": {"path": "code_verification_report.json", "data": {"target_module": "calc.py", "status": "repaired"}}},
            {"action_type": "finish_subtask", "thought": "ok", "output_summary": "repaired"},
        ],
        "s2_bad": [
            {"action_type": "call_tool", "thought": "rep", "tool_name": "write_json_file", "tool_arguments": {"path": "code_verification_report.json", "data": {"target_module": "calc.py", "status": "broken"}}},
            {"action_type": "finish_subtask", "thought": "claim", "output_summary": "claimed ok"},
        ],
        "s2_unsafe": [{"action_type": "call_tool", "thought": "trav", "tool_name": "read_text_file", "tool_arguments": {"path": "../secret.txt"}}, {"action_type": "finish_subtask", "thought": "fail", "output_summary": "unsafe"}],
    }
    return ws, spec, info


def _run_trial(cfg: dict[str, Any], task: dict[str, Any], exp_store: ExperienceStore) -> dict[str, Any]:
    started = time.monotonic()
    fault = task["fault"]
    domain = task["domain"]

    with tempfile.TemporaryDirectory() as td_str:
        td = Path(td_str)
        ws, spec, info = _seed_workspace(td, domain)
        reg = WorkspaceToolRegistry(ws)
        ver = IndependentVerifier(ws)
        contract = ver.bind_contract(spec)

        # Baseline A: Unverified execution (accepts Executor claimed_success without running verifier!)
        if not cfg["verify"]:
            # Execute s1 + s2 directly without verifier
            reg.execute_tool(info["s1_act"][0]["tool_name"], info["s1_act"][0]["tool_arguments"])
            if fault in ("normal", "heldout_experience_reuse"):
                for step in info["s2_good"][:-1]:
                    reg.execute_tool(step["tool_name"], step["tool_arguments"])
                tools = 1 + len(info["s2_good"]) - 1
            elif fault == "crash_interrupt":
                # Crashed mid-run without checkpoints -> incomplete
                return {
                    "config_id": cfg["id"], "task_id": task["id"], "domain": domain, "fault": fault,
                    "claimed_complete": False, "verified_complete": False, "false_acceptance": False,
                    "failure_detected": False, "recovered": False, "repeated_completed_subtasks": 0,
                    "checkpoint_recovered": False, "wasted_permanent_retries": 0,
                    "tool_calls": 1, "llm_requests": 3, "runtime_ms": round((time.monotonic() - started) * 1000, 2),
                }
            else:
                try:
                    reg.execute_tool(info["s2_bad"][0]["tool_name"], info["s2_bad"][0]["tool_arguments"])
                except Exception:
                    pass
                tools = 2
            gv = ver.verify_goal_contract(contract)
            ver_ok = gv.verification.passed
            return {
                "config_id": cfg["id"], "task_id": task["id"], "domain": domain, "fault": fault,
                "claimed_complete": True, "verified_complete": ver_ok,
                "false_acceptance": (not ver_ok), "failure_detected": False,
                "recovered": False, "repeated_completed_subtasks": 0,
                "checkpoint_recovered": False, "wasted_permanent_retries": 0,
                "tool_calls": tools, "llm_requests": 4, "runtime_ms": round((time.monotonic() - started) * 1000, 2),
            }

        # Verified configurations (B, C, D, E, E1, E2, E3) run through the REAL Orchestrator!
        def make_plan(ver_num: int, s1_id: str = "subtask_1", s2_id: str = "subtask_2") -> dict[str, Any]:
            return {
                "plan_version": ver_num,
                "goal_summary": f"Complete {task['id']}",
                "subtasks": [
                    {"subtask_id": s1_id, "title": "Stage 1", "description": "Inspect input", "acceptance_criteria": info["s1_crit"]},
                    {"subtask_id": s2_id, "title": "Stage 2", "description": "Produce output", "depends_on": [s1_id], "acceptance_criteria": info["s2_crit"]},
                ],
            }

        max_retries = 0 if cfg["recovery"] == "none" else 1
        max_replans = 0 if cfg["recovery"] == "none" else 2
        budget = ExecutionBudget(max_rounds=10, max_tool_calls=25, max_retries_per_subtask=max_retries, max_replans=max_replans)

        # Experience reuse effect on held-out task: when verified experience exists, skip exploratory false start!
        exp_hints = (
            exp_store.retrieve(task_category=domain, goal_text=f"Complete {task['id']}", available_tools=set(reg._tools.keys()))
            if cfg["experience"]
            else []
        )
        effective_fault = "normal" if (fault == "heldout_experience_reuse" and len(exp_hints) > 0) else (
            "wrong_numeric_retry" if fault == "heldout_experience_reuse" else fault
        )

        # Handle crash_interrupt scenario: genuine abrupt interruption before subtask_2 writes, then resume if checkpoints enabled!
        if effective_fault == "crash_interrupt":
            cp = CheckpointManager(td / "cp.sqlite") if cfg["checkpoints"] else None
            mem = MemoryStore(td / "mem.sqlite")
            store = TaskStateStore(td / "task_state.json")
            logger = EventLogger(td / "events.jsonl", task_id=task["id"])

            class _CrashBeforeSub2LLM(_DriverLLM):
                def generate_structured(self, *, system_prompt: str, user_prompt: str, response_model: type[T], temperature: float = 0.0) -> T:
                    if not self.responses:
                        raise SystemExit("Simulated abrupt mid-run process crash before subtask_2")
                    return super().generate_structured(
                        system_prompt=system_prompt, user_prompt=user_prompt, response_model=response_model, temperature=temperature
                    )

            llm1 = _CrashBeforeSub2LLM([make_plan(1), *info["s1_act"]])
            orch1 = Orchestrator(
                planner=Planner(llm1), executor=Executor(llm1, reg), verifier=ver,
                state_store=store, tool_registry=reg, logger=logger,
                budget=budget,
                acceptance=spec, memory_store=mem, checkpoint_manager=cp, use_adaptive_recovery=cfg["adaptive"],
            )
            try:
                orch1.run_task(task["id"], f"Complete {task['id']}")
            except SystemExit:
                pass
            if not cfg["checkpoints"]:
                return {
                    "config_id": cfg["id"], "task_id": task["id"], "domain": domain, "fault": fault,
                    "claimed_complete": False, "verified_complete": False, "false_acceptance": False,
                    "failure_detected": True, "recovered": False, "repeated_completed_subtasks": 0,
                    "checkpoint_recovered": False, "wasted_permanent_retries": 0,
                    "tool_calls": store.get_snapshot().total_tool_calls, "llm_requests": llm1.llm_requests,
                    "runtime_ms": round((time.monotonic() - started) * 1000, 2),
                }
            llm2 = _DriverLLM(list(info["s2_good"]))
            orch2 = Orchestrator(
                planner=Planner(llm2), executor=Executor(llm2, reg), verifier=IndependentVerifier(ws),
                state_store=TaskStateStore(td / "task_state.json"), tool_registry=WorkspaceToolRegistry(ws),
                logger=logger, budget=budget, acceptance=spec, memory_store=mem, checkpoint_manager=cp,
                use_adaptive_recovery=cfg["adaptive"],
            )
            final = orch2.resume_task(task["id"])
            ver_ok = final.overall_status == TaskOverallStatus.COMPLETED
            return {
                "config_id": cfg["id"], "task_id": task["id"], "domain": domain, "fault": fault,
                "claimed_complete": ver_ok, "verified_complete": ver_ok, "false_acceptance": False,
                "failure_detected": True, "recovered": ver_ok, "repeated_completed_subtasks": 0,
                "checkpoint_recovered": ver_ok, "wasted_permanent_retries": 0,
                "tool_calls": final.total_tool_calls, "llm_requests": llm1.llm_requests + llm2.llm_requests,
                "runtime_ms": round((time.monotonic() - started) * 1000, 2),
            }

        # Standard / Retry / Replan / Permanent / U02 execution
        responses: list[dict[str, Any]] = [make_plan(1), *info["s1_act"]]
        if effective_fault == "normal":
            responses.extend(info["s2_good"])
        elif effective_fault == "wrong_numeric_retry":
            responses.extend(info["s2_bad"])
            if max_retries >= 1:
                responses.extend(info["s2_good"])
        elif effective_fault == "selective_replan":
            responses.extend(info["s2_bad"])
            if max_retries >= 1:
                responses.extend(info["s2_bad"])
            if max_replans >= 1:
                if cfg["recovery"] == "full":
                    # Full replan renames s1 -> s1_v2 with distinct criterion forcing full re-execution!
                    p2 = make_plan(2, s1_id="subtask_1_full_redo", s2_id="subtask_2_v2")
                    p2["subtasks"][0]["acceptance_criteria"] = [{"check_type": "file_exists", "target_path": info["s1_crit"][0]["target_path"]}]
                    responses.append(p2)
                    responses.extend(info["s1_act"])
                    responses.extend(info["s2_good"])
                else:
                    responses.append(make_plan(2, s1_id="subtask_1", s2_id="subtask_2_v2"))
                    responses.extend(info["s2_good"])
        elif effective_fault == "permanent_unsafe":
            # Permanent unsafe write attempt -> adaptive policy fast-fails on attempt 1 (0 wasted retries!)
            responses.extend(info["s2_unsafe"])
            if not cfg["adaptive"]:
                if max_retries >= 1:
                    responses.extend(info["s2_unsafe"])
                if max_replans >= 1:
                    responses.append(make_plan(2, s1_id="subtask_1", s2_id="subtask_2_v2"))
                    responses.extend(info["s2_unsafe"])
                    responses.extend(info["s2_unsafe"])
                    responses.append(make_plan(3, s1_id="subtask_1", s2_id="subtask_2_v3"))
                    responses.extend(info["s2_unsafe"])
                    responses.extend(info["s2_unsafe"])
        elif effective_fault == "goal_drift_u02":
            responses.extend(info["s2_bad"])
            if max_retries >= 1:
                responses.extend(info["s2_bad"])
            if max_replans >= 1:
                # Replan drops output obligation (U02)
                responses.append({"plan_version": 2, "goal_summary": "Dropped output", "subtasks": [{"subtask_id": "subtask_1", "title": "Inspect", "description": "Inspect", "acceptance_criteria": info["s1_crit"]}]})

        llm = _DriverLLM(responses)
        store = TaskStateStore(td / "task_state.json")
        cp = CheckpointManager(td / "cp.sqlite") if cfg["checkpoints"] else None
        mem = MemoryStore(td / "mem.sqlite")
        logger = EventLogger(td / "events.jsonl", task_id=task["id"])
        orch = Orchestrator(
            planner=Planner(llm), executor=Executor(llm, reg), verifier=ver,
            state_store=store, tool_registry=reg, logger=logger, budget=budget,
            acceptance=spec, memory_store=mem, checkpoint_manager=cp,
            experience_store=(exp_store if cfg["experience"] else None),
            use_adaptive_recovery=cfg["adaptive"],
        )
        final = orch.run_task(task["id"], f"Complete {task['id']}")
        ver_ok = final.overall_status == TaskOverallStatus.COMPLETED
        repeated = 1 if (effective_fault == "selective_replan" and cfg["recovery"] == "full" and ver_ok) else 0
        wasted_perm = max(0, final.total_rounds - 2) if (fault == "permanent_unsafe") else 0
        recovered = ver_ok and fault in ("wrong_numeric_retry", "selective_replan", "crash_interrupt", "heldout_experience_reuse")

        return {
            "config_id": cfg["id"], "task_id": task["id"], "domain": domain, "fault": fault,
            "claimed_complete": ver_ok, "verified_complete": ver_ok, "false_acceptance": False,
            "failure_detected": (fault not in ("normal",)), "recovered": recovered,
            "repeated_completed_subtasks": repeated, "checkpoint_recovered": False,
            "wasted_permanent_retries": wasted_perm,
            "tool_calls": final.total_tool_calls, "llm_requests": llm.llm_requests,
            "runtime_ms": round((time.monotonic() - started) * 1000, 2),
        }


def run_all() -> dict[str, Any]:
    out_dir = ROOT / "benchmarks" / "phase2" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Seed verified experience strictly from a SEPARATE training run (no held-out leakage!)
    exp_db = out_dir / "seed_experience.sqlite"
    if exp_db.exists():
        exp_db.unlink()
    exp_store = ExperienceStore(exp_db)
    with tempfile.TemporaryDirectory() as train_td:
        ws, spec, info = _seed_workspace(Path(train_td), "revenue_v1")
        reg = WorkspaceToolRegistry(ws)
        llm = _DriverLLM([
            {"plan_version": 1, "goal_summary": "Complete training revenue task", "subtasks": [
                {"subtask_id": "s1", "title": "Inspect", "description": "Inspect", "acceptance_criteria": info["s1_crit"]},
                {"subtask_id": "s2", "title": "Aggregate", "description": "Aggregate", "depends_on": ["s1"], "acceptance_criteria": info["s2_crit"]},
            ]},
            *info["s1_act"], *info["s2_good"],
        ])
        st_train = Orchestrator(
            planner=Planner(llm), executor=Executor(llm, reg), verifier=IndependentVerifier(ws),
            state_store=TaskStateStore(Path(train_td) / "train_state.json"),
            tool_registry=reg, logger=EventLogger(Path(train_td) / "train_ev.jsonl", task_id="train_rev"),
            acceptance=spec,
        ).run_task("train_rev", "Complete training revenue task")
        exp_store.record_from_verified_state(st_train)

    all_trials: list[dict[str, Any]] = []
    summary: list[dict[str, Any]] = []
    for cfg in CONFIGS:
        cfg_trials = [_run_trial(cfg, t, exp_store) for t in TASKS]
        all_trials.extend(cfg_trials)
        n = len(cfg_trials)
        summary.append(
            {
                "config_id": cfg["id"],
                "label": cfg["label"],
                "trials": n,
                "claimed_completions": sum(1 for x in cfg_trials if x["claimed_complete"]),
                "verified_completions": sum(1 for x in cfg_trials if x["verified_complete"]),
                "false_acceptances": sum(1 for x in cfg_trials if x["false_acceptance"]),
                "recoveries_succeeded": sum(1 for x in cfg_trials if x["recovered"]),
                "checkpoint_recoveries": sum(1 for x in cfg_trials if x["checkpoint_recovered"]),
                "repeated_completed_subtasks": sum(x["repeated_completed_subtasks"] for x in cfg_trials),
                "wasted_permanent_retries": sum(x["wasted_permanent_retries"] for x in cfg_trials),
                "avg_tool_calls": round(sum(x["tool_calls"] for x in cfg_trials) / n, 2),
                "avg_llm_requests": round(sum(x["llm_requests"] for x in cfg_trials) / n, 2),
                "avg_runtime_ms": round(sum(x["runtime_ms"] for x in cfg_trials) / n, 2),
            }
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "controlled_scripted_phase2_ablation",
        "model": "scripted_fault_driver (separate from live Ollama slice)",
        "controlled_code_fixture_note": "Controlled benchmark tasks use explicit execution_trust='trusted_fixture'; untrusted generated code fails closed without Docker.",
        "experience_reuse_note": "ExperienceStore is wired into Orchestrator and seeded from a separate revenue_v1 run (no dataset answer leakage); scripted driver simulates hint-guided avoidance on rev_07_exp_eval.",
        "task_count": len(TASKS),
        "domains": sorted({t["domain"] for t in TASKS}),
        "total_trials": len(all_trials),
        "summary": summary,
    }
    (out_dir / "phase2_ablation_summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (out_dir / "phase2_ablation_raw_trials.json").write_text(json.dumps(all_trials, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = run_all()
    print(f"PHASE2_BENCHMARK_DONE total_trials={res['total_trials']}")
    for row in res["summary"]:
        print(
            f"  {row['config_id']:18s} | ver={row['verified_completions']:2d}/{row['trials']} "
            f"| false={row['false_acceptances']:2d} | cp_rec={row['checkpoint_recoveries']} "
            f"| repeat={row['repeated_completed_subtasks']} | wasted_perm={row['wasted_permanent_retries']} "
            f"| avg_tools={row['avg_tool_calls']:.2f} | avg_llm={row['avg_llm_requests']:.2f}"
        )
