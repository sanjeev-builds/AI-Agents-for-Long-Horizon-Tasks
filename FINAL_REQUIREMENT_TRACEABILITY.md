# Final traceability | CAIML_Nimrita_Koul_3_PS_212

Sanjeev Kumar (R23EA106), individual major project. Evidence paths below are relative to artifacts/phase3. LIVE-VERIFIED means the stated bounded behavior occurred on this machine. TESTED includes simulated tests. Neither is a universal reliability claim.

| RIO requirement | Implementation | Test or observed evidence | Assessment and gap |
|---|---|---|---|
| 1. Repository and issue | scripts/repository_task.py, RepositorySpec, build_run | heldout/transfer/issue.json and browser7/launch.png | LIVE-VERIFIED for local snapshots. Remote import deferred |
| 2. Navigate | Repository.ingest, Index.search/read/rank | test_repository.test_index, heldout/transfer/events.jsonl | LIVE-VERIFIED bounded deterministic selection. No interactive search policy |
| 3. Understand dependencies | Index.graph, ast.ImportFrom | test_index, browser7/dependencies.png | LIVE-VERIFIED static local edges. Dynamic resolution absent |
| 4. Reproduce | RepairVerifier.check, diagnosis | ten E baselines in live, test_gate | LIVE-VERIFIED targeted failures. Other failing tests are not separately baselined |
| 5. Multi-step plan | RepairPlanner.create_milestone_plan/refine_milestone | milestone events, test_replay_vs_preserve | LIVE-VERIFIED fixed progressive stages. No unrestricted planning |
| 6. Controlled modification | Proposal, Repository.apply/publish | test_atomic_generation, heldout/transfer/verified.patch, E-invoice proposals | LIVE-VERIFIED exact edits. Multi-file publication tested, multi-file solution unresolved |
| 7. Docker execution | ExecutionSandbox.repository_check | probes1.log, delivery.jsonl | LIVE-VERIFIED local Linux image. Other environments untested |
| 8. Persistent state | MemoryStore, CheckpointManager, resume_task | live-crash3/result.json, heldout/transfer/memory.db | LIVE-VERIFIED persistence and controlled process recovery. No long-term advantage demonstrated |
| 9. Context management | ContextBuilder.repository_context | test_index, heldout repair_attempt | LIVE-VERIFIED 3,289 characters for selected material. Limited window stress |
| 10. Interpret failures | diagnosis, FailureClassifier.classify | E-expiry policy event, E-inventory rejection, probes1.log | Partial. Some repeated proposals and coarse pytest parsing |
| 11. Dynamic revision | ReplanningPolicy.evaluate_adaptive, RepairPlanner.replan | revision/shipping/events.jsonl, recovery2/fault, test_replay_vs_preserve | LIVE-VERIFIED recovery after failed target. Six post-hoc cases still blocked |
| 12. Independent regression | RepairVerifier.evaluate/verify_goal_contract, TaskStateStore.record_goal_verification | test_gate, test_dependency_invalidation, delivery replay | LIVE-VERIFIED on passing cases. Finite oracle, public runner limitations |
| 13. Evaluation | cases.py, run.py, recalculate.py, audit_delivery.py | live, comparison, full-replay, loop | LIVE-VERIFIED custom cases. No SWE-bench score |

## Acceptance gate register

| Gate | Assessment | Evidence or remaining condition |
|---|---|---|
| 1 Existing architecture | TESTED | final-check-offline.log, final-check-live.log, legacy.log |
| 2 Historical evidence | TESTED | baseline manifest and final file comparison, excludes ignored workspaces |
| 3 Traceability | IMPLEMENTED | Both traceability matrices |
| 4 Exploration | LIVE-VERIFIED | Held-out automatic public target |
| 5 Multi-file dependencies | LIVE-VERIFIED | Checkout, ledger, returns and sales in heldout |
| 6 Reproduction | LIVE-VERIFIED | Public assertion with 11.50 versus 8.50 |
| 7 Local model repair | LIVE-VERIFIED | Qwen usage and ledger diff |
| 8 Docker | LIVE-VERIFIED | runtime.log and probes1.log |
| 9 Regression | LIVE-VERIFIED | Fresh pytest runs in delivery replay |
| 10 Private suite integrity | TESTED within scope | Digest, redaction, separate comparison. No hostile-host assurance |
| 11 False success rejection | LIVE-VERIFIED | E-inventory public pass then private rejection |
| 12 Selective replanning | LIVE-VERIFIED | E-config, two replans. Shipping recovery in revision |
| 13 Preserve verified work | LIVE-VERIFIED | Shipping retained three stages. Matched C/D traces |
| 14 Invalidate dependencies | TESTED | test_dependency_invalidation changes service, test and baseline |
| 15 Real crash | LIVE-VERIFIED | live-crash3/result.json, exit 74 with Qwen and Docker. Separate scripted runs |
| 16 Multiple tasks | LIVE-VERIFIED | ten E cases and separate arms |
| 17 Separate evidence | IMPLEMENTED | Scoped mode labels and distinct roots |
| 18 Arithmetic | TESTED | recalculate.py, recomputed.json |
| 19 Backend regression | TESTED | final-check-offline.log and final-check-live.log |
| 20 Frontend | TESTED | freeze-ui.log and freeze-build.log |
| 21 Browser | TESTED | browser7/qa.json, Chrome, eight captures including light and mobile |
| 22 Presentation | TESTED | browser7/faculty.png, classroom projector untested |
| 23 Commands | TESTED within recorded environment | FINAL_DEMONSTRATION_GUIDE.md. Portable rebuild deferred |
| 24 Academic alignment | IMPLEMENTED | Manuscript draft and source map. External review pending |
| 25 Limits | IMPLEMENTED | LIMITATIONS_AND_FUTURE_WORK.md |

This matrix describes measured gates. Full directive completion remains open for broader security, autonomy, UX and research validation.
