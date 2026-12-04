# Phase-I readiness - 14 November 2026

**CONDITIONAL PASS for the explicitly supported revenue workflow.**
U01/U02 are resolved by an immutable contract independent of model plans/replans.
See [GOAL_CONTRACT_REMEDIATION.md](GOAL_CONTRACT_REMEDIATION.md) for evidence.
No arbitrary natural-language acceptance or production durability is claimed.

## Environment and exact commands

Tested: Windows, Python 3.12.10, Pydantic 2.13.5, httpx 0.28.1, pytest 9.1.1,
existing Ollama 0.40.16 and qwen2.5:7b Q4_K_M. Project requires Python 3.11+.
No dependency/model installation occurred during remediation.

```powershell
Set-Location 'C:/Users/Sanjeev/Desktop/STACK/AAFLHT'
$env:PYTHONPATH='src;.'
python -B demo_run.py
# Check $LASTEXITCODE immediately: 0 means both scenarios passed.
```

The runner checks Ollama/model availability, then performs real live planning and
execution for success, followed by scripted incorrect-output/retry recovery.

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py --offline
```

Offline labels scripted decisions and requires no Ollama. Real tools, verification,
immutable-contract checks, state and logs still execute. Do not present it as live inference.

## Expected results

Both scenarios print `Demo validation: PASS`, `Goal contract: PASS` and `COMPLETED`.
Five demo rows produce January 5000.50, February 7499.50, March 5750.75,
total **18250.75**. The four-row integration fixture instead totals **12500.00**.

Recovery shows wrong 99999 rejected, untrusted status, retry_subtask, then passing
subtask verification on attempt 2. Final goal_verification_completed must pass before
task_completed. Persisted acceptance_contract must match the initial log entry;
goal_verification binds its fingerprint, original source digest and verified output.

Each CLI run creates a fresh directory under workspace/demo_runs. Existing callable
run directories are refused before seeding. Inspect the printed path's state,
events, source and output. Do not reuse historical directories.

## Verified validation gate

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 tests/test_goal_contract.py -v
python -B -m pytest -p no:cacheprovider -p fixture_round2 -m 'not live_llm' -v
python -B -m pytest -p no:cacheprovider -p fixture_round2 -v
```

Focused: **18 passed**. Offline: **78 passed, 3 deselected, 3.94 seconds**.
Complete: **81 passed, 0 failed/skipped, 64.27 seconds**, including all 3 live tests.
Existing fixture avoids restricted Windows tmp_path permissions without mocking live
inference or altering assertions.

Evidence: goal-contract-20261113_014021 contains three pre-fix failures, final
transcripts, independent four-scenario Decimal/hash/state/log checks, HTTP-prohibited
offline rehearsal, checkpoint ZIP and manifest. No package/model downloads occurred.

## Recovery and troubleshooting

- Import error: use project root and PYTHONPATH as shown.
- Server unavailable: start existing Ollama; use labeled offline mode if unavailable.
  Model downloads are separate setup work, never a hidden fallback.
- DEMO FAILED or contract blocked: preserve files/logs, inspect evidence, diagnose,
  then use a fresh CLI run. Do not edit JSON to manufacture completion.
- Interrupted run: no crash resume. Preserve it and start a fresh run directory.
- pytest permission error: use fixture_round2; do not delete historical workspaces.
- Restore only after inspecting the checkpoint manifest and extracting separately;
  never bulk overwrite user work. The checkpoint predates these contract fixes.

## Limits and review checklist

The declared default is sales.csv -> monthly_revenue.json, not a goal-text parser.
Configure RevenueTaskSpec explicitly for different supported paths. Missing contracts
or unpinned inputs block. Unsupported domains need a separate versioned verifier.
Legacy low-level contractless states remain plan-only compatibility records; new
Orchestrator runs do not fall back to them.

No crash resume, fsync journal, concurrent mutation lock, state/log transaction,
preemptive cancellation or total-resource budget. Use disposable copied inputs;
tools can overwrite inside the workspace. Prompt injection is not solved. Exact
comparison can safely reject unsupported rounding/precision. Later file changes
invalidate completion when loaded; no OS-level transactional artifact publication.

- [x] U01/U02 reproduced before correction and rejected afterward.
- [x] Original obligations persist independently of plans/replans.
- [x] Verified work remains preserved on goal failure.
- [x] Full offline and live suites pass.
- [x] Live, controlled recovery and offline demonstrations pass.
- [x] Contract/source/output identities and state/log agreement independently checked.
- [x] Code changes stopped after the release gate passed.
- [ ] On 14 November, repeat preflight/rehearsal on the presentation machine.

The bounded contract-based demonstration is ready for Phase I with these limitations.
