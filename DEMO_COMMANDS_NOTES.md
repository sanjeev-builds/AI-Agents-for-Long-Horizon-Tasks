# Quick Demo Commands Cheat Sheet (14 November 2026 Review)

Open PowerShell inside `C:\Users\Sanjeev\Desktop\STACK\AAFLHT` and copy-paste any block below:

---

## 1. Run Live Demo (With Local Ollama `qwen2.5:7b` — ~25 seconds)
Shows **Demo 1** (calculates `18250.75` into `monthly_revenue.json`) and **Demo 2** (catches fake `99999.0`, rejects it as `untrusted`, retries, and fixes it to `18250.75`):

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py
```

---

## 2. Run Instant Offline Backup Demo (No GPU / Ollama Needed — 1 second)
Use this if Ollama is closed or you want an instant 1-second run:

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py --offline
```

---

## 3. Run Fast Automated Tests (`78 passed` in ~3 seconds)
Runs all unit, security, sandbox, verifier, and goal-contract tests instantly:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 -m 'not live_llm'
```

---

## 4. Run Goal-Contract (`U01` / `U02`) Tests Only (`18 passed` in ~1 second)
Proves the LLM cannot skip `monthly_revenue.json` or drop it during replanning:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2 tests/test_goal_contract.py -v
```

---

## 5. Run Full 81-Test Suite Including 3 Live Ollama GPU Tests (`81 passed` in ~55 seconds)
Runs every single test in the project including live LLM calls:

```powershell
$env:PYTHONPATH='audit-round2;src;.'
python -B -m pytest -p no:cacheprovider -p fixture_round2
```

---

## Quick Numbers to Remember During Demo
- **Input (`sales.csv`):** 5 rows
  - Jan 2026: `5000.50`
  - Feb 2026: `7499.50`
  - Mar 2026: `5750.75`
  - **True Total:** **`18250.75`**
- **Demo 2 Fault Injection:**
  - Attempt 1 writes wrong total **`99999.0`** → Recorded as **`untrusted`** → Rejected by `IndependentVerifier` → Policy selects **`retry_subtask`** → Attempt 2 writes **`18250.75`** → **`COMPLETED`**.
