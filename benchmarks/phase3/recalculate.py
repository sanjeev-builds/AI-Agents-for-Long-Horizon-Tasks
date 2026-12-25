"""Independent reconstruction from saved trials and JSONL, without importing the engine."""
import hashlib
import json
from pathlib import Path
from collections import Counter
import sys


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root):
    manifest = read(root/"dataset.json")
    expected = manifest["ids"]
    paths = sorted(root.glob("*/trial.json"))
    assert len(set(expected))==len(expected)==len(paths)
    rows=[]
    for p in paths:
        r=read(p)
        assert p.parent.name==r["id"] and r["id"] in expected and r["mode"]=="live"
        log=p.parent/"events.jsonl"
        assert sha(log)==r["trace_sha256"]
        events=[json.loads(s) for s in log.read_bytes().splitlines()]
        assert [e["seq"] for e in events]==list(range(1,len(events)+1))
        assert all(e["run_id"]==r["id"] for e in events)
        tests=[e["payload"] for e in events if e["event_type"]=="repository_check"]
        assert tests and all(x["image"]==r["image"] for x in tests)
        assert all(not t["stderr"] and not t["stdout"] for t in tests if t["phase"]=="private")
        assert {x["phase"]:x["outcome"] for x in tests}==r["checks"]
        assert r["verified"]==(events[-1]["event_type"]=="task_completed")
        attempts=[e["payload"] for e in events if e["event_type"]=="repair_attempt"]
        assert attempts and len(attempts)==r["model_responses"]
        assert sum(x["usage"]["eval_count"] for x in attempts)==r["output_tokens"]
        assert sum(x["usage"]["prompt_eval_count"] for x in attempts)==r["prompt_tokens"]
        if r["verified"]:
            assert [x["phase"] for x in tests[-3:]]==["target","regression","private"]
            assert all(x["outcome"]=="pass" for x in tests[-3:])
            candidate=read(p.parent/"workspace/candidate.json")
            assert sha(p.parent/"verified.patch")==candidate["patch"]
            assert sha(p.parent/"workspace/candidate.json")==events[-2]["payload"]["output_sha256"]
            assert all(sha(p.parent/"workspace"/candidate["tree"]/k)==d for k,d in candidate["hashes"].items())
        rows.append(r)
    assert read(root/"summary.json")==summary(rows)
    return rows


def summary(rows):
    return {c:dict(n=len(g),verified=sum(r["verified"] for r in g)) for c,g in groups(rows)}


def groups(rows):
    for c in sorted(set(r["configuration"] for r in rows)):
        yield c,[r for r in rows if r["configuration"]==c]


def report(rows):
    assert len(set(r["id"] for r in rows))==len(rows)
    for name in set(r["case"] for r in rows):
        assert len({(r["baseline"],r["issue"],r["image"],r["suite"],r["model"],r["temperature"])
                    for r in rows if r["case"]==name})==1
    results=summary(rows)
    for c,g in groups(rows):
        for key in ("claims","rejected_claims","false_completion","tools","seconds","model_responses",
                    "output_tokens","prompt_tokens","retries","replans","preserved","repeated","verification_seconds","unauthorized"):
            results[c][key]=round(sum(r[key] for r in g),3)
        results[c]["reproduced"]=sum(r["checks"]["baseline"] in ("assertion failure","test failure") for r in g)
        for s in ["target","regression","private"]:
            results[c][s]=dict(Counter(r["checks"].get(s,"unreached") for r in g))
    return results


if __name__=="__main__":
    root=Path(sys.argv[1])
    live=verify(root/"live")
    original=verify(root/"comparison")
    corrected=verify(root/"full-replay")
    valid=live+[r for r in original if r["configuration"]!="C"]+corrected
    loop=verify(root/"loop")
    print(json.dumps(dict(all_valid=report(valid),matched=report([r for r in valid if r["case"] in ("config","discount")]),
        conventional=report(loop+[r for r in live if r["case"] in {x["case"] for x in loop}])),indent=2))
