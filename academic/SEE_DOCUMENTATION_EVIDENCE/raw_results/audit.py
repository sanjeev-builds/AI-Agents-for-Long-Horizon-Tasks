"""Offline audit of the packaged measurements. Python 3.11+ standard library only."""
from pathlib import Path
from hashlib import sha256
import json
from decimal import Decimal
R = Path(__file__).resolve().parent
def read(p):
    return json.loads(p.read_bytes())
def digest(p):
    return sha256(p.read_bytes()).hexdigest()
def events(path):
    return list(map(json.loads, path.read_bytes().splitlines()))
assert __debug__, "Use ordinary Python with assertions enabled"
allrows = []
kept = {}
for cohort in ("live", "loop", "comparison", "full-replay"):
    root = R / cohort
    dataset = read(root / "dataset.json")
    assert dataset["generator"] == digest(R.parent / "code_snippets/cases.py.txt")
    ids = dataset["ids"]
    assert sorted(ids) == sorted(p.parent.name for p in root.glob("*/trial.json"))
    for key in ids:
        p = root / key
        row = read(p / "trial.json")
        allrows.append(row)
        assert row["id"] == key and row["mode"] == "live"
        trace = p / "events.jsonl"
        assert row["trace_sha256"] == digest(trace)
        seq = events(trace)
        assert all(e["seq"] == i and e["run_id"] == key for i,e in enumerate(seq,1))
        checks = [e["payload"] for e in seq if e["event_type"] == "repository_check"]
        assert all(c["image"] == row["image"] for c in checks)
        assert {c["phase"]:c["outcome"] for c in checks} == row["checks"]
        calls = [e["payload"]["usage"] for e in seq if e["event_type"] == "repair_attempt"]
        assert sum(c["eval_count"] for c in calls) == row["output_tokens"]
        assert sum(c["prompt_eval_count"] for c in calls) == row["prompt_tokens"]
        assert row["verified"] == (seq[-1]["event_type"] == "task_completed")
        if row["verified"]:
            assert [c["phase"] for c in checks[-3:]] == ["target","regression","private"]
            assert all(c["outcome"] == "pass" for c in checks[-3:])
            assert (p/"verified.patch").stat().st_size == row["patch_bytes"]
        if cohort == "comparison" and key.startswith("C-"):
            continue
        assert key not in kept
        kept[key] = row
assert (len(allrows),len(kept)) == (30,28)
paired = {}
for a in ("L","E"):
    g = [r for r in kept.values() if r["configuration"] == a]
    paired[a] = {r["case"]:tuple(r[k] for k in ("baseline","issue","image","suite","model","temperature")) for r in g}
    values = (len(g),sum(r["verified"] for r in g),sum(r["prompt_tokens"]+r["output_tokens"] for r in g),
              sum(Decimal(str(r["seconds"])) for r in g))
    assert values == {"L":(10,4,16032,Decimal("180.141")),"E":(10,3,22751,Decimal("221.858"))}[a]
    print(a, "cases / verified / tokens / seconds", *values)
assert len(paired["L"]) == 10 and paired["L"] == paired["E"]
replays = events(R/"all-deliveries.jsonl")
assert len(replays) == 13 and all(r["accepted"] for r in replays)
assert {r["id"] for r in replays} == {k for k,r in kept.items() if r["verified"]} | {"transfer"}
for r in read(R/"revision-audit.json")["rows"]:
    assert r["trace_sha256"] == digest(R/"revision"/r["id"]/"events.jsonl")
print("30 archived trials, 28 included. Recorded replay and revision rows checked. No new inference.")

# Reconcile the narrative case table and chart CSV with each primary trial.
import csv
table = (R.parent / "10_RESEARCH_RESULTS.md").read_text(encoding="utf-8").splitlines()
with (R.parent / "benchmark_charts/paired-trials.csv").open(encoding="utf-8-sig") as f:
    data = list(csv.DictReader(f))
assert len(data) == 20
for row in data:
    key = row["Arm"] + "-" + row["Issue"]
    trial = kept[key]
    tokens = trial["prompt_tokens"] + trial["output_tokens"]
    assert tokens == int(row["Tokens"]) and trial["seconds"] == float(row["Seconds"])
    cells = next(s for s in table if s.startswith("| "+row["Issue"]+" |")).split("|")
    j = ("L","E").index(row["Arm"])
    assert cells[4].strip().split(" / ")[j] == f"{tokens:,}"
    assert cells[5].strip().split(" / ")[j] == format(trial["seconds"],".3f")
for r in replays:
    key = r["id"]
    cohort = {"A":"comparison","B":"comparison","C":"full-replay","D":"comparison","E":"live","L":"loop","t":"heldout"}[key[0]]
    assert digest(R / cohort / key / "verified.patch") == r["patch"]
crash = read(R/"live-crash3/result.json")
trace = events(R/"live-crash3/runs"/crash["before"]["run"]/"events.jsonl")
assert crash["before"]["pid"] != crash["after"] and crash["duplicate_refused"]
assert trace[59]["payload"]["output_sha256"] == crash["manifest"]
assert trace[49]["payload"]["restored_from_checkpoint"] is False
for kind, field in [("candidate_published","publications"),("repair_attempt","model_responses"),("tool_call_completed","tools")]:
    assert sum(e["event_type"] == kind for e in trace) == crash[field]
print("Case tables, 13 replayed patch hashes and live restart events agree.")
