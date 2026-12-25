import csv,json,hashlib,re,subprocess,sys,os
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
import httpx
from demo_run import run_live_demo
root=Path(__file__).resolve().parent
checks=[]
for logname in ['demo-live-final.txt','demo-offline-final.txt']:
    log=(root/logname).read_text(encoding='utf-16')
    match=re.search(r'All demo artifacts saved under: (.+)',log)
    if not match: raise RuntimeError('Demo did not finish: '+logname)
    folder=Path(match.group(1).strip())
    for statepath in folder.glob('*/task_state.json'):
        state=json.loads(statepath.read_text()); workspace=statepath.parent/'workspace'
        expected={}
        with (workspace/'sales.csv').open(newline='') as f:
            for row in csv.DictReader(f):
                month=row['date'][:7];expected[month]=expected.get(month,Decimal(0))+Decimal(row['revenue'])
        report=json.loads((workspace/'monthly_revenue.json').read_text(),parse_float=Decimal)
        assert report['total_revenue']==sum(expected.values(),Decimal(0))
        assert report['monthly_breakdown']==expected
        artifact=state['artifacts']['monthly_revenue.json']
        assert artifact['verified'] and artifact['sha256_hash']==hashlib.sha256((workspace/'monthly_revenue.json').read_bytes()).hexdigest()
        events=[json.loads(line) for line in (statepath.parent/'events.jsonl').read_text().splitlines()]
        assert [e['seq'] for e in events]==list(range(1,len(events)+1))
        assert all(e['task_id']==state['task_id'] for e in events)
        assert events[-1]['event_type']=='task_completed' and state['overall_status']=='completed'
        assert sum(e['payload']['tool_calls_count'] for e in events if e['event_type']=='execution_reported')==state['total_tool_calls']
        assert len([e for e in events if e['event_type']=='execution_reported'])==state['total_rounds']
        if 'recovery' in str(statepath):assert [e['payload']['passed'] for e in events if e['event_type']=='verification_completed']==[False,True]
        checks.append({'path':str(statepath),'total':str(report['total_revenue']),'months':{k:str(v) for k,v in expected.items()},'hash_matches':True,'logs_match':True})
# Explicitly prohibit any HTTP request during an offline rehearsal.
with patch.object(httpx.Client,'request',side_effect=AssertionError('Unexpected network request')):
    run_live_demo(root/'offline-network-prohibited-final',offline=True)
# Real separate-process initialization competition on the same isolated state path.
worker="from aaflht.state_store import TaskStateStore; from pathlib import Path; import sys; p=Path(sys.argv[1]);\ntry: TaskStateStore(p).initialize_task(sys.argv[2],'goal'); print('winner')\nexcept Exception as e: print(type(e).__name__)"
concurrency=[]
for i in range(5):
    path=root/f'final-process-race-{i}'/'state.json'
    children=[subprocess.Popen([sys.executable,'-B','-c',worker,str(path),str(j)],stdout=subprocess.PIPE,text=True) for j in range(2)]
    outputs=[p.communicate(timeout=20)[0].strip() for p in children]
    assert sorted(outputs)==['StateStoreError','winner'],outputs
    concurrency.append(outputs)
(root/'final-validation.json').write_text(json.dumps({'demos':checks,'offline_http_prohibited':'passed','cross_process_initialization_trials':concurrency},indent=2))
print('Independent demo totals/hashes/logs, offline HTTP prohibition and 5 process races passed.')
