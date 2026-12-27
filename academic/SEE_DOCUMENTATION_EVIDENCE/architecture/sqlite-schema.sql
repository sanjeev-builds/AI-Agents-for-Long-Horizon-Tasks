-- checkpoints.db
CREATE TABLE checkpoints (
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
                );
CREATE TABLE execution_journal (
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
                );
CREATE TABLE resume_leases (
                    run_id TEXT PRIMARY KEY,
                    lease_token TEXT NOT NULL,
                    acquired_at TEXT NOT NULL,
                    expires_at TEXT,
                    owner_pid INTEGER
                );
-- memory.db
CREATE TABLE memories (
                    memory_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    requirement_id TEXT,
                    category TEXT NOT NULL,
                    trust_level TEXT NOT NULL,
                    content TEXT NOT NULL,
                    provenance TEXT NOT NULL,
                    verified INTEGER NOT NULL,
                    confidence REAL,
                    artifact_hashes_json TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    invalidated INTEGER NOT NULL DEFAULT 0,
                    invalidation_reason TEXT,
                    expires_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
