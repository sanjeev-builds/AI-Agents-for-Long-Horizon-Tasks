# AAFLHT final pre-review verification

Verified: 13 November 2026, Asia/Calcutta. Review date: 14 November 2026.
Project: `C:\Users\Sanjeev\Desktop\STACK\AAFLHT`.
Evidence directory: `pre-review-20261113_015445-313c6d/`.

## Final release verdict

**READY WITH DOCUMENTED LIMITATIONS**

AAFLHT has passed the final pre-review verification for its supported revenue workflow. No further code changes are recommended before the Phase-I presentation.

This covers the explicit revenue_v1 contract and tested single-process review
environment. It does not establish arbitrary natural-language goal verification,
production durability or general agent reliability.

## 1. Exact automated test results

The complete suite independently reproduced the claimed baseline:

- **81 collected, 81 passed, 0 failed, 0 errors, 0 skipped.**
- Console runtime: **68.45 seconds**; JUnit suite runtime: 68.417 seconds.
- No tests deselected in the full run; all three real-model integrations executed.
- No fixture, setup, teardown or environment failures with the documented fixture.
- Separate goal-contract rerun: **18 collected, 18 passed, 0 failed/errors/skipped**,
  1.46 seconds.

Exact commands from project root, PowerShell:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -v --junitxml 'pre-review-20261113_015445-313c6d/full-suite.xml'
python -B -m pytest -p no:cacheprovider -p fixture_round2 tests/test_goal_contract.py -v --junitxml 'pre-review-20261113_015445-313c6d/goal-regressions.xml'
```

Console output is preserved in full-suite.txt and goal-regressions.txt. Existing
fixture_round2 creates fresh UUID workspaces under audit-round2; it does not mock
live inference or weaken assertions. -B prevents bytecode writes and no:cacheprovider
prevents pytest cache updates. No dependencies/models were installed or downloaded.

| Real-model integration | Result | Individual runtime |
|---|---|---:|
| test_live_ollama_executor_and_verifier_on_sales_csv | PASS | 16.196 s |
| test_live_ollama_end_to_end_orchestrator_sales_workflow | PASS | 35.339 s |
| test_live_ollama_planner_generation | PASS | 12.972 s |

Read-only inspection confirms these test bodies instantiate OllamaClient and make
local model calls without patching them. JUnit records contain no skips or failures.
The executor integration creates an actual report; the orchestrator integration
exercises the final goal contract. The separate live CLI demo also ran the genuine
Ollama client and real workspace tool operations.

Environment independently queried:

| Component | Version |
|---|---|
| OS | Windows 11, 10.0.26300 |
| Python | 3.12.10, 64-bit |
| Pydantic | 2.13.5 |
| httpx | 0.28.1 |
| pytest | 9.1.1 |
| Ollama | 0.40.16, from local /api/version |
| Model | qwen2.5:7b, Q4_K_M, from /api/tags |

Model digest:
`845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`.
Raw metadata is preserved in environment.json and ollama.json.

## 2. U01, U02 and goal-contract correctness

Existing contract tests were rerun unchanged. Additional isolated runs used the
actual Planner, Executor, Orchestrator, StateStore and IndependentVerifier. Only
model decisions were deterministic inputs; tools, persistence, verification and
policy transitions were real. Observational wrapping captured actual persisted writes.

| Independent scenario | Final status | Goal passed | Original contract | Verified progress |
|---|---|---|---|---|
| U01: source-only initial plan | blocked | False | unchanged | preserved |
| U02: replan drops report | blocked | False | unchanged | preserved |
| Corrupt output: empty object | blocked | False | unchanged | preserved |
| Valid report from actual aggregation | completed | True | unchanged | preserved |

U01 created no required report and ended blocked. Every observed persisted write
remained non-completed. U02 failed report verification twice, replanned away the
report obligation and still ended blocked. Its verified subtask_1 remained completed
with attempts=1. Neither failure emitted task_completed. Failed goal evidence persisted.

For each independent case, final contract data matched the task_initialized log.
An attempted output-path replacement in an isolated state snapshot was rejected on
save and state-file bytes remained unchanged. No production state was targeted.

The 18 unchanged regression cases also passed missing/malformed/corrupted-output
checks, wrong source/month checks, Boolean total/duplicate JSON rejection, source
and output mutation after completion, mutation between verification and commit,
frozen-contract and unsupported/absent-contract checks, and correct completion.
These inspect actual contracts, evidence, hashes, state writes and events, rather
than relying only on status strings.

Evidence: independent-regressions.json, goal-regressions.xml, and fresh U01/U02,
corrupt-output and valid-output subdirectories, each retaining state and logs.

## 3. Real live demonstration

Documented command executed unchanged:

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py
```

**PASS, exit code 0; measured process runtime 34.393 seconds.**
Fresh run: `workspace/demo_runs/run_20261113_015642_259262`.
Evidence: demo-live.txt and demo-live-result.json.

Confirmed real local-model planning, real tools including aggregate_csv_by_month,
artifact creation, independent subtask verification, persisted state, matching
artifact SHA-256 and a passing goal_verification_completed event before task_completed.
The success scenario uses actual live inference. Recovery within the runner uses
deliberate scripted fault injection, as documented.

## 4. Incorrect output and recovery

The controlled scenario ran inside both CLI modes and an additional observed
offline rehearsal. Wrapping StateStore._save captured actual stored states without
changing model decisions, verification outcomes or assertions.

Sequence observed:

```text
Incorrect total 99999
  -> execution recorded untrusted
  -> verification false
  -> policy retry_subtask
  -> aggregation writes corrected report
  -> subtask verification true
  -> original goal contract true
  -> completed
```

Exactly two attempts were recorded, with no replan in this controlled scenario.
Every captured state while the incorrect report existed had non-completed overall
status and artifact verified absent/false. A verified artifact appeared only with
the corrected report. See recovery-state-observations.json.

This is scripted decision input executing real tools and verification. It is not
represented as the model spontaneously choosing a repair. Selective replanning is
separately covered by the integration suite and U02 checks.

## 5. Offline demonstration

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py --offline
```

**PASS, exit code 0.** Fresh run:
`workspace/demo_runs/run_20261113_015551_611709`.

The console explicitly labels OFFLINE REHEARSAL with scripted decisions and no live
model inference. Fresh tool operations generate output and rejection/retry events;
the runner does not present a prerecorded trace as a new live execution.

A second fresh offline execution prohibited every httpx.Client.request by raising
if attempted. Both scenarios completed without a request. This proves independence
from Ollama without stopping or changing the user's running service. Evidence:
independent-regressions.txt and offline-http-prohibited/.

## 6. Independent numerical and artifact verification

A separate validator read actual demo CSV bytes and computed month sums directly
with csv.DictReader and Decimal. It did not call the producer's or verifier's revenue
helper. Exact totals and the complete month set matched every generated CLI report.

| Month | Independently computed revenue |
|---|---:|
| January 2026 | 5000.50 |
| February 2026 | 7499.50 |
| March 2026 | 5750.75 |
| Total | **18250.75** |

All four CLI scenarios matched. The older 12500.00 is the four-row integration
fixture's total; the current demo has a fifth March row. No total was assumed before
reading and summing the actual inputs.

Source hashes, contract fingerprints and output hashes were independently recomputed.
Report source identity, every verified tracked artifact, and matching persisted goal
evidence were checked. Fresh StateStore loads retained valid completion.

All four current reports share output SHA-256:
`dcddb1431cbbf91ba7c042790f1e9743223178a52c9202994b4e4d8cdd6a1e97`.
Contract fingerprints differ appropriately because they bind different workspaces.
All complete identities, values and paths are in demo-validation.json.

## 7. State and event-log consistency

| Scenario | Rounds | Agent tool calls | Replans | Events | Checks |
|---|---:|---:|---:|---:|---|
| Live success | 2 | 2 | 0 | 11 | PASS |
| Live runner: scripted recovery | 2 | 2 | 0 | 12 | PASS |
| Offline success | 1 | 1 | 0 | 7 | PASS |
| Offline scripted recovery | 2 | 2 | 0 | 12 | PASS |

Checked contiguous event sequences, consistent task IDs, initial/final contract
identity, passing subtask evidence, verified required output, final goal evidence,
completion-event ordering, and round/tool counts against execution_reported events.
Actual successful aggregation appears in stored ToolCallRecords. Recovery has
false-then-true verification and the explicit retry policy decision.

Tool counts retain their documented agent-selected-invocation meaning. They exclude
infrastructure listings, verification reads, hashes, persistence I/O, preflight and
model tokens. They are not total-resource accounting.

## 8. Source and historical artifact integrity

Before execution, hashed **2,294 readable pre-existing files**. After all tests and
demos: **0 changed, 0 missing**. The protected source/test/config/documentation
inventory contained 46 files, including existing bytecode. All source, tests,
demo_run.py, configuration, documentation, accessible existing task states and
historical artifacts remained unchanged.

Only fresh workspaces/evidence and this newly requested report were created. No
assertions or production files were edited, dependencies installed, bytecode
regenerated or changes pushed. Required project and readiness files are present.
The report was absent at baseline and was created separately.

Demo commands match the presentation and release guides. No unhandled exception
occurred in supported demo paths. No previously resolved critical defect returned
in the suite or independently repeated contract/recovery checks.

Evidence: baseline-manifest.json and integrity-results.json. The integrity inventory
has one explicit coverage limitation: access was denied to these old directories:

- .audit-run-20261112
- .pytest_cache
- workspace/pytest-resume-20261113

They were not modified, cleaned, unlocked or used as test destinations. Their contents
cannot be certified by the hash comparison. This did not cause fixture failures
with the documented UUID-workspace plugin.

## 9. Warnings and known limitations

No functional verification failure or new release blocker was observed. Current
remediation/readiness documents accurately retain these limits:

- Explicit revenue_v1 contracts only; no arbitrary natural-language acceptance.
- Legacy low-level contractless state APIs are compatibility behavior, not evidence
  of goal-level correctness. New Orchestrator runs do not silently use that fallback.
- No crash resume, fsync journal, simultaneous mutation lock or state/log transaction.
- Cooperative deadlines; no preemptive OS cancellation or full resource accounting.
- Later file changes invalidate completion on load, but artifact publication is not
  an OS-level transaction and hashes do not authenticate hostile same-process code.
- Inputs remain writable inside the sandbox; use fresh disposable copies.
- Prompt injection is not solved. Float producer rounding can cause safe rejection
  at unsupported precision, and size limits are not uniform.
- Three historical inaccessible directories are outside the hash inventory.

The historical audit's FAIL is explicitly identified as superseded for U01/U02 by
the bounded contract remediation. No fixes, refactors or unrelated modifications
were made during final verification.
