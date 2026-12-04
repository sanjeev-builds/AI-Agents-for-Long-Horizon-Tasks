# AAFLHT — Research Methodology, Literature Framework & Pilot Benchmark Results

## 1. Research Questions (Evaluated in Controlled Pilot)

- **RQ1:** Does deterministic independent verification reduce false completion acceptance compared to unverified LLM execution?
- **RQ2:** Does selective replanning preserve verified work and reduce unnecessary repeated execution compared to full replanning?
- **RQ3:** Does an immutable caller-bound acceptance contract prevent goal drift / requirement omission during replanning (U01/U02)?
- **RQ4:** What execution overhead (tool calls, wall-clock latency) is introduced by independent verification and bounded recovery?

## 2. Literature Survey Framework (Peer-Reviewed Anchors & Verification Status)

| # | Work | Focus | Relevance to AAFLHT | Citation Verification Note |
|---|---|---|---|---|
| 1 | Yao et al., *ReAct: Synergizing Reasoning and Acting in Language Models* (ICLR 2023) | Interleaved reasoning & tool actions | Baseline execution pattern; lacks independent verification & goal contracts | Standard peer-reviewed benchmark paper — confirm exact DOI/pages from OpenReview |
| 2 | Shinn et al., *Reflexion: Language Agents with Verbal Reinforcement Learning* (NeurIPS 2023) | Verbal self-reflection on failure | Motivates retry feedback; relies on LLM self-evaluation rather than deterministic external verification | Standard peer-reviewed paper — confirm exact NeurIPS 2023 citation |
| 3 | Wang et al., *Plan-and-Solve Prompting* (ACL 2023) | Upfront task decomposition before execution | Motivates Planner/Executor separation; does not address post-execution verification or selective replanning | Standard peer-reviewed paper — confirm ACL 2023 Anthology URL |
| 4 | Yang et al., *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering* (NeurIPS 2024) | Constrained tool interfaces & sandboxed execution | Motivates allowlisted, workspace-bounded tools rather than unrestricted shell access | Standard peer-reviewed paper — confirm NeurIPS 2024 citation |
| 5 | `PLAN-AND-ACT` (referenced in source docstrings as ICML 2025) | Planner/Actor separation for long-horizon tasks | Inspired Planner/Executor split | **[VERIFY BEFORE SUBMISSION]** Confirm exact authors, title, and ICML 2025 proceedings DOI before citing in final SEE report |
| 6 | `LongHorizon-Harness` (referenced in source docstrings as 2026) | Manager/Executor/Auditor harness separation | Inspired role isolation & external state store | **[VERIFY BEFORE SUBMISSION]** Confirm whether published (arXiv/venue) with real authors & URL; remove or replace if internal/unpublished |

*(Per strict academic integrity rules, zero DOIs, author lists, or peer-review claims are fabricated here; items 5–6 must be verified against Google Scholar/OpenReview before final report printing.)*

## 3. Pilot Comparative Evaluation Protocol (`benchmarks/`)

- **Generator:** `benchmarks/datasets/generate_datasets.py` (`seed=42`, **12 explicitly SYNTHETIC datasets**: 9 `revenue_v1` CSVs spanning 5–120 rows, 3–12 months, custom columns, sub-cent 3-decimal precision, refunds, large values + 3 `structured_json_v1` JSON datasets).
- **Runner:** `benchmarks/runner/run_pilot_benchmark.py` (`48` total trials = 4 configurations × 12 datasets).
- **Fault Distribution (12 tasks):** 3 normal clean tasks, 3 wrong-numeric false-success claims (`99999.0`, retry-recoverable), 4 repeated-failure tasks requiring selective replanning, 1 U02 goal-drift replan dropping the required output, 1 unrecoverable failure exhausting budgets.
- **Honest Mode Label:** `controlled_scripted_pilot` — deterministic fault-injection drivers running through the **real** AAFLHT `Orchestrator`, `WorkspaceToolRegistry`, `IndependentVerifier`, `TaskStateStore`, and `ReplanningPolicy`. Separate from live LLM stochastic quality benchmarks (planned for Phase II).

## 4. Measured Pilot Results (`benchmarks/results/latest_summary.json`)

| Configuration | Trials | Claimed Complete | Verified Complete | False Acceptances | Failures Detected | Recoveries Succeeded | Repeated Completed Subtasks | Avg Tool Calls | Avg Runtime (ms) | Contract Preserved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline A: Unverified Execution** | 12 | 12 | 3 | **9 (75.0%)** | 0 / 9 | 0 | 0 | 2.00 | 11.67 | 25.0% |
| **Baseline B: Verifier Only (No Recovery)** | 12 | 3 | 3 | **0 (0.0%)** | 9 / 9 | 0 | 0 | 2.00 | 105.50 | 100.0% |
| **Baseline C: Verifier + Full Replanning** | 12 | 10 | 10 | **0 (0.0%)** | 9 / 9 | 7 | **7** | 3.92 | 178.33 | 100.0% |
| **Proposed AAFLHT (Verifier + Contract + Selective Replan)** | 12 | 10 | **10** | **0 (0.0%)** | **9 / 9** | **7** | **0** | **3.42** | **174.50** | **100.0%** |

### Key Empirical Findings (Pilot Scope)
1. **RQ1 (False Acceptance):** Independent verification reduced false completion acceptance from **9/12 (75.0%)** in Baseline A to **0/12 (0.0%)** across all verified configurations (B, C, Proposed), with **9/9 (100%)** injected faults detected.
2. **RQ2 (Selective Replanning Efficiency):** Proposed AAFLHT achieved the exact same **10/12** verified completion rate as Baseline C (100% of the 10 recoverable tasks) while eliminating **7/7 (100%)** redundant re-executions of already-verified `subtask_1`, reducing average tool calls by **12.8%** (`3.92 -> 3.42`).
3. **RQ3 (Goal Drift U02):** On the U02 goal-drift task (`syn_rev_06_large_vals`), the immutable `RevenueTaskContract` prevented false completion (`0` false acceptances; `100%` contract preservation).
4. **RQ4 (Overhead & Threats to Validity):** Deterministic verification + state persistence added ~94 ms per trial over unverified execution (`11.67 ms -> 105.50 ms` on local disk), which is negligible compared to live 7B LLM inference (~15–35 s per run). **Limitation:** This is a controlled scripted-fault pilot on 12 synthetic datasets across 2 domains (`revenue_v1`, `structured_json_v1`), not a statistically powered multi-model live LLM benchmark.

## 5. Candidate Research Manuscript Outline (IEEE / Springer Foundation)

**Working Title:** *Evidence-Gated Verification and Selective Replanning for Reliable Long-Horizon LLM Agents*
1. **Abstract** — Zero-trust verification + immutable caller contracts + selective progress-preserving replanning for local 7B agents.
2. **Introduction** — False completion, arithmetic hallucination, and replan goal drift (U01/U02).
3. **Related Work** — Plan-and-execute, reflection, tool sandboxes, and verification harnesses.
4. **System Architecture** — Role separation (`PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN`), immutable contracts, DAG + stable requirement IDs.
5. **Independent Verification & Selective Recovery** — Exact Decimal oracles, SHA-256 pinning, retry vs. selective replanning formalization.
6. **Experimental Evaluation** — Phase-I controlled pilot (above) + Phase-II multi-model live benchmarks (`qwen2.5:7b`, `qwen2.5:3b`, held-out domains).
7. **Threats to Validity, Limitations & Future Work** — Single-process trust model, domain-specific verifiers, crash-resume journaling.
