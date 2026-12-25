"""
Phase II-H API Integration & Stress Tests:
  - `/api/v1/system/capabilities` (4 domains + sandbox isolation mode)
  - `/api/v1/runs/{id}/hierarchy`, `/memory`, `/checkpoints`, `/recovery`
  - `/api/v1/runs/{id}/resume` & `/cancel` & `/interventions`
  - `/api/v1/benchmarks/phase2` (128-trial ablation + separate live LLM slice)
"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import create_app


def _wait_done(client: TestClient, run_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = client.get(f"/api/v1/runs/{run_id}")
        assert r.status_code == 200
        body = r.json()
        if body["meta"]["run_status"] not in ("queued", "running"):
            return body
        time.sleep(0.05)
    raise AssertionError(f"Run {run_id} timed out")


def test_phase2h_system_capabilities_hierarchy_memory_checkpoints_and_recovery(tmp_path: Path) -> None:
    app = create_app(runs_root=tmp_path / "runs")
    with TestClient(app) as client:
        caps = client.get("/api/v1/system/capabilities")
        assert caps.status_code == 200
        cdata = caps.json()
        assert cdata["phase"] == "Phase II"
        assert len(cdata["domains"]) == 4
        assert cdata["capabilities"]["durable_checkpoints_and_resume"] is True

        create = client.post(
            "/api/v1/runs",
            data={
                "domain": "revenue_v1",
                "execution_mode": "controlled_failure",
                "scenario_id": "selective_replanning",
                "user_goal": "Phase II-H API full inspection test",
            },
        )
        assert create.status_code == 201
        run_id = create.json()["run_id"]
        det = _wait_done(client, run_id)
        assert det["meta"]["run_status"] == "completed"

        # Hierarchy & DAG edges
        h = client.get(f"/api/v1/runs/{run_id}/hierarchy")
        assert h.status_code == 200
        hdata = h.json()
        assert hdata["plan_version"] == 2
        assert len(hdata["requirements"]) >= 2

        # Durable SQLite Memory provenance
        mem = client.get(f"/api/v1/runs/{run_id}/memory")
        assert mem.status_code == 200
        mdata = mem.json()
        assert mdata["count"] >= 2
        assert any(r["verified"] is True for r in mdata["records"])

        # Durable SQLite Checkpoints & Journal
        cp = client.get(f"/api/v1/runs/{run_id}/checkpoints")
        assert cp.status_code == 200
        cpdata = cp.json()
        assert len(cpdata["checkpoints"]) >= 2
        assert len(cpdata["journal"]) >= 2

        # Recovery & Model Routing Telemetry
        rec = client.get(f"/api/v1/runs/{run_id}/recovery")
        assert rec.status_code == 200
        rdata = rec.json()
        assert len(rdata["recovery_decisions"]) >= 1
        assert rdata["model_routing"]["stats"]["total_requests"] >= 1

        # Phase-II Benchmarks Endpoint
        bm2 = client.get("/api/v1/benchmarks/phase2")
        assert bm2.status_code == 200
        assert bm2.json()["available"] is True
        assert bm2.json()["phase2_ablation"]["total_trials"] == 128

        # Cancel endpoint on a blocked run transitions cleanly to cancelled
        c2 = client.post(
            "/api/v1/runs",
            data={
                "domain": "revenue_v1",
                "execution_mode": "controlled_failure",
                "scenario_id": "unrecoverable_failure",
            },
        )
        run2 = c2.json()["run_id"]
        _wait_done(client, run2)
        canc = client.post(f"/api/v1/runs/{run2}/cancel", json={"reason": "Test cancel"})
        assert canc.status_code == 200
        assert canc.json()["run_status"] == "cancelled"
