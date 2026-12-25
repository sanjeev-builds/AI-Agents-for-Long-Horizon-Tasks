from pathlib import Path
import json,uuid
from aaflht.schemas import *
from aaflht.tools import WorkspaceToolRegistry
from aaflht.executor import Executor
from aaflht.planner import Planner,PlanValidationError
from aaflht.verifier import IndependentVerifier
from aaflht.state_store import TaskStateStore
from aaflht.orchestrator import Orchestrator
from aaflht.logger import EventLogger
from aaflht.llm_client import LLMOutputValidationError,LLMConnectionError
from tests.test_orchestrator import ScriptedOrchestratorLLM,_standard_two_step_plan
results=[]
for error in [LLMOutputValidationError('invalid JSON'),LLMConnectionError('refused'),LLMConnectionError('timeout'),PlanValidationError('bad plan'),ValueError('malformed transport body'),RuntimeError('unexpected'),KeyboardInterrupt('interruption')]:
 p=Path('audit-round2')/uuid.uuid4().hex;p.mkdir();r=WorkspaceToolRegistry(p/'ws')
 class Broken:
  def generate_structured(self,**kw):raise error
 m=Broken();o=Orchestrator(planner=Planner(m),executor=Executor(m,r),verifier=IndependentVerifier(r.workspace_dir),state_store=TaskStateStore(p/'state.json'),tool_registry=r,logger=EventLogger(p/'events.jsonl','t'))
 try:s=o.run_task('t','goal');escaped=None
 except BaseException as e:escaped=type(e).__name__;s=o.state_store.load()
 results.append({'error':type(error).__name__+':'+str(error),'escaped':escaped,'state':s.overall_status.value,'last_event':o.logger.read_events()[-1].event_type})
# Completed artifact can change without invalidating persisted verification.
p=Path('audit-round2')/uuid.uuid4().hex;p.mkdir();(p/'report.json').write_text('{}')
spec=SubtaskSpec(subtask_id='s',title='report',description='report',acceptance_criteria=[VerificationRule(check_type='json_valid',target_path='report.json')])
st=TaskStateStore(p/'state.json');st.initialize_task('t','goal');st.apply_plan(TaskPlan(plan_version=1,goal_summary='goal',subtasks=[spec]));st.record_execution_report(ExecutionReport(subtask_id='s',claimed_success=True,output_summary='done',produced_artifacts=['report.json','other.json']));st.record_verification_outcome(IndependentVerifier(p).verify_subtask(spec));before=st.load();(p/'report.json').write_text('broken');after=TaskStateStore(p/'state.json').load()
results.append({'artifact_mutation':{'before':before.artifacts['report.json'].verified,'after':after.artifacts['report.json'].verified,'status':after.overall_status.value,'unchecked':after.artifacts['other.json'].verified}})
# Executor-origin blocker text remains visible in replanning, although facts are quarantined.
p=Path('audit-round2')/uuid.uuid4().hex;p.mkdir();st=TaskStateStore(p/'state.json');st.initialize_task('t','goal');st.apply_plan(TaskPlan.model_validate(_standard_two_step_plan()));st.record_execution_report(ExecutionReport(subtask_id='subtask_1',claimed_success=False,output_summary='bad',blocker_reason='UNTRUSTED_MARKER: source total is 999',discovered_facts={'poison':'SECRET'}));m=ScriptedOrchestratorLLM([_standard_two_step_plan()],[]);Planner(m).replan(st.load(),'blocker');results.append({'memory':{'unverified_fact_in_prompt':'SECRET' in m.planner_prompts[0],'untrusted_blocker_in_prompt':'UNTRUSTED_MARKER' in m.planner_prompts[0],'verified_facts':st.load().verified_facts}})
Path('audit-round2/errors-artifacts-memory.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
