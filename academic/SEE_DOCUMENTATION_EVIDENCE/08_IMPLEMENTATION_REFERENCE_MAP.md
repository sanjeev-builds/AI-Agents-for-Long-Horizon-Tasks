# Implementation reference map

Paths in the first table beginning with a Python filename are relative to src/aaflht. Line numbers refer to fc34abd. See [source index](architecture/source-index.csv), [twelve code listings](code_snippets/implementation.md) and [schema](architecture/sqlite-schema.sql).

## Execution and evidence

| File and entry point | Receives | Produces and responsibility |
|---|---|---|
| scripts/repository_task.py and api/repository_runs.py · catalog, start | Local source, issue, allowed files, public target and separate acceptance suite, or fixture key | Filtered staged input or generated fixture. API requires matching issue and approved key |
| maintenance.py · build_run | Run path, source, issue, oracle, optional target and configuration | Connected orchestrator. Pins runner, selects target and allowed set, validates restored spec on resume |
| schemas.py L620–640 · RepositorySpec / RepositoryContract | Issue, tuple of paths, suite and image identities, limits | Frozen validated fields, bound workspace and baseline digest. fingerprint() identifies the terms |
| domains.py · DomainRegistry | Domain kind and opt-in flag | Descriptor for compatible planner and verifier paths |
| orchestrator.py · run_task, _run_task, _execute_loop | Bound task, collaborators and execution budget | Schedules eligible work, persists transitions and selects recovery or final gate |
| planner.py · Planner and maintenance.py L53–81 · RepairPlanner | Goal, refined milestones, dependencies and failure reason | Ordered milestone chain and versioned TaskPlan. Replan retains obligation IDs |
| repository.py · scan, Index, rank L164–174 | Local textual files and issue | Guarded inventory, AST import edges, definitions, test list and ranked source |
| memory.py · MemoryStore.query, invalidate_by_artifact, ContextBuilder.repository_context L469–487 | Scoped facts, issue, prior attempt, diagnostics and candidate paths | Filtered records and bounded public JSON. Artifact invalidation removes stale support |
| executor.py · Executor and maintenance.py · RepairExecutor.execute_subtask | Stage, tool allowance, feedback and evidence | Tool events and untrusted ExecutionReport. Reads, proposes and publishes within authorized scope |
| tools.py · WorkspaceToolRegistry | Workspace-scoped data operation | Bounded file operations for legacy workflows. Repair uses explicit repository operations |
| llm_client.py · OllamaClient.generate_structured | Schema and public prompt over local HTTP | Parsed Proposal or optional RepairRevision and usage metadata |
| repository.py · Repository.apply L243–260, validate | Pinned baseline and exact edits | New generation, candidate.json and recomputed unified diff. Refuses changed inventory or unauthorized scope |
| verifier.py · IndependentVerifier and maintenance.py · RepairVerifier.check, evaluate L173–189 | Original obligations, tree, test target and separate expectations | VerificationEvidence, diagnostics and GoalVerification. L uses PublicFeedbackVerifier for the repair step |
| sandbox.py · ExecutionSandbox.repository_check L376 onward | Tree, fixed operation, target or JSON arguments | Bounded result with stdout, stderr, timeout, exit and truncation flags |
| policy.py · FailureClassifier.classify, ReplanningPolicy.evaluate_adaptive L399 | History, failure type, budget and task state | Proceed, bounded retry, revised plan, escalation or termination subject to policy |
| state_store.py · apply_plan L426, record_execution_report, record_verification_outcome, record_goal_verification L723, load | Caller role, report, evidence and disk digests | Authoritative TaskState. Checks required work and revalidates files before completion and on reload |
| orchestrator.py · _finalize_goal L122–146 | All obligations and independent final result | Commits goal verification then validates again and writes verified.patch on repository success |
| checkpoint.py · record_intent, transition_journal, acquire_resume_lease, load_latest_checkpoint L452 | Attempt identity, state JSON, digests and worker | Intent journal, exclusive resume and integrity-checked fallback |
| orchestrator.py · resume_task L603 and api/repository_runs.py · interrupted, resume | Worker record, state and frozen inputs | Reconciles unfinished publication through verification and accounts for known tool events |
| logger.py · EventLogger | Typed events, run and sequence | events.jsonl, callback to run channel and replay trail |
| experience.py / router.py | Generic verified experience and routing policy | Optional reuse and model selection in compatible workflows. No cross-run experience or model-switch comparison in the pilot |

## Algorithm details

1. Parse the admitted Python files without importing them. Link local modules found in import statements. For each retained issue word, add 5 for a filename match, 3 for a definition match and 1 for a content match. Sort by descending score and path. Prefer tests importing the first editable result. An explicit target takes precedence. Dynamic imports can be missed.
2. Refine explore → reproduce → investigate → repair only as needed. Explore indexes, reproduce reads the selected test and the verifier runs it, investigate locates definitions and reads code. The executor assembles excerpts with hashes around a lexical anchor. The base JSON limit is 6,200 characters. An amended interactive payload can reach 7,200. These are character budgets.
3. Accept one to eight structured replacements. Every old substring must have exactly one match in the current working copy of its file. Parse each changed source. Make a nonempty diff of at most 32,768 bytes. Publish a new generation and atomically replace the pointer. Each proposal starts from baseline.
4. Require the expected failing test before accepting any repair. Evaluate target, public regression and private cases in order. The host compares JSON with expected returns. Recompute patch, identity and suite. A failed check prevents approval. For E a successful repair is evaluated again at the goal gate.
5. Normal plan updates carry completed requirement identities forward. Changed artifacts can invalidate that work. FullReplayStore in corrected C passes reuse_verified=False. E allows two replans and no ordinary per-step retries in build_run. L allows two retries and no replans. The later interactive API enables revise=True after a rejection and refuses a repeated proposal.

## Storage model

| Store | Identity and fields | Relationship |
|---|---|---|
| task_state.json | TaskState, contract, requirements, milestones, artifacts, facts, budgets, goal evidence | Current authoritative JSON per run. A reload can revoke completion |
| issue.json and workspace | Specification, baseline.json, candidate.json, generation names, file hashes and patch hash | Pointers refer to generation directories. The separately stored oracle is bound by suite digest |
| memory.db · memories | memory_id PK, run_id, task_id, requirement_id, category, trust, provenance, content, verified, invalidation and artifact hashes | Many records per run. Working, episodic, semantic and procedural categories have different lifetimes |
| checkpoints.db · checkpoints | checkpoint_id PK, seq, plan_version, contract_fingerprint, state_json, state_sha256, artifact_hashes_json, budget_snapshot_json, memory_refs_json | Run snapshots ordered by seq. JSON references link to memory logically |
| checkpoints.db · execution_journal | journal_id PK, unique idempotency_key, subtask_id, attempt, operation_type, side_effect_kind, status | Identity incorporates run, plan version, subtask and attempt. Reconcile incomplete work before repeating |
| checkpoints.db · resume_leases | run_id PK, owner_pid, acquisition and expiration times, internal lease identifier | At most one owner row for a run |
| events.jsonl | Run, seq, timestamp, event_type, component and payload | Ordered history supports UI replay and measurement checks. Replay does not execute tools |

## Service and UI

All endpoints share `/api/v1`. GET /repositories lists approved keys and image availability. POST /repositories validates a Launch and returns HTTP 201 with a run identity. GET /runs/{run_id}/events and /stream supply history and SSE after a sequence cursor. GET /runs/{run_id}/repository returns validated source, candidate, diff and verdict. A bad snapshot yields 409. POST /runs/{run_id}/resume checks eligibility. GET /benchmarks/software checks trace digests and excludes original C.

api/main.py and routes.py mount the API. run_manager.py owns worker metadata and channels. frontend/src/api.ts and state/eventReducer.ts consume results, order events and deduplicate observations. App.tsx selects runs. components/RepositoryStudio.tsx shows changes, imports and checks. AgentWorldCanvas.tsx and PresentationView.tsx explain playback. WorkflowStudioView, MemoryExplorerView, RecoveryCentreView and ResearchAnalyticsView expose supporting evidence. Keep the service on loopback because source can be viewed.

## Implementation milestones and deviations

| Academic target | Evidence to show | Why the design evolved |
|---|---|---|
| Approximately 30% · core | Planner, executor, verifier, schemas and revenue tests | A plan could omit a required report. The caller's fixed contract preserves the objective |
| Approximately 55% · refinement and debugging | Stable obligations, guarded state, memory, journal, invalidation and regression cases | A model claim can be wrong, evidence can age and publication can precede a crash |
| Approximately 70% · integration and consolidation | API event stream, UI, multi-module snapshot, Docker, pilot and replay | Single-module checks could not establish repository identity or regression safety |

These are retrospective evidence groupings against academic targets. They do not assign dates, measure percentage complete or imply sign-off.
