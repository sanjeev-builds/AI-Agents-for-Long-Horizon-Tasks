# AAFLHT — Final SEE Demonstration Guide

**Project:** AI Agents for Long-Horizon Tasks (`AAFLHT — Agent World`)  
**Student:** Sanjeev Kumar (`R23EA106`) · REVA University · Individual Major Project  
**Workspace Root:** `C:\Users\Sanjeev\Desktop\STACK\AAFLHT`

Use a fresh timestamped output directory for every CLI demo so historical evidence is never overwritten.

---

## 1. Preflight Check (Live Ollama + Docker)

Open PowerShell at `C:\Users\Sanjeev\Desktop\STACK\AAFLHT`:

```powershell
$env:PYTHONPATH = 'src;.'
$env:NO_PROXY = '127.0.0.1,localhost'
$demo = "workspace/demo_live_" + (Get-Date -Format yyyyMMdd_HHmmss)

ollama list
docker version --format '{{.Server.Version}}'
docker image inspect aaflht-runner:offline-311 --format '{{.Id}}'
```

- Expected model: `qwen2.5:7b`
- Expected runner image ID prefix: `sha256:0be92e3d24f3`
- If Ollama or Docker is unavailable during the exam, skip directly to **Section 5 (Offline Fallback)**.

---

## 2. Application Startup (Web UI)

### Option A — Standard One-Command Launcher (Data Domains & Agent World)
```powershell
.\start_aaflht.ps1
# Or without Ollama/Docker:
.\start_aaflht.ps1 -Offline
```
Open **http://127.0.0.1:5173** in Chrome or Edge.

### Option B — Dedicated Ports for Live Repository Studio (Recommended for Full Phase-III Demo)

**Terminal 1 (FastAPI Backend on `:8138`):**
```powershell
Set-Location C:\Users\Sanjeev\Desktop\STACK\AAFLHT
$env:PYTHONPATH = 'src'
$env:NO_PROXY = '127.0.0.1,localhost'
python -B -m uvicorn api.main:app --host 127.0.0.1 --port 8138
```

**Terminal 2 (React Frontend on `:5188`):**
```powershell
Set-Location C:\Users\Sanjeev\Desktop\STACK\AAFLHT\frontend
npm.cmd run dev -- --mode qa --port 5188 --strictPort
```

Open **http://127.0.0.1:5188**.

---

## 3. Examiner Walkthrough (9 Observable Milestones)

1. **Application Startup & Overview:** Open **Command Centre** to show live Ollama status, Docker sandbox status, verified run counts, and the 5 registered domains.
2. **Repository Studio:** Select **Repository Studio** in the sidebar → choose **New repair** → launch the **`discount`** case.
3. **Inspection & Bug Reproduction:** Watch the stage progression as AAFLHT indexes repository imports and reproduces the failing public test inside a fresh Docker container.
4. **Model-Generated Repair:** Local `qwen2.5:7b` proposes a bounded edit without touching the original source folder.
5. **Independent Verification & Verified Patch Delivery:** Inspect **Changes** (diff), **Imports**, and **Evidence** (target, full regression, and private Docker checks). Only after independent verification passes is the verified patch unlocked.
6. **Selective Replanning After Failure:** Open **Agent World** → select **`Scenario 4 — True Selective Replanning`** → click **Launch** (or **Present** for projector view). Point out that `subtask_1` passes and locks (`PRESERVED`), `subtask_2` fails verification twice with fabricated totals, and Plan `v2` fixes only `subtask_2` without repeating `subtask_1`. Confirm in **Workflows** (`Plan v1` vs `Plan v2` diff).
7. **Persistent State & Crash Recovery:** Inspect **Memory** (4 isolated SQLite layers) and **Recovery** (SHA-256 checkpoints & idempotent journal). Optionally run the live crash-recovery CLI demo in Section 4.
8. **Genuine Benchmark Results:** Open **Research Lab** to compare controlled Phase-I/II ablations (0% false acceptances, 0 repeated subtasks) separately from live Phase-III Qwen + Docker software repair results.

---

## 4. Optional Live CLI Demonstrations

```powershell
$env:PYTHONPATH = 'src;.'
$demo = "workspace/demo_cli_" + (Get-Date -Format yyyyMMdd_HHmmss)

# A. Core Revenue Verification + Controlled Rejection & Retry Recovery
python -B demo_run.py

# B. Held-Out Live Repository Repair (Local Qwen + Docker)
python -B benchmarks/phase3/transfer.py "$demo/heldout"
Get-Content "$demo/heldout/transfer/verified.patch"

# C. Real Process Interruption & Fresh-Process Checkpoint Recovery (Live Qwen + Docker)
python -B -m scripts.repository_crash "$demo/live-crash"
Get-Content "$demo/live-crash/result.json"

# D. Controlled Fault-Injection & Crash Recovery (Scripted Proposals + Real Docker)
python -B benchmarks/phase3/recovery.py "$demo/recovery"
Get-Content "$demo/recovery/results.json"

# E. Offline Research Metric Recalculation & Archive Integrity Check
python -B benchmarks/phase3/recalculate.py artifacts/phase3
python -B scripts/check_phase3_archive.py
```

---

## 5. Zero-Risk Offline Fallback (If Ollama, Docker, or Browser Fails)

If live inference or Docker cannot run in the examination room, present genuine recorded evidence (clearly labeled as recorded runs — never claim live execution occurred):

1. **Offline Interactive UI:** Run `.\start_aaflht.ps1 -Offline`, open `http://127.0.0.1:5173`, and replay **Scenario 4 (Selective Replanning)** in **Agent World → Present**, plus inspect **Workflows**, **Memory**, **Recovery**, and **Research Lab**.
2. **Recorded Software Repair Walkthrough:** Open [`artifacts/phase3/RECORDED_WALKTHROUGH.md`](artifacts/phase3/RECORDED_WALKTHROUGH.md) and [`artifacts/phase3/browser7/patch.png`](artifacts/phase3/browser7/patch.png).
3. **Recorded Live Selective Replanning Trace (Shipping Recovery):** Open [`artifacts/phase3/revision/shipping/events.jsonl`](artifacts/phase3/revision/shipping/events.jsonl) (events 49, 52, 57, 65–75) and [`artifacts/phase3/revision/shipping/verified.patch`](artifacts/phase3/revision/shipping/verified.patch).
4. **Recorded Real Process Crash Recovery:** Open [`artifacts/phase3/live-crash3/result.json`](artifacts/phase3/live-crash3/result.json).
5. **Verified Research Tables:** Open [`docs/research/FINAL_RESEARCH_RESULTS.md`](docs/research/FINAL_RESEARCH_RESULTS.md) and run `python -B benchmarks/phase3/recalculate.py artifacts/phase3` offline.
