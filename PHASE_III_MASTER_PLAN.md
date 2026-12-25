# Phase III engineering plan

The unit of evaluation is an issue on an immutable multi-file Python snapshot. A candidate requires a reproducible failure, authorized changes, public regression and private acceptance. The existing orchestrator owns state transitions.

| Stage | Gate | Failure response |
|---|---|---|
| 0 | Archive dirty sources, inspect code, run fresh baseline | Preserve logs and scope discrepancies |
| A | Bounded import, AST search and context tests | Reject escapes and over-budget trees |
| B | Restricted, pinned Docker execution | Block missing runtime or image |
| C–D | Progressive repair and independent final gate | Preserve baseline, replan only repair or block |
| E | Terminate process and reload journal | Recheck untrusted candidates |
| F | Versioned cases, matched trials, independent aggregation | Report actual sample and missing conditions |
| G–H | Inspect genuine events and demonstrate results | Label historical data and gaps |
| I | Attack boundaries, rerun suites, check browser | Retain failures |
| J | Traceability, methodology, manuscript and viva | Freeze only supported claims |

P0 precedes visual work. Remote import and SWE-bench are deferred. No paid services or shared benchmark experience.
