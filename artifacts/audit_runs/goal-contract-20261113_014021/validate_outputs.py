import csv,hashlib,json,re
from pathlib import Path
from decimal import Decimal
root=Path('workspace/current-goal-contract.txt').read_text().strip();root=Path(root)
results=[]
for filename in ['demo-live.txt','demo-offline.txt']:
    text=(root/filename).read_text(encoding='utf-16')
    match=re.search(r'All demo artifacts saved under: (.+)',text)
    if not match:raise RuntimeError('Demo did not finish: '+filename)
    folder=Path(match.group(1).strip())
    for statepath in folder.glob('*/task_state.json'):
        state=json.loads(statepath.read_text(encoding='utf-8'))
        contract=state['acceptance_contract'];goal=state['goal_verification']
        workspace=Path(contract['workspace_root'])
        source=workspace/contract['source_csv'];output=workspace/contract['output_json']
        expected={}
        with source.open(encoding='utf-8',newline='') as f:
            for row in csv.DictReader(f):
                month=row['date'][:7];expected[month]=expected.get(month,Decimal(0))+Decimal(row['revenue'])
        report=json.loads(output.read_text(encoding='utf-8'),parse_float=Decimal)
        assert report['total_revenue']==sum(expected.values(),Decimal(0))
        assert report['monthly_breakdown']==expected
        assert (workspace/report['source_csv']).resolve()==source.resolve()
        assert contract['source_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()==goal['source_sha256']
        fingerprint=hashlib.sha256(json.dumps(contract,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        assert goal['contract_sha256']==fingerprint
        assert goal['verification']['passed'] and state['overall_status']=='completed'
        digest=hashlib.sha256(output.read_bytes()).hexdigest()
        artifact=state['artifacts'][contract['output_json']]
        assert artifact['verified'] and artifact['sha256_hash']==digest==goal['output_sha256']
        events=[json.loads(line) for line in (statepath.parent/'events.jsonl').read_text(encoding='utf-8').splitlines()]
        assert events[0]['payload']['acceptance_contract']==contract
        assert [e['seq'] for e in events]==list(range(1,len(events)+1))
        assert all(e['task_id']==state['task_id'] for e in events)
        assert [e['event_type'] for e in events][-2:]==['goal_verification_completed','task_completed']
        assert events[-2]['payload']['passed'] and events[-2]['payload']['contract_sha256']==fingerprint
        assert sum(e['payload']['tool_calls_count'] for e in events if e['event_type']=='execution_reported')==state['total_tool_calls']
        assert sum(e['event_type']=='execution_reported' for e in events)==state['total_rounds']
        if 'recovery' in str(statepath):
            assert [e['payload']['passed'] for e in events if e['event_type']=='verification_completed']==[False,True]
            assert state['requirements']['subtask_1']['attempts']==2
        results.append({'state':str(statepath),'total':str(report['total_revenue']),
            'months':{k:str(v) for k,v in expected.items()},'contract_sha256':fingerprint,
            'report_sha256':digest,'source_sha256':contract['source_sha256'],'result':'passed'})
(root/'independent-validation.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
print('Independent Decimal, source identity, contract identity, artifact digest and state/log checks passed for',len(results),'scenarios.')
