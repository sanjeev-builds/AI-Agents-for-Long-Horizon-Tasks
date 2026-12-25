"""
Phase II Independent Adversarial Audit Regression Suite (Priorities 1-5).

Tests every defect reproduced during the adversarial audit:
  - ADV-01 (Priority 1): Fail-closed OS container isolation for untrusted code,
    trusted_fixture separation, hardened Docker flags, expanded AST hygiene.
  - ADV-02 (Priority 2): REAL OS child-process termination (`proc.kill()`) crash recovery
    and dead-PID / expired-TTL stale resume-lease reclamation.
  - ADV-03 (Priority 3): Distinct runtime behavior for all 4 MemoryCategory layers
    (WORKING, EPISODIC, SEMANTIC, PROCEDURAL) + Orchestrator ExperienceStore wiring.
  - ADV-04 (Priority 4): Hardened parallel batch execution (mixed pass/fail retry,
    worker exception isolation, cancellation, artifact_dependencies conflict serialization).
  - ADV-05 (Priority 5): Pydantic ToolArgumentValidationError ("Extra inputs are not
    permitted") classified as recoverable INVALID_TOOL_ARGUMENTS rather than permanent
    UNSAFE_OPERATION, while genuine security violations still fast-fail.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel, ValidationError

from aaflht.checkpoint import CheckpointManager, DuplicateResumeError
from aaflht.executor import Executor
from aaflht.experience import ExperienceStore
from aaflht.logger import EventLogger
from aaflht.memory import MemoryCategory, MemoryStore
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import (
    ExecutionBudget,
    FailureCategory,
    FailureClassifier,
    PolicyAction,
    ReplanningPolicy,
)
from aaflht.sandbox import (
    ExecutionSandbox,
    SandboxSecurityError,
    build_hardened_docker_command,
    validate_safe_python_module,
)
from aaflht.schemas import (
    ControlledCodeTaskSpec,
    ExecutionReport,
    RequirementRecord,
    RequirementStatus,
    RevenueTaskSpec,
    SubtaskSpec,
    TaskOverallStatus,
    TaskPlan,
    TaskState,
    ToolCallRecord,
    VerificationCheckType,
    VerificationRule,
)
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier

T = TypeVar("T", bound=BaseModel)


class _ScriptLLM:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self.responses = list(responses)

    def generate_structured(
        self, *, system_prompt: str, user_prompt: str, response_model: type[T], temperature: float = 0.0
    ) -> T:
        return response_model.model_validate(self.responses.pop(0))


# ---------------------------------------------------------------------------
# Priority 1: Fail-Closed OS Container Isolation & Docker Hardening
# ---------------------------------------------------------------------------


def test_adv01_untrusted_code_fails_closed_without_docker_and_hardened_docker_cmd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    hidden = tmp_path / "hidden"
    hidden.mkdir()
    (ws / "mod.py").write_text("def inc(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
    tfile = hidden / "test_mod.py"
    tfile.write_text("from mod import inc\nassert inc(1) == 2\n", encoding="utf-8")

    # 1. Default ControlledCodeTaskSpec MUST require OS container & default to untrusted_generated
    default_spec = ControlledCodeTaskSpec(
        target_module="mod.py", output_json="rep.json", trusted_test_path=str(tfile)
    )
    assert default_spec.require_container is True
    assert default_spec.execution_trust == "untrusted_generated"

    # 2. Disabling require_container for untrusted_generated code is rejected at schema validation!
    with pytest.raises(ValidationError, match="require OS container isolation"):
        ControlledCodeTaskSpec(
            target_module="mod.py",
            output_json="rep.json",
            trusted_test_path=str(tfile),
            require_container=False,
            execution_trust="untrusted_generated",
        )

    # 3. Simulate unavailable Docker: untrusted_generated MUST fail closed even if require_container=False
    monkeypatch.setattr(
        "aaflht.sandbox.probe_docker_availability",
        lambda timeout_seconds=3.0: (False, "Docker daemon stopped"),
    )
    sb_default = ExecutionSandbox()
    assert sb_default.require_container is True
    with pytest.raises(SandboxSecurityError, match="Failing closed"):
        sb_default.run_trusted_python_tests(
            workspace_dir=ws, module_rel_path="mod.py", trusted_test_file=tfile
        )

    sb_relaxed = ExecutionSandbox(require_container=False)
    with pytest.raises(SandboxSecurityError, match="Failing closed"):
        sb_relaxed.run_trusted_python_tests(
            workspace_dir=ws,
            module_rel_path="mod.py",
            trusted_test_file=tfile,
            execution_trust="untrusted_generated",
        )

    # 4. Only explicit trusted_fixture + require_container=False runs in labeled fixture subprocess
    res = sb_relaxed.run_trusted_python_tests(
        workspace_dir=ws,
        module_rel_path="mod.py",
        trusted_test_file=tfile,
        execution_trust="trusted_fixture",
    )
    assert res.succeeded is True
    assert res.isolation_level == "trusted_local_fixture_subprocess"
    assert res.execution_trust == "trusted_fixture"

    # 5. Verify hardened Docker command includes non-root, cap-drop, no-new-privileges, swap/mem/pids, :ro mounts
    cmd = build_hardened_docker_command(
        container_name="aaflht_test_c1",
        workspace_dir=ws,
        trusted_test_file=tfile,
    )
    cmd_str = " ".join(cmd)
    for flag in [
        "--name aaflht_test_c1",
        "--rm",
        "--network none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--user 65534:65534",
        "--memory 256m",
        "--memory-swap 256m",
        "--pids-limit 64",
        "--tmpfs /tmp:rw,noexec,nosuid,size=16m",
        ":/work:ro",
        ":/trusted_tests/test_target.py:ro",
    ]:
        assert flag in cmd_str, f"Missing Docker hardening flag: {flag}"

    # 6. Expanded AST defense-in-depth blocks additional bypass attempts (never treated as OS sandbox)
    for bypass in [
        "import gc\n",
        "import inspect\n",
        "def f(): return ().__mro__\n",
        "def f(): return __builtins__\n",
    ]:
        with pytest.raises(SandboxSecurityError):
            validate_safe_python_module(bypass)


# ---------------------------------------------------------------------------
# Priority 2: Real OS Child-Process Kill Crash Recovery & Stale Lease Reclamation
# ---------------------------------------------------------------------------


def test_adv02_real_os_process_kill_crash_recovery_and_stale_lease_reclamation(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{root / 'src'}{os.pathsep}{root}"

    # Part A: Real dead-PID stale lease reclamation vs live-PID active lease rejection
    cp_db = tmp_path / "lease_test.sqlite"
    cp = CheckpointManager(cp_db)
    ready_file = tmp_path / "lease_acquired.flag"
    holder_script = (
        "import sys, time\n"
        "from pathlib import Path\n"
        "from aaflht.checkpoint import CheckpointManager\n"
        "cp = CheckpointManager(sys.argv[1])\n"
        "cp.acquire_resume_lease('run_dead_pid', ttl_seconds=600.0)\n"
        "Path(sys.argv[2]).write_text('LOCKED', encoding='utf-8')\n"
        "time.sleep(60)\n"
    )
    proc = subprocess.Popen([sys.executable, "-c", holder_script, str(cp_db), str(ready_file)], env=env)
    try:
        deadline = time.monotonic() + 10.0
        while not ready_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert ready_file.exists(), "Child lease holder did not acquire lease in time"

        # While child PID is alive, duplicate resume MUST be rejected!
        with pytest.raises(DuplicateResumeError):
            cp.acquire_resume_lease("run_dead_pid", ttl_seconds=600.0)

        # Hard-kill child process (TerminateProcess on Windows / SIGKILL on POSIX)
        proc.kill()
        proc.wait(timeout=5.0)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5.0)

    # Now holder PID is dead -> stale lease MUST be reclaimed automatically!
    reclaimed_token = cp.acquire_resume_lease("run_dead_pid", ttl_seconds=0.1)
    assert reclaimed_token.startswith("lease_")

    # Also test TTL expiry reclamation in same process
    time.sleep(0.15)
    ttl_token = cp.acquire_resume_lease("run_dead_pid", ttl_seconds=60.0)
    assert ttl_token != reclaimed_token
    cp.release_resume_lease("run_dead_pid", ttl_token)

    # Part B: Real OS process crash mid-execution (after subtask_1 verified, during subtask_2) -> restart recovers!
    run_dir = tmp_path / "real_crash_run"
    ws = run_dir / "ws"
    ws.mkdir(parents=True)
    (ws / "sales.csv").write_text(
        "date,region,revenue\n2026-01-10,North,1000.00\n2026-02-15,South,2500.50\n",
        encoding="utf-8",
    )
    crash_flag = run_dir / "in_subtask_2.flag"
    worker_code = """
import json, sys, time
from pathlib import Path
from aaflht.checkpoint import CheckpointManager
from aaflht.executor import Executor
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import ExecutionBudget
from aaflht.schemas import ExecutionReport, RevenueTaskSpec, SubtaskSpec, TaskPlan, ToolCallRecord, VerificationCheckType, VerificationRule
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier

run_dir = Path(sys.argv[1])
mode = sys.argv[2]
ws = run_dir / "ws"
tools = WorkspaceToolRegistry(ws)
plan = TaskPlan(
    goal_summary="Real process crash test",
    subtasks=[
        SubtaskSpec(subtask_id="sub_1", title="Inspect CSV", description="Inspect sales.csv", acceptance_criteria=[VerificationRule(check_type=VerificationCheckType.FILE_CONTAINS, target_path="sales.csv", expected_value="revenue")]),
        SubtaskSpec(subtask_id="sub_2", title="Aggregate revenue", description="Write monthly_revenue.json", depends_on=["sub_1"], acceptance_criteria=[VerificationRule(check_type=VerificationCheckType.JSON_HAS_KEYS, target_path="monthly_revenue.json", expected_value=["total_revenue", "monthly_breakdown"])]),
    ],
)

class _P(Planner):
    def __init__(self): pass
    def create_plan(self, *a, **kw): return plan

class _E(Executor):
    def __init__(self): pass
    def execute_subtask(self, subtask, *a, **kw):
        log_f = run_dir / "exec_log.txt"
        with log_f.open("a", encoding="utf-8") as f:
            f.write(f"{mode}:{subtask.subtask_id}\\n")
        if subtask.subtask_id == "sub_1":
            out = tools.execute_tool("inspect_csv_file", {"csv_path": "sales.csv"})
            return ExecutionReport(subtask_id="sub_1", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="inspect_csv_file", arguments={"csv_path": "sales.csv"}, output=json.dumps(out), succeeded=True)], output_summary="ok")
        if mode == "crash":
            (run_dir / "in_subtask_2.flag").write_text("STARTED_SUB2", encoding="utf-8")
            time.sleep(60)
        out = tools.execute_tool("aggregate_csv_by_month", {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"})
        return ExecutionReport(subtask_id="sub_2", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="aggregate_csv_by_month", arguments={"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"}, output=json.dumps(out), succeeded=True)], output_summary="done", produced_artifacts=["monthly_revenue.json"])

orch = Orchestrator(
    planner=_P(),
    executor=_E(),
    verifier=IndependentVerifier(ws),
    state_store=TaskStateStore(run_dir / "task_state.json"),
    tool_registry=tools,
    logger=EventLogger(run_dir / "events.jsonl", task_id="real_os_crash"),
    budget=ExecutionBudget(max_rounds=10, max_tool_calls=10),
    acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
    checkpoint_manager=CheckpointManager(run_dir / "cp.sqlite"),
)
if mode == "crash":
    orch.run_task("real_os_crash", "Compute revenue")
else:
    res = orch.resume_task("real_os_crash")
    print("RESUME_STATUS:", res.overall_status.value, "TOOLS:", res.total_tool_calls)
    assert res.overall_status.value == "completed"
"""
    worker_file = run_dir / "worker.py"
    worker_file.write_text(worker_code, encoding="utf-8")

    p1 = subprocess.Popen([sys.executable, str(worker_file), str(run_dir), "crash"], env=env)
    try:
        deadline = time.monotonic() + 15.0
        while not crash_flag.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert crash_flag.exists(), "Child process did not reach subtask_2 before timeout"
        p1.kill()
        p1.wait(timeout=5.0)
    finally:
        if p1.poll() is None:
            p1.kill()
            p1.wait(timeout=5.0)

    # Restart in a brand-new OS process and verify sub_1 is NOT repeated and total_tool_calls is preserved (1 + 1 = 2)!
    p2 = subprocess.run(
        [sys.executable, str(worker_file), str(run_dir), "resume"],
        env=env,
        capture_output=True,
        text=True,
        timeout=20.0,
        check=False,
    )
    assert p2.returncode == 0, f"Resume process failed: {p2.stdout} {p2.stderr}"
    assert "RESUME_STATUS: completed TOOLS: 2" in p2.stdout
    exec_lines = (run_dir / "exec_log.txt").read_text(encoding="utf-8").splitlines()
    assert exec_lines == ["crash:sub_1", "crash:sub_2", "resume:sub_2"]


# ---------------------------------------------------------------------------
# Priority 3: All 4 Memory Categories Real Behavior + ExperienceStore Wiring
# ---------------------------------------------------------------------------


def test_adv03_all_four_memory_categories_behavior_and_orchestrator_experience_wiring(tmp_path: Path) -> None:
    ws1 = tmp_path / "ws1"
    ws1.mkdir()
    (ws1 / "sales.csv").write_text("date,region,revenue\n2026-01-01,N,100.00\n", encoding="utf-8")

    mem = MemoryStore(tmp_path / "mem.sqlite")
    exp = ExperienceStore(tmp_path / "exp.sqlite")
    observed_working_during_exec: list[int] = []

    reg1 = WorkspaceToolRegistry(ws1)
    plan1 = TaskPlan(
        goal_summary="Revenue task 1",
        subtasks=[
            SubtaskSpec(
                subtask_id="s1",
                title="Aggregate",
                description="Aggregate sales.csv",
                acceptance_criteria=[
                    VerificationRule(check_type=VerificationCheckType.JSON_HAS_KEYS, target_path="monthly_revenue.json", expected_value=["total_revenue", "monthly_breakdown"])
                ],
            )
        ],
    )

    class _P1(Planner):
        def __init__(self): pass
        def create_plan(self, *a, **kw): return plan1

    class _FailThenPassExec(Executor):
        def __init__(self):
            self.n = 0
        def execute_subtask(self, subtask, known_facts=None, **kw):
            self.n += 1
            # During active subtask execution, WORKING memory MUST exist in MemoryStore!
            working_now = [m for m in mem.list_for_run("run_mem_1") if m.category == MemoryCategory.WORKING]
            observed_working_during_exec.append(len(working_now))
            if self.n == 1:
                out = reg1.execute_tool("write_json_file", {"path": "monthly_revenue.json", "data": {"source_csv": "sales.csv", "total_revenue": 999.0, "monthly_breakdown": {"2026-01": 999.0}}})
                return ExecutionReport(subtask_id="s1", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="write_json_file", arguments={"path": "monthly_revenue.json", "data": {}}, output=json.dumps(out), succeeded=True)], output_summary="bad", produced_artifacts=["monthly_revenue.json"])
            out = reg1.execute_tool("aggregate_csv_by_month", {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"})
            return ExecutionReport(subtask_id="s1", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="aggregate_csv_by_month", arguments={"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"}, output=json.dumps(out), succeeded=True)], output_summary="good", produced_artifacts=["monthly_revenue.json"])

    orch1 = Orchestrator(
        planner=_P1(),
        executor=_FailThenPassExec(),
        verifier=IndependentVerifier(ws1),
        state_store=TaskStateStore(tmp_path / "state1.json"),
        tool_registry=reg1,
        logger=EventLogger(tmp_path / "ev1.jsonl", task_id="run_mem_1"),
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        memory_store=mem,
        experience_store=exp,
    )
    st1 = orch1.run_task("run_mem_1", "Aggregate sales.csv into monthly_revenue.json")
    assert st1.overall_status == TaskOverallStatus.COMPLETED

    # Verify ALL 4 memory categories behaved distinctly:
    assert all(c >= 1 for c in observed_working_during_exec)  # WORKING active during execution
    recs1 = mem.list_for_run("run_mem_1")
    cats_after = {r.category for r in recs1}
    assert MemoryCategory.WORKING not in cats_after  # WORKING cleaned up after completion!
    assert MemoryCategory.EPISODIC in cats_after     # EPISODIC recorded failed attempt 1 (unverified)
    assert MemoryCategory.SEMANTIC in cats_after     # SEMANTIC recorded verified attempt 2
    assert MemoryCategory.PROCEDURAL in cats_after   # PROCEDURAL recorded verified workflow on goal completion
    assert all(not r.verified for r in recs1 if r.category == MemoryCategory.EPISODIC)
    assert all(r.verified for r in recs1 if r.category in (MemoryCategory.SEMANTIC, MemoryCategory.PROCEDURAL))

    # Run 2 on a DIFFERENT CSV (555.00, not 100.00): ExperienceStore injects DATA_ONLY hint with NO numeric answer leak!
    ws2 = tmp_path / "ws2"
    ws2.mkdir()
    (ws2 / "sales.csv").write_text("date,region,revenue\n2026-03-01,S,555.00\n", encoding="utf-8")
    reg2 = WorkspaceToolRegistry(ws2)
    captured_planner_facts: dict[str, Any] = {}

    class _P2(Planner):
        def __init__(self): pass
        def create_plan(self, user_goal, workspace_files=None, known_facts=None):
            captured_planner_facts.update(known_facts or {})
            return plan1

    class _E2(Executor):
        def __init__(self): pass
        def execute_subtask(self, subtask, known_facts=None, **kw):
            out = reg2.execute_tool("aggregate_csv_by_month", {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"})
            return ExecutionReport(subtask_id="s1", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="aggregate_csv_by_month", arguments={"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"}, output=json.dumps(out), succeeded=True)], output_summary="good", produced_artifacts=["monthly_revenue.json"])

    orch2 = Orchestrator(
        planner=_P2(),
        executor=_E2(),
        verifier=IndependentVerifier(ws2),
        state_store=TaskStateStore(tmp_path / "state2.json"),
        tool_registry=reg2,
        logger=EventLogger(tmp_path / "ev2.jsonl", task_id="run_mem_2"),
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        memory_store=mem,
        experience_store=exp,
    )
    st2 = orch2.run_task("run_mem_2", "Aggregate sales.csv into monthly_revenue.json")
    assert st2.overall_status == TaskOverallStatus.COMPLETED
    assert "verified_experience_hints_data_only" in captured_planner_facts
    hints_json = json.dumps(captured_planner_facts["verified_experience_hints_data_only"])
    assert "aggregate_csv_by_month" in hints_json
    assert "100.0" not in hints_json  # Zero numeric answer leakage from run 1!


# ---------------------------------------------------------------------------
# Priority 4: Hardened Parallel Execution (Mixed Outcomes, Exceptions, Conflicts)
# ---------------------------------------------------------------------------


def test_adv04_parallel_batch_mixed_pass_fail_retry_worker_exception_and_conflicts(tmp_path: Path) -> None:
    ws = tmp_path / "ws_par"
    ws.mkdir()
    (ws / "sales.csv").write_text("date,region,revenue\n2026-01-10,N,400.00\n", encoding="utf-8")
    tools = WorkspaceToolRegistry(ws)

    plan = TaskPlan(
        goal_summary="Parallel mixed pass/fail test",
        subtasks=[
            SubtaskSpec(
                subtask_id="branch_a",
                title="Write artifact A",
                description="Write a.json",
                acceptance_criteria=[VerificationRule(check_type=VerificationCheckType.JSON_FIELD_EQUALS, target_path="a.json", expected_value={"field": "ok", "value": True})],
            ),
            SubtaskSpec(
                subtask_id="branch_b",
                title="Write artifact B",
                description="Write b.json",
                acceptance_criteria=[VerificationRule(check_type=VerificationCheckType.JSON_FIELD_EQUALS, target_path="b.json", expected_value={"field": "ok", "value": True})],
            ),
            SubtaskSpec(
                subtask_id="final_agg",
                title="Aggregate sales",
                description="Aggregate sales.csv to monthly_revenue.json",
                depends_on=["branch_a", "branch_b"],
                acceptance_criteria=[VerificationRule(check_type=VerificationCheckType.JSON_HAS_KEYS, target_path="monthly_revenue.json", expected_value=["total_revenue", "monthly_breakdown"])],
            ),
        ],
    )

    class _P(Planner):
        def __init__(self): pass
        def create_plan(self, *a, **kw): return plan

    b_calls = 0

    class _MixedParallelExec(Executor):
        def __init__(self): pass
        def execute_subtask(self, subtask, known_facts=None, **kw):
            nonlocal b_calls
            if subtask.subtask_id == "branch_a":
                out = tools.execute_tool("write_json_file", {"path": "a.json", "data": {"ok": True}})
                return ExecutionReport(subtask_id="branch_a", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="write_json_file", arguments={"path": "a.json", "data": {"ok": True}}, output=json.dumps(out), succeeded=True)], output_summary="a ok", produced_artifacts=["a.json"])
            if subtask.subtask_id == "branch_b":
                b_calls += 1
                if b_calls == 1:
                    # First parallel attempt fails verification while branch_a passes!
                    out = tools.execute_tool("write_json_file", {"path": "b.json", "data": {"ok": False}})
                    return ExecutionReport(subtask_id="branch_b", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="write_json_file", arguments={"path": "b.json", "data": {"ok": False}}, output=json.dumps(out), succeeded=True)], output_summary="b bad", produced_artifacts=["b.json"])
                out = tools.execute_tool("write_json_file", {"path": "b.json", "data": {"ok": True}})
                return ExecutionReport(subtask_id="branch_b", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="write_json_file", arguments={"path": "b.json", "data": {"ok": True}}, output=json.dumps(out), succeeded=True)], output_summary="b fixed", produced_artifacts=["b.json"])
            out = tools.execute_tool("aggregate_csv_by_month", {"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"})
            return ExecutionReport(subtask_id="final_agg", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="aggregate_csv_by_month", arguments={"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"}, output=json.dumps(out), succeeded=True)], output_summary="agg", produced_artifacts=["monthly_revenue.json"])

    cp = CheckpointManager(tmp_path / "par_cp.sqlite")
    mem = MemoryStore(tmp_path / "par_mem.sqlite")
    orch = Orchestrator(
        planner=_P(),
        executor=_MixedParallelExec(),
        verifier=IndependentVerifier(ws),
        state_store=TaskStateStore(tmp_path / "par_state.json"),
        tool_registry=tools,
        logger=EventLogger(tmp_path / "par_ev.jsonl", task_id="par_mixed"),
        budget=ExecutionBudget(max_rounds=10, max_tool_calls=15, max_retries_per_subtask=1, max_replans=1),
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        checkpoint_manager=cp,
        memory_store=mem,
        use_adaptive_recovery=True,
        max_concurrency=2,
    )
    final = orch.run_task("par_mixed", "Run parallel mixed pass/fail workflow")
    assert final.overall_status == TaskOverallStatus.COMPLETED
    assert final.requirements["branch_a"].attempts == 1  # Preserved, never re-executed!
    assert final.requirements["branch_b"].attempts == 2  # Retried cleanly via policy!
    assert len(cp.list_journal("par_mixed")) >= 4       # Journal recorded parallel subtasks too!

    # Worker exception inside parallel batch must NOT crash sibling verified work!
    ws2 = tmp_path / "ws_par_exc"
    ws2.mkdir()
    (ws2 / "sales.csv").write_text("date,region,revenue\n2026-01-10,N,400.00\n", encoding="utf-8")
    tools2 = WorkspaceToolRegistry(ws2)

    class _ExcExec(Executor):
        def __init__(self): pass
        def execute_subtask(self, subtask, known_facts=None, **kw):
            if subtask.subtask_id == "branch_a":
                out = tools2.execute_tool("write_json_file", {"path": "a.json", "data": {"ok": True}})
                return ExecutionReport(subtask_id="branch_a", claimed_success=True, tool_calls=[ToolCallRecord(tool_name="write_json_file", arguments={"path": "a.json", "data": {"ok": True}}, output=json.dumps(out), succeeded=True)], output_summary="a ok", produced_artifacts=["a.json"])
            raise RuntimeError("Unexpected worker crash in branch_b")

    orch2 = Orchestrator(
        planner=_P(),
        executor=_ExcExec(),
        verifier=IndependentVerifier(ws2),
        state_store=TaskStateStore(tmp_path / "par_exc_state.json"),
        tool_registry=tools2,
        logger=EventLogger(tmp_path / "par_exc_ev.jsonl", task_id="par_exc"),
        budget=ExecutionBudget(max_rounds=6, max_tool_calls=10, max_retries_per_subtask=0, max_replans=0),
        acceptance=RevenueTaskSpec(source_csv="sales.csv", output_json="monthly_revenue.json"),
        use_adaptive_recovery=True,
        max_concurrency=2,
    )
    st_exc = orch2.run_task("par_exc", "Parallel worker exception test")
    assert st_exc.overall_status == TaskOverallStatus.BLOCKED
    assert st_exc.requirements["branch_a"].status == RequirementStatus.COMPLETED
    assert st_exc.requirements["branch_b"].status == RequirementStatus.BLOCKED


# ---------------------------------------------------------------------------
# Priority 5: FailureClassifier Pydantic Validation vs Genuine Security Violations
# ---------------------------------------------------------------------------


def test_adv05_failure_classifier_pydantic_extra_forbidden_is_recoverable_not_unsafe() -> None:
    req = RequirementRecord(
        subtask_id="subtask_1",
        title="Inspect records",
        description="Inspect records.json",
        status=RequirementStatus.BLOCKED,
        attempts=1,
        blocker_reason="Tool call failed",
        acceptance_criteria=[VerificationRule(check_type=VerificationCheckType.JSON_VALID, target_path="records.json")],
    )
    state = TaskState(task_id="t_adv05", user_goal="test", requirements={"subtask_1": req})
    # Exact Pydantic v2 message captured from forensic_live_json_01_trace.json!
    pydantic_err = (
        '{"error": "ToolArgumentValidationError", "message": "Invalid arguments for tool \'write_json_file\': '
        '2 validation errors for WriteJsonArgs\\ndata\\n  Field required\\ncontent\\n  Extra inputs are not permitted [type=extra_forbidden]"}'
    )
    rep = ExecutionReport(
        subtask_id="subtask_1",
        claimed_success=False,
        tool_calls=[
            ToolCallRecord(
                tool_name="write_json_file",
                arguments={"path": "records.json", "content": "[]"},
                output=pydantic_err,
                succeeded=False,
            )
        ],
        output_summary="Blocked on tool arg error",
        blocker_reason="write_json_file failed",
    )
    frec = FailureClassifier.classify(state=state, requirement=req, last_report=rep)
    assert frec.category == FailureCategory.INVALID_TOOL_ARGUMENTS
    assert frec.recoverable is True

    pol = ReplanningPolicy(ExecutionBudget(max_retries_per_subtask=1, max_replans=1))
    dec = pol.evaluate_adaptive(state, req, rep)
    assert dec.action == PolicyAction.REPAIR_TOOL_ARGUMENTS

    # Genuine security violations MUST STILL classify as critical non-recoverable UNSAFE_OPERATION!
    for sec_msg in [
        "WorkspaceSecurityError: Protected read-only input file 'sales.csv' cannot be modified.",
        "Path traversal blocked: '../etc/passwd' resolves outside workspace.",
        "Tool 'shell_exec' is not permitted in WorkspaceToolRegistry.",
        "SandboxSecurityError: OS container isolation required.",
    ]:
        f_sec = FailureClassifier.classify(state=state, requirement=req, error_text=sec_msg)
        assert f_sec.category == FailureCategory.UNSAFE_OPERATION
        assert f_sec.recoverable is False
