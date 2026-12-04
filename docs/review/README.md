# AAFLHT Academic Review & Evidence Index

This directory organizes all presentation diagrams, verified execution evidence, test transcripts, and audit documentation for the **14 November 2026 REVA University Phase-I Major Project and RIO Internship Reviews**.

## Directory Structure

- **[`major_project_phase1/`](major_project_phase1/README.md)** — Phase-I Major Project review guide, release readiness, goal-contract remediation, and pre-review verification links.
- **[`rio_internship/`](rio_internship/README.md)** — RIO Internship (`CAIML_Nimrita_Koul_3_PS_212`) focus on deterministic verification, `Decimal` oracle checks, and contract-bound state persistence.
- **[`diagrams/`](diagrams/README.md)** — All 7 Mermaid (`.mmd`) diagram sources and exported `3840x2160` `.png` / `.svg` slides (also mirrored at [`docs/diagrams/`](../diagrams/README.md)).
- **[`ppt_evidence/`](ppt_evidence/README.md)** & **[`ppt_evidence.zip`](ppt_evidence.zip)** — Ready-to-use presentation evidence package:
  - `01_successful_demo/` — Live Ollama `qwen2.5:7b` execution (`sales.csv` -> `monthly_revenue.json`, total `18250.75`).
  - `02_failure_and_recovery/` — Controlled wrong-revenue injection (`99999.0`), `IndependentVerifier` rejection, and retry recovery (`18250.75`).
  - `03_testing_evidence/` — Full `81 passed` pytest transcript and `18 passed` goal-contract transcript.
  - `04_u01_u02_debugging_evidence/` — Pre-fix failures and post-fix `blocked` rejection traces for `U01`, `U02`, and contract immutability.
  - `05_implementation_evidence/` — Class, method, and line-number mapping across `src/aaflht/`.
  - `screenshots_png/` — Crisp PNG captures of the verbatim terminal and JSON outputs for PowerPoint slides.
- **[`audit_history/`](audit_history/README.md)** — Chronological Round 1, Round 2, and Deep Audit reports.
- **[`CLEANUP_MANIFEST.json`](CLEANUP_MANIFEST.json)** — Complete manifest of all files archived, relocated, or cleaned during repository organization.

