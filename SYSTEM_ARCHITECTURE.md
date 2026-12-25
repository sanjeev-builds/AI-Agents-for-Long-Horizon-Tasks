# System architecture

Sanjeev Kumar (R23EA106) owns this individual major project across all layers. The agent roles are software responsibilities. Only repair proposals use a model in the matched experiments. The current interactive workflow also requests a structured revision after rejection.

## 1. System

```mermaid
flowchart LR
  A[Local CLI or React] --> B[RunManager or build_run]
  B --> O[Orchestrator]
  O --> P[RepairPlanner]
  O --> E[RepairExecutor]
  O --> V[RepairVerifier]
  E --> Q[Loopback Ollama]
  E --> R[Versioned repository]
  V --> R
  V --> D[Disposable Docker checks]
  O --> S[TaskStateStore]
  O --> M[SQLite memory and checkpoints]
  O --> L[EventLogger]
  L --> A
```

The composition root is src/aaflht/maintenance.py. The repository path uses subclasses of Planner, Executor and IndependentVerifier. Orchestrator.run_task and resume_task retain control of scheduling, deadlines, journals, evidence and terminal state. DomainRegistry exposes the additional descriptor with include_repository=True. The old four-domain inventory and two data-upload domains stay compatible. The separate /repositories resource requires an issue and a private suite.

## 2. Execution lifecycle

```mermaid
stateDiagram-v2
  [*] --> Bound
  Bound --> Planned
  Planned --> Pending
  Pending --> Untrusted
  Untrusted --> Verified: independent check
  Untrusted --> Recovery: mismatch
  Recovery --> Pending: retry or replan
  Recovery --> Blocked: permanent failure or budget
  Verified --> Pending: more milestones
  Verified --> GoalGate: all obligations
  GoalGate --> Completed: checks and hashes agree
  GoalGate --> Blocked: missing or failed check
  Completed --> Untrusted: change detected on reload
```

## 3. API and frontend

```mermaid
sequenceDiagram
  participant UI as Repository Studio
  participant API as FastAPI
  participant R as RunManager
  participant L as JSONL and SSE
  UI->>API: POST /repositories with approved key
  API->>R: Validate suite and snapshot
  R-->>UI: Queued run ID
  R->>L: Append numbered events
  UI->>API: Read history, subscribe after sequence
  L-->>UI: Named checks, edits, status
  UI->>API: Read validated baseline and candidate
  API-->>UI: Source, patch and verification flag
```

The reducer sorts late arrivals, deduplicates sequence numbers and builds replay state. A selected-run guard limits stale updates. The current snapshot is separate from the replay cursor. A browser can view approved source code. Bind the unauthenticated development service to loopback only.

## Existing components retained

Data transformation tools remain in tools.py. Legacy execution and verification remain in executor.py and verifier.py. Generic checkpoints, contract revisions and procedural memory are available to legacy clients. The repository adapter uses a single model, single worker and isolated memory. Cross-run experience and parallel writes are disabled on this path. The recovery view can request resume for interrupted repository runs. The API checks worker ownership and checkpoint state before reconstructing the original task. A fresh process must still verify a pending candidate.
