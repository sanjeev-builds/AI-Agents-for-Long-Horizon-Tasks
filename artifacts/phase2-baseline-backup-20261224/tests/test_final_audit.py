import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
import httpx
import pytest
from aaflht.llm_client import OllamaClient, LLMOutputValidationError
from aaflht.schemas import TaskPlan

@pytest.mark.parametrize('body', [[], {'message': None}, {'message': {'content': 123}}])
def test_malformed_envelope_is_classified(body):
    response = httpx.Response(200, json=body, request=httpx.Request('POST', 'http://localhost/api/chat'))
    with patch('httpx.Client.post', return_value=response):
        with pytest.raises(LLMOutputValidationError):
            OllamaClient().generate_structured(system_prompt='s', user_prompt='u', response_model=TaskPlan)

@pytest.mark.parametrize('script', ['validate_demos.py', 'validate_outputs.py'])
def test_validator_rejects_empty_run(tmp_path, script):
    result = subprocess.run([sys.executable, str(Path('scripts', script).resolve()), str(tmp_path)], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(Path("src").resolve())})
    assert result.returncode != 0
    assert 'No task states' in result.stderr

def test_corrupt_state_fails_closed(tmp_path):
    from aaflht.state_store import TaskStateStore
    from pydantic import ValidationError
    path = tmp_path/'state.json'
    path.write_text('{"task_id":', encoding='utf-8')
    with pytest.raises(ValidationError):
        TaskStateStore(path).load()
    assert path.read_text() == '{"task_id":'

@pytest.mark.parametrize('mutation', ['wrong_path', 'extra_month', 'missing_month'])
def test_goal_rejects_uncovered_artifact_variants(tmp_path, mutation):
    import json
    from tests.test_goal_contract import make_runner, source_only_plan, FINISH, correct_report
    orch = make_runner(tmp_path, [source_only_plan()], [FINISH])
    correct_report(orch)
    output = orch.tool_registry.workspace_dir/'monthly_revenue.json'
    if mutation == 'wrong_path':
        output.rename(output.with_name('wrong.json'))
    else:
        report = json.loads(output.read_text())
        if mutation == 'extra_month':
            report['monthly_breakdown']['2026-03'] = 0
        else:
            del report['monthly_breakdown']['2026-02']
        output.write_text(json.dumps(report))
    state = orch.run_task('t', 'Revenue')
    assert state.overall_status.value != 'completed'
    assert not any(e.event_type == 'task_completed' for e in orch.logger.read_events())

def test_validation_scripts_accept_fresh_demo_and_reject_tampering(tmp_path):
    import json
    from demo_run import run_live_demo
    run = tmp_path/'demo'
    run_live_demo(run, offline=True)
    def validate(script):
        return subprocess.run([sys.executable, str(Path('scripts', script).resolve()), str(run)],
            capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(Path('src').resolve())})
    for script in ['validate_demos.py', 'validate_outputs.py']:
        result = validate(script)
        assert result.returncode == 0, result.stderr
        assert len(json.loads(result.stdout)) == 2
    output = next(run.glob('*/workspace/monthly_revenue.json'))
    report = json.loads(output.read_text())
    report['total_revenue'] = 999
    output.write_text(json.dumps(report))
    for script in ['validate_demos.py', 'validate_outputs.py']:
        assert validate(script).returncode != 0

@pytest.mark.parametrize('boundary', ['executor', 'verifier', 'goal'])
def test_boundary_failure_never_emits_completion(tmp_path, monkeypatch, boundary):
    from tests.test_goal_contract import make_runner, source_only_plan, FINISH, correct_report
    orch = make_runner(tmp_path, [source_only_plan()], [FINISH])
    correct_report(orch)
    obj, method = {'executor': (orch.executor, 'execute_subtask'),
                   'verifier': (orch.verifier, 'verify_subtask'),
                   'goal': (orch.verifier, 'verify_goal_contract')}[boundary]
    def fail(*args, **kwargs):
        raise OSError('injected boundary failure')
    monkeypatch.setattr(obj, method, fail)
    state = orch.run_task('t', 'Revenue')
    assert state.overall_status.value == 'blocked'
    assert 'injected boundary failure' in state.facts['failure_reason']
    assert not any(e.event_type == 'task_completed' for e in orch.logger.read_events())
