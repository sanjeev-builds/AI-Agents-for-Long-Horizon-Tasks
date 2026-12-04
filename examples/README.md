# Reproducible Example Inputs & Verified Outputs

This folder contains the canonical example artifacts from the AAFLHT `revenue_v1` workflow (`sales.csv -> monthly_revenue.json`):

- **`sales.csv`** — 5-row input dataset (`SHA-256: ad7a0ca3329e0678ead267e42929255fc3dc462b73627640a28837d58206a740`):
  - January 2026: `3000.00 + 2000.50 = 5000.50`
  - February 2026: `4500.25 + 2999.25 = 7499.50`
  - March 2026: `5750.75`
  - **Total Revenue:** `18250.75`
- **`monthly_revenue.json`** — Verified output report (`SHA-256: dcddb1431cbbf91ba7c042790f1e9743223178a52c9202994b4e4d8cdd6a1e97`).
- **`sample_task_state.json`** — Persisted `TaskState` showing `overall_status: "completed"`, bound `acceptance_contract`, `goal_verification`, and verified artifact SHA-256 digests.
- **`sample_events.jsonl`** — Complete 11-event JSONL audit log from `task_initialized` through `goal_verification_completed` and `task_completed`.

To generate a fresh run in `workspace/demo_runs/`, execute from the project root:

```powershell
$env:PYTHONPATH='src;.'
python -B demo_run.py
```

