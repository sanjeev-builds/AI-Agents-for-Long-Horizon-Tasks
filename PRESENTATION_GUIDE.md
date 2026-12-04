# Phase I presentation and viva guide

Remediation update (13 November): **CONDITIONAL PASS for the supported revenue
contract**. U01/U02 are resolved: the original task-level source/output requirements
persist independently of the plan and must pass deterministic final verification.
All 81 tests and both demos pass. Describe this as verification of an explicit
caller/application contract, not arbitrary natural-language goal verification.
See [GOAL_CONTRACT_REMEDIATION.md](GOAL_CONTRACT_REMEDIATION.md) and
[RELEASE_READINESS.md](RELEASE_READINESS.md) before presenting.

Project: AI Agents for Long Horizon Tasks (AAFLHT)  
Student: Sanjeev Kumar, R23EA106, REVA University  
Review target: 14 November 2026

## Opening explanation

“An agent can claim it has finished a task even when its output is wrong. This
prototype separates planning, execution, and verification. An execution report is
stored as untrusted. The orchestrator accepts completion only after deterministic
checks pass. It saves evidence and uses failures to retry or replan within a budget.”

The Phase I demonstration is a bounded CSV-to-JSON revenue workflow. It demonstrates
the control architecture for long-horizon tasks; it does not establish performance
on arbitrary long-horizon benchmarks.

## Run the demonstration

Run from the project root with Python 3.11 or later and dependencies installed.
For a fresh environment, install with `python -m pip install -e ".[dev]"`.

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py
```

The default run checks local Ollama and the configured `qwen2.5:7b` model first.
The error message identifies an unavailable server or model. Planning structure
and tool counts can vary between live runs.

For a rehearsal without a running model:

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py --offline
```

Offline mode uses scripted decisions for both scenarios and labels them explicitly.
The orchestrator, tools, state store, policy, and verifier still execute normally.
It provides no evidence of live model planning quality. The second scenario uses
scripted fault injection in both modes.

Each run creates a new directory in `workspace/demo_runs/`. A successful exit
requires completed state, oracle-matching totals, and a matching verified artifact
digest for both scenarios. Recovery must show failed verification followed by
passing verification in exactly two attempts. Failures produce a nonzero exit
status and an artifact directory for inspection.

| Value | Expected |
|---|---:|
| January 2026 | 5000.50 |
| February 2026 | 7499.50 |
| March 2026 | 5750.75 |
| Total revenue | 18250.75 |

Decimal oracle values are displayed as strings to retain exact values; the report
can represent these values as JSON numbers.

## Five-minute walkthrough

1. **Problem and design (45 seconds):** Explain why a success claim cannot
   establish correctness. Show the loop below.
2. **Live success (90 seconds):** Run the default demo. Point out the validated
   plan, verification evidence, report, and artifact hash.
3. **Controlled recovery (60 seconds):** Show the `99999.0` false report being
   rejected, `recorded_status=untrusted`, `retry_subtask`, and the passing second
   attempt. This demonstrates retry; selective replanning has a separate test.
4. **Persistence (45 seconds):** Open the run's `task_state.json` and `events.jsonl`.
   Explain which component controls each step.
5. **Evidence and limitations (60 seconds):** Show test results and Phase II work.

```mermaid
flowchart LR
    G[User goal] --> P[Planner: validated subtasks]
    P --> O[Orchestrator]
    O --> E[Executor: allowlisted tools]
    E --> U[Execution report: untrusted]
    U --> V[Read-only deterministic verifier]
    V --> S[Orchestrator saves evidence and state]
    S --> D{Policy and budget}
    D -->|Next subtask or retry| E
    D -->|Replan incomplete work| P
    D -->|All verified| C[Completed]
    D -->|Cannot continue| B[Blocked or budget exceeded]
```

## Source walkthrough

All component files below are in `src/aaflht/`.

| File | Responsibility | Point to explain |
|---|---|---|
| `schemas.py` | Pydantic contracts | Claims and evidence have separate types. |
| `planner.py` | Plan generation and validation | Malformed plans are rejected; replanning preserves verified work. |
| `executor.py` | Fresh subtask context and bounded actions | Reports results but cannot establish completion. |
| `tools.py` | Validated, allowlisted operations | Paths resolve within the workspace; arbitrary shell execution is unavailable. |
| `verifier.py` | Read-only acceptance checks | Recomputes revenue from pinned source CSVs using Decimal. |
| `state_store.py` | Persistent authoritative state | Evidence gates completion; artifact hashes are rechecked on load. |
| `orchestrator.py` | Coordination and state mutations | Connects planning, execution, verification, and recovery. |
| `policy.py` | Retry, replan, and budgets | Bounds rounds, tool calls, replans, retries, and runtime. |
| `logger.py` | JSONL event history | Explains acceptance, rejection, and retry decisions. |

Role and single-writer rules are application-level boundaries, not OS isolation
against hostile code in the same Python process.

## Validation commands

```powershell
$env:PYTHONPATH='src;.'
python -B -m pytest -p no:cacheprovider -m 'not live_llm'
# Omit the -m expression to include the three live Ollama tests.
```

In the restricted Windows agent environment, default pytest temporary-directory
permissions can prevent fixture setup. The existing audit fixture uses unique
workspace directories without changing assertions:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -m 'not live_llm'
```

See `AUDIT_REMEDIATION.md` and `AUDIT_ROUND_2_REMEDIATION.md` for prior audit
evidence and documented diagnostic-script limitations.

## Viva questions and answer points

**Why use an independent verifier?** A completion claim is not evidence.
Deterministic checks inspect actual files and compare revenue with source data.

**What does independent mean?** Verification uses read-only deterministic code
rather than asking the executor to judge itself. Revenue reference calculation is
separate from the aggregation tool. Both share the runtime and filesystem, so
this is logical independence.

**Retry versus replan?** Retry repeats one failed subtask with verification
feedback. Replanning revises remaining work while preserving verified completed
requirements. The demo shows retry; the integration test
`test_orchestrator_selective_replanning_preserves_verified_subtasks` covers replan.

**How are infinite loops prevented?** Budgets and deterministic policy bound
retries, rounds, tool calls, replans, and elapsed runtime. Terminal states distinguish
completion, blocked work, and budget exhaustion.

**What is remembered?** Requirements, attempts, reports, evidence, artifacts,
counters, and facts persist in JSON. Planner context uses verified facts and trusted
input metadata. Unverified claims do not automatically become trusted facts.

**Why hashes?** They bind artifact records to file bytes and allow later changes
to invalidate verification. A hash alone does not prove semantic correctness.

**What if the source CSV changes?** The verifier pins source paths and digests at
construction and rejects changes detected during verification.

**Why use an LLM if tools do arithmetic?** The LLM selects a plan and actions from
a natural-language goal. Deterministic tools compute precise values and the
verifier checks them. The simple workflow makes control and trust boundaries visible.

**What do tests prove?** They exercise validation, workspace boundaries, evidence
gates, recovery, replanning preservation, budgets, and audited regressions. Live
tests show model integration for this workflow; they do not measure general agent
reliability or benchmark superiority.

**What remains for Phase II?** General output contracts, multi-domain evaluations
and baselines, cross-process locking and durable journaling, crash resume, and
stronger isolation. Deadlines are cooperative and cannot forcibly interrupt every
OS operation. Automatic workspace listing is excluded from agent tool counters.

## Closing statement

“Phase I implements and tests the full control loop on a bounded workflow. A false
success claim cannot complete a requirement without passing verification. Phase II
will extend the contracts and evaluate longer and more varied tasks.”
