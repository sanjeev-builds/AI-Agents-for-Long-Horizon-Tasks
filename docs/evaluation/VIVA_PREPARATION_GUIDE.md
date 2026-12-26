# Viva preparation | AAFLHT — Agent World

Sanjeev Kumar · R23EA106 · Individual B.Tech major project · REVA University

## A two-minute explanation

I built a local software maintenance agent that works from an issue and a copy of a Python repository. It records the original requirements, explores the code, reproduces a failure and asks a local model for a small change. A separate checker runs tests in Docker and compares private outputs. The system keeps evidence, including failed attempts, so that recovery can preserve useful work. I evaluated it on small multi-module tasks. It solved some issues and repeatedly failed on others. My main finding is that detecting a bad answer and producing a good repair are different engineering problems.

Open the refund patch first. Then show the rejected inventory candidate, the controlled recovery and the results table. Explain what was automated, what was scripted and which evidence is still missing.

## Problem and design

1. **What makes this long horizon?** Several dependent operations must agree across time. A later patch can invalidate an earlier result. The refund example had 19 executor records and seven container checks. One model response generated the patch.
2. **How does this differ from a chat answer?** The application reads a snapshot, proposes a change, runs checks and persists evidence. A chat suggestion by itself does none of these operations.
3. **How does it differ from a conventional coding loop?** The proposed configuration separates candidate status from acceptance and records journal entries, verified facts and preserved obligations. The comparison loop keeps the common safety boundary and uses targeted feedback.
4. **Who owns each component?** I am responsible for the whole individual project, including the planner, execution, verification, memory, API, visual interface and experiments.
5. **Are the animated agents separate language models?** No. They display software responsibilities. One local Qwen model proposes edits. Planning and scoring here use deterministic code.
6. **Why local inference?** It fits the available GPU and requires no paid service. Local execution still needs explicit controls on what enters prompts and logs.
7. **What is a goal contract?** A frozen record of the issue, permitted paths, target test, private suite identity, baseline hash, image and budgets. A new plan cannot silently remove these obligations.
8. **How can a requirement be revised?** The general engine records an explicit human decision and contract version. The repository form binds the authorized issue. Stage a fresh import for a different issue or suite.
9. **What is a DAG?** A directed acyclic graph. Reproduction follows exploration. Repair depends on investigation. A cycle would prevent the scheduler from determining a valid order.
10. **Why hierarchical planning?** A milestone states an outcome. Refinement produces the executable step when dependencies are ready. This keeps the overall sequence stable when a patch fails.

## Understanding and editing

11. **How does the agent understand a repository?** Python AST parsing identifies modules, definitions and imports. A lexical score ranks files against the issue. This does not establish full runtime behavior.
12. **Give a dependency example.** The refund test imports checkout. Checkout uses ledger.balance, which calls sold and refunded. The incorrect arithmetic is in ledger.py.
13. **What is heuristic?** A matching word in a filename increases relevance. An import in an AST is a parsed observation. Neither guarantees a function executes for every input.
14. **What if the chosen test passes at baseline?** The issue is unreproduced under that target. The system should stop and require better coverage or a new target.
15. **How are missing dependencies handled?** Import or collection failure is classified separately from a normal assertion failure. The agent cannot install arbitrary packages during a run.
16. **How do you control the context window?** ContextBuilder limits excerpts, previous attempts, public diagnostics and memory. A character budget is approximate. The model server separately reports tokens.
17. **How does a structured edit work?** The model specifies a relative path, existing text and replacement. The existing text must match once. Ambiguous replacements fail.
18. **Can a repair span files?** Yes. A proposal can contain several edits. Only after all affected files validate does one pointer publish the complete generation.
19. **Why start again from the baseline?** It prevents accidental accumulation of rejected edits. The next proposal must include all intended changes, which can be harder for a small model.
20. **What happens to my original repository?** Nothing is written there. The workflow delivers a reviewable diff against a separate snapshot.

## Verification and security

21. **Why independent verification?** An executor can confidently assert that a patch works. In the primary sample, 18 of 21 proposed-success claims were rejected.
22. **How do you prevent false completion?** Execution reports enter an untrusted state. Successful stage checks and an original-contract goal result are required before the state store commits completion.
23. **What if a repair introduces another bug?** A public regression can reject it. Returning the constant 180 fixes one discount example and breaks a zero-discount case.
24. **Why include private checks?** Inventory passed the public tests but failed the external cases. The additional inputs test behavior the executor did not see in its prompt.
25. **Can candidate code see private answers?** Expected outputs stay on the host. The private runner receives test inputs. Candidate code necessarily observes those arguments.
26. **How do you prevent test tampering?** Scope checks reject test paths, the validator compares every file with the original inventory and Docker mounts the generation read-only. In-process interference with public pytest is still a risk.
27. **Why Docker?** Executing repository tests imports arbitrary code. A container limits the files, privileges, network and resources available to it. Static checks alone cannot isolate execution.
28. **What if Docker stops?** No host execution is substituted. The image probe refuses a new run or the check fails. An older recording can be examined separately.
29. **How did you test isolation?** An in-container probe checked non-root UID, loopback networking, absent host secrets, read-only files and resource controls. Separate probes exercised large output, timeout and cancellation.
30. **What does SHA-256 establish?** It detects content changes relative to a trusted reference. It cannot establish who wrote the code or whether its behavior is correct.

## Memory and recovery

31. **What are the four memory layers?** Working memory tracks the current step. Episodic memory records prior events. Semantic memory stores verified observations. Procedural memory retains successful workflow patterns.
32. **How does memory reduce drift?** It can bring back a verified dependency and its evidence without injecting the entire log. This experiment did not isolate its causal benefit.
33. **Can failed attempts be remembered?** Yes. Rejections are untrusted observations. They can guide the next edit without becoming facts about correctness.
34. **Why selective replanning?** A failed change need not invalidate the original reproduction. Keeping three unaffected stages through two revisions avoided six repeated stage instances on config.
35. **When must verified evidence be reopened?** When a source or dependency hash changes. Changing service.py can invalidate a verified candidate even if the edited rules.py is intact.
36. **What is a checkpoint?** A stored task-state snapshot with an integrity hash. Restoration can use it when the current JSON state is unavailable.
37. **How does the journal help?** It records intention, execution and verification. A candidate published before a crash can be rechecked instead of applied twice.
38. **How was the crash real?** The controlled patch experiment exited a child with code 73. A separate experiment used a Qwen patch and exited the FastAPI worker with code 74. A different process resumed against the existing files and database. A single publication remained.
39. **What is a resume lease?** A time-bounded exclusive claim on restart. A live duplicate was rejected and a dead process's lease was reclaimed.
40. **What remains uncertain about restart?** The crash covered one publication window. Power loss, every possible corruption pattern and strict cumulative usage accounting across restarts are unresolved.

## Research interpretation

41. **How were the benchmarks designed?** Ten generated multi-file Python tasks have a public failure, regression and separate input/output cases. Each run starts in a fresh folder with no shared experience store.
42. **What is the sample size?** The primary E sample has ten issues. A through D use two shared issues each. The conventional loop ran the same ten cases and delivered four, compared with three for E. Scripted recovery and browser checks are outside those samples.
43. **How does the local model fail?** It can preserve incorrect truthiness logic, ignore a quantity in a discount, repeat edits or attempt to edit a protected test.
44. **What is your engineering contribution?** I integrated controlled repository editing, evidence-based acceptance, persistent recovery and observability into one local framework and recorded its behavior. I make no priority claim.
45. **Which observations support it?** The refund delivery, rejected inventory candidate, matched rework counts and process-restart evidence demonstrate specific mechanisms. These observations do not establish general superiority.
46. **How do you measure overhead?** Record model tokens, execution time and container durations separately. Verification work includes reproduction. Subtracting two uncontrolled runtimes cannot isolate a causal cost.
47. **What are the threats to validity?** Small, related tasks, finite oracles, one host, one model, shared harness code, nonrandom ordering and limited repetitions restrict generalization.
48. **Why no SWE-bench result?** The problem permits a custom suite. Local cases provide inspectable evidence at modest cost. No SWE-bench compatibility or score is claimed.
49. **What are practical uses?** Candidate patches for small internal tools, regression triage and teaching evidence-based review. A human should review changes before integration.
50. **What would you improve next?** Build externally reviewed cases, detect semantically equivalent edits, extend retrieval to package dependencies and repeat matched trials. Preserve failures to see whether behavior genuinely changes.
