# RIO Internship Review Materials (14 November 2026)

**Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`  
**Student:** Sanjeev Kumar (`R23EA106`), REVA University  
**Centre Lead:** Dr. Nimrita Koul  
**Faculty Guide:** Dr. Shashikala N  

---

## RIO Research & Engineering Focus

Within the single-author AAFLHT codebase (`src/aaflht/`), the RIO Internship review highlights the **Deterministic Verification & Contract-Bound State Subsystem**:

1. **Immutable Goal-Level Acceptance Contracts (`src/aaflht/schemas.py`):**
   - `RevenueTaskSpec` (`kind="revenue_v1"`, `source_csv="sales.csv"`, `output_json="monthly_revenue.json"`)
   - `RevenueTaskContract` (pins resolved `workspace_root`, pre-execution `source_sha256`, and contract `fingerprint()`)
   - `GoalVerification` (records final gate verification over contract, source, and output SHA-256 digests)
2. **Read-Only Deterministic Verification (`src/aaflht/verifier.py`):**
   - `IndependentVerifier.bind_contract()` — Pins caller input files before LLM planning/execution.
   - `IndependentVerifier.verify_subtask()` — Evaluates 7 deterministic check types (`file_exists`, `file_contains`, `json_valid`, `json_has_keys`, `json_field_equals`, `command_output_contains`, `file_unchanged`).
   - `IndependentVerifier._reference_revenue()` — Recomputes monthly and total revenue directly from pinned `sales.csv` using `decimal.Decimal` (**exact Decimal equality** for revenue totals and monthly values; generic `0.01` tolerance applies only to non-revenue `json_field_equals`), independent of the Executor's aggregation tool.
   - `IndependentVerifier.verify_goal_contract()` — Final completion gate preventing omitted-report (`U01`) or replan-dropped-obligation (`U02`) false completions.
3. **Authoritative Single-Writer State Store (`src/aaflht/state_store.py`):**
   - Enforces `caller_role="orchestrator"`, marks all Executor reports `UNTRUSTED`, blocks replacement of `acceptance_contract` on save, and revalidates SHA-256 digests on `load()`.

---

## RIO Diagrams & Evidence Files

- **RIO Module Diagram (Mermaid Source):** [`../../diagrams/07_rio_internship_module.mmd`](../../diagrams/07_rio_internship_module.mmd)
- **RIO Module Diagram (SVG Vector):** [`../../diagrams/07_rio_internship_module.svg`](../../diagrams/07_rio_internship_module.svg)
- **RIO Module Diagram (4K PNG for Slides):** [`../../diagrams/07_rio_internship_module.png`](../../diagrams/07_rio_internship_module.png)
- **Implementation Class & Line Reference Map:** [`../ppt_evidence/05_implementation_evidence/implementation_reference_map.md`](../ppt_evidence/05_implementation_evidence/implementation_reference_map.md)
- **Goal-Contract Test Suite (`18/18 Passed`):** [`../ppt_evidence/03_testing_evidence/pytest_goal_contract_18_passed.txt`](../ppt_evidence/03_testing_evidence/pytest_goal_contract_18_passed.txt)

