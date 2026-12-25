# Agent World 3.0 review

The desktop captures use a 1440 × 900 Chrome viewport and include the entire page. The phone captures use a 390 × 900 viewport. The browser read the local FastAPI service through the existing Vite proxy.

## Reviewing the evidence

- [Command Centre](01-command.png) and [the laboratory](02-world.png) show a recorded controlled-failure scenario. The orange action opens the world. Ctrl+K or Cmd+K searches pages and runs.
- [Verification at event 17](03-verification.png) shows the numerical mismatch in the second task. Open Inspect to see the evidence known at that position. Run snapshot is separate and can include later evidence. During follow mode the lab shows the latest event, so a fast burst can supersede an animation. Replay or step through the stream to see individual transfers.
- [Plan revisions](04-plan.png) matches the retained first task and revised second task in run `run_20261224_130137_ca797fd6`. When only IDs are recorded, the graph cannot recover every intermediate title or dependency. The current plan and recorded revision membership are kept separate.
- [Memory](05-memory.png) uses recorded requirement IDs and matching artifact hashes. [Recovery](06-recovery.png) places checkpoint snapshots on the timeline by their recorded creation times. The API exposes save-time counters and state digests. It lacks a preflight resume decision, proof of a fresh integrity check and remaining per-run budget limits. Backend checks still govern resume.
- [Phase II ablation](07-research.png) is separate from the historical live evaluation. The existing GET `/api/v1/benchmarks/phase2` response has no dedicated post-fix dataset. [Post-fix evaluation](08-post-fix.png) was loaded in Research Lab → Post-fix live by choosing `artifacts/phase2-adversarial-audit-20261224/live_validation_post_fix.json`. The browser checks the exact file against SHA-256 `57ce14a7e2c5f5b487fef0a506a4b7b2b9055100aefbc293aef526831bd94a3b` and reads it in memory. Leaving Research Lab clears that import. No data was added to the API or combined with historical results. Docker runtime validation remains incomplete.
- [Run History](09-history.png), [Settings](10-settings.png), [light theme](11-light.png), [mobile laboratory](12-mobile-world.png), [mobile graph](13-mobile-plan.png) and [mobile workflow creation](14-mobile-workflow.png) show the rest of the workspace.

## Validation

From `frontend`, `npm test` passed 16 tests across four suites. `npm run build` passed. TypeScript also passed with unused local and parameter checks enabled.

Chrome checks covered all nine destinations, the command palette, fullscreen, stepping and playback, evidence filtering, the plan comparison, checkpoint selection, disabled resume on a completed run, CSV download, separate historical 2/3 and imported 4/4 results, artifact preview, light mode and reduced motion. No horizontal document overflow was observed at 390 px.

A browser-only stream check used recorded events and simulated running metadata. Pausing at event 5 held the inspector there while events 6–9 arrived. Follow live advanced to event 9. The test made no API writes. These checks did not launch a new model job, submit a human decision, cancel or resume a workflow, run Docker or recertify the Python backend.
