# Viva guide

## Opening answer

“I built AAFLHT to study how a local agent can maintain the same objective across a sequence of repository actions. It can reproduce a failure, request an edit, check the result independently and preserve evidence across a replan or interruption. On ten authored issues my full configuration delivered three verified repairs and a simpler loop delivered four. The useful result is evidence about when to reject or recover work. Improving repair quality remains open.”

## Technical questions

| Faculty question | Short answer and evidence |
|---|---|
| Why call this long horizon? | Later decisions depend on earlier work and evidence can expire. Receipt involved 19 executor calls but only one proposal. Avoid claiming prolonged autonomous reasoning. |
| What was your contribution? | Individual design and implementation of orchestration, integration, verification, persistence, interface and experiments using existing models and libraries. See 01 and 08. |
| Are these separate model agents? | Planner, executor and verifier are software roles. The matched repair plan is fixed and progressively refined. Qwen generates replacements. The interactive path may also request a work order. |
| Why keep a contract when a plan already exists? | A plan describes the current route. The contract fixes what must be delivered. U01 and U02 show how a required output could disappear. |
| How is stale evidence detected? | Revalidate baseline, candidate, authorized differences and output hashes. Invalidate dependent verification on changed artifacts. A hash establishes identity, not behavioral correctness. |
| Why can a private check fail with exit code zero? | The candidate may return valid JSON containing wrong values. The host compares those values with its expectations. Show E-inventory event 54. |
| What enters the container? | Read-only snapshot, fixed operation and any required inputs. Expected private answers stay on the host. The candidate sees the arguments. |
| Does Docker guarantee safety? | No. Show image identity and actual isolation probes. The daemon, host evaluator, finite oracle and public test environment remain trust assumptions. |
| What is the ranking algorithm? | Match issue words against path, defined names and contents with weights 5, 3, 1. Sort by score and path, then prefer tests importing the selected module. |
| Is a dependency graph a task DAG? | The source graph links imports and can include cycles. The work plan uses ordered dependencies to select ready obligations. |
| How is context bounded? | Target plus ranked public excerpts, short feedback, previous proposal and verified memory. Base cap 6,200 characters, revised payload up to 7,200. Tokens are measured separately. |
| What does an atomic change protect? | A fresh tree is assembled before replacing its manifest pointer. An interrupted swap leaves the previous pointer usable in the tested case. It does not commit the journal simultaneously. |
| How are memory and checkpoints different? | Memory retrieves facts and observations. A checkpoint snapshots state. The journal records intended effects, and a lease coordinates ownership. See figure 11. |
| Did the crash restore a checkpoint? | Live-crash3 event 50 says false for checkpoint restoration. Surviving state and journal reconciliation were enough. The corrupt-state fallback was tested separately. |
| What did the new process actually do? | It recovered a missing tool count and rechecked the published candidate. Event 55 reconciled the journal. Event 60 recorded the output digest. Duplicate resume was refused. |
| What is left untested? | Earlier failure windows, event loss, browser reconnection during a worker crash, wider codebases, adversarial repositories and concurrent trust boundaries. |
| How does playback work? | The API provides history and SSE. The frontend orders and deduplicates events. The replay position can precede the latest run state. |
| Why SQLite? | Local transactions, explicit keys and queryable recovery metadata suit one workstation. The current study does not evaluate distributed concurrency. |

## Research and internship questions

| Question | Evidence-based answer |
|---|---|
| What is distinctive relative to the four papers? | The contribution is combining fixed acceptance, scoped edits and restart reconciliation in a local workflow and measuring its failures. No claim of inventing the underlying concepts. |
| What is the conventional baseline? | L has targeted feedback and two possible retries. It shares intake, safe tools and final scoring. It lacks E's verified memory, checkpoints and replans. |
| Why did E lose? | Shipping was the only discordant pair. The runs differ in prompts, feedback, time and bundled mechanisms. There is insufficient evidence to isolate a cause. |
| Why retain C twice? | The first C accidentally reused completed work. Both invalid observations remain archived for transparency. Only corrected C enters the comparison. |
| Did selective replanning work? | It retained three prior stages twice on config. That saved repeated execution, while config remained unsolved. |
| Can the seventh follow-up change E to 4/10? | No. Rerunning selected failures with a changed inference policy is a different study. Shipping was one of seven selected cases. |
| How did you measure cost? | Sum Ollama prompt and generated token counts, and sum recorded per-trial seconds over all ten cases. No currency, energy or deployment estimate. |
| What was the biggest evidence limitation? | One author designed the small issues and checks. Independent review, broader tasks and repeated matched runs are needed. |
| What do the 192 passes mean? | The archived offline pytest selection passed all selected cases. Three additional live tests used Ollama. Neither number gives line coverage or repair accuracy. |
| Is this published? | The latest located paper is a draft. Give an updated status only with authentic documentation. |
| What internship skills can you demonstrate? | Explain a source index, HTTP stream, database journal, process exit and regression test. Use only personally confirmed ratings and feedback. |
| Who handled each module? | Sanjeev Kumar implemented the complete individual project. The internship focus is verification within that project. |
| Which phase is complete? | The current university submission is Phase I. Engineering I–III describe internal work. Academic Phase II is proposed and requires institutional confirmation. |

**Bring to the viva** · [Case matrix](benchmark_charts/02-outcomes.svg), [gate source](code_snippets/implementation.md), [restart record](raw_results/live-crash3/result.json), [original draft](research_manuscript/RESEARCH_MANUSCRIPT_PHASE_III.md) and the approved student records.
