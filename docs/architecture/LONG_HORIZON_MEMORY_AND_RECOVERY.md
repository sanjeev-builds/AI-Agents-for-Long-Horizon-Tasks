# Memory and restart behavior

## 9. Memory lifecycle

```mermaid
flowchart LR
 W[Working focus] --> E[Executor report]
 E --> V[Verifier]
 V -->|failed| U[Episodic observation]
 V -->|passed| S[Semantic fact with artifact hashes]
 S --> C[ContextBuilder]
 V -->|goal passed| P[Procedural record]
 M[Changed file on reload] --> X[Invalidate dependent evidence]
 X --> D[Exclude invalidated memories on resume]
```

Each repository run uses its own memory.db. The canonical orchestrator writes working, episodic, semantic and procedural records. Verified facts refer to artifact hashes. The manifest hashes transitively bind the source. Restoration invalidates memories linked to unverified artifacts. No shared experience database is supplied to benchmark runs.

ContextBuilder.repository_context constructs a JSON payload with a 6,200-character cap, including the issue, bounded diagnostic tail, previous proposal, a short verified-memory excerpt and ranked line ranges with source hashes. This is a character limit, not a token count. Ollama reported a 4,096-token context while inspected. The held-out prompt contained 3,289 characters, used 1,383 prompt tokens with instructions and yielded 61 tokens. The agent did not use a model call for each tool.

## 10. Interrupted publication

```mermaid
sequenceDiagram
 participant A as Worker
 participant D as SQLite
 participant R as Repository
 participant B as Fresh process
 A->>D: Save milestone checkpoint and STARTED
 A->>R: Publish complete candidate pointer
 A->>D: Hold lease and reject duplicate
 Note over A: Process exits with code 73
 B->>D: Reclaim dead PID lease
 B->>R: Validate contract and generation
 B->>R: Rerun public and private checks
 B->>D: Commit reconciled journal
 B->>R: Final verification and patch
```

benchmarks/phase3/recovery.py terminates its own child through os._exit after publication, before execution-report persistence. A new process reuses validated JSON state and SQLite journal. It does not need a second model proposal. In recovery1 the process IDs were 115928 and 75552. The candidate manifest digest remained 828ed1128a842237700e030b6c783a29f10773f37c9b86b1157448a71fc58492. There was one publication and three unaffected stages. The crash deliberately bypassed normal cleanup. The patch producer was scripted and Docker checks were real.

## Live model and FastAPI restart

scripts/repository_crash.py launches two dedicated processes with FastAPI TestClient. The first exits with code 74 at candidate publication. A persisted worker record associates the approved key with a process. An unfinished run with a dead owner and a checkpoint becomes interrupted. A new process restores the task, checks the original evaluator and revalidates the published bytes. The API rejects another resume of the completed run.

The first invocation failed to import the project from script mode. Module invocation fixed it. The second run recovered correctly but reported ten tools for eleven completed events. Publication had occurred before the execution report. Orchestrator now recovers completed tool events from the unfinished attempt. The [third run](../../artifacts/phase3/live-crash3/result.json) moved from PID 118256 to 148244 with one model reply, one publication, eleven tools and the same candidate manifest. This tests the HTTP application within each process. A browser reconnect across this interruption was not tested.

The normal restart reads the current task state first. Recovery from a corrupt JSON file uses the latest integrity-checked SQLite snapshot. The process experiment did not deliberately corrupt that JSON. A hard crash before event persistence can leave uncounted tool or model usage. The runtime deadline restarts on resume. These limitations matter to long-running deployment.

The held-out live run made 19 executor calls and seven separate Docker invocations. Counting only the executor, it is near the requested lower threshold. Its single inference does not establish reliable multi-turn deliberation. The invoice run used three responses, 19 executor calls and four Docker checks and was blocked. The later post-hoc invoice experiment recorded 25 executor calls, two amendments and three proposals. It still failed. Shipping succeeded after one amendment with 13 executor calls and eight container checks. The strongest test of future work is a successful task requiring many substantive decisions across multiple repairs.
