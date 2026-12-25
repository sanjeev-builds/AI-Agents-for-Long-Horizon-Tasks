"""Controlled fault injection with real container checks and real process termination."""
import json
import os
from pathlib import Path
import subprocess
import sys

from cases import CASES, fixture
from aaflht.maintenance import build_run
from aaflht.repository import Proposal, atomic, encode, digest
from aaflht.checkpoint import CheckpointManager, DuplicateResumeError


class Injected:
    def __init__(self, wrong):
        self.wrong = wrong

    def generate_structured(self, **kwargs):
        new = "return 180" if self.wrong else "return price - price * percent // 100"
        self.wrong = False
        return Proposal(edits=[dict(path="rules.py", old="return price + price * percent // 100", new=new)])


def main():
    root = Path(sys.argv[1]).resolve()
    mode = sys.argv[2] if len(sys.argv)>2 else "driver"
    run = root/"crash"
    if mode == "driver":
        root.mkdir(parents=True, exist_ok=False)
        issue, oracle = fixture(root/"input", CASES[0])
        atomic(root/"oracle.json",oracle.model_dump_json())
        engine = build_run(root/"fault", root/"input", issue, oracle, target="test_issue.py",model=Injected(True))
        state = engine.run_task("fault",issue)
        assert state.overall_status.value=="completed" and state.replan_count==1
        events = engine.logger.read_events()
        assert any(e.event_type=="repository_check" and e.payload["phase"]=="regression"
                   and e.payload["exit_code"]==1 for e in events)
        preserved = next(e.payload["preserved_subtask_ids"] for e in events if e.event_type=="verified_progress_preserved")
        assert len(preserved)==3
        cmd = [sys.executable, "-B", __file__, str(root)]
        interrupted = subprocess.run(cmd+["interrupt"])
        assert interrupted.returncode==73, interrupted.returncode
        before = digest((run/"workspace/candidate.json").read_bytes())
        subprocess.run(cmd+["restart"],check=True)
        after = digest((run/"workspace/candidate.json").read_bytes())
        events = [json.loads(line) for line in (run/"events.jsonl").read_text(encoding="utf8").splitlines()]
        assert before==after and sum(e["event_type"]=="candidate_published" for e in events)==1
        assert any(e["event_type"]=="journal_reconciled_verified" for e in events)
        result = dict(mode="controlled fault injection", regression_rejected=True, preserved=preserved,
                      process_exit=interrupted.returncode, before=before, after=after,
                      pid_before=int((root/"pid-interrupt").read_text()),pid_after=int((root/"pid-restart").read_text()),
                      publications=1, duplicate_resume_rejected=True, recovery="completed")
        atomic(root/"results.json",encode(result))
        print(result)
        return
    from aaflht.maintenance import Oracle
    oracle = Oracle.model_validate_json((root/"oracle.json").read_bytes())
    atomic(root/("pid-"+mode),str(os.getpid()))
    def hook(event):
        if event.event_type=="candidate_published" and mode=="interrupt":
            manager = CheckpointManager(run/"checkpoints.db")
            assert manager.load_latest_checkpoint("crash")
            manager.acquire_resume_lease("crash")
            try:
                manager.acquire_resume_lease("crash")
            except DuplicateResumeError:
                os._exit(73)
    engine = build_run(run,root/"input",CASES[0][2],oracle,model=Injected(False),target="test_issue.py",
                       resume=mode=="restart",on_event=hook)
    if mode=="interrupt":
        engine.run_task("crash",CASES[0][2])
        raise RuntimeError("Crash point missed")
    result = engine.resume_task("crash")
    assert result.overall_status.value=="completed",result.overall_status


if __name__=="__main__":
    main()
