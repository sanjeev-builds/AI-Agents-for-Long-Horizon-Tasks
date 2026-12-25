"""
Priority 5: Fresh Post-Fix Genuine Live Local Ollama (`qwen2.5:7b`) Validation
across varied `structured_json_v1` and `revenue_v1` inputs.

Preserves original historical `benchmarks/phase2/results/live_llm_slice.json` untouched
and writes new evidence to `artifacts/phase2-adversarial-audit-20261224/live_validation_post_fix.json`.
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
from aaflht.experience import ExperienceStore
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


def main() -> None:
    out_dir = ROOT / "artifacts" / "phase2-adversarial-audit-20261224"
    out_dir.mkdir(parents=True, exist_ok=True)

    probe = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
    health = probe.check_health(require_model=True)

    cases = [
        {
            "task_id": "live_json_01_post_fix",
            "domain": "structured_json_v1",
            "goal": "Read records.json, group records by category summing amount using transform_json_records, and write category_summary.json.",
            "seed_file": (
                "records.json",
                json.dumps(
                    [
                        {"category": "compute", "amount": 500.25},
                        {"category": "storage", "amount": 250.75},
                        {"category": "compute", "amount": 499.75},
                    ],
                    indent=2,
                ),
            ),
            "spec": StructuredJsonTaskSpec(source_json="records.json", output_json="category_summary.json"),
        },
        {
            "task_id": "live_json_02_custom_fields",
            "domain": "structured_json_v1",
            "goal": "Read expenses.json, group records by department summing cost_usd using transform_json_records with group_by_field='department' and value_field='cost_usd', and write dept_summary.json.",
            "seed_file": (
                "expenses.json",
                json.dumps(
                    [
                        {"department": "R&D", "cost_usd": 1200.50},
                        {"department": "Infra", "cost_usd": 450.25},
                        {"department": "R&D", "cost_usd": 799.50},
                        {"department": "Security", "cost_usd": 300.00},
                    ],
                    indent=2,
                ),
            ),
            "spec": StructuredJsonTaskSpec(
                source_json="expenses.json",
                output_json="dept_summary.json",
                group_by_field="department",
                value_field="cost_usd",
            ),
        },
        {
            "task_id": "live_rev_01_post_fix",
            "domain": "revenue_v1",
            "goal": "Read sales.csv, calculate total and monthly revenue using aggregate_csv_by_month, and write monthly_revenue.json.",
            "seed_file": (
                "sales.csv",
                "date,region,revenue\n2026-01-10,North,3000.00\n2026-01-22,South,2000.50\n2026-02-05,East,4500.25\n",
            ),
            "spec": RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        },
        {
            "task_id": "live_rev_02_custom_cols_post_fix",
            "domain": "revenue_v1",
            "goal": "Read ledger.csv (date column 'tx_date', amount column 'net_amount'), calculate total and monthly revenue using aggregate_csv_by_month with date_column='tx_date' and amount_column='net_amount', and write ledger_summary.json.",
            "seed_file": (
                "ledger.csv",
                "tx_date,unit,net_amount\n2026-06-03,Core,1500.75\n2026-06-19,Core,499.25\n2026-07-08,Lab,2250.50\n",
            ),
            "spec": RevenueTaskSpec(
                source_csv="ledger.csv",
                output_json="ledger_summary.json",
                date_column="tx_date",
                amount_column="net_amount",
            ),
        },
    ]

    results: list[dict[str, Any]] = []
    for item in cases:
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
            exp = ExperienceStore(td / "exp.sqlite")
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
                experience_store=exp,
                use_adaptive_recovery=True,
            )
            final = orch.run_task(item["task_id"], item["goal"])
            stats = router.get_stats()
            out_file = ws / item["spec"].output_json
            results.append(
                {
                    "task_id": item["task_id"],
                    "domain": item["domain"],
                    "overall_status": final.overall_status.value,
                    "verified_complete": final.overall_status == TaskOverallStatus.COMPLETED,
                    "goal_contract_passed": bool(final.goal_verification and final.goal_verification.verification.passed),
                    "plan_version": final.plan_version,
                    "replan_count": final.replan_count,
                    "total_rounds": final.total_rounds,
                    "total_tool_calls": final.total_tool_calls,
                    "llm_requests": stats["total_requests"],
                    "total_tokens": stats["total_tokens"],
                    "checkpoints_saved": len(cp.list_checkpoints(item["task_id"])),
                    "memories_stored": len(mem.list_for_run(item["task_id"], include_invalidated=False)),
                    "experiences_stored": len(exp.list_all()),
                    "output_preview": json.loads(out_file.read_text(encoding="utf-8")) if out_file.is_file() else None,
                    "duration_seconds": round(time.monotonic() - started, 2),
                }
            )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "genuine_live_local_llm_post_fix_validation",
        "model": DEFAULT_OLLAMA_MODEL,
        "ollama_health": health,
        "trials": len(results),
        "verified_completions": sum(1 for r in results if r["verified_complete"]),
        "false_acceptances": sum(1 for r in results if r["overall_status"] == "completed" and not r["goal_contract_passed"]),
        "results": results,
    }
    out_path = out_dir / "live_validation_post_fix.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
