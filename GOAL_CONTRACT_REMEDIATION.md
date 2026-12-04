# Goal-contract correctness remediation — 13 November 2026

## Verdict

**U01 and U02 are resolved for the explicitly supported `revenue_v1` task contract.**
**Release recommendation: CONDITIONAL PASS for the bounded Phase-I review.**

All 81 tests pass, including the three real Ollama integration tests. Both demo modes
and controlled failure/retry pass. Independent verification of actual demo outputs
confirms numerical values, source identity, contract identity, artifact hashes and
state/log agreement. Code changes stopped after this gate passed.

This is not arbitrary natural-language goal verification. The application/caller
chooses an explicit revenue contract; the LLM controls the plan, not acceptance.
Remaining durability, isolation and broader-domain limitations still apply.

## Checkpoint and change control

Before changing code, saved `goal-contract-20261113_014021/checkpoint.zip` and
`checkpoint-manifest.json` containing the prior source, tests, top-level Python,
Markdown and configuration, with SHA-256 hashes and modification times. No Git
repository exists, so there is no commit-based modified-file baseline. The manifest
is the baseline. Historical generated demo directories were not reused or deleted.
All regression workspaces are new UUID directories; CLI runs use new timestamp paths.
No installs, model downloads, pushes or publication occurred.

## Root causes and before-fix reproductions

The original completion condition was: every requirement in the *current plan*
has passing subtask evidence. The plan itself defined the complete requirement set.

- **U01:** A valid source-only `file_contains` plan omitted the report. Its one
  requirement passed, so the state store and orchestrator accepted completion.
- **U02:** Replanning replaced incomplete requirements while preserving completed
  ones. The model could drop the report obligation, then complete the remaining
  source checks. No independent goal-level obligation survived that replacement.
- **Related case:** All source-checking subtasks could pass while a separate,
  incorrect final report remained unchecked.

These three regressions were written first and run against the checkpoint code.
**All three failed because the old system returned `completed`.** The exact output
is `goal-contract-20261113_014021/before.txt`. The regressions use the real Planner,
Executor, Verifier, StateStore and Orchestrator with deterministic model decisions;
they do not fabricate completion evidence or claim live-model exploitation.

## Contract design

### Trusted request and immutable binding

`RevenueTaskSpec` is a frozen, extra-fields-forbidden application request identifying
the supported version, source path and required output path. The existing
Orchestrator API remains usable: its declared application default is the fixed
`sales.csv → monthly_revenue.json` revenue profile. It is not inferred from goal text,
workspace filenames or model output. The demos explicitly supply that profile.

Callers can configure another supported source/output pair:

```python
from aaflht.schemas import RevenueTaskSpec

orchestrator = Orchestrator(
    # Existing planner/executor/verifier/store/registry/logger arguments...
    acceptance=RevenueTaskSpec(
        source_csv="sales.csv",
        output_json="monthly_revenue.json",
    ),
)
```

Before planning or execution, the verifier binds this request to its resolved
workspace, canonical source/output paths and pinned pre-execution source SHA-256.
That produces a frozen `RevenueTaskContract`, persisted by `initialize_task`.
Input and output must resolve to distinct workspace files. A SHA-256 fingerprint
identifies the entire bound contract, including version, workspace and source hash.

The Planner does not produce this type. Its TaskPlan schema has no authority to
replace it. Trusted contract metadata is supplied to planning and execution through
existing verified context. Replans can replace subtasks but cannot update the
persisted contract. The store compares it with the original on every save and
rejects replacement. Snapshot changes cannot alter the authoritative contract.

### Fixed revenue_v1 obligations

Completion requires all of the following:

1. The original required output file exists at the bound workspace path.
2. The pinned source still exists and has its original digest.
3. Output is an unambiguous JSON object. Duplicate JSON keys and nonfinite constants
   are rejected.
4. Required fields are present: `source_csv`, `total_revenue`, `monthly_breakdown`.
5. Report source identity resolves to the exact contracted source, independently of
   other CSVs or model assertions.
6. Total, exact month set and each month's value match the verifier's independent
   CSV/Decimal calculation. Boolean, string and null numeric substitutes fail.
7. Evidence records the contract fingerprint, source digest and the digest of the
   output bytes actually parsed. Source/output stability is checked during verification.
8. The store checks those digests again at completion commit and records the output
   as verified even if the executor omitted it from its artifact self-report.
9. Every current subtask is independently verified as before.

The contract does not verify optional metadata such as row_count or demand proof
that the file was newly produced in this invocation. A pre-existing report may pass
only if it satisfies the complete original contract and current pinned input.

### Completion gate and persisted invariants

For contracted tasks, `apply_plan` and `record_verification_outcome` no longer mark
the task completed just because all subtasks pass. They preserve per-subtask evidence
and completion, leaving overall completion to the goal gate.

When all subtasks are completed, the Orchestrator independently evaluates the bound
contract. This covers normal subtask completion and replans that contain only
previously completed work. `record_goal_verification` is the completion commit.

Passing evidence is persisted separately as `goal_verification`. TaskState's model
invariant rejects contracted completion without matching passing goal evidence,
source identity and verified output digest. State loading rechecks the source and
required output using the contract's explicit workspace root. Mutation/removal
invalidates passing goal evidence and completed status. Failed goal evidence is
retained for diagnosis rather than discarded because its output is absent.

A failed final contract produces overall `blocked` plus a
`goal_verification_completed` failure event and a terminal `task_blocked` event.
Already verified requirements remain completed. There is no false intermediate
persisted `completed` status and no task_completed event for the omitted-output cases.
This change deliberately does not add a new automatic recovery/resume mechanism for
an entirely omitted obligation; it fails safely while preserving verified work.

### Missing, unsupported and legacy contracts

- `acceptance=None` explicitly refuses execution and persists a classified blocked
  result; no model-selected fallback contract is created.
- Unknown contract kinds/extra parameters are rejected by request validation.
- A missing/unpinned source is recorded as an unsatisfied binding and blocks before
  model execution; it cannot later be promoted by the model.
- Goal text is descriptive input to planning, not an acceptance parser. Applications
  must select the appropriate supported contract and configure different filenames
  explicitly. A custom-pair test proves final contract verification with two sources.
- Direct low-level StateStore callers and historical states without contracts retain
  legacy plan-only behavior for compatibility with existing APIs/tests. Their
  `acceptance_contract=None` is not evidence of goal verification. The Orchestrator
  never falls back to this mode for a new application run.

## Files changed

| File | Change |
|---|---|
| src/aaflht/schemas.py | Frozen spec/bound contract, goal evidence and contracted-completion invariants. |
| src/aaflht/verifier.py | Trusted binding and deterministic final contract verification over pinned source and actual output bytes. |
| src/aaflht/state_store.py | Persist immutable contract at initialization, prevent subtask-only completion, commit goal evidence and recheck contracted artifact/source integrity. |
| src/aaflht/orchestrator.py | Declared supported application profile, explicit unsupported handling and final contract gate with audit events. |
| demo_run.py | Explicit revenue request, passing goal-evidence requirement and visible contract result. |
| tests/test_goal_contract.py | 18 contract regression and boundary cases. |

Existing test bodies/assertions were preserved. README, presentation and release
readiness documentation now distinguish the current bounded release from the
historical failed audit. No agent framework, new domain, UI, dependency or unrelated
refactor was introduced.

## Tests and evidence

All transcripts below are in `goal-contract-20261113_014021/`.

| Validation | Result | Evidence |
|---|---|---|
| Initial regressions against old code | 3 failed: U01, U02, wrong final output | before.txt |
| Focused final contract suite | 18 passed; 1.35 s | focused-final.txt |
| Full offline suite | 78 passed, 3 deselected; 3.94 s | offline-final.txt |
| Full suite including all real Ollama tests | **81 collected, 81 passed, 0 failed/skipped; 64.27 s** | full-final.txt |
| Offline demo and controlled recovery | Exit 0; both goals pass | demo-offline.txt |
| Live demo and controlled recovery | Exit 0; both goals pass | demo-live.txt |
| Offline with all HTTP prohibited | Pass | offline-http-check.json / .txt |
| Independent numerical/hash/state/log validation | 4 scenarios pass | independent-validation.json / .txt |

The expanded focused tests cover valid completion/persistence, contract fingerprint,
missing or malformed output, wrong source identity, changed source, wrong months,
null identity, Boolean totals, duplicate JSON keys, mutation after completion,
mutation between verification and commit, missing/unsupported requests, immutable
save rejection, and explicit custom paths. U02 also asserts preserved completed
work/attempt count and an unchanged contract across replanning. Negative cases check
that no completed state is saved or completion event emitted.

Exact commands from project root, PowerShell:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 tests/test_goal_contract.py -v
python -B -m pytest -p no:cacheprovider -p fixture_round2 -m 'not live_llm' -v
python -B -m pytest -p no:cacheprovider -p fixture_round2 -v

$env:PYTHONPATH='src;.'
python -B demo_run.py --offline
python -B demo_run.py
```

The existing fixture avoids restricted Windows temporary-directory permissions;
it does not mock live inference or weaken assertions. Environment remains Python
3.12.10, Pydantic 2.13.5, httpx 0.28.1 and pytest 9.1.1 with the existing local
qwen2.5:7b model. Source/tests also pass AST syntax parsing without bytecode writes.

## Independent end-to-end results

Live run: `workspace/demo_runs/run_20261113_014708_179108`.
Offline run: `workspace/demo_runs/run_20261113_014547_011059`.

Both use the five-row demo fixture: January **5000.50**, February **7499.50**,
March **5750.75**, total **18250.75**. The four-row integration fixture remains
**12500.00** with no March row.

An independent validation script parses actual CSVs with Decimal, verifies every
month/total and report source, recomputes source/output/contract hashes, and compares
persisted state with the initial contract and final events. It also checks event
sequence/task IDs, execution round/tool counts, recovery false→true ordering and
exactly two recovery attempts. All four CLI scenarios passed.

Recovery remains honestly scripted in both modes; the successful live scenario uses
real Ollama planning and execution. Offline is explicitly labeled and also passed
with HTTP requests prohibited. A successful task now ends with a passing
goal_verification_completed event followed by task_completed.

## Remaining limitations and extension path

The supported contract fixes acceptance authority, not every earlier audit finding.
No general natural-language verifier, multi-domain contract registry, crash resume,
fsync journal, cross-process mutation lock, state/log transaction, preemptive runtime
cancellation or complete resource accounting was added. Role/default arguments and
hashes are application integrity controls, not authentication against hostile
same-process code or a user directly rewriting the state file.

Files can still change after the final digest check; loads detect later changes,
but this is not an OS-level transactional publication guarantee. Inputs remain
writable inside the sandbox: use disposable copies. Prompt-injection concerns,
float producer rounding, size limits and malformed-envelope API classification from
the earlier audit remain. Exact comparison may safely reject unsupported precision.
Ordinary subtask verification retains its prior conservative multi-source behavior;
the final contract itself resolves its source explicitly.

Phase II should generalize the explicit versioned request/binding/verifier pattern
to new domains, retaining immutable acceptance authority and contract-bound evidence.
Add transactional durability and resumable idempotent operations separately, then
evaluate longer horizons and comparative baselines. Model-generated acceptance must
not silently replace caller-approved obligations.

**Final recommendation:** the explicitly configured revenue workflow is ready for
the Phase-I review with these documented limitations. U01/U02 no longer complete
without the original required report. The complete requested validation gate passed;
no further code changes were made afterward.
