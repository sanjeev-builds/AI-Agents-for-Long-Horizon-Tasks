# AAFLHT — Agent World | Phase III engineering audit

**Sanjeev Kumar · R23EA106 · REVA University · Individual Major Project**  
AI Agents for Long Horizon Tasks · CAIML_Nimrita_Koul_3_PS_212 · 25 December 2026  
B.Tech CSE (Artificial Intelligence and Machine Learning) · 2026–27  
Faculty Guide Dr. Shashikala N · Centre Lead Dr. Nimrita Koul

## 1. Executive verdict

**Freeze candidate for a local demonstration and pilot study. Phase III remains incomplete.** An approved multi-file Python repository can now reach a real failing test, a Qwen edit, independent Docker evaluation and an inspectable patch. The strongest result is the ability to distinguish successful and failed candidates and recover specific interrupted work. The proposed configuration solved fewer issues than the targeted-feedback loop in this pilot.

| Area | Assessment | Reason |
|---|---|---|
| University problem statement | Substantial bounded coverage | A real repository workflow exercises all thirteen requirements at different depths. General navigation and diagnosis remain limited |
| Core architecture | IMPLEMENTED and TESTED | Existing orchestrator, state, evidence, memory and checkpoints retained |
| Software maintenance | LIVE-VERIFIED on selected cases | Three of ten in the main E sample. A separate live correction succeeded after an initial failure |
| Security validation | TESTED in part | Real container probes, restricted operations and negative unit tests. No hostile-host assurance |
| Research evaluation | LIVE-VERIFIED pilot | Matched L/E cases, smaller A–D comparison and independent arithmetic. No demonstrated advantage |
| Frontend and UX | TESTED in part | Chrome, Vitest, build and eight captures. Larger visual redesign and accessibility coverage remain open |
| Academic documentation | IMPLEMENTED draft | Traceability, diagrams, methods, evidence, limitations and viva. External review outstanding |
| Demonstration readiness | TESTED locally | Four demonstration paths and recorded fallback. Fresh inference can fail |

IMPLEMENTED denotes code or documentation present. TESTED requires an executed check, which may be controlled. LIVE-VERIFIED denotes the specific observed live behavior. BLOCKED indicates an unfinished run or unmet prerequisite. DEFERRED means outside this freeze. Test counts measure executed checks only.

## 2. Original problem alignment

The unit of work is a repository snapshot plus an issue. Independent verification requires reproducing a public failure, restricting changes, passing the target and the full public suite, passing separate private cases and rechecking identity. The hierarchy schedules work. The model selects exact edits and can suggest a revised work order. Navigation and tool choice remain substantially deterministic. See [the baseline map](PHASE_III_REQUIREMENT_TRACEABILITY.md) and [the final matrix](FINAL_REQUIREMENT_TRACEABILITY.md).

## 3. Initial repository status

Branch dev/agent-world-phase1 started at 09ba192470fdcfd1cf6d298dee657cb9a177ba96 with numerous tracked changes and untracked Phase II sources and artifacts. [The baseline audit](PHASE_III_BASELINE_AUDIT.md) describes the actual modules, environment and initial gaps. [Status](../../artifacts/phase3/status.txt) and [945 file hashes](../../artifacts/phase3/manifest.json) precede implementation. The local before.zip archive contains 187 files and passed ZIP integrity verification. It excludes historical artifact trees and ignored run data. Restore only reviewed files from a separately extracted copy. The original README is also archived under docs/phase2.

The fresh baseline was 157 offline Python passes, three live Ollama passes, 24 frontend passes and a successful build after a shell restriction. Docker Desktop initially had no running Linux engine. The available GPU was an RTX 4070 Laptop with 8,188 MiB VRAM. Windows reported 15,926,300 KiB of visible RAM.

## 4–5. Defects, remediation and retained failures

| Observation | Cause and correction | Evidence |
|---|---|---|
| Prior Python task handled a single controlled module | No repository identity, reproduction gate or versioned source transaction. Added a repository domain and independent evaluator | tests/test_repository.py, tests/test_maintenance.py, heldout |
| Docker unavailable at baseline | Started local engine. No dedicated runner existed. Assembled the restricted Python runtime from locally available layers and libraries | runtime.log, probes1.log |
| Full replanning appeared to preserve verified stages | An internal state reload reintroduced completed work. Explicitly disable reuse in the full-replay ablation. Retain and exclude original C | comparison, full-replay, test_replay_vs_preserve |
| Repeated rejected edits consumed checks | Original policy could republish the same proposal. Interactive repairs now request a bounded amendment and refuse an identical proposal | live/E-inventory, test_revision_blocks_duplicate_proposal, staged-trial |
| Process interruption left a running status | Persist worker ownership and approved key. Surface interruption only with dead owner and checkpoint. Resume with original contract and suite | test_worker_eligibility, scripts/repository_crash.py |
| Crash accounting omitted one completed tool | Publication preceded execution-report persistence. Reconcile the unfinished attempt against completed tool events. Run the harness as a module after an initial import failure | live-crash.log, live-crash2, live-crash3 |
| Runtime error called an assertion failure | A printed caller line contained assert. Read pytest exception diagnostics instead. First focused run reproduced two failures. Extra coverage handles multiline assertion details | diagnostic-before.log, diagnostic-after.log, diagnostic-final.json, final-check-offline.log |
| Early browser checks stalled | The test needed a selected run, actual readiness, a stable status locator, a confirmed POST and exit from presentation before sidebar navigation | browser1 through browser5 retained. browser6 and browser7 finished |
| Historical UI and backend counts differed from the working tree | Recounted and archived prior documentation. Kept older experiments separate | baseline logs, docs/phase2/README_20261224.md |

The staged trial is an important negative result. A shorter issue and narrower scope produced a call to an undefined function, followed by a rejected duplicate and an invalid two-file candidate. No patch was delivered. Rechecking the public logs from this trial and the L/E arms changed six diagnostic labels across 86 checks. No pass or fail changed. [Original evidence](../../artifacts/phase3/staged-trial/events.jsonl) and [reclassified labels](../../artifacts/phase3/diagnostic-final.json) remain distinct.

## 6. File inventory

[The final manifest](../../artifacts/phase3/final-manifest.json) compares file hashes with the dirty baseline. Git status alone cannot attribute this work.

- New Python modules are src/aaflht/repository.py, src/aaflht/maintenance.py and api/repository_runs.py. Existing domains, memory, orchestrator, policy, sandbox, schemas, state_store, API models, routes and run_manager were extended.
- scripts/repository_task.py, repository_crash.py, verify_repository_sandbox.py and check_phase3_archive.py handle authorization, interruption, probes and local integrity checks. benchmarks/phase3 contains the generator, runners, replay, recalculation and an alternative Dockerfile. tests/test_repository.py and tests/test_maintenance.py exercise core invariants.
- RepositoryStudio.tsx, repository.css, repository.test.ts and frontend/tests/repository.mjs are new. App, API client, types, event reducer, evidence, presentation, recovery, AgentWorldCanvas and Vite configuration changed. The production build regenerated the tracked TypeScript build cache.
- The root README, .gitignore, Phase III documents, archived README and artifacts/phase3 complete the record. The local snapshot archive and staged inputs are ignored. No Git history or staging operation was performed.

## 7. Architecture changes

[System architecture](../architecture/SYSTEM_ARCHITECTURE.md) and [workflow](../architecture/SOFTWARE_MAINTENANCE_WORKFLOW.md) explain the control flow. The additional domain is opt-in for compatibility. RepairPlanner, RepairExecutor and RepairVerifier specialize the original interfaces. TaskStateStore owns completion. Every candidate starts from the baseline. A new generation is published through a pointer. The final verifier compares baseline, candidate, patch, permitted scope, suite identity and image. Source changes invalidate dependent evidence conservatively. The host compares private expected values without sharing them with the model or candidate.

## 8–9. Live traces and verified repair

[Receipt events](../../artifacts/phase3/heldout/transfer/events.jsonl) show selection of test_refunds.py without an explicit filename. The observed receipt was 11.50 instead of 8.50. The [ledger patch](../../artifacts/phase3/heldout/transfer/verified.patch) subtracts refunds. Three public tests and private evaluation passed. Both behavioral rounds succeeded. One model response, 19 executor calls and seven container invocations were recorded separately. [A second run](../../artifacts/phase3/heldout-repeat/transfer/events.jsonl) after the diagnostic fix selected the same target and delivered the same change. This fixture was authored for transfer testing. No independently sourced external repository is claimed.

## 10. Failed repair and recovery

The [shipping trace](../../artifacts/phase3/revision/shipping/events.jsonl) records a spontaneous incomplete Qwen edit. Event 52 rejected the target. Event 57 preserved exploration, reproduction and investigation. The model amended the work order and [changed the threshold](../../artifacts/phase3/revision/shipping/verified.patch) to use the discounted subtotal inclusively. Checks passed twice. [Replay](../../artifacts/phase3/revision-audit.json) independently rechecked this delivery. The separate [controlled experiment](../../artifacts/phase3/recovery2/results.json) deliberately returned a constant, passed the target and failed a regression before correction.

## 11. Real process-crash recovery

The deliberate [live interruption](../../artifacts/phase3/live-crash3/result.json) terminated PID 118256 with exit code 74 after a Qwen candidate was published. PID 148244 restored the FastAPI application through TestClient, verified the same manifest in Docker, reconciled the journal and completed. There was one publication, one model response, eleven completed tools and a refused subsequent resume. The [restart guide](../architecture/LONG_HORIZON_MEMORY_AND_RECOVERY.md) separates this from the scripted process exits and documents limits. No browser reconnect or power-loss guarantee follows.

## 12. Docker execution

[Runtime record](../../artifacts/phase3/runtime.log) and [live probes](../../artifacts/phase3/probes1.log) cover Linux container use, restricted identity, filesystem and network behavior, output limits, timeout, cancellation and zero remaining matching containers. The image is aaflht-runner:offline-311, ID beginning 0be92e3d24f3. No model, container base or large dependency download was required. The [trust model](../architecture/SECURITY_AND_SANDBOX_DESIGN.md) distinguishes real probes from simulations. The legacy controlled-module image and general package installation remain outside these results.

## 13–14. Final regressions

| Check | Observed result | Record |
|---|---|---|
| Python offline | 192 passed, 3 deselected, 64.18 s | [Log](../../artifacts/phase3/final-check-offline.log) |
| Python live legacy integrations | 3 passed, 192 deselected, 49.50 s | [Log](../../artifacts/phase3/final-check-live.log) |
| Phase II controlled acceptance demonstrations | Eight reported pass under their own criteria | [Record](../../artifacts/phase3/legacy.log) |
| Frontend Vitest | 25 passed in six files | [Log](../../artifacts/phase3/freeze-ui.log) |
| TypeScript and Vite | Production build succeeded, Vite 7.96 s | [Log](../../artifacts/phase3/freeze-build.log) |

The three live pytest tests exercise older sales tasks. Software evidence is in the distinct Docker and Qwen experiments. The latest backend-only change modified traceback classification after browser QA.

## 15–16. Browser QA and screenshots

[Chrome QA record](../../artifacts/phase3/browser7/qa.json) shows matching viewport and document widths, with no captured page or console errors, HTTP responses of 400 or greater or non-abort network failures. The test launched a real discount run, waited for all four gates, checked seven Docker records, opened a result, visited presentation and research, switched themes and reloaded. It used reduced motion. Temporary QA services on 8138 and 5188 were closed after testing. Existing services were left alone.

[Launch](../../artifacts/phase3/browser7/launch.png) · [Patch](../../artifacts/phase3/browser7/patch.png) · [Imports](../../artifacts/phase3/browser7/dependencies.png) · [Evidence at 1366](../../artifacts/phase3/browser7/evidence.png) · [Mobile at 390](../../artifacts/phase3/browser7/mobile.png) · [Presentation](../../artifacts/phase3/browser7/faculty.png) · [Research](../../artifacts/phase3/browser7/research.png) · [Light theme](../../artifacts/phase3/browser7/light.png)

## 17–19. Method, observations and findings

[Protocol](../research/BENCHMARK_METHODOLOGY.md) · [Results](../research/FINAL_RESEARCH_RESULTS.md) · [E trials](../../artifacts/phase3/live) · [L trials](../../artifacts/phase3/loop) · [A–D](../../artifacts/phase3/comparison) · [Corrected C](../../artifacts/phase3/full-replay) · [Recalculation](../../artifacts/phase3/freeze-recalculated.json) · [Replay](../../artifacts/phase3/all-deliveries.jsonl)

| Ten common issues, one trial per configuration | L targeted-feedback loop | E proposed system |
|---|---:|---:|
| Baseline failures reproduced | 10 | 10 |
| Independently accepted | 4 | 3 |
| Model replies | 18 | 22 |
| Input plus output tokens | 16,032 | 22,751 |
| Elapsed seconds | 180.141 | 221.858 |

Two of six L target-passing candidates failed private scoring. E rejected 18 of 21 untrusted repair claims. Across the 28 included observations, all 12 delivered benchmark patches passed a fresh same-suite replay. The held-out delivery was replayed separately. The recomputation matched the original summary byte for byte. On config, corrected C repeated six verified stage instances and D preserved six. Neither solved it. These observations support individual safeguards. They do not establish superiority, significance or isolated memory, checkpoint or retry effects.

The seven selected E failures were later rerun with additional work-order inference. Only shipping passed. Invoice required 25 executor calls and five replies and remained blocked. No successful, sustained sequence of many model decisions has been demonstrated. This post-hoc series, the receipt demonstrations, scripted faults, browser runs and process experiments remain outside the comparison.

## 20–21. Limits and requirement-level status

Read [all 25 gate assessments](FINAL_REQUIREMENT_TRACEABILITY.md) and [remaining work](../research/LIMITATIONS_AND_FUTURE_WORK.md). Important restrictions include small authored repositories, fixed milestones, coarse test attribution, no general dependency provisioning, finite private oracles, possible interference with public pytest, incomplete security and concurrency testing, and limited frontend redesign. The image assembly is workstation-specific. No SWE-bench score, broad codebase reliability or publication is claimed.

## 22–23. Reproduce and explain

Follow [the PowerShell guide](../../FINAL_DEMONSTRATION_GUIDE.md) for preflight, launch, local intake, the four demonstrations and verification. For a classroom without the runtime, open [the recorded walkthrough](../../artifacts/phase3/RECORDED_WALKTHROUGH.md). Use [the implementation map](../architecture/IMPLEMENTATION_REFERENCE_MAP.md), [50 viva questions](VIVA_PREPARATION_GUIDE.md) and [manuscript](../research/RESEARCH_MANUSCRIPT_PHASE_III.md) to explain the code and research limits.

## 24. Recommended engineering freeze

Preserve this workstation configuration, both raw comparison cohorts, the excluded C observations, separate revision data and failed runs. Freeze the bounded demonstrator for faculty review. Version any new prompt, corpus or evaluation rule separately. Prioritize externally reviewed issues with repeated matched trials, stronger isolation checks and a genuinely successful multi-turn repair before expanding the research claim. This recommendation does not create a Git commit or release.
