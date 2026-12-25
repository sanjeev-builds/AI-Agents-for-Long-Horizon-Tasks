from cases import CASES, fixture
from aaflht.maintenance import build_run
from pathlib import Path
import sys
run = Path("artifacts/phase3") / sys.argv[1]
src = run.with_name(run.name+"-input")
issue, oracle = fixture(src, CASES[int(sys.argv[2])])
engine = build_run(run,src,issue,oracle,target="test_issue.py")
state = engine.run_task(run.name,issue)
print(state.overall_status, state.total_tool_calls)
for ev in engine.logger.read_events():
    print(ev.event_type, str(ev.payload)[:250])
