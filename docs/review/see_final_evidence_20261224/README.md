# AAFLHT — Final SEE Presentation Evidence Pack (24 December 2026)

- **Project:** AI Agents for Long-Horizon Tasks (AAFLHT) — *Agent World*
- **Problem Statement ID:** `CAIML_Nimrita_Koul_3_PS_212`
- **Student:** Sanjeev Kumar (`R23EA106`), B.Tech CSE (AI & ML), 7th Semester, REVA University
- **Individual Module:** Independent Verification and Selective Replanning

## Complete 12-Item SEE Evidence Index

| # | Evidence Item | Location | Verified Contents |
|---|---|---|---|
| **1** | Actual Architecture Diagrams | `01_diagrams/` | Updated Mermaid sources (`01_system_architecture.mmd`, `02_execution_flowchart.mmd`, `04_uml_sequence_diagram.mmd`, `06_dfd_level_1.mmd`) matching Dec 24 full-stack implementation |
| **2** | Genuine Frontend Screenshots | `screenshots/` | 7 real Google Chrome PNG captures (`01` initial lab, `02` verifier panel, `03` animated courier walking corridor, `04` Plan v1→v2 selective replan diff, `05` verified artifacts SHA-256, `06` 48-trial Research Benchmarks, `07` 1024×768 responsive view) |
| **3** | Successful Live Execution Trace | `03_successful_execution_trace/` | Live `qwen2.5:7b` `demo_run.py` console log (`18250.75`, `COMPLETED`, `20` events) + `events.jsonl` + `task_state.json` |
| **4** | Failed Verification & Retry Trace | `04_failed_verification_trace/` | Controlled fault (`99999.0` claimed → recorded `UNTRUSTED` → Verifier rejects → `retry_subtask` → Attempt 2 `18250.75` verified) `events.jsonl` + `task_state.json` |
| **5** | Selective Replanning Recovery Trace | `05_selective_replanning_trace/` | Live API run `run_20261224_102221_9575d472` (`plan_version=2`, `replan_count=1`, `verified_progress_preserved` locking `subtask_1` at `attempts=1`) `events.jsonl` + `task_state.json` + `run_meta.json` |
| **6** | Verified Output Artifacts | `06_verified_artifacts/` | `sales.csv` (SHA-256 `ad7a0ca3...`), `monthly_revenue.json` (`18250.75`, SHA-256 `dcddb143...`), `validate_outputs_live_demo.txt` (`result: "passed"`) |
| **7** | Final Automated Test & QA Results | `07_test_results/` | `pytest_offline_run1..3.txt` (`129/129 × 3`), `pytest_live_llm.txt` (`3/3`), `frontend_vitest.txt` (`6/6`), `frontend_build.txt`, `browser_qa_report.json` (`all_checks_passed: true`), `n01_postfix_repro.txt` |
| **8** | Research Benchmark Tables & Raw Data | `08_research_benchmarks/` | `latest_summary.json`, `raw_trials.json` (48 trials), `manifest.json` (12 synthetic datasets), `RESEARCH_METHODOLOGY.md` |
| **9** | Individual Module Explanation | `09_individual_module_explanation.md` | Faculty-ready technical walkthrough of Independent Verification & Selective Replanning |
| **10** | Implementation Milestone Evidence | `10_implementation_milestone_evidence.md` | Verified Phase-I milestone summary across backend, API, frontend, tests, live LLM & pilot benchmarks |
| **11** | Five-Minute Live Demonstration Script | `11_five_minute_live_demo_script.md` | Step-by-step viva script using `.\start_aaflht.ps1` + live `qwen2.5:7b` |
| **12** | Offline Demonstration Fallback Instructions | `12_offline_demo_fallback_instructions.md` | Transparent offline rehearsal commands (`.\start_aaflht.ps1 -Offline`, `demo_run.py --offline`, `pytest`) |
