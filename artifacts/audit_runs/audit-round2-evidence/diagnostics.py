from pathlib import Path
import json,uuid,threading
from concurrent.futures import ThreadPoolExecutor
from aaflht.schemas import *
from aaflht.verifier import IndependentVerifier
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry
from aaflht.executor import Executor
from aaflht.planner import Planner
from aaflht.orchestrator import Orchestrator
from aaflht.logger import EventLogger
from aaflht.policy import ExecutionBudget
from tests.test_orchestrator import ScriptedOrchestratorLLM
out=[]
def emit(name,expected,observed,ok):out.append(dict(scenario=name,expected=expected,observed=observed,result='PASS' if ok else 'FAIL'))
def ws():
 p=Path('audit-round2')/uuid.uuid4().hex;p.mkdir();return p
base='date,revenue\n2026-01-01,10\n2026-02-01,20\n'
def spec(check='json_has_keys',path='report.json'):
 return SubtaskSpec(subtask_id='s',title='Calculate revenue',description='Compute monthly revenue from sales.csv',acceptance_criteria=[VerificationRule(check_type=check,target_path=path,expected_value=['total_revenue','monthly_breakdown'] if check=='json_has_keys' else None)])
def verify_case(name,data,source=base,check='json_has_keys',path='report.json',mutate=False,expected=False):
 p=ws()
 if source is not None:(p/'sales.csv').write_text(source)
 v=IndependentVerifier(p)
 if mutate:(p/'sales.csv').write_text(base.replace('10','99'))
 (p/path).write_text(json.dumps(data))
 try:actual=v.verify_subtask(spec(check,path)).passed
 except Exception as e:actual=type(e).__name__
 emit(name,expected,actual,actual==expected)
good={'total_revenue':30,'monthly_breakdown':{'2026-01':10,'2026-02':20}}
verify_case('missing source',good,None)
verify_case('fabricated source metadata with correct values',{**good,'source_csv':'invented.csv'},expected=False)
verify_case('mutated source',good,mutate=True)
verify_case('wrong total',{**good,'total_revenue':99})
verify_case('wrong types',{'total_revenue':'30','monthly_breakdown':42})
verify_case('missing month',{**good,'monthly_breakdown':{'2026-01':10}})
verify_case('extra month',{**good,'monthly_breakdown':{**good['monthly_breakdown'],'2026-03':0}})
for x in [float('nan'),float('inf'), 'broken']:
 verify_case('invalid output number '+str(x),{**good,'total_revenue':x})
verify_case('empty object bypass',{},check='json_valid')
verify_case('non-json suffix bypass',{'total_revenue':99},check='json_valid',path='report.txt')
verify_case('empty CSV',{'total_revenue':0,'monthly_breakdown':{}},source='')
verify_case('header-only CSV',{'total_revenue':0,'monthly_breakdown':{}},source='date,revenue\n',expected=True)
verify_case('incorrect headers',good,source=base.replace('revenue','sales'))
verify_case('invalid date',good,source=base.replace('2026-01-01','2026-99-99'))
verify_case('nonfinite CSV',good,source=base.replace(',10',',NaN'))
verify_case('duplicate month and negative',{'total_revenue':8,'monthly_breakdown':{'2026-01':8}},source='date,revenue\n2026-01-01,10\n2026-01-02,-2\n',expected=True)
verify_case('large-number tolerance',{'total_revenue':1000000000500,'monthly_breakdown':{'2026-01':1000000000500}},source='date,revenue\n2026-01-01,1000000000000\n')
# Real orchestrator false completion using weak plan and pre-existing output.
p=ws();r=WorkspaceToolRegistry(p/'ws');(r.workspace_dir/'sales.csv').write_text(base);(r.workspace_dir/'report.json').write_text('{}')
plan=TaskPlan(plan_version=1,goal_summary='Calculate revenue',subtasks=[spec('json_valid')])
m=ScriptedOrchestratorLLM([plan.model_dump(mode='json')],[dict(action_type='finish_subtask',thought='already done',produced_artifacts=['report.json'])])
o=Orchestrator(planner=Planner(m),executor=Executor(m,r),verifier=IndependentVerifier(r.workspace_dir),state_store=TaskStateStore(p/'state.json'),tool_registry=r,logger=EventLogger(p/'events.jsonl','t'))
s=o.run_task('t','Calculate monthly revenue into report.json')
emit('stale empty report promoted','not completed',{'status':s.overall_status.value,'verified':s.artifacts['report.json'].verified,'path':str(p)},s.overall_status.value!='completed')
# Count real registry calls, including infrastructure.
class Counted(WorkspaceToolRegistry):
 def __init__(self,p):super().__init__(p);self.calls=[]
 def execute_tool(self,name,args=None):self.calls.append(name);return super().execute_tool(name,args)
for limit,attempts in [(0,1),(1,1),(1,2),(2,2),(2,3)]:
 p=ws();r=Counted(p)
 actions=[dict(action_type='call_tool',thought='write',tool_name='write_json_file',tool_arguments={'path':f'{i}.json','data':{}}) for i in range(attempts)]+[dict(action_type='finish_subtask',thought='done')]
 m=ScriptedOrchestratorLLM([],actions)
 report=Executor(m,r).execute_subtask(spec(),max_tool_calls=limit)
 emit(f'budget {limit} attempts {attempts}','agent calls <= limit',{'actual_registry_calls':len(r.calls),'recorded':len(report.tool_calls),'reason':report.budget_exceeded_reason},len(report.tool_calls)<=limit)
try:ExecutionBudget(max_tool_calls=0);zero=True
except Exception:zero=False
emit('zero configured budget','supported',zero,zero)
# Existing corrupted/valid states rejected byte-for-byte.
for kind in ['corrupt','valid']:
 p=ws()/'state.json';store=TaskStateStore(p)
 if kind=='corrupt':p.write_text('broken')
 else:store.initialize_task('original','goal')
 before=p.read_bytes()
 try:store.initialize_task('new','goal');rejected=False
 except Exception:rejected=True
 emit('existing '+kind+' state','rejected unchanged',rejected and p.read_bytes()==before,rejected and p.read_bytes()==before)
# Deterministically align two callers after existence check, then serialize saves.
p=ws()/'state.json';barrier=threading.Barrier(2);lock=threading.Lock()
class RaceStore(TaskStateStore):
 def _save(self,state):
  barrier.wait(timeout=10)
  with lock:super()._save(state)
def initialize(i):
 try:RaceStore(p).initialize_task(str(i),'goal');return 'success'
 except Exception as e:return type(e).__name__
with ThreadPoolExecutor(2) as pool:results=list(pool.map(initialize,[1,2]))
emit('concurrent initialization interleaving','one success',results,results.count('success')==1)
# Stale cached writer overwrites newer persisted changes.
p=ws()/'state.json';a=TaskStateStore(p);a.initialize_task('t','goal');b=TaskStateStore(p);b.load();a.record_fact('first',1);b.record_fact('second',2)
emit('concurrent stale writer','both facts retained',TaskStateStore(p).load().verified_facts,'first' in TaskStateStore(p).load().verified_facts)
# Trusted API accepts unchecked claim; not an Executor-access exploit.
p=ws()/'state.json';st=TaskStateStore(p);st.initialize_task('t','goal');st.record_fact('false_claim',99)
emit('record_fact evidence requirement','not automatically verified',st.load().verified_facts,'false_claim' not in st.load().verified_facts)
# Unexpected tool error escapes the advertised terminal-state boundary.
p=ws();r=WorkspaceToolRegistry(p/'ws')
class Crash:
 def generate_structured(self,**kwargs):raise RuntimeError('unexpected failure')
m=Crash();o=Orchestrator(planner=Planner(m),executor=Executor(m,r),verifier=IndependentVerifier(r.workspace_dir),state_store=TaskStateStore(p/'state.json'),tool_registry=r,logger=EventLogger(p/'events.jsonl','t'))
try:o.run_task('t','goal');err='none'
except Exception as e:err=type(e).__name__
emit('unexpected exception','classified terminal state',{'exception':err,'state':o.state_store.load().overall_status.value},False)
Path('audit-round2/adversarial-results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
