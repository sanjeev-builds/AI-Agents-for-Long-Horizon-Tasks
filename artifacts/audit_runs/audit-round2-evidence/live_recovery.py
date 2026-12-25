from pathlib import Path
import json,csv
from decimal import Decimal
from collections import defaultdict
from aaflht.llm_client import OllamaClient
from aaflht.tools import WorkspaceToolRegistry
from aaflht.planner import Planner
from aaflht.executor import Executor
from aaflht.verifier import IndependentVerifier
from aaflht.state_store import TaskStateStore
from aaflht.logger import EventLogger
from aaflht.orchestrator import Orchestrator
from tests.test_orchestrator import SAMPLE_SALES_CSV
p=Path('audit-round2/live-recovery');p.mkdir();w=p/'workspace';w.mkdir();(w/'sales.csv').write_text(SAMPLE_SALES_CSV)
class RecordedModel(OllamaClient):
 def generate_structured(self,**kwargs):
  response=super().generate_structured(**kwargs)
  with (p/'model.jsonl').open('a') as f:f.write(json.dumps({'response_model':kwargs['response_model'].__name__,'prompt':kwargs['user_prompt'],'response':response.model_dump(mode='json')})+'\n')
  return response
class CountedTools(WorkspaceToolRegistry):
 def execute_tool(self,name,arguments=None):
  with (p/'tools.jsonl').open('a') as f:f.write(json.dumps({'name':name,'arguments':arguments})+'\n')
  return super().execute_tool(name,arguments)
class DisruptFiles(IndependentVerifier):
 removed=0
 def verify_subtask(self,subtask,**kwargs):
  target=self.workspace_dir/'monthly_revenue.json'
  if self.removed<2 and target.exists() and any(r.target_path=='monthly_revenue.json' for r in subtask.acceptance_criteria):
   self.removed+=1;target.rename(p/f'interrupted-output-{self.removed}.json')
  return super().verify_subtask(subtask,**kwargs)
m=RecordedModel();health=m.check_health();r=CountedTools(w);v=DisruptFiles(w)
o=Orchestrator(planner=Planner(m),executor=Executor(m,r),verifier=v,state_store=TaskStateStore(p/'state.json'),tool_registry=r,logger=EventLogger(p/'events.jsonl','live_recovery'))
s=o.run_task('live_recovery','Read sales.csv, calculate monthly revenue and total revenue, and write monthly_revenue.json containing total_revenue and monthly_breakdown. Do not change sales.csv.')
monthly=defaultdict(Decimal)
for row in csv.DictReader((w/'sales.csv').open()):monthly[row['date'][:7]]+=Decimal(row['revenue'])
a=json.loads((w/'monthly_revenue.json').read_text()) if (w/'monthly_revenue.json').exists() else None
events=[e.event_type for e in o.logger.read_events()]
result={'health':health,'status':s.overall_status.value,'rounds':s.total_rounds,'replans':s.replan_count,'recorded_calls':s.total_tool_calls,'actual_registry_calls':len((p/'tools.jsonl').read_text().splitlines()),'injected_file_losses':v.removed,'events':events,'expected':{'total_revenue':float(sum(monthly.values())),'monthly_breakdown':{k:float(v) for k,v in monthly.items()}},'actual':a,'verified_facts':s.verified_facts}
(p/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
