# Internship SEE · AI Agents for Long Horizon Tasks
Sanjeev Kumar · R23EA106 · AIML-B · B.Tech CSE (AI & ML) · Semester VII · 2026–27  
REVA University · Centre for AI & ML · Faculty Guide Dr. Shashikala N · Centre Lead Dr. Nimrita Koul

## Chapter 1 — Organization, Team and Module Overview

[REVA Internship Opportunities](https://rio.reva.edu.in/) connects academic preparation with university projects, faculty guidance and placement-oriented learning. The Centre for AI & ML provides the academic context for this work. The project applies local language-model inference to a software engineering problem where an answer must be checked against external evidence.

**AI Agents for Long Horizon Tasks**, CAIML_Nimrita_Koul_3_PS_212, is Sanjeev Kumar's individual major project. The student integrated the planner, executor, verifier, state, recovery, application and evaluation. Faculty supervision and centre leadership are academic roles. There is no division of the engineering work among teammates. The recorded internship review highlights deterministic verification and contract-bound state as a technical focus within the full project.

A repository issue becomes a series of dependent obligations. An approved test must fail before a patch can be credited. The executor proposes changes, the verifier evaluates the candidate, and the state store records completion only when the required evidence agrees. This makes the difference between an attempted solution and an accepted result visible to a reviewer.

Use [architecture](diagrams/01-architecture.svg) to explain the complete project and [verification](diagrams/04-verification.svg) for the internship focus. Python, Pydantic, SQLite, Docker, Ollama, FastAPI, React and TypeScript support these responsibilities. [07](07_TECHNOLOGY_STACK.md) lists exact observed versions. Confirm the internship period, official reporting structure and approved task wording with authentic records.

## Chapter 2 — Technical Fundamentals and Placement-Aligned Proficiency

### Evidence for self-assessment

Use the institution's scale if provided. A suggested working scale is 1 introduced, 2 can follow an example, 3 can implement independently, 4 can diagnose and justify trade-offs, 5 can generalize and defend the design. Leave both score columns blank until the student supplies them. An unrecorded baseline should remain unrecorded. The [editable CSV](architecture/proficiency.csv) repeats these rows.

| Topic | Baseline 1–5 | Current 1–5 | Demonstrable example |
|---|---|---|---|
| Data structures and algorithms | | | Map modules to dependencies with dictionaries and sets, sort issue scores and schedule a dependency graph |
| Operating systems | | | Explain PID ownership, exit 74, exclusive resume, atomic pointer replacement and process isolation |
| DBMS | | | Query by run and sequence, use a unique idempotency key, distinguish a journal entry from a state snapshot |
| Computer networks | | | Explain HTTP requests, SSE after_seq, loopback services and disabled container networking |
| Python | | | Inspect ast.ImportFrom, validate structured data and compare exact Decimal revenue totals |
| AI agents and LLMs | | | Build bounded context, distinguish generation from checking and interpret usage counts |
| API development | | | Validate Launch, diagnose 404, 409, 422 and 503 and inspect a repository response |
| Software testing | | | Use fixtures, parameterization, dependency mutation, container probes and browser QA |

Two examples support technical discussion. The index scores names and definitions before selecting limited excerpts, trading recall against prompt size. The restart logic consults durable evidence after an interrupted publication, trading extra checks for reduced risk of a duplicate effect. These examples support a technical explanation without estimating personal improvement numerically.

## Chapter 3 — Workplace Practices, Documentation and Industry Tools

| Practice | Concrete evidence | Professional relevance |
|---|---|---|
| Modular design | RepairPlanner, RepairExecutor and RepairVerifier extend shared classes in maintenance.py | A change to candidate evaluation can be reviewed independently of the screen |
| Version control | [Local history](architecture/git-snapshot.txt), commits ff76494, 9675d49 and fc34abd | Trace integration changes. No pull-request or remote-host claim |
| Documentation | FINAL_REQUIREMENT_TRACEABILITY.md, BENCHMARK_METHODOLOGY.md and [documented interfaces](08_IMPLEMENTATION_REFERENCE_MAP.md) | Connect a requirement to a test and state any remaining limitation |
| Debugging | [Before](raw_results/diagnostic-before.log) and [after](raw_results/diagnostic-after.log) logs | Separate diagnostic correctness from functional correctness |
| Regression testing | Test altered service, protected test and baseline files after approval | Ensure earlier evidence cannot approve a changed dependency |
| Docker | [Isolation probes](raw_results/probes1.log) and container identity in trial.json | Record what actually executed and inspect cleanup |
| FastAPI and Ollama | api/repository_runs.py, routes.py and llm_client.py | Keep HTTP authorization checks separate from structured model requests |
| React and TypeScript | RepositoryStudio.tsx, eventReducer.ts, Vitest and [browser session](raw_results/browser7/qa.json) | Connect frontend statements to recorded events and guard against stale selection |
| Experiment tracking | Separate live, loop, comparison, full-replay and revision folders | Preserve excluded rows and prevent double counting |

A concrete debugging example is the staged trial. The public failure printed an assertion line, yet the called function raised NameError. The old classifier used misleading text. Revised parsing used the pytest exception. Six diagnostic labels changed among 86 stored checks with no change to the pass/fail outcomes. A reliable report preserves the old trace and publishes the correction separately.

## Chapter 4 — Guide Feedback and Professional Conduct

The project files identify the guide, centre lead and required technical behavior. They record engineering reviews and changes. No signed meeting record or verbatim guide feedback was verified. The following changes can be discussed as responses to documented findings. Attribution to a person requires a separate record.

| Documented need or review finding | Action and evidence |
|---|---|
| A plan omitted the requested artifact | Pin the original goal. Both historical omission cases are blocked in raw_results/contract_history |
| A previous controlled-code path lacked a repository gate | Require a baseline and protected tests. See heldout/transfer and test_gate |
| A comparison accidentally preserved work | Correct full replay, retain excluded observations and identify the replacement rows |
| A published edit could precede accounting | Reconcile completed tool events and verify the candidate before continuing |

Professional conduct is evidenced by honest treatment of negative results, keeping test expectations outside inference, respecting authorized changes, and preserving records needed to reproduce the analysis. No attendance or punctuality conclusion can be drawn from Git activity. Insert only authenticated dates, remarks, actions and confirmations from [14](14_STUDENT_INPUT_REQUIRED.md).

## Chapter 5 — Reflection, Placement Readiness and Capstone Showcase

### Technical learning supported by the work

The inventory case demonstrates why a test can exit normally even when the host rejects the private values. The config case shows why preserving earlier work does not guarantee a more accurate next proposal. The worker experiment illustrates the gap between publishing a file and committing the execution report. These cases support discussion of algorithmic choices, operating system boundaries, database design and experiment interpretation.

### Personal reflection prompts

- Which fault was hardest to diagnose, what first explanation proved wrong, and which record changed the conclusion?
- During a real mock interview, what was asked, what answer was given and what would improve it? Include a date or score only with a record.
- Which technical explanation became clearer after a documented review? Attach the actual remark or mark the item pending.
- Which skill still needs practice? Choose an observable follow-up and show how progress would be checked.

### Portfolio and resume wording for student review

- Built an individual local Python maintenance prototype combining structured LLM edits, immutable task contracts, Docker-based regression checks and an inspectable React interface.
- Evaluated two repair configurations on ten matched issues each and documented private-check rejections, inference costs and a controlled two-process recovery.

A portfolio entry can show the [verified diff](screenshots/10-verified-discount-diff.png), [gate chart](benchmark_charts/03-gates.svg) and [restart record](raw_results/live-crash3/result.json). Confirm any publication permissions before sharing files or naming a public URL.

### Capstone demonstration

Show the discount issue, identify a dependency, inspect the failed baseline, explain the change from addition to subtraction and open the accepted evidence. Switch to the recorded inventory case, then contrast a successful restart with a failed repair. Close with the paired study and one realistic optimization. Follow [16](16_LIVE_DEMO_SCRIPT.md) and identify recorded material explicitly.

## Chapter 6 — Conclusion

The project provides evidence of applied Python, data structures, HTTP services, SQLite persistence, container-based testing and frontend integration. Its strongest placement discussion is a practical explanation of why a system can reject an apparently successful model response and how it reconciles an interrupted action. The comparative study also establishes the importance of documenting unfavorable outcomes. Personal learning gains, professional feedback and placement milestones require student confirmation.
