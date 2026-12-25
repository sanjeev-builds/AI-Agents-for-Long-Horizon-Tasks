"""
Bounded Run Manager & SSE Event Broadcaster for AAFLHT Agent World.

- Isolates every run under `workspace/api_runs/{run_id}/`.
- Uses a bounded single-worker ThreadPoolExecutor (`max_workers=1`) so local Ollama
  never gets overloaded and the FastAPI event loop never blocks.
- Persists authoritative run metadata (`run_meta.json`), `task_state.json`, and
  `events.jsonl` so historical runs remain inspectable and replayable across restarts.
- Assigns opaque `artifact_id`s so clients can never supply arbitrary filesystem paths.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Callable

from aaflht.checkpoint import CheckpointManager, DuplicateResumeError
from aaflht.domains import DomainRegistry
from aaflht.executor import Executor
from aaflht.llm_client import DEFAULT_OLLAMA_MODEL, OllamaClient
from aaflht.logger import EventLogger, LogEntry
from aaflht.memory import MemoryStore
from aaflht.orchestrator import Orchestrator
from aaflht.planner import Planner
from aaflht.policy import ExecutionBudget
from aaflht.router import ModelRouter
from aaflht.sandbox import probe_docker_availability
from aaflht.schemas import (
    HumanDecision,
    RevenueTaskSpec,
    StructuredJsonTaskSpec,
    TaskOverallStatus,
    TaskState,
)
from aaflht.state_store import TaskStateStore
from aaflht.tools import WorkspaceToolRegistry, compute_sha256, resolve_workspace_path
from aaflht.verifier import IndependentVerifier
from api.models import ArtifactItem, DomainKind, ExecutionMode, RunDetailResponse, RunSummary
from api.scenarios import DEFAULT_SALES_CSV, DEFAULT_STRUCTURED_JSON, build_scenario_llm

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB upload safety cap
TERMINAL_EVENT_TYPES = frozenset(
    {"task_completed", "task_blocked", "budget_exceeded", "task_failed", "task_cancelled"}
)
TERMINAL_RUN_STATUSES = frozenset(
    {"completed", "blocked", "budget_exceeded", "failed", "cancelled"}
)
INTERNAL_FILES = frozenset(
    {
        "task_state.json",
        "events.jsonl",
        "run_meta.json",
        "memory.sqlite",
        "memory.sqlite-wal",
        "memory.sqlite-shm",
        "checkpoints.sqlite",
        "checkpoints.sqlite-wal",
        "checkpoints.sqlite-shm",
    }
)
META_LOCK_RETRY_ATTEMPTS = 12
META_LOCK_BASE_DELAY_SECONDS = 0.005


class MetadataStorageError(RuntimeError):
    """Raised when persistent run metadata cannot be read or written due to a transient storage lock/IO error."""


def _is_transient_windows_lock_error(exc: OSError) -> bool:
    if isinstance(exc, PermissionError):
        return True
    winerr = getattr(exc, "winerror", None)
    return winerr in (5, 32, 33)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _sanitize_run_id(run_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{4,64}", run_id):
        raise ValueError("Invalid run_id format.")
    return run_id


class _RunChannel:
    """Thread-safe pub/sub bridge from synchronous Orchestrator worker to async SSE clients."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[LogEntry | None]]] = []
        self.done = False

    def publish(self, entry: LogEntry) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for loop, q in subs:
            if not loop.is_closed():
                loop.call_soon_threadsafe(q.put_nowait, entry)

    def close(self) -> None:
        with self._lock:
            self.done = True
            subs = list(self._subscribers)
        for loop, q in subs:
            if not loop.is_closed():
                loop.call_soon_threadsafe(q.put_nowait, None)

    def subscribe(self, loop: asyncio.AbstractEventLoop) -> asyncio.Queue[LogEntry | None]:
        q: asyncio.Queue[LogEntry | None] = asyncio.Queue(maxsize=512)
        with self._lock:
            if self.done:
                q.put_nowait(None)
            else:
                self._subscribers.append((loop, q))
        return q

    def unsubscribe(self, q: asyncio.Queue[LogEntry | None]) -> None:
        with self._lock:
            self._subscribers = [(lp, sub_q) for lp, sub_q in self._subscribers if sub_q is not q]


class RunManager:
    """Manages isolated AAFLHT runs, persistence, artifact downloads, and SSE streaming."""

    def __init__(self, runs_root: str | Path = Path("workspace") / "api_runs") -> None:
        self.runs_root = Path(runs_root).resolve()
        self.runs_root.mkdir(parents=True, exist_ok=True)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="aaflht-worker")
        self._lock = threading.Lock()
        self._meta_lock = threading.RLock()
        self._meta_cache: dict[str, RunSummary] = {}
        self._channels: dict[str, _RunChannel] = {}
        self._active_runs: set[str] = set()
        self.repository_cancels: dict[str, threading.Event] = {}

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    @property
    def active_count(self) -> int:
        with self._lock:
            return len(self._active_runs)

    def _run_dir(self, run_id: str) -> Path:
        safe_id = _sanitize_run_id(run_id)
        target = (self.runs_root / safe_id).resolve()
        if not target.is_relative_to(self.runs_root):
            raise ValueError("Invalid run directory.")
        return target

    def _write_meta(self, run_dir: Path, meta: RunSummary) -> None:
        """Atomically persist `run_meta.json` under `_meta_lock` with bounded Windows lock retries."""
        meta_path = run_dir / "run_meta.json"
        payload = meta.model_dump_json(indent=2)
        with self._meta_lock:
            existing = self._meta_cache.get(meta.run_id)
            if (
                existing is not None
                and existing.run_status in TERMINAL_RUN_STATUSES
                and meta.run_status not in TERMINAL_RUN_STATUSES
            ):
                # Prevent stale non-terminal updates from overwriting a recorded terminal state.
                return

            tmp = run_dir / f"run_meta.{uuid.uuid4().hex}.tmp"
            last_exc: OSError | None = None
            try:
                tmp.write_text(payload, encoding="utf-8")
                for attempt in range(META_LOCK_RETRY_ATTEMPTS):
                    try:
                        tmp.replace(meta_path)
                        self._meta_cache[meta.run_id] = meta
                        return
                    except OSError as exc:
                        if not _is_transient_windows_lock_error(exc):
                            raise
                        last_exc = exc
                        time.sleep(min(0.1, META_LOCK_BASE_DELAY_SECONDS * (attempt + 1)))
            finally:
                if tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
            raise MetadataStorageError(
                f"Transient storage error persisting metadata for '{meta.run_id}': {last_exc}"
            ) from last_exc

    def _update_meta(
        self,
        run_id: str,
        run_dir: Path,
        updater: Callable[[RunSummary], RunSummary],
        *,
        fallback_base: RunSummary,
    ) -> RunSummary:
        """Synchronized read-modify-write of `run_meta.json` preserving monotonic terminal states."""
        with self._meta_lock:
            current = self._meta_cache.get(run_id)
            if current is None:
                try:
                    current = self._read_meta(run_dir) or fallback_base
                except MetadataStorageError:
                    current = fallback_base
            updated = updater(current)
            self._write_meta(run_dir, updated)
            return updated

    def _read_meta(self, run_dir: Path) -> RunSummary | None:
        """Read `run_meta.json` under `_meta_lock`; never mask transient lock errors as 404."""
        meta_path = run_dir / "run_meta.json"
        with self._meta_lock:
            cached = self._meta_cache.get(run_dir.name)
            if not meta_path.exists():
                if cached is not None and run_dir.exists():
                    return cached
                return None

            last_exc: OSError | None = None
            for attempt in range(META_LOCK_RETRY_ATTEMPTS):
                try:
                    raw = meta_path.read_text(encoding="utf-8")
                    parsed = RunSummary.model_validate_json(raw)
                    self._meta_cache[parsed.run_id] = parsed
                    return parsed
                except OSError as exc:
                    if not _is_transient_windows_lock_error(exc):
                        raise MetadataStorageError(
                            f"Storage error reading metadata for '{run_dir.name}': {exc}"
                        ) from exc
                    last_exc = exc
                    time.sleep(min(0.1, META_LOCK_BASE_DELAY_SECONDS * (attempt + 1)))
                except Exception as exc:
                    raise MetadataStorageError(
                        f"Corrupted or unreadable metadata for '{run_dir.name}': {exc}"
                    ) from exc

            if cached is not None:
                return cached
            raise MetadataStorageError(
                f"Transient file-lock error reading metadata for '{run_dir.name}': {last_exc}"
            ) from last_exc

    def _load_state_dict(self, run_dir: Path) -> tuple[TaskState | None, dict[str, Any] | None]:
        state_path = run_dir / "task_state.json"
        if not state_path.exists():
            return None, None
        try:
            st = TaskStateStore(state_path).load()
            return st, st.model_dump(mode="json")
        except Exception:
            try:
                return None, json.loads(state_path.read_text(encoding="utf-8"))
            except Exception:
                return None, None

    def _refresh_summary_from_state(self, run_dir: Path, meta: RunSummary) -> RunSummary:
        st, _ = self._load_state_dict(run_dir)
        if meta.domain == "repository_maintenance_v1" and meta.run_id not in self._active_runs:
            from api.repository_runs import interrupted
            if interrupted(run_dir, meta):
                meta = meta.model_copy(update={"run_status": "interrupted"})
        if st is None:
            if meta.domain == "repository_maintenance_v1" and meta.run_status == "completed":
                return meta.model_copy(update={"run_status": "blocked", "error": "Repository state unavailable"})
            return meta
        if meta.domain == "repository_maintenance_v1" and meta.run_status == "completed" and st.overall_status.value != "completed":
            meta = meta.model_copy(update={"run_status": "blocked", "error": "Repository verification invalidated"})
        verified_reqs = sum(1 for r in st.requirements.values() if r.status.value == "completed")
        update: dict[str, Any] = {
            "overall_status": st.overall_status.value,
            "plan_version": st.plan_version,
            "total_rounds": st.total_rounds,
            "total_tool_calls": st.total_tool_calls,
            "replan_count": st.replan_count,
            "verified_requirements": verified_reqs,
            "total_requirements": len(st.requirements),
        }
        return meta.model_copy(update=update)

    def create_and_start_run(
        self,
        *,
        domain: DomainKind,
        user_goal: str,
        execution_mode: ExecutionMode,
        scenario_id: str | None = None,
        uploaded_bytes: bytes | None = None,
        uploaded_filename: str | None = None,
        date_column: str = "date",
        amount_column: str = "revenue",
        group_by_field: str = "category",
        value_field: str = "amount",
        max_rounds: int = 10,
        max_tool_calls: int = 25,
        max_retries_per_subtask: int = 1,
        max_replans: int = 2,
        max_runtime_seconds: float = 180.0,
        model_name: str = DEFAULT_OLLAMA_MODEL,
    ) -> RunSummary:
        if execution_mode == "historical_replay":
            raise ValueError("Cannot create a new run in historical_replay mode; inspect an existing run.")
        if uploaded_bytes is not None and len(uploaded_bytes) > MAX_UPLOAD_BYTES:
            raise ValueError(f"Uploaded file exceeds maximum allowed size ({MAX_UPLOAD_BYTES} bytes).")

        run_id = f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        run_dir = self._run_dir(run_id)
        ws_dir = run_dir / "workspace"
        ws_dir.mkdir(parents=True, exist_ok=False)

        # Server-controlled safe filenames (clients never control arbitrary filesystem paths)
        if domain == "revenue_v1":
            if uploaded_filename and not uploaded_filename.lower().endswith(".csv"):
                raise ValueError("Domain 'revenue_v1' only accepts .csv files.")
            source_file = "sales.csv"
            output_file = "monthly_revenue.json"
            content_bytes = uploaded_bytes if uploaded_bytes is not None else DEFAULT_SALES_CSV.encode("utf-8")
            (ws_dir / source_file).write_bytes(content_bytes)
            acceptance: RevenueTaskSpec | StructuredJsonTaskSpec = RevenueTaskSpec(
                source_csv=source_file,
                output_json=output_file,
                date_column=date_column,
                amount_column=amount_column,
            )
            default_goal = (
                f"Read {source_file}, calculate total and monthly revenue using aggregate_csv_by_month "
                f"(date_column='{date_column}', amount_column='{amount_column}'), and write {output_file}."
            )
        else:
            if uploaded_filename and not uploaded_filename.lower().endswith(".json"):
                raise ValueError("Domain 'structured_json_v1' only accepts .json files.")
            source_file = "records.json"
            output_file = "category_summary.json"
            content_bytes = uploaded_bytes if uploaded_bytes is not None else DEFAULT_STRUCTURED_JSON.encode("utf-8")
            (ws_dir / source_file).write_bytes(content_bytes)
            acceptance = StructuredJsonTaskSpec(
                source_json=source_file,
                output_json=output_file,
                group_by_field=group_by_field,
                value_field=value_field,
            )
            default_goal = (
                f"Read {source_file}, group records by '{group_by_field}' summing '{value_field}' "
                f"using transform_json_records, and write {output_file}."
            )

        effective_goal = user_goal.strip() or default_goal
        budget = ExecutionBudget(
            max_rounds=max_rounds,
            max_tool_calls=max_tool_calls,
            max_retries_per_subtask=max_retries_per_subtask,
            max_replans=max_replans,
            max_runtime_seconds=max_runtime_seconds,
        )

        # Build LLM client strictly according to declared mode (NEVER silently fall back!)
        if execution_mode == "live":
            llm_client: Any = OllamaClient(model=model_name)
            effective_model = model_name
        else:
            eff_scenario = scenario_id or (
                "structured_json_success" if domain == "structured_json_v1" else "normal_success"
            )
            llm_client = build_scenario_llm(
                eff_scenario,
                source_file=source_file,
                output_file=output_file,
                date_column=date_column,
                amount_column=amount_column,
                group_by_field=group_by_field,
                value_field=value_field,
            )
            effective_model = f"scripted:{eff_scenario}"

        meta = RunSummary(
            run_id=run_id,
            task_id=run_id,
            domain=domain,
            execution_mode=execution_mode,
            scenario_id=scenario_id,
            user_goal=effective_goal,
            run_status="queued",
            model_name=effective_model,
            created_at=_utc_now(),
        )
        self._write_meta(run_dir, meta)

        channel = _RunChannel()
        with self._lock:
            self._channels[run_id] = channel
            self._active_runs.add(run_id)

        def _worker() -> None:
            started = time.monotonic()
            running_meta = meta
            try:
                running_meta = self._update_meta(
                    run_id,
                    run_dir,
                    lambda cur: cur.model_copy(update={"run_status": "running"}),
                    fallback_base=meta,
                )
                registry = WorkspaceToolRegistry(ws_dir)
                store = TaskStateStore(run_dir / "task_state.json")
                mem_store = MemoryStore(run_dir / "memory.sqlite")
                cp_mgr = CheckpointManager(run_dir / "checkpoints.sqlite")
                router = ModelRouter(
                    clients={effective_model: llm_client},
                    default_model=effective_model,
                )
                logger = EventLogger(
                    run_dir / "events.jsonl",
                    task_id=run_id,
                    run_id=run_id,
                    on_event=channel.publish,
                )
                verifier = IndependentVerifier(ws_dir)
                orch = Orchestrator(
                    planner=Planner(router),
                    executor=Executor(router, registry, max_steps_per_subtask=5),
                    verifier=verifier,
                    state_store=store,
                    tool_registry=registry,
                    logger=logger,
                    budget=budget,
                    acceptance=acceptance,
                    memory_store=mem_store,
                    checkpoint_manager=cp_mgr,
                )
                final_state = orch.run_task(run_id, effective_goal)
                # Persist router telemetry summary cleanly into run_dir
                (run_dir / "routing_telemetry.json").write_text(
                    json.dumps(
                        {
                            "stats": router.get_stats(),
                            "history": [r.model_dump(mode="json") for r in router.get_history()],
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                elapsed = round(time.monotonic() - started, 3)
                status_map = {
                    TaskOverallStatus.COMPLETED: "completed",
                    TaskOverallStatus.BLOCKED: "blocked",
                    TaskOverallStatus.BUDGET_EXCEEDED: "budget_exceeded",
                    TaskOverallStatus.PAUSED: "paused",
                    TaskOverallStatus.CLARIFICATION_REQUIRED: "clarification_required",
                    TaskOverallStatus.APPROVAL_REQUIRED: "approval_required",
                    TaskOverallStatus.CANCELLED: "cancelled",
                }
                final_status = status_map.get(final_state.overall_status, "blocked")
                terminal_error = (
                    final_state.facts.get("failure_reason")
                    or final_state.facts.get("goal_contract_failure")
                    or final_state.facts.get("budget_exceeded_reason")
                )
                self._update_meta(
                    run_id,
                    run_dir,
                    lambda cur: self._refresh_summary_from_state(
                        run_dir,
                        cur.model_copy(
                            update={
                                "run_status": final_status,
                                "completed_at": _utc_now(),
                                "elapsed_seconds": elapsed,
                                "error": terminal_error,
                            }
                        ),
                    ),
                    fallback_base=running_meta,
                )
            except Exception as exc:
                elapsed = round(time.monotonic() - started, 3)
                err_text = f"{type(exc).__name__}: {exc}"
                try:
                    self._update_meta(
                        run_id,
                        run_dir,
                        lambda cur: cur.model_copy(
                            update={
                                "run_status": "failed",
                                "completed_at": _utc_now(),
                                "elapsed_seconds": elapsed,
                                "error": err_text,
                            }
                        ),
                        fallback_base=running_meta,
                    )
                except MetadataStorageError:
                    with self._meta_lock:
                        self._meta_cache[run_id] = running_meta.model_copy(
                            update={
                                "run_status": "failed",
                                "completed_at": _utc_now(),
                                "elapsed_seconds": elapsed,
                                "error": err_text,
                            }
                        )
            finally:
                channel.close()
                with self._lock:
                    self._active_runs.discard(run_id)

        self._executor.submit(_worker)
        return meta

    def list_runs(self) -> list[RunSummary]:
        items: list[RunSummary] = []
        if not self.runs_root.exists():
            return items
        for child in sorted(self.runs_root.iterdir(), reverse=True):
            if not child.is_dir():
                continue
            try:
                meta = self._read_meta(child)
            except MetadataStorageError:
                continue
            if meta is not None:
                items.append(self._refresh_summary_from_state(child, meta))
        return items

    def list_artifacts(self, run_id: str) -> list[ArtifactItem]:
        run_dir = self._run_dir(run_id)
        ws_dir = run_dir / "workspace"
        if not ws_dir.exists():
            return []
        meta = self._read_meta(run_dir)
        if meta and meta.domain == 'repository_maintenance_v1':
            # Only the repository endpoint exposes validated snapshots, never orphan generations.
            return []
        st, _ = self._load_state_dict(run_dir)
        contract_output = (
            st.acceptance_contract.output_json
            if (st is not None and st.acceptance_contract is not None)
            else None
        )
        tracked = st.artifacts if st is not None else {}

        items: list[ArtifactItem] = []
        for fpath in sorted(ws_dir.rglob("*")):
            if fpath.is_symlink() or not fpath.resolve().is_relative_to(ws_dir.resolve()):
                continue
            if not fpath.is_file() or fpath.name in INTERNAL_FILES:
                continue
            rel = fpath.relative_to(ws_dir).as_posix()
            art_id = "art_" + hashlib.sha256(rel.encode("utf-8")).hexdigest()[:12]
            rec = tracked.get(rel)
            size = fpath.stat().st_size
            ctype = "application/json" if rel.endswith(".json") else ("text/csv" if rel.endswith(".csv") else "text/plain")
            preview: str | None = None
            if size <= 16_384:
                try:
                    preview = fpath.read_text(encoding="utf-8")[:4000]
                except Exception:
                    preview = None
            items.append(
                ArtifactItem(
                    artifact_id=art_id,
                    path=rel,
                    produced_by_subtask=rec.produced_by_subtask if rec else "input_dataset",
                    verified=bool(rec.verified) if rec else False,
                    is_contract_output=(rel == contract_output),
                    sha256_hash=(rec.sha256_hash if (rec and rec.sha256_hash) else compute_sha256(fpath)),
                    size_bytes=size,
                    content_type=ctype,
                    preview=preview,
                )
            )
        return items

    def resolve_artifact_file(self, run_id: str, artifact_id: str) -> tuple[Path, ArtifactItem] | None:
        run_dir = self._run_dir(run_id)
        ws_dir = run_dir / "workspace"
        for item in self.list_artifacts(run_id):
            if item.artifact_id == artifact_id:
                resolved = resolve_workspace_path(ws_dir, item.path)
                if resolved.is_file():
                    return resolved, item
        return None

    def get_run_detail(self, run_id: str) -> RunDetailResponse | None:
        run_dir = self._run_dir(run_id)
        meta = self._read_meta(run_dir)
        if meta is None:
            return None
        meta = self._refresh_summary_from_state(run_dir, meta)
        _, state_dict = self._load_state_dict(run_dir)
        events = self.get_events(run_id)
        with self._lock:
            is_active = run_id in self._active_runs
        return RunDetailResponse(
            meta=meta,
            state=state_dict,
            artifacts=self.list_artifacts(run_id),
            event_count=len(events),
            is_historical_replay=(not is_active and meta.run_status in ("completed", "blocked", "budget_exceeded", "failed")),
        )

    def get_events(self, run_id: str, *, after_seq: int = 0) -> list[dict[str, Any]]:
        run_dir = self._run_dir(run_id)
        log_path = run_dir / "events.jsonl"
        if not log_path.exists():
            return []
        entries = EventLogger(log_path, task_id=run_id, run_id=run_id).read_events()
        return [e.model_dump(mode="json") for e in entries if e.seq > after_seq]

    def get_verification_report(self, run_id: str) -> dict[str, Any] | None:
        detail = self.get_run_detail(run_id)
        if detail is None:
            return None
        state = detail.state or {}
        reqs = state.get("requirements", {})
        requirements_view = []
        for req_id, req in reqs.items():
            requirements_view.append(
                {
                    "subtask_id": req_id,
                    "requirement_id": req.get("requirement_id"),
                    "title": req.get("title"),
                    "status": req.get("status"),
                    "depends_on": req.get("depends_on", []),
                    "attempts": req.get("attempts", 0),
                    "acceptance_criteria": req.get("acceptance_criteria", []),
                    "verification_evidence": req.get("verification_evidence"),
                    "verification_history": req.get("verification_history", []),
                    "attempt_history": req.get("attempt_history", []),
                    "blocker_reason": req.get("blocker_reason"),
                }
            )
        return {
            "run_id": run_id,
            "overall_status": state.get("overall_status"),
            "plan_version": state.get("plan_version", 0),
            "replan_count": state.get("replan_count", 0),
            "acceptance_contract": state.get("acceptance_contract"),
            "goal_verification": state.get("goal_verification"),
            "requirements": requirements_view,
            "artifacts": [a.model_dump(mode="json") for a in detail.artifacts],
        }

    # --- Phase II-H Read & Control Endpoints ---

    def get_hierarchy(self, run_id: str) -> dict[str, Any] | None:
        detail = self.get_run_detail(run_id)
        if detail is None:
            return None
        state = detail.state or {}
        milestones = list((state.get("milestones") or {}).values())
        reqs = list((state.get("requirements") or {}).values())
        edges = []
        for r in reqs:
            for dep in r.get("depends_on", []):
                edges.append({"from": dep, "to": r["subtask_id"], "kind": "subtask_dependency"})
            for adep in r.get("artifact_dependencies", []):
                edges.append({"from": adep, "to": r["subtask_id"], "kind": "artifact_dependency"})
        return {
            "run_id": run_id,
            "plan_version": state.get("plan_version", 0),
            "contract_version": state.get("contract_version", 1),
            "milestones": milestones,
            "requirements": [
                {
                    "subtask_id": r["subtask_id"],
                    "requirement_id": r.get("requirement_id"),
                    "milestone_id": r.get("milestone_id"),
                    "title": r.get("title"),
                    "status": r.get("status"),
                    "required": r.get("required", True),
                    "depends_on": r.get("depends_on", []),
                    "artifact_dependencies": r.get("artifact_dependencies", []),
                    "attempts": r.get("attempts", 0),
                }
                for r in reqs
            ],
            "edges": edges,
        }

    def get_memory_snapshot(self, run_id: str) -> dict[str, Any] | None:
        run_dir = self._run_dir(run_id)
        if self._read_meta(run_dir) is None:
            return None
        db_path = run_dir / ('memory.db' if (run_dir/'memory.db').exists() else 'memory.sqlite')
        if not db_path.exists():
            return {"run_id": run_id, "count": 0, "records": []}
        recs = MemoryStore(db_path).list_for_run(run_id, include_invalidated=True)
        return {
            "run_id": run_id,
            "count": len(recs),
            "records": [r.model_dump(mode="json") for r in recs],
        }

    def get_checkpoints_snapshot(self, run_id: str) -> dict[str, Any] | None:
        run_dir = self._run_dir(run_id)
        if self._read_meta(run_dir) is None:
            return None
        db_path = run_dir / ('checkpoints.db' if (run_dir/'checkpoints.db').exists() else 'checkpoints.sqlite')
        if not db_path.exists():
            return {"run_id": run_id, "checkpoints": [], "journal": []}
        mgr = CheckpointManager(db_path)
        cps = mgr.list_checkpoints(run_id)
        journal = mgr.list_journal(run_id)
        return {
            "run_id": run_id,
            "checkpoints": [
                {
                    "checkpoint_id": c.checkpoint_id,
                    "seq": c.seq,
                    "plan_version": c.plan_version,
                    "active_subtask_id": c.active_subtask_id,
                    "state_sha256": c.state_sha256,
                    "artifact_hashes": c.artifact_hashes,
                    "budget_snapshot": c.budget_snapshot,
                    "created_at": c.created_at.isoformat(),
                }
                for c in cps
            ],
            "journal": [j.model_dump(mode="json") for j in journal],
        }

    def get_recovery_and_routing(self, run_id: str) -> dict[str, Any] | None:
        detail = self.get_run_detail(run_id)
        if detail is None:
            return None
        run_dir = self._run_dir(run_id)
        events = self.get_events(run_id)
        decisions = [
            {
                "seq": ev["seq"],
                "subtask_id": ev.get("subtask_id"),
                "action": ev["payload"].get("action"),
                "reason": ev["payload"].get("reason"),
                "failure_record": ev["payload"].get("failure_record"),
                "backoff_seconds": ev["payload"].get("backoff_seconds", 0.0),
                "timestamp": ev["timestamp"],
            }
            for ev in events
            if ev["event_type"] == "policy_decision"
        ]
        routing_path = run_dir / "routing_telemetry.json"
        routing = (
            json.loads(routing_path.read_text(encoding="utf-8"))
            if routing_path.exists()
            else {"stats": None, "history": []}
        )
        state = detail.state or {}
        return {
            "run_id": run_id,
            "pending_intervention": state.get("pending_intervention"),
            "human_decisions": state.get("human_decisions", []),
            "contract_version": state.get("contract_version", 1),
            "contract_revisions": state.get("contract_revisions", []),
            "recovery_decisions": decisions,
            "model_routing": routing,
        }

    def cancel_run(self, run_id: str, reason: str = "Cancelled via API") -> RunSummary | None:
        run_dir = self._run_dir(run_id)
        meta = self._read_meta(run_dir)
        if meta is None:
            return None
        if meta.domain == "repository_maintenance_v1":
            with self._lock:
                event = self.repository_cancels.get(run_id)
                if event:
                    event.set()
            return meta
        state_path = run_dir / "task_state.json"
        if state_path.exists():
            store = TaskStateStore(state_path)
            st = store.load()
            if st.overall_status not in (TaskOverallStatus.COMPLETED, TaskOverallStatus.CANCELLED):
                store.set_overall_status(
                    TaskOverallStatus.CANCELLED,
                    reason=reason,
                    fact_key="cancelled_reason",
                    caller_role="orchestrator",
                )
                EventLogger(run_dir / "events.jsonl", task_id=run_id, run_id=run_id).log_event(
                    "task_cancelled", {"reason": reason}, component="orchestrator"
                )
        updated = self._update_meta(
            run_id,
            run_dir,
            lambda cur: cur.model_copy(
                update={"run_status": "cancelled", "completed_at": _utc_now(), "error": reason}
            ),
            fallback_base=meta,
        )
        return updated

    def submit_intervention_decision(
        self, run_id: str, decision: HumanDecision
    ) -> RunDetailResponse | None:
        run_dir = self._run_dir(run_id)
        meta = self._read_meta(run_dir)
        if meta is None:
            return None
        store = TaskStateStore(run_dir / "task_state.json")
        state = store.apply_human_decision(decision, caller_role="orchestrator")
        EventLogger(run_dir / "events.jsonl", task_id=run_id, run_id=run_id).log_event(
            "human_decision_recorded",
            {
                **decision.model_dump(mode="json"),
                "resulting_status": state.overall_status.value,
            },
            component="orchestrator",
            plan_version=state.plan_version,
        )
        status_val = state.overall_status.value
        mapped = status_val if status_val in ("completed", "blocked", "budget_exceeded", "cancelled", "paused") else "running"
        self._update_meta(
            run_id,
            run_dir,
            lambda cur: self._refresh_summary_from_state(
                run_dir, cur.model_copy(update={"run_status": mapped})
            ),
            fallback_base=meta,
        )
        return self.get_run_detail(run_id)

    def resume_run(
        self, run_id: str, *, confirm_unknown_action: str | None = None
    ) -> RunDetailResponse | None:
        run_dir = self._run_dir(run_id)
        meta = self._read_meta(run_dir)
        if meta is None:
            return None
        if meta.domain == "repository_maintenance_v1":
            from api.repository_runs import resume
            return resume(self, run_dir, meta)
        ws_dir = run_dir / "workspace"
        cp_path = run_dir / "checkpoints.sqlite"
        if not cp_path.exists():
            raise ValueError(f"Run '{run_id}' has no durable checkpoints database to resume from.")
        cp_mgr = CheckpointManager(cp_path)
        mem_store = MemoryStore(run_dir / "memory.sqlite")
        registry = WorkspaceToolRegistry(ws_dir)
        store = TaskStateStore(run_dir / "task_state.json")
        logger = EventLogger(run_dir / "events.jsonl", task_id=run_id, run_id=run_id)
        verifier = IndependentVerifier(ws_dir)

        if meta.execution_mode == "live":
            llm_client: Any = OllamaClient(model=meta.model_name or DEFAULT_OLLAMA_MODEL)
        else:
            llm_client = build_scenario_llm(
                meta.scenario_id or ("structured_json_success" if meta.domain == "structured_json_v1" else "normal_success"),
                source_file="records.json" if meta.domain == "structured_json_v1" else "sales.csv",
                output_file="category_summary.json" if meta.domain == "structured_json_v1" else "monthly_revenue.json",
            )
        orch = Orchestrator(
            planner=Planner(llm_client),
            executor=Executor(llm_client, registry, max_steps_per_subtask=5),
            verifier=verifier,
            state_store=store,
            tool_registry=registry,
            logger=logger,
            memory_store=mem_store,
            checkpoint_manager=cp_mgr,
            use_adaptive_recovery=True,
        )
        final_state = orch.resume_task(run_id, confirm_unknown_action=confirm_unknown_action)
        status_map = {
            TaskOverallStatus.COMPLETED: "completed",
            TaskOverallStatus.BLOCKED: "blocked",
            TaskOverallStatus.BUDGET_EXCEEDED: "budget_exceeded",
            TaskOverallStatus.APPROVAL_REQUIRED: "approval_required",
            TaskOverallStatus.CLARIFICATION_REQUIRED: "clarification_required",
            TaskOverallStatus.PAUSED: "paused",
            TaskOverallStatus.CANCELLED: "cancelled",
        }
        self._update_meta(
            run_id,
            run_dir,
            lambda cur: self._refresh_summary_from_state(
                run_dir,
                cur.model_copy(
                    update={"run_status": status_map.get(final_state.overall_status, "blocked")}
                ),
            ),
            fallback_base=meta,
        )
        return self.get_run_detail(run_id)

    @staticmethod
    def get_system_capabilities() -> dict[str, Any]:
        docker_ok, docker_msg = probe_docker_availability()
        return {
            "phase": "Phase II",
            "ownership": "Individual Major Project (Sanjeev Kumar, R23EA106, REVA University)",
            "domains": [d.model_dump() for d in DomainRegistry().list_domains()],
            "sandbox": {
                "docker_available": docker_ok,
                "untrusted_code_execution_enabled": docker_ok,
                "isolation_mode": "os_container" if docker_ok else "disabled_fail_closed_for_untrusted_code",
                "details": docker_msg,
            },
            "capabilities": {
                "hierarchical_planning": True,
                "persistent_sqlite_memory": True,
                "durable_checkpoints_and_resume": True,
                "adaptive_failure_classification": True,
                "dependency_aware_parallel_execution": True,
                "model_routing": True,
                "human_in_the_loop_oversight": True,
                "verified_experience_adaptation": True,
            },
        }

    async def stream_events(self, run_id: str, *, after_seq: int = 0) -> AsyncIterator[str]:
        """Yield SSE frames: replays missed persisted events then streams live events."""
        run_dir = self._run_dir(run_id)
        if not (run_dir / "run_meta.json").exists():
            yield f"event: error\ndata: {json.dumps({'detail': 'Run not found'})}\n\n"
            return

        loop = asyncio.get_running_loop()
        with self._lock:
            channel = self._channels.get(run_id)
        q = channel.subscribe(loop) if channel is not None else None

        last_sent_seq = after_seq
        terminal_seen = False
        try:
            # 1. Replay missed persisted events first (deduplicated by seq)
            for ev in self.get_events(run_id, after_seq=last_sent_seq):
                last_sent_seq = ev["seq"]
                yield f"id: {ev['seq']}\nevent: {ev['event_type']}\ndata: {json.dumps(ev)}\n\n"
                if ev["event_type"] in TERMINAL_EVENT_TYPES:
                    terminal_seen = True

            if terminal_seen or q is None:
                return

            # 2. Stream live events with periodic heartbeat
            while True:
                try:
                    item = await asyncio.wait_for(q.get(), timeout=10.0)
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if item is None:
                    # Flush any remaining persisted events on close
                    for ev in self.get_events(run_id, after_seq=last_sent_seq):
                        last_sent_seq = ev["seq"]
                        yield f"id: {ev['seq']}\nevent: {ev['event_type']}\ndata: {json.dumps(ev)}\n\n"
                    return
                if item.seq <= last_sent_seq:
                    continue
                last_sent_seq = item.seq
                ev_dict = item.model_dump(mode="json")
                yield f"id: {item.seq}\nevent: {item.event_type}\ndata: {json.dumps(ev_dict)}\n\n"
                if item.event_type in TERMINAL_EVENT_TYPES:
                    return
        finally:
            if channel is not None and q is not None:
                channel.unsubscribe(q)
