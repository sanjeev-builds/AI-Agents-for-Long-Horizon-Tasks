# Five-Minute Live SEE Demonstration Script

## Pre-Demo Checklist (2 Minutes Before Viva)
1. Ensure local Ollama is running (`ollama list` shows `qwen2.5:7b`).
2. Open PowerShell in `C:\Users\Sanjeev\Desktop\STACK\AAFLHT` and run:
   ```powershell
   .\start_aaflht.ps1
   ```
3. Confirm green `[OK] Local Ollama reachable with qwen2.5:7b available.` and open **http://127.0.0.1:5173** in Chrome or Edge.
4. Click **Present** (top right) for clean presentation mode if desired.

## Minute-by-Minute Live Script

### Minute 0:00 – 1:00 | Architecture & Live Model Preflight
- Point to the top bar green badge: **`Ollama: qwen2.5:7b`** (real local 7B inference, no cloud API key).
- Explain the 8 workstations in the **Agent World Laboratory**: Planner Room, Orchestrator Hub, Executor Lab (8 allowlisted tools), Independent Verifier (read-only exact `Decimal`), State & Evidence Vault (single-writer + SHA-256), Recovery & Replan Room, Budget, and Audit Log.
- State the core design invariant: *"Executor claims; Verifier proves; immutable contract locks the goal; selective replanning preserves verified work."*

### Minute 1:00 – 2:15 | Live Demo 1: False Success Rejection & Retry Recovery (Scenario B/C)
- Click Quick Demo button **`2. False 99999 -> Retry`**.
- Watch the courier carry the untrusted amber output from Executor Lab → State Vault → Independent Verifier, turn red on rejection, route to Recovery Room (`RETRY`), and return green (`VERIFIED SEALED`) on Attempt 2.
- Open the right-hand **`Verifier`** tab: show **Attempt #1 FAILED** (`observed total_revenue=99999.0 != ground-truth 18250.75`) even though `claimed_success=true`, followed by **Attempt #2 PASSED** and **Immutable Goal Contract: PASSED**.

### Minute 2:15 – 3:30 | Live Demo 2: Selective Replanning Preserving Verified Progress (Scenario D)
- Click Quick Demo button **`3. Selective Replan`**.
- Open the **`Plan / Replan`** tab: highlight `Plan Version: v2`, `Local Retries: 1`, `Selective Replans: 1`, **`PRESERVED: subtask_1`** (locked at `attempts=1`, shown in `State & Evidence Vault: LOCKED VERIFIED: subtask_1`), and **`REVISED: subtask_2_revised`**.
- Click **`Artifacts`** tab: show verified `monthly_revenue.json` (`CONTRACT OUTPUT`) with SHA-256 digest `dcddb143...` and working download/preview.

### Minute 3:30 – 4:30 | Live Demo 3: Genuine Live Ollama `qwen2.5:7b` Execution (Scenario H)
- Click **`+ Custom / Live Ollama`** (or run `python -B demo_run.py` in a visible terminal window):
  ```powershell
  $env:PYTHONPATH = "src;."
  python -B demo_run.py
  ```
- Show real local `qwen2.5:7b` generating a live plan, executing `aggregate_csv_by_month`, producing `18250.75`, and passing independent goal-contract verification (~30–35 seconds).

### Minute 4:30 – 5:00 | Pilot Research Results & Phase-I Wrap-Up
- Click **`Research Benchmarks`** in the left sidebar.
- Point out the honest label (`controlled_scripted_pilot`, 48 trials across 12 synthetic datasets) and key numbers: **75% false acceptances (Baseline A) → 0% (Proposed AAFLHT)** and **7 repeated verified subtasks (Baseline C) → 0 (Proposed AAFLHT)**.
- Conclude with Phase-II roadmap (multi-model live benchmarks, crash-resume journaling, broader domain registry).
