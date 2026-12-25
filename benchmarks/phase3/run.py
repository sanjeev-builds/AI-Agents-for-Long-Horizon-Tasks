"""Live only. Each configuration receives a new run directory and the same case."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from aaflht.maintenance import build_run
from aaflht.repository import atomic, digest, encode, manifest, scan
from cases import CASES, VERSION, fixture


def trial(root, case, config):
    name, difficulty = case[:2]
    run = root / (config+"-"+name)
    source = root / ("input-"+run.name)
    issue, oracle = fixture(source, case)
    engine = build_run(run, source, issue, oracle, target="test_issue.py", configuration=config)
    started = time.monotonic()
    start = datetime.now(timezone.utc).isoformat()
    state = engine.run_task(run.name,issue)
    events = engine.logger.read_events()
    def facts(kind):
        return [e.payload for e in events if e.event_type == kind]
    attempts = facts("repair_attempt")
    tests = facts("repository_check")
    checks = {x["phase"]:x["outcome"] for x in tests}
    preserved = facts("verified_progress_preserved")
    completed = [e.subtask_id for e in events if e.event_type=="verification_completed" and e.payload["passed"]]
    claimed = [e for e in events if e.subtask_id=="repair" and e.event_type=="execution_reported" and e.payload["claimed_success"]]
    success = state.overall_status.value=="completed"
    usage = [x["usage"] for x in attempts]
    row = dict(id=run.name, case=name, difficulty=difficulty, configuration=config, version=VERSION,
               mode="live", model=engine.executor.llm_client.model, temperature=0, start=start,
               status=state.overall_status.value, verified=success, baseline=digest(encode(manifest(scan(source)))),
               issue=issue, suite=engine.acceptance.suite, image=engine.acceptance.image,
               seconds=round(time.monotonic()-started,3), tools=state.total_tool_calls,
               model_responses=len(attempts), context_chars=[a["context_chars"] for a in attempts],
               prompt_tokens=sum(a["prompt_eval_count"] for a in usage) if usage and all(usage) else None,
               output_tokens=sum(a["eval_count"] for a in usage) if usage and all(usage) else None,
               retries=len(facts("subtask_queued_for_retry")), replans=state.replan_count,
               preserved=sum(len(p["preserved_subtask_ids"]) for p in preserved),
               repeated=len(completed)-len(set(completed)), completed_stages=len(set(completed)),
               claims=len(claimed), rejected_claims=sum(1 for e in events if e.event_type=="verification_completed"
                    and e.subtask_id=="repair" and not e.payload["passed"]),
               false_completion=bool(success and not (state.goal_verification and state.goal_verification.verification.passed)),
               checks=checks, verification_seconds=round(sum(t["duration_seconds"] for t in tests),3),
               patch_bytes=(run/"verified.patch").stat().st_size if success else None,
               unauthorized=sum("write denied" in str(p).lower() for p in facts("execution_reported")),
               trace_sha256=digest((run/"events.jsonl").read_bytes()))
    atomic(run/"trial.json", encode(row))
    print(row["id"],row["status"],row["seconds"],row["checks"],flush=True)
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--configs",default="E")
    parser.add_argument("--cases",nargs="+",type=int,default=list(range(len(CASES))))
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    ids = [c+"-"+CASES[i][0] for i in args.cases for c in args.configs]
    atomic(args.output/"dataset.json",encode(dict(ids=ids, version=VERSION, generator=digest(
        Path(__file__).with_name("cases.py").read_bytes()), tools=40, seconds=300)))
    rows = [trial(args.output,CASES[i],c) for i in args.cases for c in args.configs]
    atomic(args.output/"summary.json",encode({c:dict(n=sum(r["configuration"]==c for r in rows),
        verified=sum(r["configuration"]==c and r["verified"] for r in rows)) for c in args.configs}))
