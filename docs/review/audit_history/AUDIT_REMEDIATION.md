# Audit remediation evidence — 12 November 2026

Scope: smallest corrections to Astra audit baseline. Existing test bodies/assertions were not changed. New tests are in tests/test_audit_regressions.py. Test workspaces are UUID directories under audit-diagnostics-20261112; existing task artifacts were not reused or overwritten. No packages/models installed.

## Implemented

- F1/F5: missing or ambiguous source fails numerical verification; report-controlled source_csv no longer selects an oracle. Verifier pins CSV paths/hashes at construction and rejects changed inputs. Reference calculation uses independent csv/Decimal/date logic, not the producer function. Revenue-bearing JSON receives semantic checks even when the model chose only json_valid.
- F2 (partial): Executor refuses the next agent-selected tool call beyond remaining budget and preserves the calls already made. Orchestrator records budget_exceeded instead of verifying/completing. Deadline checks surround execution and precede verification commit; Ollama request timeout is bounded by remaining time.
- F4: legacy facts remains an untrusted observation record for compatibility; planner/executor/policy consume verified_facts. No Executor-discovered fact is automatically promoted. Trusted CSV headers are read separately and supplied to initial/replanning context.
- F3 (overwrite protection): initialize_task rejects existing paths and preserves original bytes. It does not implement resume.
- F6: only paths explicitly checked by passing evidence are marked verified; unrelated reported artifacts stay unverified.
- F8: model/plan/schema/tool/I/O errors reaching the orchestration boundary produce persisted blocked state and task_failed event where storage remains writable.

## Before/after evidence

Commands use python -B -m pytest -p no:cacheprovider -p audit_fixture. This audit fixture avoids the Windows pytest directory-permission issue; it does not mock the LLM.

- audit-regressions-before.txt: four failed (missing source, fabricated source, source mutation, overwrite). audit-regressions-after.txt: four passed.
- audit-secondary-before.txt: three failed (tool-limit API absent, poisoned planner context, unchecked artifact). Important: the tool test initially fails at the absent API; the original behavioural reproduction is Astra's LIMIT=1 ACTUAL=2 STATUS=completed diagnostic. The new integration test asserts one call and budget_exceeded.
- audit-tertiary-before.txt: two failed (json_valid bypass, unclassified malformed-model error).
- audit-metadata-before.txt: missing trusted-metadata API reproduced; first live failure provides behavioural evidence of repeated fabricated headers.
- audit-policy-before.txt: unverified requires_replan controlled policy, regression failed.
- audit-fixes-full-1.txt: 36 passed, 1 failed in 163.25s. Live orchestration exhausted replans on invented date,sales headers. Retained, not hidden.
- audit-fixes-full-final.txt: 41 passed in 57.51s including all three live tests, after trusted input metadata correction.
- audit-fixes-confirmation.txt: authoritative final run after policy and deadline regressions; see terminal summary.

## Explicit Phase II deferrals, highest severity first

1. HIGH — F7/general task contract: a plan can omit goal obligations or produce an unrelated valid object. Revenue-bearing objects are guarded, but arbitrary natural-language goal coverage is not proven. Needs explicit caller-approved immutable output contracts, not heuristic interpretation of goal text.
2. HIGH — F2 strict runtime cancellation: current synchronous operations are not forcibly cancelled. HTTP timeout is per I/O phase, not an absolute process-kill deadline; filesystem tools may run beyond deadline before control returns. Requires isolated cancellable workers and transactional artifact publication. Do not claim hard wall-clock bounds.
3. HIGH — F3 crash resume: overwrite is prevented, but separate-process resume/reconciliation remains absent. Needs durable in-flight records and idempotent side effects.
4. HIGH — stale artifacts/goal-level completion: checked-path tracking does not bind every artifact to its digest or revalidate earlier completed outputs after later mutations. Also no concurrent-writer exclusion or exclusive-create race protection.
5. MEDIUM — F10 accounting: total_tool_calls retains original agent-selected invocation semantics to preserve existing assertions. Automatic workspace listing is still uncounted; no hard bound on all infrastructure operations or LLM token usage is claimed.
6. MEDIUM — F9 durability: atomic JSON replacement is not a state/log transaction or fsync-backed power-loss guarantee. No journal/schema migration or corruption recovery added.
7. MEDIUM — tool data semantics: producer float rounding, date validation, finite-value checks and verifier custom-column support need a shared domain contract with separate implementations. Independent oracle now fails closed on unsupported headers; custom-column verification remains limited.
8. MEDIUM — security boundary: caller_role remains an architectural convention. Source pinning detects mutation but does not prevent writes to input files; protect immutable inputs before running with valuable user data. Symlink race resistance and OS isolation remain unproven.
9. Research: benchmarks, ablations, token metrics, long dependency graphs and production readiness remain unverified.

These deferrals mean this is a tested remediation increment, not closure of every audit finding. No strict runtime or recovery claim should appear in the presentation.
