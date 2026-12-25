"""Local-only repository intake. The browser selects an opaque staged ID."""
from pathlib import Path
import json
import re
import os
import tempfile
import threading
import time
import uuid

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from aaflht.maintenance import Oracle, build_run, runner_id
from aaflht.repository import Repository, guard, digest, atomic, encode
from aaflht.checkpoint import _is_pid_alive, DuplicateResumeError
from aaflht.sandbox import SandboxSecurityError
from aaflht.schemas import TaskOverallStatus
from api.models import RunSummary
from api.run_manager import _RunChannel, _utc_now
from benchmarks.phase3.cases import CASES, fixture

ROOT = Path("workspace/repository_imports")


class Launch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z0-9_]{2,40}$")
    issue: str = Field(min_length=5, max_length=1200)
    seconds: int = Field(ge=30, le=900, default=300)
    tools: int = Field(ge=6, le=80, default=40)


def catalog():
    items = [dict(key=k, issue=i, difficulty=d, target="test_issue.py") for k,d,i,*_ in CASES]
    if ROOT.is_dir():
        guard(ROOT)
        for p in sorted(ROOT.iterdir()):
            if re.fullmatch("local_[0-9a-f]{12}",p.name) and (p/"request.json").exists():
                guard(p)
                guard(p/"request.json")
                items.append(dict(key=p.name,difficulty="local",**json.loads((p/"request.json").read_bytes())))
    return items


def start(manager, req):
    item = next((x for x in catalog() if x["key"]==req.key),None)
    if not item:
        raise HTTPException(404,"Unknown repository")
    if item["issue"].strip()!=req.issue.strip():
        raise HTTPException(422,"A different issue requires a new authorized acceptance suite")
    rid = "run_"+uuid.uuid4().hex[:16]
    run = manager._run_dir(rid)
    channel = _RunChannel()
    cancelled = threading.Event()
    with tempfile.TemporaryDirectory(dir=manager.runs_root) as tmp:
        if item["difficulty"]=="local":
            folder = ROOT/req.key
            source, _ = Repository(folder/"data").load(True)
            guard(folder/"private.json")
            oracle = Oracle.model_validate_json((folder/"private.json").read_bytes())
        else:
            source = Path(tmp)/"repo"
            _,oracle = fixture(source,next(c for c in CASES if c[0]==req.key))
        engine = build_run(run,source,item["issue"],oracle,target=item["target"],allowed=item.get("allowed"),
                           seconds=req.seconds,tools=req.tools,on_event=channel.publish,cancel=cancelled.is_set,revise=True)
    meta = RunSummary(run_id=rid, task_id=rid, domain="repository_maintenance_v1", execution_mode="live",
                      user_goal=item["issue"],run_status="queued",model_name="qwen2.5:7b",created_at=_utc_now())
    atomic(run/"worker.json",encode(dict(key=req.key,pid=os.getpid())))
    manager._write_meta(run,meta)
    with manager._lock:
        manager._channels[rid]=channel
        manager._active_runs.add(rid)
        manager.repository_cancels[rid]=cancelled

    def worker():
        begin=time.monotonic()
        status="failed"
        error=None
        try:
            if cancelled.is_set():
                status="cancelled"
                return
            manager._update_meta(rid, run, lambda cur: cur.model_copy(update=dict(run_status="running")),fallback_base=meta)
            state=engine.run_task(rid,item["issue"])
            status=state.overall_status.value
            if cancelled.is_set() and status!="completed":
                engine.state_store.set_overall_status(TaskOverallStatus.CANCELLED,reason="Cancelled by user",
                                                      fact_key="cancelled_reason",caller_role="orchestrator")
                engine.logger.log_event("task_cancelled",{"reason":"Cancelled by user"})
                status="cancelled"
            error=state.facts.get("failure_reason")
        except Exception as exc:
            error=type(exc).__name__
            engine.logger.log_event("task_failed",{"reason":error})
        finally:
            try:
                manager._update_meta(rid,run,lambda cur: manager._refresh_summary_from_state(
                    run,cur.model_copy(update=dict(run_status=status,completed_at=_utc_now(),
                    elapsed_seconds=time.monotonic()-begin,error=error))),fallback_base=meta)
            finally:
                channel.close()
                with manager._lock:
                    manager._active_runs.discard(rid)
                    manager.repository_cancels.pop(rid,None)
    manager._executor.submit(worker)
    return meta


def interrupted(run, meta):
    """Only an interrupted worker with a durable checkpoint is eligible."""
    if meta.run_status not in ("running", "queued") or not (run/"checkpoints.db").is_file():
        return False
    try:
        guard(run/"worker.json")
        pid = json.loads((run/"worker.json").read_bytes())["pid"]
        return type(pid) is int and pid > 0 and not _is_pid_alive(pid)
    except (KeyError, OSError, ValueError, TypeError):
        return False


def resume(manager, run, meta):
    rid=meta.run_id
    if not interrupted(run, meta):
        raise ValueError("No eligible interrupted repository run")
    key=json.loads((run/"worker.json").read_bytes())["key"]
    item=next((x for x in catalog() if x["key"]==key), None)
    if not item:
        raise ValueError("Original evaluation suite unavailable")
    if item["difficulty"]=="local":
        path=ROOT/key/"private.json"
        guard(path)
        oracle=Oracle.model_validate_json(path.read_bytes())
    else:
        case=next(c for c in CASES if c[0]==key)
        oracle=Oracle(module="service",function="submit",cases=case[-1])
    with manager._lock:
        if rid in manager._active_runs:
            raise DuplicateResumeError("Repository worker is already active")
        manager._active_runs.add(rid)
    try:
        engine=build_run(run,None,meta.user_goal,oracle,resume=True,revise=True)
        # The SQLite lease inside resume_task arbitrates concurrent processes.
        state=engine.resume_task(rid)
        status=state.overall_status.value
        if status not in {"completed","cancelled","blocked","budget_exceeded","paused"}:
            status="failed"
        manager._update_meta(rid,run,lambda cur: manager._refresh_summary_from_state(
            run,cur.model_copy(update=dict(run_status=status,completed_at=_utc_now()))),fallback_base=meta)
    except SandboxSecurityError as exc:
        raise ValueError("Docker image is unavailable") from exc
    finally:
        with manager._lock:
            manager._active_runs.discard(rid)
    return manager.get_run_detail(rid)


def register(router, manager):
    @router.get("/repositories")
    def repositories():
        try:
            image = runner_id()
        except SandboxSecurityError:
            image = None
        return dict(image=image,items=catalog())

    @router.post("/repositories",status_code=201)
    def launch(req: Launch):
        try:
            return start(manager,req)
        except SandboxSecurityError:
            raise HTTPException(503,"Docker or the local pytest image is unavailable")
        except (ValueError, OSError):
            raise HTTPException(400,"Repository import failed validation")

    @router.get("/runs/{run_id}/repository")
    def inspect_repository(run_id: str):
        run = manager._run_dir(run_id)
        meta = manager._read_meta(run)
        if not meta or meta.domain!="repository_maintenance_v1":
            raise HTTPException(404,"No repository for this run")
        repo=Repository(run/"workspace")
        try:
            _, files=repo.load(True)
            state,_=manager._load_state_dict(run)
            candidate={}
            verified=False
            patch=""
            if state and (repo.root/"candidate.json").exists():
                _,candidate,patch=repo.validate(state.acceptance_contract)
                verified=state.overall_status.value=="completed" and bool(state.goal_verification) and (
                    digest((repo.root/"candidate.json").read_bytes())==state.goal_verification.output_sha256)
            return dict(baseline=files,candidate=candidate,verified=verified,patch=patch)
        except (OSError, ValueError, KeyError, SyntaxError):
            raise HTTPException(409,"Repository integrity check failed")

    @router.get("/benchmarks/software")
    def software():
        rows=[]
        for name in ("live","comparison","full-replay","loop"):
            root=Path("artifacts/phase3")/name
            for path in sorted(root.glob("*/trial.json")):
                row=json.loads(path.read_bytes())
                if name=="comparison" and row["configuration"]=="C":
                    continue  # Preserved invalid baseline. See engineering audit.
                if row["trace_sha256"]==digest((path.parent/"events.jsonl").read_bytes()):
                    rows.append(row)
        return rows
