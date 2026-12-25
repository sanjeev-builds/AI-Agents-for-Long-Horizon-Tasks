"""
API Integration & Security Tests for AAFLHT Agent World (`api/`).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import create_app


def _wait_for_run(client: TestClient, run_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        resp = client.get(f"/api/v1/runs/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["meta"]["run_status"] not in ("queued", "running"):
            return data
        time.sleep(0.05)
    raise AssertionError(f"Run {run_id} did not finish within {timeout}s")


def test_api_health_and_domains(tmp_path: Path) -> None:
    app = create_app(runs_root=tmp_path / "runs")
    with TestClient(app) as client:
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        d = client.get("/api/v1/domains")
        assert d.status_code == 200
        body = d.json()
        domain_kinds = {x["kind"] for x in body["domains"]}
        assert domain_kinds == {"revenue_v1", "structured_json_v1"}
        assert len(body["scenarios"]) >= 7


@pytest.mark.parametrize(
    "scenario_id,domain,expected_status",
    [
        ("normal_success", "revenue_v1", "completed"),
        ("false_success_retry", "revenue_v1", "completed"),
        ("selective_replanning", "revenue_v1", "completed"),
        ("unrecoverable_failure", "revenue_v1", "blocked"),
        ("input_integrity_protection", "revenue_v1", "completed"),
        ("goal_drift_u02", "revenue_v1", "blocked"),
        ("structured_json_success", "structured_json_v1", "completed"),
    ],
)
def test_api_all_controlled_scenarios_end_to_end(
    tmp_path: Path, scenario_id: str, domain: str, expected_status: str
) -> None:
    app = create_app(runs_root=tmp_path / "runs")
    with TestClient(app) as client:
        mode = "offline_demo" if "success" in scenario_id else "controlled_failure"
        create = client.post(
            "/api/v1/runs",
            data={
                "domain": domain,
                "execution_mode": mode,
                "scenario_id": scenario_id,
                "user_goal": f"Run scenario {scenario_id}",
            },
        )
        assert create.status_code == 201, create.text
        run_id = create.json()["run_id"]

        detail = _wait_for_run(client, run_id)
        assert detail["meta"]["run_status"] == expected_status

        events_resp = client.get(f"/api/v1/runs/{run_id}/events")
        assert events_resp.status_code == 200
        events = events_resp.json()["events"]
        assert len(events) >= 5
        assert [e["seq"] for e in events] == list(range(1, len(events) + 1))

        ver_resp = client.get(f"/api/v1/runs/{run_id}/verification")
        assert ver_resp.status_code == 200
        ver = ver_resp.json()
        assert ver["acceptance_contract"] is not None

        if scenario_id == "false_success_retry":
            ev_types = [e["event_type"] for e in events]
            assert "subtask_queued_for_retry" in ev_types
            req2 = next(r for r in ver["requirements"] if r["subtask_id"] == "subtask_2")
            assert len(req2["attempt_history"]) == 2
            assert req2["verification_history"][0]["passed"] is False
            assert req2["verification_history"][1]["passed"] is True

        if scenario_id == "selective_replanning":
            ev_types = [e["event_type"] for e in events]
            assert "replan_applied" in ev_types
            assert "verified_progress_preserved" in ev_types
            req1 = next(r for r in ver["requirements"] if r["subtask_id"] == "subtask_1")
            assert req1["attempts"] == 1
            assert req1["status"] == "completed"

        if scenario_id == "goal_drift_u02":
            assert ver["goal_verification"]["verification"]["passed"] is False


def test_api_custom_csv_upload_artifact_download_and_sse_replay(tmp_path: Path) -> None:
    app = create_app(runs_root=tmp_path / "runs")
    custom_csv = b"tx_date,amount\n2026-04-01,100.005\n2026-04-15,200.005\n"
    with TestClient(app) as client:
        create = client.post(
            "/api/v1/runs",
            data={
                "domain": "revenue_v1",
                "execution_mode": "offline_demo",
                "scenario_id": "normal_success",
                "date_column": "tx_date",
                "amount_column": "amount",
            },
            files={"file": ("ledger.csv", custom_csv, "text/csv")},
        )
        assert create.status_code == 201
        run_id = create.json()["run_id"]
        detail = _wait_for_run(client, run_id)
        assert detail["meta"]["run_status"] == "completed"

        # Download verified contract output by opaque artifact_id
        arts = client.get(f"/api/v1/runs/{run_id}/artifacts").json()
        out_art = next(a for a in arts if a["is_contract_output"])
        assert out_art["verified"] is True
        dl = client.get(f"/api/v1/runs/{run_id}/artifacts/{out_art['artifact_id']}")
        assert dl.status_code == 200
        payload = dl.json()
        assert payload["total_revenue"] == 300.01
        assert payload["monthly_breakdown"] == {"2026-04": 300.01}

        # SSE replay with Last-Event-ID
        all_events = client.get(f"/api/v1/runs/{run_id}/events").json()["events"]
        mid_seq = len(all_events) // 2
        sse = client.get(
            f"/api/v1/runs/{run_id}/stream",
            headers={"Last-Event-ID": str(mid_seq)},
        )
        assert sse.status_code == 200
        assert f"id: {len(all_events)}" in sse.text
        assert f"id: {mid_seq}\n" not in sse.text


def test_api_security_rejects_bad_extensions_and_path_traversal(tmp_path: Path) -> None:
    app = create_app(runs_root=tmp_path / "runs")
    with TestClient(app) as client:
        bad_ext = client.post(
            "/api/v1/runs",
            data={"domain": "revenue_v1", "execution_mode": "offline_demo"},
            files={"file": ("evil.exe", b"MZ...", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400

        bad_run = client.get("/api/v1/runs/..%2F..%2Fsecret")
        assert bad_run.status_code in (400, 404)

        bad_id = client.get("/api/v1/runs/bad!id")
        assert bad_id.status_code == 400


def test_n01_concurrent_polling_stress_never_returns_404_or_loses_terminal_state(tmp_path: Path) -> None:
    """Regression test for N01: aggressive concurrent polling on Windows NTFS never yields 404 or hangs."""
    from concurrent.futures import ThreadPoolExecutor

    app = create_app(runs_root=tmp_path / "runs")
    with TestClient(app) as client:
        for scenario_id, domain, expected in [
            ("false_success_retry", "revenue_v1", "completed"),
            ("selective_replanning", "revenue_v1", "completed"),
            ("unrecoverable_failure", "revenue_v1", "blocked"),
            ("structured_json_success", "structured_json_v1", "completed"),
        ]:
            mode = "offline_demo" if "success" in scenario_id else "controlled_failure"
            create = client.post(
                "/api/v1/runs",
                data={"domain": domain, "execution_mode": mode, "scenario_id": scenario_id},
            )
            assert create.status_code == 201
            run_id = create.json()["run_id"]

            stop_flag = False
            observed_statuses: list[int] = []

            def _hammer() -> None:
                while not stop_flag:
                    r = client.get(f"/api/v1/runs/{run_id}")
                    observed_statuses.append(r.status_code)
                    time.sleep(0.002)

            with ThreadPoolExecutor(max_workers=3) as pool:
                futs = [pool.submit(_hammer) for _ in range(3)]
                try:
                    detail = _wait_for_run(client, run_id, timeout=10.0)
                finally:
                    stop_flag = True
                for f in futs:
                    f.result()

            assert detail["meta"]["run_status"] == expected
            assert 404 not in observed_statuses
            assert all(code == 200 for code in observed_statuses)


def test_n01_transient_lock_retries_and_persistent_lock_returns_503_not_404(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deterministic unit/API regression for N01: transient locks retry cleanly; persistent locks return 503."""
    from api.run_manager import RunManager

    runs_root = tmp_path / "runs"
    app = create_app(runs_root=runs_root)
    with TestClient(app) as client:
        create = client.post(
            "/api/v1/runs",
            data={"domain": "revenue_v1", "execution_mode": "offline_demo", "scenario_id": "normal_success"},
        )
        assert create.status_code == 201
        run_id = create.json()["run_id"]
        detail = _wait_for_run(client, run_id)
        assert detail["meta"]["run_status"] == "completed"

    # Fresh RunManager simulates restart (empty in-memory cache)
    app_restart = create_app(runs_root=runs_root)
    orig_read_text = Path.read_text
    transient_calls = {"count": 0}

    def flaky_read_text(self: Path, *args, **kwargs):
        if self.name == "run_meta.json" and transient_calls["count"] < 2:
            transient_calls["count"] += 1
            raise PermissionError(13, "Access is denied", str(self))
        return orig_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", flaky_read_text)
    with TestClient(app_restart) as client:
        resp = client.get(f"/api/v1/runs/{run_id}")
        assert resp.status_code == 200
        assert resp.json()["meta"]["run_status"] == "completed"
        assert transient_calls["count"] == 2

    # Persistent lock on a fresh RunManager must return HTTP 503, NEVER false 404
    app_locked = create_app(runs_root=runs_root)

    def always_locked(self: Path, *args, **kwargs):
        if self.name == "run_meta.json":
            raise PermissionError(13, "Access is denied", str(self))
        return orig_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", always_locked)
    with TestClient(app_locked) as client:
        resp = client.get(f"/api/v1/runs/{run_id}")
        assert resp.status_code == 503
        # Genuinely nonexistent run still returns 404
        missing = client.get("/api/v1/runs/run_does_not_exist_0001")
        assert missing.status_code == 404


def test_n01_stale_update_blocked_and_worker_exception_records_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stale non-terminal writes cannot overwrite terminal state; worker failures persist 'failed'."""
    from api.run_manager import RunManager

    runs_root = tmp_path / "runs"
    mgr = RunManager(runs_root=runs_root)
    meta = mgr.create_and_start_run(
        domain="revenue_v1",
        user_goal="Normal run",
        execution_mode="offline_demo",
        scenario_id="normal_success",
    )
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        det = mgr.get_run_detail(meta.run_id)
        if det and det.meta.run_status not in ("queued", "running"):
            break
        time.sleep(0.02)
    assert det is not None and det.meta.run_status == "completed"

    # Attempt stale non-terminal overwrite -> must be ignored
    mgr._write_meta(mgr._run_dir(meta.run_id), det.meta.model_copy(update={"run_status": "running"}))
    reloaded = RunManager(runs_root=runs_root).get_run_detail(meta.run_id)
    assert reloaded is not None and reloaded.meta.run_status == "completed"

    # Worker exception must record terminal 'failed' status instead of staying 'queued'/'running'
    def boom(*args, **kwargs):
        raise RuntimeError("simulated worker crash")

    monkeypatch.setattr("api.run_manager.Orchestrator.run_task", boom)
    crash_meta = mgr.create_and_start_run(
        domain="revenue_v1",
        user_goal="Crash test",
        execution_mode="offline_demo",
        scenario_id="normal_success",
    )
    deadline = time.monotonic() + 10.0
    crash_det = None
    while time.monotonic() < deadline:
        crash_det = mgr.get_run_detail(crash_meta.run_id)
        if crash_det and crash_det.meta.run_status not in ("queued", "running"):
            break
        time.sleep(0.02)
    mgr.shutdown()
    assert crash_det is not None
    assert crash_det.meta.run_status == "failed"
    assert "simulated worker crash" in (crash_det.meta.error or "")
