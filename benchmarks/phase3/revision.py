"""Exploratory rerun of previous failures, excluded from the matched study."""
import sys
from pathlib import Path
from cases import CASES, fixture
from aaflht.maintenance import build_run
from aaflht.repository import atomic, encode

root = Path(sys.argv[1])
root.mkdir(parents=True,exist_ok=False)
for i in [4,1,9,6,7,8,3]:
    name=CASES[i][0]
    source=root/("input-"+name)
    issue,oracle=fixture(source,CASES[i])
    engine=build_run(root/name,source,issue,oracle,target="test_issue.py",revise=True)
    state=engine.run_task(name, issue)
    events=engine.logger.read_events()
    replies=[e for e in events if e.event_type in ("repair_attempt","repair_revision")]
    row=dict(id=name,mode="live exploratory revision",status=state.overall_status.value,
             revision_count=sum(e.event_type=="repair_revision" for e in replies),
             responses=len(replies),tokens=sum(e.payload["usage"]["eval_count"]+
                                                e.payload["usage"]["prompt_eval_count"] for e in replies),
             tools=state.total_tool_calls,replans=state.replan_count,
             checks=[e.payload["outcome"] for e in events if e.event_type=="repository_check"])
    atomic(root/name/"observation.json",encode(row))
    print(encode(row),flush=True)
