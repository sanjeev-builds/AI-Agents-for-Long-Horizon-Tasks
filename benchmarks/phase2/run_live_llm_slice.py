"""
Phase II-G: Bounded Genuine Live Local LLM Trial Slice (Ollama `qwen2.5:7b`).

Strictly labeled `genuine_live_local_llm` and saved separately to
`benchmarks/phase2/results/live_llm_slice.json` — NEVER merged with scripted ablation results.
Runs 3 genuine live tasks across `revenue_v1` and `structured_json_v1`, recording actual
model ID, wall-clock duration, token usage (via `OllamaClient.last_usage` / `ModelRouter`),
tool calls, and deterministic oracle verification outcomes.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from aaflht.checkpoint import CheckpointManager
from aaflht.executor import Executor
from aaflht.llm_client import DEFAULT_OLLAMA_MODEL, OllamaClient
from aaflht.logger import EventLogger
from aaflht.memory import MemoryStore
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import ExecutionBudget
from aaflht.router import ModelRouter
from aaflht.schemas import RevenueTaskSpec, StructuredJsonTaskSpec, TaskOverallStatus
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier


def run_live_slice() -> dict[str, Any]:
    out_dir = ROOT / "benchmarks" / "phase2" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    probe = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
    health = probe.check_health(require_model=True)

    live_tasks = [
        {
            "task_id": "live_rev_01",
            "domain": "revenue_v1",
            "goal": "Read sales.csv, calculate total and monthly revenue using aggregate_csv_by_month, and write monthly_revenue.json with keys total_revenue and monthly_breakdown.",
            "seed_file": ("sales.csv", "date,region,revenue\n2026-01-10,North,3000.00\n2026-01-22,South,2000.50\n2026-02-05,East,4500.25\n"),
            "spec": RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        },
        {
            "task_id": "live_rev_02_custom_cols",
            "domain": "revenue_v1",
            "goal": "Read sales.csv (date column 'tx_date', amount column 'amount'), calculate total and monthly revenue using aggregate_csv_by_month with date_column='tx_date' and amount_column='amount', and write monthly_revenue.json.",
            "seed_file": ("sales.csv", "tx_date,dept,amount\n2026-04-01,AI,1250.50\n2026-04-15,Cloud,749.50\n2026-05-02,AI,2000.00\n"),
            "spec": RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json", date_column="tx_date", amount_column="amount"),
        },
        {
            "task_id": "live_json_01",
            "domain": "structured_json_v1",
            "goal": "Read records.json, group records by category summing amount using transform_json_records, and write category_summary.json.",
            "seed_file": ("records.json", json.dumps([{"category": "compute", "amount": 500.25}, {"category": "storage", "amount": 250.75}, {"category": "compute", "amount": 499.75}], indent=2)),
            "spec": StructuredJsonTaskSpec(source_json="records.json", output_json="category_summary.json"),
        },
    ]

    results: list[dict[str, Any]] = []
    for item in live_tasks:
        started = time.monotonic()
        with tempfile.TemporaryDirectory() as td_str:
            td = Path(td_str)
            ws = td / "ws"
            ws.mkdir()
            fname, content = item["seed_file"]
            (ws / fname).write_text(content, encoding="utf-8")

            raw_client = OllamaClient(model=DEFAULT_OLLAMA_MODEL, timeout_seconds=90.0)
            router = ModelRouter(clients={DEFAULT_OLLAMA_MODEL: raw_client}, default_model=DEFAULT_OLLAMA_MODEL)
            reg = WorkspaceToolRegistry(ws)
            store = TaskStateStore(td / "task_state.json")
            mem = MemoryStore(td / "memory.sqlite")
            cp = CheckpointManager(td / "cp.sqlite")
            logger = EventLogger(td / "events.jsonl", task_id=item["task_id"])
            orch = Orchestrator(
                planner=Planner(router),
                executor=Executor(router, reg, max_steps_per_subtask=5),
                verifier=IndependentVerifier(ws),
                state_store=store,
                tool_registry=reg,
                logger=logger,
                budget=ExecutionBudget(max_rounds=8, max_tool_calls=15, max_retries_per_subtask=1, max_replans=1, max_runtime_seconds=120.0),
                acceptance=item["spec"],
                memory_store=mem,
                checkpoint_manager=cp,
                use_adaptive_recovery=True,
            )
            final = orch.run_task(item["task_id"], item["goal"])
            stats = router.get_stats()
            results.append(
                {
                    "task_id": item["task_id"],
                    "domain": item["domain"],
                    "overall_status": final.overall_status.value,
                    "verified_complete": final.overall_status == TaskOverallStatus.COMPLETED,
                    "plan_version": final.plan_version,
                    "replan_count": final.replan_count,
                    "total_rounds": final.total_rounds,
                    "total_tool_calls": final.total_tool_calls,
                    "llm_requests": stats["total_requests"],
                    "total_tokens": stats["total_tokens"],
                    "checkpoints_saved": len(cp.list_checkpoints(item["task_id"])),
                    "verified_memories_stored": len(mem.list_for_run(item["task_id"], include_invalidated=False)),
                    "duration_seconds": round(time.monotonic() - started, 2),
                }
            )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "genuine_live_local_llm",
        "model": DEFAULT_OLLAMA_MODEL,
        "ollama_health": health,
        "trials": len(results),
        "verified_completions": sum(1 for r in results if r["verified_complete"]),
        "results": results,
    }
    (out_dir / "live_llm_slice.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = run_live_slice()
    print(json.dumps(res, indent=2))
