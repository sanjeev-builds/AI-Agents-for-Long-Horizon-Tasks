"""
Phase II-C: Durable Execution Journal, Checkpoints, Idempotency & Crash Recovery.

Architecture:
  - `TaskStateStore` (`task_state.json`) remains the authoritative runtime state API.
  - `CheckpointManager` (SQLite, WAL mode, `synchronous=FULL`, `RLock`) persists:
      1. SHA-256 integrity-verified point-in-time `CheckpointRecord` snapshots.
      2. Append/update `JournalEntry` lifecycle records (`INTENDED` -> `STARTED` ->
         `EXECUTED` -> `VERIFIED` -> `COMMITTED` | `FAILED` | `UNKNOWN_OUTCOME`)
         keyed by deterministic `idempotency_key`s.
      3. Exclusive active-resume leases so duplicate concurrent `resume_task()` calls
         are rejected deterministically (`DuplicateResumeError`).
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Iterator

from pydantic import BaseModel, ConfigDict, Field

from aaflht.schemas import TaskState, utc_now


def _is_pid_alive(pid: int) -> bool:
    """Cross-platform check whether an OS process ID is still running."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == STILL_ACTIVE
            return False
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class JournalStatus(str, Enum):
    INTENDED = "intended"
    STARTED = "started"
    EXECUTED = "executed"
    VERIFIED = "verified"
    COMMITTED = "committed"
    FAILED = "failed"
    UNKNOWN_OUTCOME = "unknown_outcome"


class SideEffectKind(str, Enum):
    IDEMPOTENT = "idempotent"
    IRREVERSIBLE = "irreversible"


class CheckpointError(RuntimeError):
    """Base error for checkpoint integrity or durability failures."""


class CheckpointIntegrityError(CheckpointError):
    """Raised when a persisted checkpoint fails SHA-256 verification."""


class DuplicateResumeError(CheckpointError):
    """Raised when a concurrent or duplicate resume attempt collides with an active lease."""


class JournalEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    journal_id: str
    idempotency_key: str
    run_id: str
    subtask_id: str
    attempt: int = Field(..., ge=1)
    operation_type: str = "subtask_execution"
    side_effect_kind: SideEffectKind = SideEffectKind.IDEMPOTENT
    status: JournalStatus
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class CheckpointRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checkpoint_id: str
    run_id: str
    task_id: str
    seq: int = Field(..., ge=1)
    plan_version: int = Field(..., ge=0)
    contract_fingerprint: str | None = None
    active_subtask_id: str | None = None
    state_json: str
    state_sha256: str
    artifact_hashes: dict[str, str] = Field(default_factory=dict)
    budget_snapshot: dict[str, Any] = Field(default_factory=dict)
    memory_refs: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


def make_idempotency_key(run_id: str, plan_version: int, subtask_id: str, attempt: int) -> str:
    raw = f"{run_id}|v{plan_version}|{subtask_id}|attempt_{attempt}".encode("utf-8")
    return f"idem_{hashlib.sha256(raw).hexdigest()[:24]}"


class CheckpointManager:
    """Thread-safe SQLite durable checkpoint & execution journal manager."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=FULL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.row_factory = sqlite3.Row
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS checkpoints (
                    checkpoint_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    plan_version INTEGER NOT NULL,
                    contract_fingerprint TEXT,
                    active_subtask_id TEXT,
                    state_json TEXT NOT NULL,
                    state_sha256 TEXT NOT NULL,
                    artifact_hashes_json TEXT NOT NULL,
                    budget_snapshot_json TEXT NOT NULL,
                    memory_refs_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS execution_journal (
                    journal_id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    run_id TEXT NOT NULL,
                    subtask_id TEXT NOT NULL,
                    attempt INTEGER NOT NULL,
                    operation_type TEXT NOT NULL,
                    side_effect_kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS resume_leases (
                    run_id TEXT PRIMARY KEY,
                    lease_token TEXT NOT NULL,
                    acquired_at TEXT NOT NULL,
                    expires_at TEXT,
                    owner_pid INTEGER
                )
                """
            )
            # Backward-compatible schema upgrade for pre-existing checkpoint SQLite databases
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(resume_leases)").fetchall()}
            if "expires_at" not in cols:
                conn.execute("ALTER TABLE resume_leases ADD COLUMN expires_at TEXT")
            if "owner_pid" not in cols:
                conn.execute("ALTER TABLE resume_leases ADD COLUMN owner_pid INTEGER")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_cp_run_seq ON checkpoints(run_id, seq)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jr_run_status ON execution_journal(run_id, status)")

    # --- Exclusive Resume Leases (with Stale-Lease TTL & Dead-PID Reclamation) ---

    def acquire_resume_lease(
        self,
        run_id: str,
        *,
        ttl_seconds: float = 300.0,
        owner_pid: int | None = None,
    ) -> str:
        token = f"lease_{uuid.uuid4().hex[:16]}"
        now = utc_now()
        expires = now + timedelta(seconds=max(0.05, ttl_seconds))
        pid = os.getpid() if owner_pid is None else int(owner_pid)
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT lease_token, acquired_at, expires_at, owner_pid FROM resume_leases WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if existing is not None:
                exp_raw = existing["expires_at"]
                holder_pid = existing["owner_pid"]
                is_expired = False
                if exp_raw:
                    try:
                        is_expired = datetime.fromisoformat(exp_raw) <= now
                    except ValueError:
                        is_expired = True
                # Dead-process reclamation: if another process died holding the lease (e.g. SIGKILL), reclaim it
                is_dead_holder = (
                    holder_pid is not None
                    and int(holder_pid) != os.getpid()
                    and not _is_pid_alive(int(holder_pid))
                )
                if is_expired or is_dead_holder:
                    conn.execute("DELETE FROM resume_leases WHERE run_id = ?", (run_id,))
                else:
                    raise DuplicateResumeError(
                        f"Run '{run_id}' already has an active resume lease; duplicate resume rejected."
                    )
            try:
                conn.execute(
                    "INSERT INTO resume_leases (run_id, lease_token, acquired_at, expires_at, owner_pid) VALUES (?, ?, ?, ?, ?)",
                    (run_id, token, now.isoformat(), expires.isoformat(), pid),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateResumeError(
                    f"Run '{run_id}' already has an active resume lease; duplicate resume rejected."
                ) from exc
        return token

    def renew_resume_lease(self, run_id: str, lease_token: str, *, ttl_seconds: float = 300.0) -> bool:
        expires = utc_now() + timedelta(seconds=max(0.05, ttl_seconds))
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE resume_leases SET expires_at = ? WHERE run_id = ? AND lease_token = ?",
                (expires.isoformat(), run_id, lease_token),
            )
            return cur.rowcount > 0

    def release_resume_lease(self, run_id: str, lease_token: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "DELETE FROM resume_leases WHERE run_id = ? AND lease_token = ?",
                (run_id, lease_token),
            )

    # --- Execution Journal ---

    def record_intent(
        self,
        *,
        run_id: str,
        plan_version: int,
        subtask_id: str,
        attempt: int,
        operation_type: str = "subtask_execution",
        side_effect_kind: SideEffectKind = SideEffectKind.IDEMPOTENT,
        details: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> JournalEntry:
        idem = idempotency_key or make_idempotency_key(run_id, plan_version, subtask_id, attempt)
        now = utc_now()
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM execution_journal WHERE idempotency_key = ?",
                (idem,),
            ).fetchone()
            if existing is not None:
                return self._row_to_journal(existing)
            jid = f"jr_{uuid.uuid4().hex[:16]}"
            conn.execute(
                """
                INSERT INTO execution_journal (
                    journal_id, idempotency_key, run_id, subtask_id, attempt,
                    operation_type, side_effect_kind, status, details_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    jid,
                    idem,
                    run_id,
                    subtask_id,
                    attempt,
                    operation_type,
                    side_effect_kind.value,
                    JournalStatus.INTENDED.value,
                    json.dumps(details or {}, sort_keys=True),
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
            row = conn.execute("SELECT * FROM execution_journal WHERE journal_id = ?", (jid,)).fetchone()
            return self._row_to_journal(row)

    def transition_journal(
        self,
        journal_id: str,
        status: JournalStatus,
        *,
        details_update: dict[str, Any] | None = None,
    ) -> JournalEntry:
        now = utc_now().isoformat()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM execution_journal WHERE journal_id = ?", (journal_id,)).fetchone()
            if row is None:
                raise KeyError(f"Journal entry '{journal_id}' not found.")
            merged = json.loads(row["details_json"])
            if details_update:
                merged.update(details_update)
            conn.execute(
                "UPDATE execution_journal SET status = ?, details_json = ?, updated_at = ? WHERE journal_id = ?",
                (status.value, json.dumps(merged, sort_keys=True), now, journal_id),
            )
            updated = conn.execute("SELECT * FROM execution_journal WHERE journal_id = ?", (journal_id,)).fetchone()
            return self._row_to_journal(updated)

    def list_journal(self, run_id: str) -> list[JournalEntry]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM execution_journal WHERE run_id = ? ORDER BY created_at ASC",
                (run_id,),
            ).fetchall()
        return [self._row_to_journal(r) for r in rows]

    def find_unfinished_entries(self, run_id: str) -> list[JournalEntry]:
        unfinished = (
            JournalStatus.INTENDED.value,
            JournalStatus.STARTED.value,
            JournalStatus.EXECUTED.value,
            JournalStatus.VERIFIED.value,
            JournalStatus.UNKNOWN_OUTCOME.value,
        )
        placeholders = ",".join("?" for _ in unfinished)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM execution_journal WHERE run_id = ? AND status IN ({placeholders}) ORDER BY created_at ASC",
                (run_id, *unfinished),
            ).fetchall()
        return [self._row_to_journal(r) for r in rows]

    @staticmethod
    def _row_to_journal(row: sqlite3.Row) -> JournalEntry:
        return JournalEntry(
            journal_id=row["journal_id"],
            idempotency_key=row["idempotency_key"],
            run_id=row["run_id"],
            subtask_id=row["subtask_id"],
            attempt=int(row["attempt"]),
            operation_type=row["operation_type"],
            side_effect_kind=SideEffectKind(row["side_effect_kind"]),
            status=JournalStatus(row["status"]),
            details=json.loads(row["details_json"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    # --- Durable Checkpoints ---

    def save_checkpoint(
        self,
        *,
        run_id: str,
        state: TaskState,
        active_subtask_id: str | None = None,
        memory_refs: list[str] | None = None,
    ) -> CheckpointRecord:
        state_json = state.model_dump_json()
        state_sha = hashlib.sha256(state_json.encode("utf-8")).hexdigest()
        art_hashes = {
            p: a.sha256_hash
            for p, a in state.artifacts.items()
            if a.verified and a.sha256_hash
        }
        budget_snap = {
            "total_rounds": state.total_rounds,
            "total_tool_calls": state.total_tool_calls,
            "replan_count": state.replan_count,
            "plan_version": state.plan_version,
        }
        contract_fp = (
            state.acceptance_contract.fingerprint()
            if state.acceptance_contract is not None
            else None
        )
        now = utc_now()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM checkpoints WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            next_seq = int(row["max_seq"]) + 1
            cp_id = f"cp_{run_id}_{next_seq:04d}"
            conn.execute(
                """
                INSERT INTO checkpoints (
                    checkpoint_id, run_id, task_id, seq, plan_version,
                    contract_fingerprint, active_subtask_id, state_json, state_sha256,
                    artifact_hashes_json, budget_snapshot_json, memory_refs_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cp_id,
                    run_id,
                    state.task_id,
                    next_seq,
                    state.plan_version,
                    contract_fp,
                    active_subtask_id,
                    state_json,
                    state_sha,
                    json.dumps(art_hashes, sort_keys=True),
                    json.dumps(budget_snap, sort_keys=True),
                    json.dumps(list(memory_refs or [])),
                    now.isoformat(),
                ),
            )
            saved = conn.execute("SELECT * FROM checkpoints WHERE checkpoint_id = ?", (cp_id,)).fetchone()
            return self._row_to_checkpoint(saved)

    def load_latest_checkpoint(self, run_id: str) -> CheckpointRecord | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM checkpoints WHERE run_id = ? ORDER BY seq DESC LIMIT 1",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        cp = self._row_to_checkpoint(row)
        actual_sha = hashlib.sha256(cp.state_json.encode("utf-8")).hexdigest()
        if actual_sha != cp.state_sha256:
            raise CheckpointIntegrityError(
                f"Checkpoint '{cp.checkpoint_id}' SHA-256 mismatch: expected {cp.state_sha256}, observed {actual_sha}."
            )
        return cp

    def list_checkpoints(self, run_id: str) -> list[CheckpointRecord]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM checkpoints WHERE run_id = ? ORDER BY seq ASC",
                (run_id,),
            ).fetchall()
        return [self._row_to_checkpoint(r) for r in rows]

    @staticmethod
    def _row_to_checkpoint(row: sqlite3.Row) -> CheckpointRecord:
        return CheckpointRecord(
            checkpoint_id=row["checkpoint_id"],
            run_id=row["run_id"],
            task_id=row["task_id"],
            seq=int(row["seq"]),
            plan_version=int(row["plan_version"]),
            contract_fingerprint=row["contract_fingerprint"],
            active_subtask_id=row["active_subtask_id"],
            state_json=row["state_json"],
            state_sha256=row["state_sha256"],
            artifact_hashes=json.loads(row["artifact_hashes_json"]),
            budget_snapshot=json.loads(row["budget_snapshot_json"]),
            memory_refs=json.loads(row["memory_refs_json"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
