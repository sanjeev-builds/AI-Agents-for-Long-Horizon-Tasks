"""Independent regressions for the November 13 audit; no live model needed."""
import json
from pathlib import Path

import pytest

from aaflht.executor import Executor
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.schemas import SubtaskSpec, VerificationRule
from aaflht.state_store import TaskStateStore, StateStoreError
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier
from tests.test_orchestrator import ScriptedOrchestratorLLM


def runner(tmp_path, model):
    registry = WorkspaceToolRegistry(tmp_path / 'workspace')
    return Orchestrator(planner=Planner(model), executor=Executor(model, registry),
        verifier=IndependentVerifier(registry.workspace_dir),
        state_store=TaskStateStore(tmp_path / 'state.json'), tool_registry=registry,
        logger=EventLogger(tmp_path / 'events.jsonl', 't'))


def test_duplicate_run_preserves_existing_state_and_log(tmp_path):
    orch = runner(tmp_path, ScriptedOrchestratorLLM([], []))
    orch.state_store.initialize_task('t', 'original goal')
    before = orch.state_store.state_file_path.read_bytes()
    with pytest.raises(StateStoreError):
        orch.run_task('t', 'different goal')
    assert orch.state_store.state_file_path.read_bytes() == before
    assert not orch.logger.log_file_path.exists()


def test_initialization_cannot_replace_a_concurrent_winner(tmp_path, monkeypatch):
    target = tmp_path / 'state.json'
    target.write_text('concurrent winner', encoding='utf-8')
    original_exists = Path.exists
    # Model stale existence observations: atomic publication must still reject it.
    monkeypatch.setattr(Path, 'exists', lambda p: False if p == target else original_exists(p))
    with pytest.raises(StateStoreError):
        TaskStateStore(target).initialize_task('loser', 'goal')
    assert target.read_text(encoding='utf-8') == 'concurrent winner'


def test_revenue_rejects_one_cent_error(tmp_path):
    (tmp_path / 'sales.csv').write_text('date,revenue\n2026-01-01,10.00\n')
    (tmp_path / 'report.json').write_text(json.dumps({
        'total_revenue': 10.01, 'monthly_breakdown': {'2026-01': 10.01}}))
    spec = SubtaskSpec(subtask_id='s', title='Revenue', description='Revenue',
        acceptance_criteria=[VerificationRule(check_type='json_has_keys',
            target_path='report.json', expected_value=['total_revenue','monthly_breakdown'])])
    assert not IndependentVerifier(tmp_path).verify_subtask(spec).passed


def test_multiple_inputs_cannot_be_selected_by_output(tmp_path):
    (tmp_path / 'sales.csv').write_text('date,revenue\n2026-01-01,10\n')
    (tmp_path / 'other.csv').write_text('date,revenue\n2026-01-01,99\n')
    (tmp_path / 'report.json').write_text(json.dumps({'source_csv':'other.csv',
        'total_revenue':99, 'monthly_breakdown':{'2026-01':99}}))
    spec = SubtaskSpec(subtask_id='s', title='Revenue from sales.csv', description='Calculate revenue',
        acceptance_criteria=[VerificationRule(check_type='json_has_keys', target_path='report.json',
            expected_value=['total_revenue','monthly_breakdown'])])
    verifier = IndependentVerifier(tmp_path)
    assert not verifier.verify_subtask(spec).passed
    assert not verifier.verify_subtask(spec, source_csv_for_numerical_check='sales.csv').passed
    assert verifier.verify_subtask(spec, source_csv_for_numerical_check='other.csv').passed


def test_demo_refuses_existing_run_directory_before_writes(tmp_path):
    from demo_run import run_live_demo
    workspace = tmp_path / 'demo1_offline_success' / 'workspace'
    workspace.mkdir(parents=True)
    source = workspace / 'sales.csv'
    source.write_text('user-owned data', encoding='utf-8')
    with pytest.raises(FileExistsError):
        run_live_demo(tmp_path, offline=True)
    assert source.read_text(encoding='utf-8') == 'user-owned data'


@pytest.mark.parametrize('body', [
    'date,revenue\n2026-99-99,10\n',
    'date,revenue\n2026-01-01,NaN\n',
    'date,revenue,revenue\n2026-01-01,10,99\n',
])
def test_producer_rejects_ambiguous_or_invalid_input(tmp_path, body):
    from aaflht.tools import WorkspaceToolError
    (tmp_path / 'sales.csv').write_text(body)
    with pytest.raises(WorkspaceToolError):
        WorkspaceToolRegistry(tmp_path).execute_tool('aggregate_csv_by_month', {'csv_path':'sales.csv'})


def test_verifier_rejects_duplicate_source_headers(tmp_path):
    (tmp_path / 'sales.csv').write_text('date,revenue,revenue\n2026-01-01,10,99\n')
    (tmp_path / 'report.json').write_text(json.dumps({'total_revenue':99,'monthly_breakdown':{'2026-01':99}}))
    spec=SubtaskSpec(subtask_id='s',title='Revenue',description='Revenue',acceptance_criteria=[
        VerificationRule(check_type='json_valid',target_path='report.json')])
    assert not IndependentVerifier(tmp_path).verify_subtask(spec).passed


def test_checked_output_is_tracked_even_when_executor_omits_it(tmp_path):
    from aaflht.schemas import ExecutionReport, TaskPlan
    output=tmp_path/'report.json'
    output.write_text('{"status":"ok"}')
    spec=SubtaskSpec(subtask_id='s',title='Status',description='Status',acceptance_criteria=[
        VerificationRule(check_type='json_valid',target_path='report.json')])
    store=TaskStateStore(tmp_path/'state.json')
    store.initialize_task('t','Write status')
    store.apply_plan(TaskPlan(goal_summary='Status',subtasks=[spec]))
    store.record_execution_report(ExecutionReport(subtask_id='s',claimed_success=True,output_summary='done'))
    store.record_verification_outcome(IndependentVerifier(tmp_path).verify_subtask(spec))
    output.write_text('broken')
    assert store.load().overall_status.value != 'completed'
