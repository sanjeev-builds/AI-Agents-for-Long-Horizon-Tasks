"""Check the post-hoc sample separately. Replay accepted candidates in Docker."""
import json
from pathlib import Path
import sys

from audit_delivery import audit
from cases import CASES
from aaflht.maintenance import Oracle
from aaflht.repository import digest, encode, manifest, scan
from recalculate import read, sha, verify


def main(root):
    failed = {r["case"]: r for r in verify(root / "live") if not r["verified"]}
    observations = sorted((root / "revision").glob("*/observation.json"))
    assert {p.parent.name for p in observations} == set(failed)
    rows = []
    for path in observations:
        run = path.parent
        trial = failed[run.name]
        log = run / "events.jsonl"
        events = [json.loads(line) for line in log.read_bytes().splitlines()]
        assert all(e["seq"] == i and e["run_id"] == run.name for i, e in enumerate(events, 1))
        contract = events[0]["payload"]["acceptance_contract"]
        for k in ("image", "suite", "issue"):
            assert contract[k] == trial[k]
        pointer = run / "workspace" / "baseline.json"
        assert contract["source_sha256"] == sha(pointer)
        assert digest(encode(read(pointer)["hashes"])) == trial["baseline"]
        kinds = [e["event_type"] for e in events]
        assert kinds[-1] in ("task_completed", "task_blocked")
        checks = [e["payload"] for e in events if e["event_type"] == "repository_check"]
        assert all(not (c["stdout"] or c["stderr"]) for c in checks if c["phase"] == "private")
        usage = [e["payload"]["usage"] for e in events if e["event_type"] in ("repair_revision", "repair_attempt")]
        row = dict(id=run.name, mode="live exploratory revision", status=kinds[-1][5:],
                   revision_count=kinds.count("repair_revision"), responses=len(usage),
                   tokens=sum(u["prompt_eval_count"] + u["eval_count"] for u in usage),
                   tools=kinds.count("tool_call_completed"), replans=kinds.count("replan_applied"),
                   checks=[c["outcome"] for c in checks])
        assert row == read(path)
        row["trace_sha256"] = sha(log)
        if row["status"] == "completed":
            case = next(c for c in CASES if c[0] == run.name)
            oracle = Oracle(module="service", function="submit", cases=case[-1])
            source = run.parent / ("input-" + run.name)
            row["replay"] = audit(run, oracle, manifest(scan(source)))
            assert row["replay"]["accepted"]
        else:
            assert not (run / "verified.patch").exists()
        rows.append(row)
    print(json.dumps(dict(sample="post-hoc E failures", n=len(rows),
                          accepted=sum("replay" in r for r in rows), rows=rows), indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
