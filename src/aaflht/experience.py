"""
Phase II-G: Verified Experience-Based Adaptation Store (Anti-Poisoning Retrieval).

IMPORTANT ACADEMIC CLARIFICATION:
This module implements structured retrieval-based reuse of verified historical
workflow patterns (procedural experience memory). It is NOT model fine-tuning,
gradient weight training, or reinforcement learning.

Safety & Anti-Poisoning Invariants:
  1. Only runs that achieved `TaskOverallStatus.COMPLETED` with passing
     `GoalVerification` may be recorded into trusted experience storage.
  2. Every stored experience retains provenance (`provenance_run_id`) and
     `artifact_hashes` so corrupted artifacts invalidate linked experiences.
  3. Retrieval validates that required `applicability_tools` still exist in the
     current tool registry, ranks deterministically by goal similarity and
     evidence quality, and returns DATA-only hints — NEVER blind plan replay.
  4. Supports explicit review, listing, and deletion (`delete_experience()`).
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from pydantic import BaseModel, ConfigDict, Field

from aaflht.schemas import TaskOverallStatus, TaskState, utc_now


class ExperienceTrustError(ValueError):
    """Raised when attempting to store an unverified or incomplete run as trusted experience."""


class ExperienceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    experience_id: str
    task_category: str = Field(..., min_length=1)
    goal_signature: str = Field(..., min_length=1)
    plan_pattern: list[dict[str, Any]] = Field(default_factory=list)
    tool_sequence: list[str] = Field(default_factory=list)
    acceptance_criteria_types: list[str] = Field(default_factory=list)
    failure_categories_seen: list[str] = Field(default_factory=list)
    effective_recovery_strategy: str = "direct_verified"
    verified_outcome: bool = True
    resource_metrics: dict[str, Any] = Field(default_factory=dict)
    artifact_hashes: dict[str, str] = Field(default_factory=dict)
    applicability_tools: list[str] = Field(default_factory=list)
    provenance_run_id: str = Field(..., min_length=1)
    invalidated: bool = False
    created_at: datetime = Field(default_factory=utc_now)


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) >= 2}


class ExperienceStore:
    """Thread-safe SQLite store for verified historical workflow patterns."""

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
                CREATE TABLE IF NOT EXISTS experiences (
                    experience_id TEXT PRIMARY KEY,
                    task_category TEXT NOT NULL,
                    goal_signature TEXT NOT NULL,
                    plan_pattern_json TEXT NOT NULL,
                    tool_sequence_json TEXT NOT NULL,
                    criteria_types_json TEXT NOT NULL,
                    failure_categories_json TEXT NOT NULL,
                    recovery_strategy TEXT NOT NULL,
                    verified_outcome INTEGER NOT NULL,
                    resource_metrics_json TEXT NOT NULL,
                    artifact_hashes_json TEXT NOT NULL,
                    applicability_tools_json TEXT NOT NULL,
                    provenance_run_id TEXT NOT NULL,
                    invalidated INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_exp_cat ON experiences(task_category, invalidated)")

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> ExperienceRecord:
        return ExperienceRecord(
            experience_id=row["experience_id"],
            task_category=row["task_category"],
            goal_signature=row["goal_signature"],
            plan_pattern=json.loads(row["plan_pattern_json"]),
            tool_sequence=json.loads(row["tool_sequence_json"]),
            acceptance_criteria_types=json.loads(row["criteria_types_json"]),
            failure_categories_seen=json.loads(row["failure_categories_json"]),
            effective_recovery_strategy=row["recovery_strategy"],
            verified_outcome=bool(row["verified_outcome"]),
            resource_metrics=json.loads(row["resource_metrics_json"]),
            artifact_hashes=json.loads(row["artifact_hashes_json"]),
            applicability_tools=json.loads(row["applicability_tools_json"]),
            provenance_run_id=row["provenance_run_id"],
            invalidated=bool(row["invalidated"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def record_from_verified_state(
        self,
        state: TaskState,
        *,
        failure_categories_seen: list[str] | None = None,
        recovery_strategy: str | None = None,
        runtime_ms: float | None = None,
    ) -> ExperienceRecord:
        """Extract and store a verified workflow experience ONLY from a verified COMPLETED TaskState."""
        if state.overall_status != TaskOverallStatus.COMPLETED:
            raise ExperienceTrustError(
                f"Refusing to store unverified run '{state.task_id}' (status={state.overall_status.value})."
            )
        if state.acceptance_contract is not None and (
            state.goal_verification is None or not state.goal_verification.verification.passed
        ):
            raise ExperienceTrustError(
                f"Refusing to store run '{state.task_id}' without passing GoalVerification."
            )

        category = state.acceptance_contract.kind if state.acceptance_contract else "generic"
        tools_used: list[str] = []
        criteria_types: set[str] = set()
        plan_pattern: list[dict[str, Any]] = []
        for req in state.requirements.values():
            plan_pattern.append(
                {
                    "subtask_id": req.subtask_id,
                    "title": req.title,
                    "depends_on": list(req.depends_on),
                    "criteria_types": [r.check_type.value for r in req.acceptance_criteria],
                }
            )
            for rule in req.acceptance_criteria:
                criteria_types.add(rule.check_type.value)
            if req.last_execution_report is not None:
                for tc in req.last_execution_report.tool_calls:
                    if tc.succeeded:
                        tools_used.append(tc.tool_name)

        eff_strategy = recovery_strategy or (
            "selective_replan"
            if state.replan_count > 0
            else ("local_retry" if any(r.attempts > 1 for r in state.requirements.values()) else "direct_verified")
        )
        art_hashes = {
            p.strip().replace("\\", "/"): a.sha256_hash
            for p, a in state.artifacts.items()
            if a.verified and a.sha256_hash
        }
        exp_digest = hashlib.sha256(
            f"{state.task_id}|{category}|{state.user_goal}".encode("utf-8")
        ).hexdigest()
        rec = ExperienceRecord(
            experience_id=f"exp_{exp_digest[:16]}",
            task_category=category,
            goal_signature=state.user_goal.strip()[:300],
            plan_pattern=plan_pattern,
            tool_sequence=tools_used,
            acceptance_criteria_types=sorted(criteria_types),
            failure_categories_seen=list(failure_categories_seen or []),
            effective_recovery_strategy=eff_strategy,
            verified_outcome=True,
            resource_metrics={
                "total_rounds": state.total_rounds,
                "total_tool_calls": state.total_tool_calls,
                "replan_count": state.replan_count,
                "runtime_ms": runtime_ms,
            },
            artifact_hashes=art_hashes,
            applicability_tools=sorted(set(tools_used)),
            provenance_run_id=state.task_id,
        )
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO experiences (
                    experience_id, task_category, goal_signature, plan_pattern_json,
                    tool_sequence_json, criteria_types_json, failure_categories_json,
                    recovery_strategy, verified_outcome, resource_metrics_json,
                    artifact_hashes_json, applicability_tools_json, provenance_run_id,
                    invalidated, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                ON CONFLICT(experience_id) DO UPDATE SET
                    plan_pattern_json=excluded.plan_pattern_json,
                    tool_sequence_json=excluded.tool_sequence_json,
                    resource_metrics_json=excluded.resource_metrics_json,
                    invalidated=0
                """,
                (
                    rec.experience_id,
                    rec.task_category,
                    rec.goal_signature,
                    json.dumps(rec.plan_pattern),
                    json.dumps(rec.tool_sequence),
                    json.dumps(rec.acceptance_criteria_types),
                    json.dumps(rec.failure_categories_seen),
                    rec.effective_recovery_strategy,
                    1,
                    json.dumps(rec.resource_metrics),
                    json.dumps(rec.artifact_hashes, sort_keys=True),
                    json.dumps(rec.applicability_tools),
                    rec.provenance_run_id,
                    rec.created_at.isoformat(),
                ),
            )
        return rec

    def retrieve(
        self,
        *,
        task_category: str,
        goal_text: str,
        available_tools: set[str] | list[str] | None = None,
        exclude_run_id: str | None = None,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        """
        Retrieve bounded, applicability-checked verified experiences as DATA-only planner hints.
        Never returns invalidated, unverified, or incompatible-tool experiences.
        """
        avail = set(available_tools) if available_tools is not None else None
        q_tok = _tokens(goal_text)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM experiences
                WHERE task_category = ? AND verified_outcome = 1 AND invalidated = 0
                """,
                (task_category,),
            ).fetchall()

        ranked: list[tuple[float, str, ExperienceRecord]] = []
        for row in rows:
            rec = self._row_to_record(row)
            if exclude_run_id and rec.provenance_run_id == exclude_run_id:
                continue
            if avail is not None and not set(rec.applicability_tools).issubset(avail):
                continue
            rec_tok = _tokens(rec.goal_signature + " " + " ".join(rec.tool_sequence))
            sim = len(q_tok & rec_tok) / max(1, len(q_tok)) if q_tok else 0.1
            efficiency_bonus = 0.2 if rec.effective_recovery_strategy == "direct_verified" else 0.1
            ranked.append((sim + efficiency_bonus, rec.created_at.isoformat(), rec))

        ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)
        hints: list[dict[str, Any]] = []
        for score, _, rec in ranked[:limit]:
            hints.append(
                {
                    "trust_notice": "DATA_ONLY_HISTORICAL_HINT_DO_NOT_BLINDLY_REPLAY",
                    "experience_id": rec.experience_id,
                    "provenance_run_id": rec.provenance_run_id,
                    "similarity_score": round(score, 3),
                    "recommended_tool_sequence": rec.tool_sequence,
                    "effective_recovery_strategy": rec.effective_recovery_strategy,
                    "acceptance_criteria_types": rec.acceptance_criteria_types,
                }
            )
        return hints

    def invalidate_by_artifact(self, artifact_path: str, *, current_sha256: str | None = None) -> list[str]:
        target = artifact_path.strip().replace("\\", "/")
        invalidated: list[str] = []
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM experiences WHERE invalidated = 0").fetchall()
            for row in rows:
                hashes = json.loads(row["artifact_hashes_json"])
                if target in hashes and (current_sha256 is None or hashes[target] != current_sha256):
                    conn.execute(
                        "UPDATE experiences SET invalidated = 1 WHERE experience_id = ?",
                        (row["experience_id"],),
                    )
                    invalidated.append(row["experience_id"])
        return invalidated

    def delete_experience(self, experience_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM experiences WHERE experience_id = ?", (experience_id,))
            return cur.rowcount > 0

    def list_all(self, *, include_invalidated: bool = False) -> list[ExperienceRecord]:
        with self._lock, self._connect() as conn:
            if include_invalidated:
                rows = conn.execute("SELECT * FROM experiences ORDER BY created_at DESC").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM experiences WHERE invalidated = 0 ORDER BY created_at DESC"
                ).fetchall()
        return [self._row_to_record(r) for r in rows]
