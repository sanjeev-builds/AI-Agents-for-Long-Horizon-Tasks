"""Goal completion must be independent of model-selected subtask checks."""
import json
import hashlib
import pytest

from aaflht.executor import Executor
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier
from tests.test_orchestrator import ScriptedOrchestratorLLM, _standard_two_step_plan

SOURCE = 'date,revenue\n2026-01-01,10.00\n2026-02-01,20.00\n'
FINISH = {'action_type':'finish_subtask', 'thought':'Claim success'}


def source_only_plan():
    return {'plan_version':1, 'goal_summary':'Revenue report', 'subtasks':[
        {'subtask_id':'inspect', 'title':'Inspect input', 'description':'Inspect input',
         'acceptance_criteria':[{'check_type':'file_contains','target_path':'sales.csv',
                                 'expected_value':'date,revenue'}]}]}


def make_runner(tmp_path, plans, actions, **kwargs):
    registry = WorkspaceToolRegistry(tmp_path/'workspace')
    (registry.workspace_dir/'sales.csv').write_text(SOURCE, encoding='utf-8')
    model = ScriptedOrchestratorLLM(plans, actions)
    orch = Orchestrator(planner=Planner(model), executor=Executor(model,registry),
        verifier=IndependentVerifier(registry.workspace_dir),
        state_store=TaskStateStore(tmp_path/'state.json'), tool_registry=registry,
        logger=EventLogger(tmp_path/'events.jsonl','t'), **kwargs)
    return orch


def test_u01_initial_source_only_plan_cannot_complete(tmp_path):
    orch=make_runner(tmp_path,[source_only_plan()],[FINISH])
    state=orch.run_task('t','Write monthly_revenue.json from sales.csv')
    assert state.overall_status.value != 'completed'
    assert state.requirements['inspect'].status.value == 'completed'
    assert not (orch.tool_registry.workspace_dir/'monthly_revenue.json').exists()
    assert not any(e.event_type=='task_completed' for e in orch.logger.read_events())
    assert not state.goal_verification.verification.passed


def correct_report(orch):
    orch.tool_registry.execute_tool('aggregate_csv_by_month', {
        'csv_path':'sales.csv','output_json_path':'monthly_revenue.json'})


def test_valid_original_contract_passes_and_persists(tmp_path):
    orch=make_runner(tmp_path,[source_only_plan()],[FINISH])
    correct_report(orch)
    state=orch.run_task('t','This text does not define acceptance requirements')
    assert state.overall_status.value == 'completed'
    assert state.goal_verification.verification.passed
    contract=state.acceptance_contract
    assert contract.source_sha256 == hashlib.sha256((orch.tool_registry.workspace_dir/'sales.csv').read_bytes()).hexdigest()
    assert state.goal_verification.contract_sha256 == contract.fingerprint()
    assert state.goal_verification.output_sha256 == state.artifacts[contract.output_json].sha256_hash
    assert orch.state_store.load().acceptance_contract == contract
    assert orch.logger.read_events()[-2].event_type == 'goal_verification_completed'
    assert orch.logger.read_events()[-1].event_type == 'task_completed'


@pytest.mark.parametrize('mutation', ['missing','malformed','source','wrong_identity','wrong_months','null_identity','bool_total','duplicate_json'])
def test_final_contract_rejects_bad_files(tmp_path, mutation, monkeypatch):
    orch=make_runner(tmp_path,[source_only_plan()],[FINISH])
    correct_report(orch)
    output=orch.tool_registry.workspace_dir/'monthly_revenue.json'
    report=json.loads(output.read_text())
    if mutation=='missing': output.unlink()
    elif mutation=='malformed': output.write_text('{broken')
    elif mutation=='source': (orch.tool_registry.workspace_dir/'sales.csv').write_text(SOURCE.replace('10.00','99.00'))
    elif mutation=='duplicate_json': output.write_text('{"source_csv":"sales.csv","total_revenue":999,"total_revenue":30,"monthly_breakdown":{"2026-01":10,"2026-02":20}}')
    else:
        if mutation=='wrong_identity': report['source_csv']='other.csv'
        if mutation=='null_identity': report['source_csv']=None
        if mutation=='wrong_months': report['monthly_breakdown']={'2026-01':30}
        if mutation=='bool_total': report['total_revenue']=True
        output.write_text(json.dumps(report))
    saved=[]
    original=orch.state_store._save
    def capture(state):
        saved.append(state.overall_status.value)
        original(state)
    monkeypatch.setattr(orch.state_store,'_save',capture)
    state=orch.run_task('t','Whatever the model says')
    assert state.overall_status.value != 'completed'
    assert 'completed' not in saved
    assert not any(e.event_type=='task_completed' for e in orch.logger.read_events())


@pytest.mark.parametrize('target', ['source','output'])
def test_post_completion_mutation_invalidates_contract(tmp_path, target):
    orch=make_runner(tmp_path,[source_only_plan()],[FINISH])
    correct_report(orch)
    state=orch.run_task('t','Goal')
    assert state.overall_status.value=='completed'
    path=state.acceptance_contract.source_csv if target=='source' else state.acceptance_contract.output_json
    (orch.tool_registry.workspace_dir/path).write_text('corrupted')
    loaded=TaskStateStore(orch.state_store.state_file_path).load()
    assert loaded.overall_status.value!='completed'
    assert loaded.goal_verification is None


def test_no_contract_is_explicitly_blocked(tmp_path):
    orch=make_runner(tmp_path,[],[],acceptance=None)
    state=orch.run_task('t','No contract')
    assert state.overall_status.value=='blocked'
    assert 'No supported task-level' in state.facts['failure_reason']


def test_contract_is_frozen_and_cannot_be_replaced_on_save(tmp_path):
    from aaflht.schemas import RevenueTaskSpec
    from aaflht.state_store import StateStoreError
    orch=make_runner(tmp_path,[source_only_plan()],[FINISH])
    state=orch.run_task('t','Goal')
    with pytest.raises(ValueError):
        state.acceptance_contract.output_json='different.json'
    state.acceptance_contract=state.acceptance_contract.model_copy(update={'output_json':'different.json'})
    before=orch.state_store.state_file_path.read_bytes()
    with pytest.raises(StateStoreError,match='immutable'):
        orch.state_store._save(state)
    assert orch.state_store.state_file_path.read_bytes()==before
    with pytest.raises(ValueError): RevenueTaskSpec(kind='unsupported')


def test_changed_files_between_verification_and_commit_cannot_complete(tmp_path, monkeypatch):
    orch=make_runner(tmp_path,[source_only_plan()],[FINISH])
    correct_report(orch)
    original=orch.state_store.record_goal_verification
    def mutate(goal, **kwargs):
        (orch.tool_registry.workspace_dir/'monthly_revenue.json').write_text('{}')
        return original(goal, **kwargs)
    monkeypatch.setattr(orch.state_store,'record_goal_verification',mutate)
    state=orch.run_task('t','Goal')
    assert state.overall_status.value!='completed'
    assert not any(e.event_type=='task_completed' for e in orch.logger.read_events())


def test_explicit_custom_contract_works_with_multiple_sources(tmp_path):
    from aaflht.schemas import RevenueTaskSpec
    plan=source_only_plan()
    orch=make_runner(tmp_path,[plan],[FINISH],acceptance=RevenueTaskSpec(source_csv='other.csv',output_json='report.txt'))
    (orch.tool_registry.workspace_dir/'other.csv').write_text('date,revenue\n2026-03-01,7\n')
    # Construct verifier after all trusted inputs exist, as at application startup.
    orch.verifier=IndependentVerifier(orch.tool_registry.workspace_dir)
    orch.tool_registry.execute_tool('aggregate_csv_by_month',{'csv_path':'other.csv','output_json_path':'report.txt'})
    state=orch.run_task('t','Arbitrary text')
    assert state.overall_status.value=='completed'
    assert state.acceptance_contract.source_csv=='other.csv'
    assert state.acceptance_contract.output_json=='report.txt'
    assert not (orch.tool_registry.workspace_dir/'monthly_revenue.json').exists()


def test_u02_replan_cannot_drop_report_obligation(tmp_path):
    orch=make_runner(tmp_path,[_standard_two_step_plan(),source_only_plan()],
                     [FINISH,FINISH,FINISH,FINISH])
    state=orch.run_task('t','Write monthly_revenue.json from sales.csv')
    assert state.overall_status.value != 'completed'
    assert state.replan_count == 1
    assert state.requirements['subtask_1'].status.value == 'completed'
    assert state.requirements['subtask_1'].attempts == 1
    assert not any(e.event_type=='task_completed' for e in orch.logger.read_events())
    initial=orch.logger.read_events()[0].payload['acceptance_contract']
    assert state.acceptance_contract.model_dump() == initial
    assert not state.goal_verification.verification.passed


def test_correct_subtasks_with_wrong_final_output_cannot_complete(tmp_path):
    orch=make_runner(tmp_path,[source_only_plan()],[FINISH])
    (orch.tool_registry.workspace_dir/'monthly_revenue.json').write_text(json.dumps({
        'source_csv':'sales.csv','total_revenue':999,'monthly_breakdown':{'2026-01':999}}))
    state=orch.run_task('t','Write monthly_revenue.json from sales.csv')
    assert state.overall_status.value != 'completed'
    assert state.requirements['inspect'].status.value == 'completed'
