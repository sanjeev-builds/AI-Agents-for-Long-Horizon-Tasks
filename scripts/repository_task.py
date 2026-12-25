"""Authorize an import locally, never through a browser-supplied host path."""
import argparse
from pathlib import Path
import uuid
from aaflht.maintenance import Oracle, build_run
from aaflht.repository import Repository, atomic, encode, editable, Index

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
p.add_argument("suite", type=Path)
p.add_argument("--issue", required=True)
p.add_argument("--target", required=True)
p.add_argument("--allow", nargs="+", required=True)
p.add_argument("--run", type=Path, help="Run now instead of staging for the UI")
args = p.parse_args()
if args.suite.resolve().is_relative_to(args.source.resolve()):
    p.error("Keep private evaluation outside the source directory")
if args.suite.stat().st_size > 16384:
    p.error("Suite too large")
oracle = Oracle.model_validate_json(args.suite.read_bytes())
if args.run:
    engine = build_run(args.run, args.source, args.issue, oracle, allowed=args.allow, target=args.target, revise=True)
    state = engine.run_task(args.run.name,args.issue)
    print(state.overall_status.value)
    raise SystemExit(0 if state.overall_status.value=="completed" else 1)
key = "local_"+uuid.uuid4().hex[:12]
root = Path("workspace/repository_imports")/key
repo = Repository(root/"data")
files = repo.ingest(args.source)
if not all(k in files and editable(k) for k in args.allow) or args.target not in Index(files).rank(args.issue)[1]:
    p.error("Invalid scope or public test")
atomic(root/"private.json",oracle.model_dump_json())
atomic(root/"request.json",encode(dict(issue=args.issue,target=args.target,allowed=args.allow)))
print("Staged for Repository Studio", key)
