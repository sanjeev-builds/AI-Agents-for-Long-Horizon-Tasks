# Offline Demonstration Fallback Instructions

Use this fallback if local Ollama (`qwen2.5:7b`) cannot run on the presentation machine (e.g., low RAM, GPU/service unavailable, or strict exam-hall restrictions).

> **Academic Integrity Rule:** Always inform examiners explicitly that offline mode uses deterministic scripted LLM decisions driving the **real** AAFLHT Orchestrator, WorkspaceToolRegistry, IndependentVerifier, TaskStateStore, and ReplanningPolicy — never claim offline mode is live LLM inference.

## Option 1 — Full-Stack Web UI in Offline Mode (Recommended Fallback)
```powershell
cd C:\Users\Sanjeev\Desktop\STACK\AAFLHT
.\start_aaflht.ps1 -Offline
```
1. Open **http://127.0.0.1:5173**. The top bar will truthfully show Ollama offline while all 5 Quick Demo buttons work end-to-end against the real FastAPI backend and AAFLHT engine:
   - `1. Multi-Stage DAG` (3-stage dependency-aware workflow)
   - `2. False 99999 -> Retry` (false completion rejection + retry recovery)
   - `3. Selective Replan` (Plan v1 → Plan v2 preserving verified `subtask_1`)
   - `4. U02 Goal Drift Blocked` (replan drops required output → immutable contract blocks completion)
   - `5. JSON Domain` (`structured_json_v1` second verifiable domain)
2. Also showcase **Run History** (historical replay of completed runs) and **Research Benchmarks** (48-trial pilot results).

## Option 2 — Offline CLI Demonstration
```powershell
cd C:\Users\Sanjeev\Desktop\STACK\AAFLHT
$env:PYTHONPATH = "src;."
python -B demo_run.py --offline
```
- Clearly prints `OFFLINE REHEARSAL: Scripted decisions; no live model inference`, executes Demo 1 (`18250.75`, `COMPLETED`) and Demo 2 (`99999.0` rejected → `retry_subtask` → `18250.75` verified), and persists full `task_state.json`, `events.jsonl`, and `monthly_revenue.json`.

## Option 3 — Live Automated Offline Verification Suite
```powershell
$env:PYTHONPATH = "audit-round2;src;."
python -B -m pytest -m "not live_llm" -v
```
- Runs all **129/129** offline Python tests in ~12 seconds (core engine, B02–B12 remediations, DAG/stable IDs, `structured_json_v1`, API + SSE + `N01` concurrent stress tests).
- Show preserved live Ollama proof from `docs/review/see_final_evidence_20261224/03_successful_execution_trace/` and `07_test_results/pytest_live_llm.txt`.
