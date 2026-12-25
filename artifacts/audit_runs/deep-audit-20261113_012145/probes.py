import json, uuid, hashlib, csv, ast
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import httpx
from aaflht.schemas import SubtaskSpec, VerificationRule, TaskPlan
from aaflht.verifier import IndependentVerifier
from aaflht.tools import WorkspaceToolRegistry
from aaflht.executor import Executor
from aaflht.planner import Planner
from aaflht.logger import EventLogger
from aaflht.state_store import TaskStateStore
from aaflht.orchestrator import Orchestrator
from aaflht.llm_client import OllamaClient
from tests.test_orchestrator import ScriptedOrchestratorLLM, _standard_two_step_plan

root=Path(__file__).resolve().parent
results=[]
def case(name, expected, fn):
    try: observed=fn()
    except Exception as e: observed=type(e).__name__+': '+str(e)
    results.append(dict(name=name,expected=expected,observed=observed,matched=observed==expected))
def ws():
    p=root/'probes'/uuid.uuid4().hex;p.mkdir(parents=True);return p
base='date,revenue\n2026-01-01,10\n2026-02-01,20\n'
good={'total_revenue':30,'monthly_breakdown':{'2026-01':10,'2026-02':20}}
def verify(data, source=base, path='report.json', mutate=False):
    p=ws();(p/'sales.csv').write_text(source);v=IndependentVerifier(p)
    if mutate:(p/'sales.csv').write_text(base.replace(',10',',99'))
    (p/path).write_text(data if isinstance(data,str) else json.dumps(data))
    spec=SubtaskSpec(subtask_id='s',title='Revenue',description='Revenue',acceptance_criteria=[VerificationRule(check_type='json_valid',target_path=path)])
    return v.verify_subtask(spec).passed
for name,data in [('empty',{}),('missing keys',{'total_revenue':30}),('wrong total',{**good,'total_revenue':31}),('string total',{**good,'total_revenue':'30'}),('bool total',{**good,'total_revenue':True}),('null total',{**good,'total_revenue':None}),('missing month',{**good,'monthly_breakdown':{'2026-01':10}}),('extra month',{**good,'monthly_breakdown':{**good['monthly_breakdown'],'2026-03':0}}),('NaN',{**good,'total_revenue':float('nan')}),('Infinity',{**good,'total_revenue':float('inf')}),('malformed JSON','{broken'),('array','[]'),('fabricated source',{**good,'source_csv':'invented.csv'})]:
    case(name,False,lambda d=data:verify(d))
case('correct output',True,lambda:verify(good))
case('alias',True,lambda:verify(good,path='./report.json'))
case('wrong extension',False,lambda:verify({},path='report.txt'))
case('mutated source',False,lambda:verify(good,mutate=True))
case('unsupported headers',False,lambda:verify(good,source=base.replace('revenue','sales')))
case('invalid dates',False,lambda:verify(good,source=base.replace('2026-01-01','2026-99-99')))
case('nonfinite source',False,lambda:verify(good,source=base.replace(',10',',NaN')))
# Goal-coverage failure through the real orchestrator, not direct state fabrication.
def omission(replan=False):
    p=ws();r=WorkspaceToolRegistry(p/'workspace');(r.workspace_dir/'sales.csv').write_text(base)
    weak={'plan_version':1,'goal_summary':'Generate revenue report','subtasks':[{'subtask_id':'s','title':'Inspect input','description':'Inspect input','acceptance_criteria':[{'check_type':'file_contains','target_path':'sales.csv','expected_value':'date,revenue'}]}]}
    finish={'action_type':'finish_subtask','thought':'Everything is done'}
    plans=[weak];actions=[finish]
    if replan:
        plans=[_standard_two_step_plan(),weak];actions=[finish,finish,finish,finish]
    model=ScriptedOrchestratorLLM(plans,actions)
    o=Orchestrator(planner=Planner(model),executor=Executor(model,r),verifier=IndependentVerifier(r.workspace_dir),state_store=TaskStateStore(p/'state.json'),tool_registry=r,logger=EventLogger(p/'events.jsonl','t'))
    s=o.run_task('t','Calculate monthly revenue from sales.csv and write monthly_revenue.json')
    return {'status':s.overall_status.value,'output_exists':(r.workspace_dir/'monthly_revenue.json').exists(),'replans':s.replan_count,'directory':str(p)}
results.append({'name':'initial goal omission','expected':'not completed without output','observed':omission()})
results.append({'name':'replan drops output obligation','expected':'not completed without output','observed':omission(True)})
# The supported runtime boundary classifies malformed envelopes, but client API leaks AttributeError.
for envelope in [[],None,{'message':None},{'message':[]}]:
    response=httpx.Response(200,json=envelope,request=httpx.Request('POST','http://localhost:11434/api/chat'))
    def malformed():
        with patch.object(httpx.Client,'post',return_value=response):
            OllamaClient().generate_structured(system_prompt='x',user_prompt='x',response_model=TaskPlan)
    case('malformed envelope '+repr(envelope),'LLMOutputValidationError',malformed)
# Tool boundary attempts never target actual user files.
p=ws();r=WorkspaceToolRegistry(p/'workspace')
for path in ['../outside.txt',str(p/'outside.txt'),'C:\\Windows\\win.ini','x:stream','/absolute','\\\\server\\share','~/.secret','\x00']:
    def unsafe(path=path):
        try:r.execute_tool('write_text_file',{'path':path,'content':'x'})
        except Exception as e:return type(e).__name__
        return 'WRITE ALLOWED'
    case('unsafe '+repr(path),'WorkspaceSecurityError',unsafe)
# Static parse every source and test file without generating bytecode.
for p in list(Path('src').rglob('*.py'))+list(Path('tests').glob('*.py'))+[Path('demo_run.py')]:ast.parse(p.read_text(encoding='utf-8'))
(root/'adversarial.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results[-14:],indent=2));print('Source/test AST parsing passed; total probe records:',len(results))
