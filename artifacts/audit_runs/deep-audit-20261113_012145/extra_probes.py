import json,uuid,os
from pathlib import Path
from aaflht.tools import WorkspaceToolRegistry,resolve_workspace_path
from aaflht.state_store import TaskStateStore
from aaflht.schemas import SubtaskSpec,TaskPlan,ExecutionReport
from aaflht.verifier import IndependentVerifier
root=Path('workspace/current-deep-audit.txt').read_text().strip();root=Path(root)
results=[]
def record(name,fn):
    try:value=fn()
    except Exception as e:value={'exception':type(e).__name__,'detail':str(e)}
    results.append({'name':name,'observed':value})
def folder():
    p=root/'extra'/uuid.uuid4().hex;p.mkdir(parents=True);return p
p=folder();r=WorkspaceToolRegistry(p/'workspace');outside=p/'outside';outside.mkdir();(outside/'sentinel').write_text('untouched')
def symlink():
    os.symlink(outside,r.workspace_dir/'link',target_is_directory=True)
    try:r.execute_tool('write_text_file',{'path':'link/sentinel','content':'wrong'})
    except Exception as e:
        assert (outside/'sentinel').read_text()=='untouched';return type(e).__name__
    return 'escaped'
record('symlink escape',symlink)
for name,data in [('invalid date','date,revenue\n2026-99-99,10\n'),('NaN amount','date,revenue\n2026-01-01,NaN\n'),('duplicate headers','date,revenue,revenue\n2026-01-01,10,99\n')]:
    (r.workspace_dir/'sales.csv').write_text(data)
    record('producer '+name,lambda:r.execute_tool('aggregate_csv_by_month',{'csv_path':'sales.csv'}))
# A valid checked output omitted from the execution report receives no tracked hash.
p=folder();(p/'report.json').write_text('{"status":"ok"}')
spec=SubtaskSpec(subtask_id='s',title='Write status',description='Write status',acceptance_criteria=[{'check_type':'json_valid','target_path':'report.json'}])
st=TaskStateStore(p/'state.json');st.initialize_task('t','write status');st.apply_plan(TaskPlan(goal_summary='status',subtasks=[spec]));st.record_execution_report(ExecutionReport(subtask_id='s',claimed_success=True,output_summary='done'))
st.record_verification_outcome(IndependentVerifier(p).verify_subtask(spec));(p/'report.json').write_text('broken')
record('unreported checked artifact mutation',lambda:{'status':st.load().overall_status.value,'artifacts':st.load().artifacts})
# Explicitly retained evidence of atomic-looking but nontransactional state/log failure.
p=folder();(p/'corrupt.json').write_text('{broken')
record('corrupted state',lambda:TaskStateStore(p/'corrupt.json').load())
(root/'extra-findings.json').write_text(json.dumps(results,indent=2,default=str));print(json.dumps(results,indent=2,default=str))
