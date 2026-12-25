"""
JSONL Event Logger for AAFLHT (Phase 4).

Why this module exists:
-----------------------
While `TaskStateStore` persists the *latest* state of a long-horizon task in
`task_state.json`, an append-only audit trail is essential for debugging,
demonstrating the `PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN` loop to
faculty, and analyzing why retries or replans occurred.

`EventLogger` writes each lifecycle event as a single-line JSON object (JSONL)
with an incrementing sequence number, UTC timestamp, event type, optional
`subtask_id`, and structured payload.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field

from aaflht.schemas import utc_now

EVENT_SCHEMA_VERSION = "1.0"


class LogEntry(BaseModel):
    """Single immutable versioned event record written to the JSONL log file."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default=EVENT_SCHEMA_VERSION, min_length=1)
    run_id: str | None = None
    seq: int = Field(..., ge=1, description="Monotonically increasing event sequence number")
    timestamp: datetime = Field(default_factory=utc_now)
    task_id: str = Field(..., min_length=1)
    event_type: str = Field(..., min_length=1)
    component: str = Field(default="orchestrator", min_length=1)
    subtask_id: str | None = None
    requirement_id: str | None = None
    attempt: int | None = None
    plan_version: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class EventLogger:
    """
    Append-only JSON Lines (`.jsonl`) logger for orchestrator lifecycle events,
    with optional real-time callback hooks for live streaming (SSE).
    """

    def __init__(
        self,
        log_file_path: str | Path,
        task_id: str,
        *,
        run_id: str | None = None,
        on_event: Callable[[LogEntry], None] | None = None,
    ) -> None:
        self.log_file_path = Path(log_file_path)
        self.task_id = task_id
        self.run_id = run_id or task_id
        self._on_event = on_event
        self._seq = 0
        self.log_file_path.parent.mkdir(parents=True, exist_ok=True)
        if self.log_file_path.exists():
            # Resume sequence number if appending to an existing log
            existing_lines = [
                line for line in self.log_file_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self._seq = len(existing_lines)

    def log_event(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
        *,
        subtask_id: str | None = None,
        component: str = "orchestrator",
        requirement_id: str | None = None,
        attempt: int | None = None,
        plan_version: int | None = None,
    ) -> LogEntry:
        """Append a structured `LogEntry` to the `.jsonl` file and notify listeners."""
        self._seq += 1
        entry = LogEntry(
            schema_version=EVENT_SCHEMA_VERSION,
            run_id=self.run_id,
            seq=self._seq,
            task_id=self.task_id,
            event_type=event_type,
            component=component,
            subtask_id=subtask_id,
            requirement_id=requirement_id,
            attempt=attempt,
            plan_version=plan_version,
            payload=payload or {},
        )
        with self.log_file_path.open("a", encoding="utf-8") as f:
            f.write(entry.model_dump_json() + "\n")
        if self._on_event is not None:
            try:
                self._on_event(entry)
            except Exception:
                # Streaming listener errors must never disrupt authoritative execution.
                pass
        return entry

    def read_events(self) -> list[LogEntry]:
        """Read and validate all `LogEntry` records from the `.jsonl` file."""
        if not self.log_file_path.exists():
            return []
        entries: list[LogEntry] = []
        for line in self.log_file_path.read_text(encoding="utf-8").splitlines():
            cleaned = line.strip()
            if cleaned:
                entries.append(LogEntry.model_validate_json(cleaned))
        return entries

