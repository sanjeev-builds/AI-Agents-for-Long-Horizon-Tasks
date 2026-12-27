# AI Agents for Long Horizon Tasks
**REVA Major Project Phase-1 SEE · Individual Major Project**  
Sanjeev Kumar · R23EA106 · AIML-B · Semester VII · 2026–27  
B.Tech CSE (AI & ML) · Centre for AI & ML · REVA University  
Faculty Guide Dr. Shashikala N · Centre Lead Dr. Nimrita Koul

## Chapter 1 — Introduction

### Background and motivation

A customer receives a refund, yet the receipt balance increases. Finding the fault requires tracing a checkout call into a ledger, reproducing the discrepancy, changing the arithmetic and checking that sales and formatting still work. An agent can propose a plausible edit long before the evidence justifies accepting it. A failure halfway through also raises a practical question about which previous steps are safe to keep.

A **long-horizon software maintenance task** is an issue whose resolution depends on a sequence of related decisions, observations and changes. Earlier evidence can become stale after an edit. Work may need to survive a rejected proposal or an interruption. Horizon describes these dependencies and the need to maintain the objective across them. A long trace alone does not establish extensive model reasoning.

### Problem statement and objectives

University title **AI Agents for Long Horizon Tasks**, ID **CAIML_Nimrita_Koul_3_PS_212**. The following is a working paraphrase from FINAL_REQUIREMENT_TRACEABILITY.md. The [thirteen-part engineering traceability matrix](architecture/FINAL_REQUIREMENT_TRACEABILITY.md) documents the interpretation. Obtain the approved text before representing it as a university quotation.

Develop an agent that can take a repository and issue, navigate the code, reproduce a defect, plan and execute bounded changes, retain useful evidence across steps, revise failed work and independently verify the result in an isolated environment. Compare performance against a simpler repair loop.

| Objective | Measurable check | Evidence |
|---|---|---|
| O1 Ground a repair in an observed failure | Count reproduced baselines on ten matched issues | 10/10 in both arms |
| O2 Require verified delivery | Count accepted patches and rejections after public success | E delivered 3/10. L lost two public successes at private evaluation |
| O3 Preserve valid progress | Count stage instances repeated or retained on config | C repeated six. D and E each retained six |
| O4 Recover a published candidate | Count publications and model replies across a deliberate process exit | One of each, completion and duplicate resume refused |
| O5 Assess comparative cost and success | Report all assigned issues, token totals and elapsed seconds | Matched table in Chapter 7 |

These are evaluation checks derived from the implemented study. No historical target threshold is implied.

### Scope and ownership

Sanjeev Kumar individually designed and integrated the engine, model adapter, state and recovery, verification, sandbox boundary, API, Agent World interface and experiments. The software roles separate responsibilities within one project. Earlier CSV, JSON, document and controlled-code domains provide complementary evidence. The main evaluation concerns small, approved local Python snapshots. Dynamic dependencies, unattended remote changes, hostile multi-tenant operation and production-level reliability are beyond the demonstrated scope.

## Chapter 2 — Literature Survey and Requirement Analysis

### Literature comparison

Numbers refer to [the verified bibliography](12_VERIFIED_REFERENCES.md). The final column identifies limits for the present engineering question.

| Work | Approach | Strength | Limit for this project |
|---|---|---|---|
| Yao et al., 2022 [1] | Interleave reasoning with external actions | Observations can guide subsequent decisions | Action histories alone do not certify a repository deliverable |
| Shinn et al., 2023 [2] | Retain language feedback between attempts | Enables revision without model weight updates | A remembered statement may be wrong or stale |
| Jimenez et al., 2023 [3] | Evaluate patches on issues from real Python projects | Grounds success in software behavior across repositories | A task benchmark does not specify an interruption protocol. Its scale exceeds this pilot |
| Yang et al., 2024 [4] | Design interfaces for navigating and editing repositories | Makes tool design an explicit research variable | Performance on those tasks does not establish this local model's feasibility or cost |

### Gaps translated into requirements

| Local research need | Functional requirement and implementation | Test or unresolved question |
|---|---|---|
| A plan can omit the requested result | FR1 bind snapshot, issue, scope and acceptance before planning. Preserve them on replan | U01/U02 and scope-drift regressions |
| Code selection must fit local context | FR2 connect imports, rank likely tests and files, pass bounded excerpts | Index fixture and receipt target selection. Dynamic resolution open |
| A patch can satisfy only visible examples | FR3 reproduce failure, validate exact edits, run target, regression and host-scored private cases | Inventory rejection. Oracle independence remains limited |
| Feedback can be stale | FR4 distinguish observations from facts and invalidate evidence after mutation | Dependency invalidation tests. Long-term benefit unmeasured |
| A worker can exit between publication and recording | FR5 persist intent and progress, reconcile on resume and prevent duplicates | Live-crash3 tests one window |
| Rebuilding every stage may waste effort | FR6 recover within budget, preserve valid work and track revisions | Corrected C compared with D and E |
| Human review needs a traceable result | FR7 expose a reviewable diff, evidence timeline and matched metrics | Browser7, replay and paired results |

Non-functional requirements are bounded resources, reproducible accounting, local privacy, controlled filesystem access, isolation, recoverability and inspectable outcomes. The default repair budget is 300 seconds and 40 executor calls. Missing Docker blocks repository execution. Changes to a test or manifest invalidate acceptance. The browser must keep the selected run and sequence visible during replay. Evidence for one host cannot establish general portability or security.

Python provides AST inspection and deterministic arithmetic. Pydantic enforces data shape, SQLite persists the journal and memories, Ollama supplies local inference and Docker separates candidate execution. FastAPI and SSE deliver progress to a typed React interface. [07](07_TECHNOLOGY_STACK.md) gives installed versions and hardware. [The versioned generator](code_snippets/cases.py.txt) supplies three simple, four intermediate, two complex and one long-horizon case, including protected tests and separate acceptance values. The ten issues are author-created.

## Chapter 3 — System Design

The system separates proposing an action, checking its result and committing state. Repository Studio passes an approved key to FastAPI. RunManager starts work through build_run. The CLI also reaches the same engine. The orchestration layer binds a contract, refines a plan, selects ready work and records outcomes. [Architecture](diagrams/01-architecture.svg) and [module interfaces](08_IMPLEMENTATION_REFERENCE_MAP.md) provide the full data path.

### Planning, execution and verification

RepairPlanner progressively produces explore, reproduce, investigate and repair. Each step depends on the preceding one. RepairExecutor reads the ranked context and obtains structured replacements from local Qwen. Planning and navigation in the matched experiment are substantially deterministic. An interactive rejection may request a separate structured work order, which cannot change authorization.

Repository.apply creates a candidate generation from baseline and publishes a pointer only after checking edit scope, uniqueness and syntax. The executor's report starts untrusted. RepairVerifier verifies the public failure, runs independent tests and compares private output on the host. TaskStateStore checks the original contract fingerprint, required work and source and output identities. The orchestrator exports verified.patch after the successful goal check. The original folder remains available for review.

### State, memory and service integration

TaskState contains milestone and requirement records, verified artifacts, task status and goal evidence. The repository contract includes the immutable issue, authorized files, target, suite digest, image ID, limits, workspace and source hash. A plan revision changes the work description while the terms remain pinned.

MemoryStore separates temporary focus, episode observations, verified semantics and procedures. CheckpointManager records state snapshots, action intent and ownership. The failure policy can retain completed requirements, stop unsafe work or replan within limits. On restart the worker validates identity and checks an unfinished candidate before considering another edit. See [table definitions](architecture/sqlite-schema.sql) and the storage relationships in 08.

The service supplies history, SSE updates, repository state and benchmark rows. The reducer orders events and removes duplicates. UI playback can show an earlier position while the latest snapshot already says completed. Source inspection is sensitive, so the demonstration is local.

## Chapter 4 — Detailed Design

Each figure is available as editable Mermaid and a scalable SVG in diagrams/. Use the SVG for printing and the matching source for changes.

| Figure | Caption and reading point |
|---|---|
| [4.1 Architecture](diagrams/01-architecture.svg) | Controller, adapters, platform services and the persistence boundary |
| [4.2 Execution](diagrams/02-execution.svg) | An untrusted attempt needs step evidence and a final goal decision |
| [4.3 Repository to patch](diagrams/03-repository-to-patch.svg) | Trace a receipt defect from filtered snapshot through candidate publication |
| [4.4 Independent verification](diagrams/04-verification.svg) | A public pass can still end in private rejection or digest mismatch |
| [4.5 Selective replanning](diagrams/05-selective-replanning.svg) | Shipping keeps three stages and revises only the unresolved repair |
| [4.6 UML use cases](diagrams/06-uml-use-cases.svg) | The operator can authorize, inspect, resume and review |
| [4.7 UML sequence](diagrams/07-uml-sequence.svg) | Successful path from launch to a separately retrieved result |
| [4.8 UML classes](diagrams/08-uml-classes.svg) | Repair-specific adapters extend the common interfaces |
| [4.9 DFD level 0](diagrams/09-dfd-context.svg) | Operator, inference endpoint and runner exchange distinct data |
| [4.10 DFD level 1](diagrams/10-dfd-level-one.svg) | Binding, planning, editing, evaluating and reporting use persistent stores |
| [4.11 SQLite](diagrams/11-sqlite.svg) | Run identifiers and references link memories, checkpoints, journal and lease |
| [4.12 Docker](diagrams/12-docker-boundaries.svg) | Candidate inputs cross into the container while expected outputs stay on the host |

The gate requires an intact contract, verified required stages, reproduction, authorized change, passing behavioral checks and a matching final snapshot. An unavailable check cannot establish success. Candidate trees, journal records and event logs serve different purposes. A log entry evidences an observation. State transitions still require validated evidence.

## Chapter 5 — Implementation

The development host ran Windows 11, Python 3.12.10, Node 24.19.0, Ollama 0.40.23 and Docker 28.5.1 at inspection. The container used Python 3.11.15. The [Git record](architecture/git-snapshot.txt) documents the local branch and commits. No remote URL was established.

| Academic target | Material demonstrated | Listing or capture |
|---|---|---|
| Approximately 30% · core | Typed objective, planner, tools, executor, independent verification and state | schemas.py L620–640 illustrates the present contract, verifier.py supplies the original data checks |
| Approximately 55% · completion, refinement and debugging | Stable IDs, trust handling, invalidation, memory, leases and diagnostic fixes | checkpoint.py L452–466, state_store.py L723–744 and [memory view](screenshots/05-memory-explorer.png) |
| Approximately 70% · integration and consolidation | Snapshot import, Docker, API, SSE, frontend inspection and measured pilot | [Imports](screenshots/09-imports.png), [diff](screenshots/10-verified-discount-diff.png) and [evidence](screenshots/11-verification-and-pytest.png) |

These are academic target groupings. They carry no claim of historical completion or university approval. The three internal engineering phases are described in [01](01_PROJECT_IDENTITY.md).

The move from output inspection to an immutable caller contract addressed false completion. Progressive planning and persistent identity allowed valid work to survive a revision. The move from controlled module repair to versioned multi-file snapshots allowed reproduction and regression checks to refer to a specific tree. The interactive revision path followed repeated proposal failures. Recheck it separately from the original pilot.

Use [verbatim listings](code_snippets/implementation.md) for the algorithm discussion. Index.rank weights filename, definition and body matches 5, 3 and 1. Repository.apply checks each old substring against an authorized working copy. RepairVerifier.evaluate runs ordered, short-circuit checks. TaskStateStore.record_goal_verification rechecks what is about to be committed. The detailed paths, budgets, inputs and outputs appear in [08](08_IMPLEMENTATION_REFERENCE_MAP.md).

## Chapter 6 — Testing

The test design isolates policy errors with controlled cases and then checks integration through live inference, container probes, the browser and dedicated worker processes. [09](09_TEST_CASES_AND_BUG_LOG.md) provides 17 representative cases, expected and observed behavior, and eight historical defects with corrective evidence. Insert those tables here in the university layout.

The recorded filters passed 192 offline Python tests in 64.18 seconds and three live Ollama tests in 49.50 seconds. Vitest passed 25 tests across six files. The UI production build completed in 7.96 seconds. The final Chrome workflow captured eight views with an empty error list. These are execution counts. Code coverage is unmeasured.

The highest-value negative cases are a source-only plan, changed dependencies, missing Docker and a public pass with wrong private output. Container probes observed restricted execution, capped output, termination and cleanup. In a separate experiment the worker exited deliberately after publishing the edit. A new worker reconciled the incomplete action. The exact boundary matters because stronger interruption guarantees would require additional tests.

## Chapter 7 — Results and Discussion

| Live paired measure | Conventional L | AAFLHT E |
|---|---:|---:|
| Reproduced / assigned | 10/10 | 10/10 |
| Verified deliveries | 4/10 | 3/10 |
| Tokens | 16,032 | 22,751 |
| Elapsed seconds | 180.141 | 221.858 |

![Matched repair and cost results](benchmark_charts/01-comparison.svg)

Both arms delivered discount, pages and serialize. L alone delivered shipping in this comparison. Two of six visible successes in L failed private checks. E rejected 18 of 21 repair claims and prevented another unauthorized edit. The measured difference favors L by one issue. E required more time and tokens. No general superiority follows from ten authored cases or from a single run per condition.

Three distinct observations explain what the system did achieve. The separate receipt run corrected the sign in ledger.py and passed both evaluation rounds. On config, corrected C repeated six stage instances while D and E retained six, yet none resolved the issue. A separate follow-up repaired shipping after an initial rejection while retaining three stages. That single recovery came from seven selected reruns under a changed policy.

The receipt database held five verified memories and nine checkpoints. In a separate live-edit process experiment the worker exited with code 74 after publication. The new process reused surviving state, reconciled the journal and completed with one model reply and one publication. The same-suite replay accepted all twelve benchmark deliveries. [10](10_RESEARCH_RESULTS.md) contains per-case results, exact traces, scripted exclusions and threats. Avoid pooling the separate recovery demonstrations or historical ablations with the pilot.

## Chapter 8 — Phase-1 Status and Phase-2 Plan

Academic Phase I has an integrated, locally demonstrated prototype and a reproducible pilot analysis. Evidence covers each core workflow stage. Research validation is partial because repair accuracy is limited, the corpus is small and no isolated advantage has been established. University sign-off, individual records and the final institutional layout remain outstanding. The manuscript is a draft. No publication, patent or startup outcome is claimed.

The [proposed Phase II plan](11_PHASE_2_ACADEMIC_PLAN.md) begins by fixing the evaluation protocol. It then compares context selection and planning cost, evaluates coding models, broadens tasks and tests isolation and recovery. It ends with focused frontend review and manuscript revision. The schedule is relative to academic approval. Guide meetings, attendance and signatures require student evidence.

## Chapter 9 — Conclusion and Future Work

AAFLHT turns an issue into an inspectable chain of decisions. The system can reproduce a defect, propose a bounded edit, reject an incomplete repair and deliver a verified patch on selected tasks. An immutable contract protects the original objective when the plan changes. Retaining evidence made it possible to avoid repeated steps and reconcile a specific interrupted publication.

The central lesson is that preserving valid progress and generating the right fix are separate problems. Improved recovery did not yield a better aggregate repair rate in this pilot. A stronger study should include independently specified issues, multiple matched runs, separately varied mechanisms, measured cost and longer tasks that require several substantive model decisions.

**Supporting material** · [References](12_VERIFIED_REFERENCES.md) · [Screenshot captions](screenshots/CAPTIONS.md) · [Student-supplied records](14_STUDENT_INPUT_REQUIRED.md)
