# Major Project Phase-1 SEE · 12 core slides

Use the approved master when supplied. Keep presenter cues off the slide. The optional technical slides are appendix material for questions. Numbers in brackets refer to [12](12_VERIFIED_REFERENCES.md).

## Slide 1 — Official cover page

REVA University · Centre for AI & ML  
B.Tech CSE (AI & ML) · Semester VII · 2026–27  
**AI Agents for Long Horizon Tasks**  
AAFLHT — Agent World · Individual Major Project · Phase-1 SEE  
Sanjeev Kumar · R23EA106 · AIML-B  
Faculty Guide Dr. Shashikala N · Centre Lead Dr. Nimrita Koul  
CAIML_Nimrita_Koul_3_PS_212

*Visual* · Approved REVA cover master and emblem pending. Keep this slide text-only until supplied.

## Slide 2 — Introduction

**A refund increased the balance. Where did the fault enter?**

- Expected 8.50, observed 11.50.
- Trace checkout to the ledger, reproduce the error and propose a repair.
- Keep the original objective across failures and changes.

*Visual* · [Receipt diff](raw_results/heldout/transfer/verified.patch) beside a simple checkout → ledger callout.  
*Cue* · Define the horizon by dependent decisions. The separate receipt run required one model reply.

## Slide 3 — Literature gaps and requirements

- ReAct [1] and Reflexion [2] motivate action and feedback.
- SWE-bench [3] and SWE-agent [4] motivate repository tasks and tool design.
- This study checks whether evidence survives a failed change or interruption.

*Visual* · Three rows pairing stale context with hashes, partial success with private checks, and interruption with a journal.  
*Cue* · State that the ten issues were locally authored.

## Slide 4 — Problem and objectives

**Can a local agent resolve an issue and show why its patch deserves acceptance?**

- Reproduce the original failure and deliver only after independent checks.
- Measure preserved stages and duplicate publications.
- Compare verified repairs, tokens and elapsed time on matched tasks.

*Visual* · [Issue intake](screenshots/08-issue-intake.png), focus on the launch form.  
*Cue* · Tie each measure to O1–O5 in Chapter 1.

## Slide 5 — System design

- Orchestrator schedules planning, execution and independent verification.
- Qwen proposes exact edits inside a fixed scope.
- SQLite retains evidence and recovery information.

*Visual* · [Architecture](diagrams/01-architecture.svg).  
*Cue* · Agent roles are software responsibilities in one individual project.

## Slide 6 — Detailed design

- Explore → reproduce → investigate → repair.
- Validate candidate scope, target, regression and private behavior.
- Recheck file identities before delivery.

*Visual* · [Verification decision](diagrams/04-verification.svg).  
*Cue* · Explain why private values remain on the host and a public pass can be rejected.

## Slide 7 — Implementation progress

- ≈30% academic target · contracts, planner and tools.
- ≈55% · state protection, debugging, memory and recovery.
- ≈70% · repository integration, Docker, API and Agent World.

*Visual* · [Imports](screenshots/09-imports.png), with local commit fc34abd in the caption.  
*Cue* · These are evidence groupings for the university targets. Internal engineering I–III describe separate development stages.

## Slide 8 — Testing and bug fixes

- 192 offline Python + 3 live Ollama tests passed.
- 25 frontend tests passed. Chrome QA recorded eight views.
- Fixed dropped obligations, unintended full-replay reuse and missed tool accounting.

*Visual* · Use the three selection totals from [09](09_TEST_CASES_AND_BUG_LOG.md) and a short before/after row for one defect.  
*Cue* · Counts describe executed checks. Coverage was not measured. The three live tests are separate from repository trials.

## Slide 9 — Results and live demonstration

- Conventional L delivered 4/10. AAFLHT E delivered 3/10.
- E used 6,719 extra tokens and 41.717 extra seconds.
- Show the discount diff, then explain the private rejection on inventory.

*Visual* · [Matched comparison](benchmark_charts/01-comparison.svg). Switch to Studio or label the [recorded fallback](screenshots/10-verified-discount-diff.png).  
*Cue* · Do not count the separate shipping revision as a fourth E success.

## Slide 10 — Phase-1 status and Phase-2 plan

- Integrated prototype and exploratory study available. Manuscript in draft.
- Compare smaller contexts, planning policies and coding models.
- Repeat external tasks and test additional restart and isolation boundaries.

*Visual* · Four proposed blocks from [11](11_PHASE_2_ACADEMIC_PLAN.md), ending with evidence UI and accessibility review.  
*Cue* · The timeline begins after approval.

## Slide 11 — Conclusion

- The system can reject a visible success and recover a published edit.
- Saved stages did not guarantee a better repair.
- Comparative advantage remains unproven.

*Visual* · [Gate counts](benchmark_charts/03-gates.svg).  
*Cue* · Emphasize the small authored sample and need for independent repeats.

## Slide 12 — Thank you

**Thank you · Questions**  
Sanjeev Kumar · R23EA106 · AI Agents for Long Horizon Tasks

*Visual* · Minimal closing master. Keep [presentation mode](screenshots/12-presentation-mode.png) available for questions.

## Optional technical appendix · up to five slides

| Topic | Slide-ready takeaway | Visual |
|---|---|---|
| A1 Contract and state | An executor claim stays untrusted until evidence matches the original goal | [Class diagram](diagrams/08-uml-classes.svg) and state_store.py L723 |
| A2 Selective replanning | Config repeated six stage instances in C. D preserved six and still failed | [Replan flow](diagrams/05-selective-replanning.svg) as the separate shipping example |
| A3 Process recovery | Exit 74 → new PID → one publication → duplicate refused | [Process record](raw_results/live-crash3/result.json) and events 49–61 |
| A4 Trust boundary | Fresh container, read-only tree, private expected values on host | [Docker](diagrams/12-docker-boundaries.svg) |
| A5 Pilot exclusions | Twenty primary observations, eight additional included, two excluded | [Case matrix](benchmark_charts/02-outcomes.svg) for the primary twenty |
