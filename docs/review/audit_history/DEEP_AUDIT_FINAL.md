# AAFLHT deep system audit — 13 November 2026

Historical audit record: the FAIL below describes the checkpoint before goal-contract
remediation. U01/U02 are now resolved for the explicit revenue contract, with 81/81
tests and both demos passing. Current verdict is CONDITIONAL PASS for Phase I; see
[GOAL_CONTRACT_REMEDIATION.md](../../../GOAL_CONTRACT_REMEDIATION.md). Original audit evidence
and findings below are retained for traceability.

## Executive verdict

**FAIL: a critical false-completion path remains in the core orchestrator.**

The supported live and offline demos work, and the hardening changes pass regression
tests. However, a structurally valid initial plan can check only source contents,
omit the requested revenue report, and receive `completed`. A replan can also drop
the output obligation after failed attempts and complete without the report. Both
were reproduced through the real component stack with deterministic model responses.
No live-model exploitation of this bypass is claimed.

The demo's separate `_validate_demo` rejects missing/incorrect reports. A supervised
demonstration is feasible, but the core release fails the requested reliability gate.
The audit request explicitly deferred immutable goal-level contracts to Phase II.
I have not implemented that architectural change or substituted unreliable goal-text
heuristics. These unresolved P0 findings prevent release approval. Earlier Round 2
PASS claims do not override this new evidence.

## Scope, preservation and environment

Read all eleven package modules, all existing test modules, demo runner, project
configuration, README, presentation guide, earlier remediation reports and Round 2
audit/diagnostics. DEMO_GUIDE.md is absent; PRESENTATION_GUIDE.md is its equivalent.
No project AGENTS.md was found. One historical pytest workspace denies enumeration
and was left untouched. Historical generated files were inspected selectively.

No Git repository exists here, so pre-existing modifications relative to a commit
cannot be identified. All initial files were treated as user work. Before changing
source, saved a recoverable source/test/top-level-document ZIP and SHA-256, size,
mtime manifest in `deep-audit-20261113_012145/checkpoint.zip` and
`checkpoint-manifest.json`. The archive excludes historical generated workspaces.
Tests used new UUID directories; demos used new timestamp directories. No packages
or models installed, no push/publication, no deletion of historical artifacts.
There was no exhaustive initial hash inventory of generated artifacts; preservation
is supported by isolated new destinations rather than a full historical hash audit.

Tested Windows environment: Python 3.12.10, Pydantic 2.13.5, httpx 0.28.1, pytest
9.1.1. Ollama reports 0.40.16; qwen2.5:7b Q4_K_M model digest:
`845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`.
Server/model metadata are retained in the evidence directory. Dependencies specify
minimum versions, not a reproducible lockfile.

## Architecture and execution flow

| Component | Actual responsibility and boundary |
|---|---|
| schemas | Pydantic contracts enforce consistent evidence/status, not semantic goal coverage or evidence authenticity. |
| llm_client | Local HTTP structured generation, JSON/schema validation, remaining-time timeout. Some malformed envelope shapes leak AttributeError at direct API level. |
| planner | Stateless model client; unique IDs, safe lexical paths, rule parameters and one content check across the plan. No goal coverage or dependency-graph contract. |
| tools | Seven allowlisted operations, resolved workspace paths, no shell/generated-code execution. Writes allow replacement inside the workspace. |
| executor | Fresh subtask context, bounded steps and selected tool invocations. No state-store/verifier reference; success remains a claim. |
| verifier | Creates deterministic evidence; pins CSV paths/hashes; separate CSV/Decimal/date reference calculation. Verifies selected criteria, not immutable goal obligations. |
| state_store | Authoritative JSON requirements, attempts, facts, artifacts, evidence and counters. Role strings/defaults are application conventions, not security capabilities. |
| policy | Deterministic retry/replan/abort using status, attempts, verified facts and configured limits. |
| orchestrator | Coordinates initialization, metadata, planning, execution, evidence commits and recovery; catches Exception after successful initialization when storage/logging remain usable. |
| logger | Sequenced append-only JSONL, separate from JSON state writes; no cross-file transaction or concurrent-writer coordination. |
| demo | Fresh fixture, real live success scenario, scripted failure/retry, separate report/oracle/hash checks; explicitly labeled offline decisions. |

Real flow: initialize → trusted metadata → plan/validate/apply → budget check →
fresh executor → store untrusted report/counters → independent verifier → store
evidence/digests → snapshot → completion or policy/retry/replan.

The orchestrator owns state transitions; only passing evidence permits completed
requirements. Arbitrary same-process Python can construct evidence or use default
role arguments, so this is logical isolation, not protection against hostile code.
No circular imports were found. Main coupling risks: inferred artifact roots,
content-driven revenue heuristics, duplicated input assumptions, broad exception
handling and absence of a task-contract interface. No unrelated refactor was made.

Verified facts are separated from legacy untrusted facts. Executor discoveries are
not automatically promoted for later planning. Local executor accumulated facts
still mix model observations with trusted starting context. Verification feedback
can contain untrusted text. Policy embeds raw blocker text in its reason, which
reaches the replanner trigger even though the separate blocker field is quarantined.
The earlier regression uses a clean trigger and misses this indirect route. No
successful live prompt-injection persuasion is claimed.

## Baseline and test evidence

Commands from project root, PowerShell:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -v
python -B -m pytest -p no:cacheprovider -p fixture_round2 -m 'not live_llm' -v
```

The existing fixture creates unique workspace directories without mocking live
tests or weakening assertions. Earlier direct pytest invocation in this restricted
environment encountered WinError 5 in tmp_path setup/cleanup; this audit consistently
used the documented fixture. It is an environment workaround, not an application fix.

All evidence filenames below are under `deep-audit-20261113_012145/`.

| Run | Result | Evidence |
|---|---|---|
| Unchanged complete baseline | 53 collected, 53 passed, no failures/skips; 59.13 s; 3 live | baseline-full.txt |
| First new regressions before fixes | 4 failed | focused-before.txt |
| Demo overwrite before fix | 1 failed | demo-overwrite-before.txt |
| First corrections plus old audit regressions | 27 passed | focused-after.txt |
| Intermediate full suite | 58 passed; 54.43 s; 3 live | final-full.txt |
| Secondary regressions before fixes | 5 failed, 5 passed | secondary-before.txt |
| Final offline | 60 passed, 3 deselected; 2.61 s | final-offline-2.txt |
| Final complete | 63 collected, 63 passed, 0 failed/skipped; 60.70 s; all 3 live | final-full-2.txt |

Ten regression cases were added in tests/test_deep_audit.py; each failed before its
correction. Existing assertions were preserved. All source/test Python parses via
AST without writing bytecode; this is syntax validation, not type/security analysis.
No new formatter or analyzer installed.

Some store tests intentionally synthesize evidence without physical files: they
test consistency, not real correctness. Live planner tests check schema/content-check
presence, not goal coverage. Some integration assertions use the producer helper
as oracle with hardcoded expected values; this audit separately recomputes Decimal
results from actual CSVs. Larger test count does not prove higher general reliability.
Repeated full runs and demos establish fixture repeatability, not statistical model
stability or arbitrary-domain performance.

Old diagnostics.py was not rerun in place because it overwrites historical results.
Its hardcoded False and contradictory verified-facts expectations mean its summary
count is unsuitable as a release gate. New probes preserve actual observations.

## Defects reproduced and minimal fixes

| ID | Priority | Before | After / regression proof |
|---|---|---|---|
| D01 | P0 | One-cent tolerance accepted 10.01 for source 10.00. | Revenue requires finite numeric exact Decimal equality for totals and months. Generic field comparison remains compatible. |
| D02 | P0 | With two pinned inputs, output metadata selected the wrong source and passed. | Multiple sources require explicit caller override; tests cover ambiguity, mismatched override and valid override. |
| D03 | P1 | Reusing a state path and task ID classified initialization rejection as failure of the old task, changing its state/log. | Reject existing state outside failure classification; classify only after this invocation initialized. Byte-preservation and no-log regression passes. |
| D04 | P0 | Stale existence checks followed by replace could overwrite a concurrent initializer. Earlier race test serialized saves and missed that window. | Exclusive hard-link publication of fully written staging bytes. Conflict raises StateStoreError; unsupported filesystems fail closed. Deterministic stale-observation test and five real two-process trials pass. |
| D05 | P0 | Calling run_live_demo on an existing directory overwrote sales.csv before state conflict detection. | Reserve run directory with exist_ok=False before seeding; sentinel test passes. |
| D06 | P1 | Producer accepted invalid calendar dates and nonfinite amounts. | Validate dates and finite amounts before aggregation; new regressions pass. |
| D07 | P0 | Duplicate revenue headers made producer and verifier both discard the first column and accept the last column's sum. | Both independent input readers reject duplicate headers; producer and verifier regressions pass. |
| D08 | P1 | Checked output omitted from executor artifact list escaped hash tracking and remained completed after corruption. | Register physically resolved checked files independently of the self-report; mutation regression passes. Source files checked by evidence are tracked too. |

Changed runtime files: demo_run.py, orchestrator.py, state_store.py, tools.py,
verifier.py. No public API removals. Exact revenue comparison intentionally rejects
precision/rounding discrepancies; producer still uses float and per-row rounding,
which can safely reject unsupported inputs. No currency rounding policy was invented.

## Unresolved findings

| ID | Priority | Finding and evidence |
|---|---|---|
| U01 | P0 | Initial source-only file_contains plan reports completed without monthly_revenue.json. adversarial.json: initial goal omission. |
| U02 | P0 | After two report failures, replan drops report obligation and completes without output. adversarial.json: replan drops output obligation. |
| U03 | P1 | Store searches parent/workspace/ws for artifact paths instead of explicit workspace binding; ambiguous decoys possible. Digest is sampled after verification, not bound to bytes in evidence. Static finding; concurrent swap not exploited. |
| U04 | P1 | Reload-before-save avoids sequential stale instances, but simultaneous read/modify/write still lacks lock/CAS. Exclusive initialization is not general writer exclusion. |
| U05 | P1 | Raw blocker text indirectly enters replanner through policy reason. Static data-flow finding; direct quarantine regression does not cover it. |
| U06 | P2 | Malformed list envelopes and non-dict messages leak AttributeError from direct Ollama API; orchestrator catches and blocks. Reproduced. |
| U07 | P2 | Tools can overwrite source files inside workspace; pinned hashes detect later semantic use but cannot prevent data loss. Use disposable copied inputs. |
| U08 | P2 | Only read_text_file has a 1 MiB cap. CSV/verifier/listing operations lack uniform size/work limits. Report row_count/extra metadata are not generally verified. |
| U09 | P2 | No dependency graph; contradictory/repeated semantic subtasks may pass shape validation. Colon diagnostic syntax also conflicts with lexical planner path validation. |
| U10 | P3 | Crash resume, durable journaling, transactional state/log writes, full accounting, hard cancellation and comparative evaluation remain absent. |

U01/U02 are not silently waived as noncritical Phase II work. Their proper remedy
requires the contract implementation explicitly excluded from this audit's scope.
No claim is made that all reproducible P0 defects were fixed; approval is withheld
instead of adding a brittle heuristic or redesigning completion before the review.

## Security, persistence and budgets

probes.py records 34 cases: empty/missing/incorrect JSON, types, missing/extra months,
nonfinite output, malformed JSON, fabricated/mutated inputs, wrong extension, aliases,
unsupported headers/dates, malformed envelopes, both goal omissions and eight unsafe
path forms. Real symlink escape was rejected without changing an isolated outside
sentinel. Absolute/UNC/drive/alternate-stream/null/home/traversal writes were rejected.
No destructive test targeted project/user files. OS-level symlink replacement races
were not tested; resolved paths do not provide a race-free filesystem capability.
extra-findings.json preserves invalid-producer and missing-tracking behavior before
the secondary corrections. Regression tests are the after-fix authority.

Selected tool invocations are capped before the next call and normal tool errors
are counted. Existing tests cover zero/one-call boundaries, maximum rounds, retries,
selective replanning, expired deadline and request timeout bounds. Exactly-at-limit
completion within a subtask is permitted; another subtask is conservatively blocked
after total call capacity is used. Replanning resets replaced subtask attempts but
global round/replan limits still bound the run. Unexpected exceptions can interrupt
local reporting and lose accounting of already executed calls.

Infrastructure listings, verification, hashing, state/log I/O, preflight and tokens
are excluded from tool counts. Deadlines are cooperative between operations, with
HTTP timeout bounded by remaining time; no preemptive syscall/process cancellation.
Do not claim hard runtime or total-resource bounds.

State saves stage and replace JSON; initialization now exclusively publishes a
fully written file on tested NTFS. No fsync durability, cross-process mutation lock,
write-ahead journal, resume or state/log transaction. Corrupt state raises validation
error, never silently resets. Same task ID in different files is not globally banned.
Digest invalidation returns a downgraded loaded snapshot but does not immediately
persist/log it. Later writes save it. Storage/log failures can escape error
classification; KeyboardInterrupt remains unswallowed. Application role strings
and mark_failed are not security capability controls.

## Real demonstrations and numerical evidence

Four-row integration fixture: January 5000.50, February 7499.50, total **12500.00**.
Current demo includes March 5750.75: correct total **18250.75**. The differing totals
reflect different fixtures, not a discrepancy to hide.

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py
python -B demo_run.py --offline
```

Both commands succeeded before and after secondary hardening; final transcripts:
demo-live-final.txt and demo-offline-final.txt. Live success uses genuine local model
planning/execution and actual file tools. Recovery is scripted in both modes: wrong
99999 → verification false/untrusted → retry → aggregation → verification true,
exactly two attempts. Offline labels scripted decisions. An additional rehearsal
with HTTP requests patched to raise proves no Ollama dependency.

Independent validation recomputes every demo month/total with Decimal, actual report
hashes, event sequence, task IDs, persisted status, invocation/round counters and
recovery ordering. independent-validation.json retains the first final-stage checks;
final-validation.json covers the last code revision. Five separate-process
initialization competitions each returned one winner. These are sampled races,
not proof against all schedules or power-loss modes.

## Release recommendation and subjective estimates

**FAIL for the requested core reliability release.** A supervised bounded demo is
operational with copied disposable inputs and the independent final report check.
Do not announce an unqualified release PASS or claim arbitrary long-horizon safety.
Retain the checkpoint and hardened code; no speculative redesign was performed.

Subjective estimates, not grades or measured results: core component implementation
**75%**; bounded Phase-I presentation preparation **85%**, with formal approval blocked;
full project **45%**, assuming durable resume, multiple domains, longer horizons and
comparative evaluation are required. These have no objective denominator; findings
and validation gates take precedence over percentages.
