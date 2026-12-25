import json
import pytest
from aaflht.verifier import IndependentVerifier
from aaflht.schemas import VerificationRule
from aaflht.state_store import TaskStateStore, StateStoreError

def rule():
    return VerificationRule(check_type='json_has_keys',target_path='report.json',expected_value=['total_revenue','monthly_breakdown'])

def test_missing_source_fails_closed(tmp_path):
    (tmp_path/'report.json').write_text(json.dumps({'total_revenue':'wrong','monthly_breakdown':42}))
    assert not IndependentVerifier(tmp_path).run_single_check(rule()).passed

def test_report_cannot_select_fabricated_source(tmp_path):
    (tmp_path/'sales.csv').write_text('date,revenue\n2026-01-01,10\n')
    verifier=IndependentVerifier(tmp_path)
    (tmp_path/'fake.csv').write_text('date,revenue\n2026-01-01,99\n')
    (tmp_path/'report.json').write_text(json.dumps({'source_csv':'fake.csv','total_revenue':99,'monthly_breakdown':{'2026-01':99}}))
    assert not verifier.run_single_check(rule()).passed

def test_source_mutation_rejected(tmp_path):
    (tmp_path/'sales.csv').write_text('date,revenue\n2026-01-01,10\n')
    verifier=IndependentVerifier(tmp_path)
    (tmp_path/'sales.csv').write_text('date,revenue\n2026-01-01,99\n')
    (tmp_path/'report.json').write_text(json.dumps({'total_revenue':99,'monthly_breakdown':{'2026-01':99}}))
    assert not verifier.run_single_check(rule()).passed

def test_initialization_preserves_existing_bytes(tmp_path):
    p=tmp_path/'state.json';p.write_text('user data')
    with pytest.raises(StateStoreError):TaskStateStore(p).initialize_task('new','goal')
    assert p.read_text()=='user data'

def test_executor_tool_budget_stops_before_second_write(tmp_path):
    from tests.test_orchestrator import ScriptedOrchestratorLLM, _standard_two_step_plan
    from aaflht.schemas import TaskPlan
    from aaflht.executor import Executor
    from aaflht.tools import WorkspaceToolRegistry
    call=lambda path: dict(action_type='call_tool',thought='write',tool_name='write_json_file',tool_arguments={'path':path,'data':{}})
    llm=ScriptedOrchestratorLLM([], [call('first.json'),call('second.json')])
    executor=Executor(llm,WorkspaceToolRegistry(tmp_path))
    report=executor.execute_subtask(TaskPlan.model_validate(_standard_two_step_plan()).subtasks[1],max_tool_calls=1)
    assert len(report.tool_calls)==1
    assert report.budget_exceeded_reason
    assert not (tmp_path/'second.json').exists()

def test_untrusted_facts_not_in_planner_context(tmp_path):
    from tests.test_state_store import _build_sample_plan
    from aaflht.schemas import ExecutionReport
    from aaflht.planner import Planner
    from tests.test_orchestrator import ScriptedOrchestratorLLM, _standard_two_step_plan
    store=TaskStateStore(tmp_path/'state.json');store.initialize_task('t','goal');store.apply_plan(_build_sample_plan())
    store.record_execution_report(ExecutionReport(subtask_id='subtask_1',claimed_success=True,output_summary='claimed',discovered_facts={'poison':'FABRICATED_SECRET'}))
    llm=ScriptedOrchestratorLLM([_standard_two_step_plan()],[])
    Planner(llm).replan(store.load(),'retry')
    assert 'FABRICATED_SECRET' not in llm.planner_prompts[0]

def test_unchecked_artifact_stays_unverified(tmp_path):
    from tests.test_state_store import _build_sample_plan
    from aaflht.schemas import ExecutionReport,VerificationEvidence,VerificationCheckResult
    store=TaskStateStore(tmp_path/'state.json');store.initialize_task('t','goal');store.apply_plan(_build_sample_plan())
    store.record_execution_report(ExecutionReport(subtask_id='subtask_1',claimed_success=True,output_summary='claim',produced_artifacts=['phantom.json']))
    store.record_verification_outcome(VerificationEvidence(subtask_id='subtask_1',passed=True,check_results=[VerificationCheckResult(check_type='file_exists',target_path='sales.csv',passed=True,details='exists')],summary='passed'))
    assert not store.load().artifacts['phantom.json'].verified

def test_json_valid_cannot_bypass_revenue_check(tmp_path):
    (tmp_path/'sales.csv').write_text('date,revenue\n2026-01-01,10\n')
    (tmp_path/'report.json').write_text(json.dumps({'total_revenue':99,'monthly_breakdown':{'2026-01':99}}))
    from aaflht.schemas import SubtaskSpec
    task=SubtaskSpec(subtask_id='s',title='report',description='report',acceptance_criteria=[VerificationRule(check_type='json_valid',target_path='report.json')])
    assert not IndependentVerifier(tmp_path).verify_subtask(task).passed

def test_orchestrator_classifies_model_failure(tmp_path):
    from aaflht.orchestrator import Orchestrator
    from aaflht.planner import Planner
    from aaflht.executor import Executor
    from aaflht.tools import WorkspaceToolRegistry
    from aaflht.logger import EventLogger
    from aaflht.llm_client import LLMOutputValidationError
    class Broken:
        def generate_structured(self,**kwargs):raise LLMOutputValidationError('bad model JSON')
    registry=WorkspaceToolRegistry(tmp_path/'ws');model=Broken()
    runner=Orchestrator(planner=Planner(model),executor=Executor(model,registry),verifier=IndependentVerifier(registry.workspace_dir),state_store=TaskStateStore(tmp_path/'state.json'),tool_registry=registry,logger=EventLogger(tmp_path/'events.jsonl','t'))
    state=runner.run_task('t','goal')
    assert state.overall_status.value=='blocked'
    assert runner.logger.read_events()[-1].event_type=='task_failed'

def test_orchestrator_enforces_tool_limit(tmp_path):
    from tests.test_orchestrator import ScriptedOrchestratorLLM,_standard_two_step_plan,SAMPLE_SALES_CSV
    from aaflht.orchestrator import Orchestrator
    from aaflht.planner import Planner
    from aaflht.executor import Executor
    from aaflht.tools import WorkspaceToolRegistry
    from aaflht.logger import EventLogger
    from aaflht.policy import ExecutionBudget
    registry=WorkspaceToolRegistry(tmp_path/'ws');registry.execute_tool('write_text_file',{'path':'sales.csv','content':SAMPLE_SALES_CSV})
    plan=_standard_two_step_plan();plan['subtasks']=plan['subtasks'][1:]
    call=dict(action_type='call_tool',thought='aggregate',tool_name='aggregate_csv_by_month',tool_arguments={'csv_path':'sales.csv','output_json_path':'monthly_revenue.json'})
    model=ScriptedOrchestratorLLM([plan],[call,call,dict(action_type='finish_subtask',thought='done')])
    runner=Orchestrator(planner=Planner(model),executor=Executor(model,registry),verifier=IndependentVerifier(registry.workspace_dir),state_store=TaskStateStore(tmp_path/'state.json'),tool_registry=registry,logger=EventLogger(tmp_path/'events.jsonl','t'),budget=ExecutionBudget(max_tool_calls=1))
    state=runner.run_task('t','goal')
    assert state.overall_status.value=='budget_exceeded'
    assert state.total_tool_calls==1
    assert runner.logger.read_events()[-1].event_type=='budget_exceeded'

def test_planner_receives_trusted_input_metadata():
    from tests.test_orchestrator import ScriptedOrchestratorLLM,_standard_two_step_plan
    from aaflht.planner import Planner
    model=ScriptedOrchestratorLLM([_standard_two_step_plan()],[])
    Planner(model).create_plan('report',['sales.csv'],known_facts={'csv_headers':{'sales.csv':['date','region','revenue']}})
    assert 'region' in model.planner_prompts[0]

def test_unverified_replan_request_does_not_control_policy(tmp_path):
    from tests.test_state_store import _build_sample_plan
    from aaflht.schemas import ExecutionReport,VerificationEvidence,VerificationCheckResult
    from aaflht.policy import ReplanningPolicy
    store=TaskStateStore(tmp_path/'state.json');store.initialize_task('t','goal');store.apply_plan(_build_sample_plan())
    report=ExecutionReport(subtask_id='subtask_1',claimed_success=True,output_summary='done',discovered_facts={'requires_replan':True})
    store.record_execution_report(report)
    req=store.record_verification_outcome(VerificationEvidence(subtask_id='subtask_1',passed=True,check_results=[VerificationCheckResult(check_type='file_exists',target_path='sales.csv',passed=True,details='exists')],summary='exists'))
    assert ReplanningPolicy().evaluate_post_subtask(store.load(),req,report).action.value=='proceed_next_subtask'

def test_expired_deadline_stops_model_request(monkeypatch):
    from aaflht.llm_client import RUN_DEADLINE, RuntimeBudgetExceeded, remaining_timeout
    monkeypatch.setattr('aaflht.llm_client.time.monotonic',lambda:10.0)
    token=RUN_DEADLINE.set(9.0)
    try:
        with pytest.raises(RuntimeBudgetExceeded):remaining_timeout(120)
    finally:RUN_DEADLINE.reset(token)

def test_request_timeout_cannot_exceed_remaining_budget(monkeypatch):
    from aaflht.llm_client import RUN_DEADLINE, remaining_timeout
    monkeypatch.setattr('aaflht.llm_client.time.monotonic',lambda:10.0)
    token=RUN_DEADLINE.set(12.0)
    try:assert remaining_timeout(120)==2.0
    finally:RUN_DEADLINE.reset(token)


# ---------------------------------------------------------------------------
# Round 2 Remediation Regression Tests (R2-01 through R2-10)
# ---------------------------------------------------------------------------


def test_r2_01_empty_json_object_and_stale_report_rejected(tmp_path):
    from aaflht.executor import Executor
    from aaflht.logger import EventLogger
    from aaflht.orchestrator import Orchestrator
    from aaflht.planner import Planner
    from aaflht.schemas import SubtaskSpec, TaskOverallStatus, TaskPlan
    from aaflht.tools import WorkspaceToolRegistry
    from tests.test_orchestrator import ScriptedOrchestratorLLM

    ws = tmp_path / "ws"
    registry = WorkspaceToolRegistry(ws)
    (ws / "sales.csv").write_text("date,revenue\n2026-01-01,10\n2026-02-01,20\n", encoding="utf-8")
    (ws / "report.json").write_text("{}", encoding="utf-8")

    subtask = SubtaskSpec(
        subtask_id="s",
        title="Calculate revenue",
        description="Compute monthly revenue from sales.csv",
        acceptance_criteria=[VerificationRule(check_type="json_valid", target_path="report.json")],
    )
    verifier = IndependentVerifier(ws)
    assert not verifier.verify_subtask(subtask).passed

    plan = TaskPlan(plan_version=1, goal_summary="Calculate revenue", subtasks=[subtask])
    llm = ScriptedOrchestratorLLM(
        [plan.model_dump(mode="json")],
        [dict(action_type="finish_subtask", thought="already done", produced_artifacts=["report.json"])],
    )
    orch = Orchestrator(
        planner=Planner(llm),
        executor=Executor(llm, registry),
        verifier=verifier,
        state_store=TaskStateStore(tmp_path / "state.json"),
        tool_registry=registry,
        logger=EventLogger(tmp_path / "events.jsonl", "t"),
    )
    state = orch.run_task("t", "Calculate monthly revenue into report.json")
    assert state.overall_status != TaskOverallStatus.COMPLETED
    assert state.artifacts["report.json"].verified is False


def test_r2_02_non_json_extension_cannot_bypass_revenue_verification(tmp_path):
    from aaflht.schemas import SubtaskSpec

    (tmp_path / "sales.csv").write_text("date,revenue\n2026-01-01,10\n2026-02-01,20\n", encoding="utf-8")
    (tmp_path / "report.txt").write_text(json.dumps({"total_revenue": 99}), encoding="utf-8")
    subtask = SubtaskSpec(
        subtask_id="s",
        title="Calculate revenue",
        description="Compute monthly revenue from sales.csv",
        acceptance_criteria=[VerificationRule(check_type="json_valid", target_path="report.txt")],
    )
    assert not IndependentVerifier(tmp_path).verify_subtask(subtask).passed


def test_r2_03_large_number_relative_tolerance_rejected(tmp_path):
    from aaflht.schemas import SubtaskSpec

    (tmp_path / "sales.csv").write_text("date,revenue\n2026-01-01,1000000000000\n", encoding="utf-8")
    (tmp_path / "report.json").write_text(
        json.dumps(
            {
                "total_revenue": 1000000000500,
                "monthly_breakdown": {"2026-01": 1000000000500},
            }
        ),
        encoding="utf-8",
    )
    subtask = SubtaskSpec(
        subtask_id="s",
        title="Calculate revenue",
        description="Compute monthly revenue from sales.csv",
        acceptance_criteria=[rule()],
    )
    assert not IndependentVerifier(tmp_path).verify_subtask(subtask).passed


def test_r2_04_fabricated_source_csv_provenance_with_correct_numbers_rejected(tmp_path):
    from aaflht.schemas import SubtaskSpec

    (tmp_path / "sales.csv").write_text("date,revenue\n2026-01-01,10\n2026-02-01,20\n", encoding="utf-8")
    (tmp_path / "report.json").write_text(
        json.dumps(
            {
                "source_csv": "invented.csv",
                "total_revenue": 30,
                "monthly_breakdown": {"2026-01": 10, "2026-02": 20},
            }
        ),
        encoding="utf-8",
    )
    subtask = SubtaskSpec(
        subtask_id="s",
        title="Calculate revenue",
        description="Compute monthly revenue from sales.csv",
        acceptance_criteria=[rule()],
    )
    assert not IndependentVerifier(tmp_path).verify_subtask(subtask).passed


def test_r2_05_concurrent_initialization_and_stale_writer_protection(tmp_path):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    state_path = tmp_path / "race_state.json"
    barrier = threading.Barrier(2)
    lock = threading.Lock()

    class RaceStore(TaskStateStore):
        def _save(self, state):
            barrier.wait(timeout=10)
            with lock:
                super()._save(state)

    def init_worker(idx: int) -> str:
        try:
            RaceStore(state_path).initialize_task(str(idx), "goal")
            return "success"
        except Exception as exc:
            return type(exc).__name__

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(init_worker, [1, 2]))
    assert results.count("success") == 1

    # Stale cached writer test
    stale_path = tmp_path / "stale_state.json"
    store_a = TaskStateStore(stale_path)
    store_a.initialize_task("t", "goal")
    store_b = TaskStateStore(stale_path)
    store_b.load()
    store_a.record_fact("first", 1, verified=True)
    store_b.record_fact("second", 2, verified=True)
    reloaded = TaskStateStore(stale_path).load()
    assert reloaded.facts.get("first") == 1
    assert reloaded.facts.get("second") == 2
    assert reloaded.verified_facts.get("first") == 1
    assert reloaded.verified_facts.get("second") == 2


def test_r2_06_and_r2_07_artifact_canonicalization_and_digest_revalidation(tmp_path):
    from aaflht.schemas import ExecutionReport, SubtaskSpec, TaskOverallStatus, TaskPlan

    (tmp_path / "report.json").write_text("{}", encoding="utf-8")
    spec = SubtaskSpec(
        subtask_id="s",
        title="report",
        description="report",
        acceptance_criteria=[VerificationRule(check_type="json_valid", target_path="report.json")],
    )
    store = TaskStateStore(tmp_path / "state.json")
    store.initialize_task("t", "goal")
    store.apply_plan(TaskPlan(plan_version=1, goal_summary="goal", subtasks=[spec]))
    store.record_execution_report(
        ExecutionReport(
            subtask_id="s",
            claimed_success=True,
            output_summary="done",
            produced_artifacts=["./report.json", "other.json"],
        )
    )
    store.record_verification_outcome(IndependentVerifier(tmp_path).verify_subtask(spec))
    before = store.load()
    assert "report.json" in before.artifacts
    assert before.artifacts["report.json"].verified is True
    assert before.artifacts["other.json"].verified is False
    assert before.artifacts["report.json"].sha256_hash is not None

    # Mutate verified artifact on disk -> reload must invalidate verification and completion
    (tmp_path / "report.json").write_text("broken", encoding="utf-8")
    after = TaskStateStore(tmp_path / "state.json").load()
    assert after.artifacts["report.json"].verified is False
    assert after.overall_status != TaskOverallStatus.COMPLETED


def test_r2_08_unexpected_runtime_and_value_errors_classified_and_logged(tmp_path):
    from aaflht.executor import Executor
    from aaflht.logger import EventLogger
    from aaflht.orchestrator import Orchestrator
    from aaflht.planner import Planner
    from aaflht.tools import WorkspaceToolRegistry

    for idx, err in enumerate([ValueError("malformed transport body"), RuntimeError("unexpected failure")]):
        run_dir = tmp_path / f"err_{idx}"
        run_dir.mkdir()
        registry = WorkspaceToolRegistry(run_dir / "ws")

        class CrashingModel:
            def generate_structured(self, **kwargs):
                raise err

        model = CrashingModel()
        orch = Orchestrator(
            planner=Planner(model),
            executor=Executor(model, registry),
            verifier=IndependentVerifier(registry.workspace_dir),
            state_store=TaskStateStore(run_dir / "state.json"),
            tool_registry=registry,
            logger=EventLogger(run_dir / "events.jsonl", "t"),
        )
        state = orch.run_task("t", "goal")
        assert state.overall_status.value == "blocked"
        assert orch.logger.read_events()[-1].event_type == "task_failed"


def test_r2_09_fact_promotion_requires_evidence_and_blocker_text_quarantined(tmp_path):
    from aaflht.planner import Planner
    from aaflht.schemas import ExecutionReport, TaskPlan
    from tests.test_orchestrator import ScriptedOrchestratorLLM, _standard_two_step_plan

    store = TaskStateStore(tmp_path / "state.json")
    store.initialize_task("t", "goal")
    store.apply_plan(TaskPlan.model_validate(_standard_two_step_plan()))
    store.record_fact("false_claim", 99)
    loaded = store.load()
    assert "false_claim" not in loaded.verified_facts
    assert loaded.facts["false_claim"] == 99

    store.record_execution_report(
        ExecutionReport(
            subtask_id="subtask_1",
            claimed_success=False,
            output_summary="bad",
            blocker_reason="UNTRUSTED_MARKER: source total is 999",
            discovered_facts={"poison": "SECRET"},
        )
    )
    llm = ScriptedOrchestratorLLM([_standard_two_step_plan()], [])
    Planner(llm).replan(store.load(), "blocker")
    assert "SECRET" not in llm.planner_prompts[0]
    assert "UNTRUSTED_MARKER" not in llm.planner_prompts[0]


def test_r2_10_zero_tool_call_budget_supported_and_enforced(tmp_path):
    from aaflht.executor import Executor
    from aaflht.logger import EventLogger
    from aaflht.orchestrator import Orchestrator
    from aaflht.planner import Planner
    from aaflht.policy import ExecutionBudget
    from aaflht.tools import WorkspaceToolRegistry
    from tests.test_orchestrator import SAMPLE_SALES_CSV, ScriptedOrchestratorLLM, _standard_two_step_plan

    budget = ExecutionBudget(max_tool_calls=0)
    assert budget.max_tool_calls == 0

    registry = WorkspaceToolRegistry(tmp_path / "ws")
    registry.execute_tool("write_text_file", {"path": "sales.csv", "content": SAMPLE_SALES_CSV})
    plan = _standard_two_step_plan()
    plan["subtasks"] = plan["subtasks"][1:]
    call = dict(
        action_type="call_tool",
        thought="aggregate",
        tool_name="aggregate_csv_by_month",
        tool_arguments={"csv_path": "sales.csv", "output_json_path": "monthly_revenue.json"},
    )
    model = ScriptedOrchestratorLLM([plan], [call])
    orch = Orchestrator(
        planner=Planner(model),
        executor=Executor(model, registry),
        verifier=IndependentVerifier(registry.workspace_dir),
        state_store=TaskStateStore(tmp_path / "state.json"),
        tool_registry=registry,
        logger=EventLogger(tmp_path / "events.jsonl", "t"),
        budget=budget,
    )
    state = orch.run_task("t", "goal")
    assert state.overall_status.value == "budget_exceeded"
    assert state.total_tool_calls == 0
