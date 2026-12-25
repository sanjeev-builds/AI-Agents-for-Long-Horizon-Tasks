import csv,json,hashlib,re,xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from aaflht.state_store import TaskStateStore
root=Path(r'C:\Users\Sanjeev\Desktop\STACK\AAFLHT\pre-review-20261113_015445-313c6d')
results=[]
for filename in ['demo-live.txt','demo-offline.txt']:
    text=(root/filename).read_text(encoding='utf-16')
    match=re.search(r'All demo artifacts saved under: (.+)',text)
    if not match:raise RuntimeError('Demo did not complete: '+filename)
    folder=Path(match.group(1).strip())
    if filename=='demo-offline.txt':assert 'OFFLINE REHEARSAL: Scripted decisions; no live model inference' in text
    else:assert 'Live End-to-End Orchestration' in text and 'ollama_reachable' in text
    for statepath in sorted(folder.glob('*/task_state.json')):
        state=json.loads(statepath.read_text(encoding='utf-8'));contract=state['acceptance_contract'];goal=state['goal_verification']
        workspace=Path(contract['workspace_root']);source=workspace/contract['source_csv'];output=workspace/contract['output_json']
        monthly={}
        with source.open(encoding='utf-8',newline='') as f:
            for row in csv.DictReader(f):
                m=row['date'][:7];monthly[m]=monthly.get(m,Decimal(0))+Decimal(row['revenue'])
        total=sum(monthly.values(),Decimal(0))
        report=json.loads(output.read_text(encoding='utf-8'),parse_float=Decimal)
        assert report['total_revenue']==total and report['monthly_breakdown']==monthly
        assert (workspace/report['source_csv']).resolve()==source.resolve()
        assert contract['source_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()==goal['source_sha256']
        contract_hash=hashlib.sha256(json.dumps(contract,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        digest=hashlib.sha256(output.read_bytes()).hexdigest()
        assert goal['contract_sha256']==contract_hash and goal['output_sha256']==digest
        assert goal['verification']['passed'] and state['overall_status']=='completed'
        for path,artifact in state['artifacts'].items():
            if artifact['verified']:assert artifact['sha256_hash']==hashlib.sha256((workspace/path).read_bytes()).hexdigest()
        assert state['artifacts'][contract['output_json']]['verified']
        assert TaskStateStore(statepath).load().overall_status.value=='completed'
        events=[json.loads(line) for line in (statepath.parent/'events.jsonl').read_text(encoding='utf-8').splitlines()]
        assert events[0]['payload']['acceptance_contract']==contract
        assert [e['seq'] for e in events]==list(range(1,len(events)+1))
        assert all(e['task_id']==state['task_id'] for e in events)
        assert [e['event_type'] for e in events][-2:]==['goal_verification_completed','task_completed']
        assert events[-2]['payload']['passed'] and events[-2]['payload']['contract_sha256']==contract_hash
        executions=[e for e in events if e['event_type']=='execution_reported']
        assert len(executions)==state['total_rounds']
        assert sum(e['payload']['tool_calls_count'] for e in executions)==state['total_tool_calls']
        assert all(r['status']=='completed' and r['verification_evidence']['passed'] for r in state['requirements'].values())
        calls=[call for r in state['requirements'].values() for call in r['last_execution_report']['tool_calls']]
        assert calls and any(c['succeeded'] and c['tool_name']=='aggregate_csv_by_month' for c in calls)
        assert any(e['event_type']=='plan_created' for e in events)
        if 'recovery' in statepath.parent.name:
            assert [e['payload']['passed'] for e in events if e['event_type']=='verification_completed']==[False,True]
            assert state['requirements']['subtask_1']['attempts']==2
            assert any(e['event_type']=='policy_decision' and e['payload']['action']=='retry_subtask' for e in events)
        results.append({'mode':filename,'scenario':statepath.parent.name,'state':str(statepath),'computed_total':str(total),
            'computed_months':{k:str(v) for k,v in monthly.items()},'rounds':state['total_rounds'],'tool_calls':state['total_tool_calls'],
            'replans':state['replan_count'],'events':len(events),'contract_sha256':contract_hash,'output_sha256':digest,'result':'passed'})
(root/'demo-validation.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
print(json.dumps(results,indent=2))
