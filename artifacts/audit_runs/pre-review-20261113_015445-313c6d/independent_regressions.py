import json,hashlib
from pathlib import Path
from unittest.mock import patch
import httpx
from demo_run import run_live_demo
from aaflht.executor import Executor
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.schemas import RevenueTaskSpec
from aaflht.state_store import TaskStateStore,StateStoreError
from aaflht.tools import WorkspaceToolRegistry
from aaflht.verifier import IndependentVerifier
from tests.test_orchestrator import ScriptedOrchestratorLLM,_standard_two_step_plan
root=Path(r'C:\Users\Sanjeev\Desktop\STACK\AAFLHT\pre-review-20261113_015445-313c6d')
source='date,revenue\n2026-01-01,10.00\n2026-02-01,20.00\n'
finish={'action_type':'finish_subtask','thought':'Claim finished'}
weak={'plan_version':1,'goal_summary':'Report','subtasks':[{'subtask_id':'inspect','title':'Inspect source','description':'Inspect source','acceptance_criteria':[{'check_type':'file_contains','target_path':'sales.csv','expected_value':'date,revenue'}]}]}
results=[]
for name in ['U01','U02','corrupt-output','valid-output']:
    case=root/name;case.mkdir();registry=WorkspaceToolRegistry(case/'workspace')
    (registry.workspace_dir/'sales.csv').write_text(source,encoding='utf-8')
    plans=[weak];actions=[finish]
    if name=='U02':plans=[_standard_two_step_plan(),weak];actions=[finish]*4
    if name=='corrupt-output':(registry.workspace_dir/'monthly_revenue.json').write_text('{}')
    if name=='valid-output':
        plans=[_standard_two_step_plan()]
        actions=[finish,{'action_type':'call_tool','thought':'Aggregate','tool_name':'aggregate_csv_by_month','tool_arguments':{'csv_path':'sales.csv','output_json_path':'monthly_revenue.json'}},finish]
    model=ScriptedOrchestratorLLM(plans,actions);store=TaskStateStore(case/'state.json');logger=EventLogger(case/'events.jsonl',name)
    orch=Orchestrator(planner=Planner(model),executor=Executor(model,registry),verifier=IndependentVerifier(registry.workspace_dir),state_store=store,tool_registry=registry,logger=logger,acceptance=RevenueTaskSpec())
    snapshots=[];original=store._save
    def observe(state):
        original(state)
        snapshots.append(json.loads(store.state_file_path.read_text(encoding='utf-8')))
    with patch.object(store,'_save',side_effect=observe):state=orch.run_task(name,'Produce original contracted report')
    persisted=store.load();events=logger.read_events()
    assert persisted.acceptance_contract.model_dump()==events[0].payload['acceptance_contract']
    if name!='valid-output':
        assert state.overall_status.value=='blocked'
        assert all(s['overall_status']!='completed' for s in snapshots)
        assert not any(e.event_type=='task_completed' for e in events)
        assert not state.goal_verification.verification.passed
        assert any(r.status.value=='completed' for r in state.requirements.values())
    else:
        assert persisted.overall_status.value=='completed'
        assert persisted.goal_verification.verification.passed
        report=json.loads((registry.workspace_dir/'monthly_revenue.json').read_text())
        assert report['total_revenue']==30 and report['monthly_breakdown']=={'2026-01':10,'2026-02':20}
    if name=='U02':
        assert state.replan_count==1
        assert state.requirements['subtask_1'].status.value=='completed' and state.requirements['subtask_1'].attempts==1
    # Attempt to weaken an isolated snapshot, then verify rejection and byte preservation.
    before=store.state_file_path.read_bytes()
    candidate=store.load();candidate.acceptance_contract=candidate.acceptance_contract.model_copy(update={'output_json':'ignored.json'})
    try:store._save(candidate)
    except (StateStoreError,ValueError):pass
    else:raise AssertionError('Weakened contract was accepted')
    assert store.state_file_path.read_bytes()==before
    (case/'observed-state-writes.json').write_text(json.dumps(snapshots,indent=2),encoding='utf-8')
    results.append({'case':name,'status':state.overall_status.value,'contract_unchanged':True,'goal_passed':state.goal_verification.verification.passed,'replans':state.replan_count,'verified_progress_preserved':True,'state_writes':len(snapshots)})
# Observe actual state saves in the existing offline demo, without changing decisions.
observed=[];save=TaskStateStore._save
def watch(store,state):
    save(store,state)
    if store.state_file_path.parent.name!='demo2_controlled_recovery':return
    persisted=json.loads(store.state_file_path.read_text(encoding='utf-8'))
    report_path=store.state_file_path.parent/'workspace'/'monthly_revenue.json'
    if report_path.exists():
        report=json.loads(report_path.read_text())
        artifact=persisted['artifacts'].get('monthly_revenue.json')
        if report.get('total_revenue')==99999:
            assert persisted['overall_status']!='completed'
            assert not artifact or not artifact['verified']
        observed.append({'status':persisted['overall_status'],'report_total':report.get('total_revenue'),'artifact_verified':artifact['verified'] if artifact else None})
with patch.object(httpx.Client,'request',side_effect=AssertionError('Offline attempted HTTP')),patch.object(TaskStateStore,'_save',watch):
    run_live_demo(root/'offline-http-prohibited',offline=True)
assert any(x['report_total']==99999 for x in observed)
assert any(x['report_total']==18250.75 and x['artifact_verified'] for x in observed)
(root/'independent-regressions.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
(root/'recovery-state-observations.json').write_text(json.dumps({'http_prohibited':True,'observations':observed},indent=2),encoding='utf-8')
print('Independent U01/U02, corrupt/valid output, immutable-save and recovery artifact checks passed; offline HTTP prohibited.')
