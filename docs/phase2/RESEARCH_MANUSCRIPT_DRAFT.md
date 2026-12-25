# Evidence-Gated Autonomous Agents for Long-Horizon Tasks: Independent Verification, Selective Replanning, Durable Checkpointing, and Adaptive Failure Recovery

**Draft Research Manuscript (IEEE / Springer Format — Pre-Submission Working Draft)**  
**Author:** Sanjeev Kumar (`R23EA106`)  
**Faculty Guide:** Dr. Shashikala N | **Centre Lead:** Dr. Nimrita Koul  
**Affiliation:** School of Computer Science and Engineering, REVA University, Bengaluru, India  
**Date:** 24 December 2026  

> *Integrity Notice:* All experimental metrics in this draft are taken verbatim from measured JSON outputs produced by this repository (`benchmarks/results/latest_summary.json`, `benchmarks/phase2/results/phase2_ablation_summary.json`, and `benchmarks/phase2/results/live_llm_slice.json`). Scripted controlled ablations and genuine live local LLM runs (`qwen2.5:7b`) are reported in strictly separate sections. External literature references are marked `[REF-NEEDED]` pending formal bibliographic verification before submission; no unverified citations or DOIs are fabricated.

---

## Abstract

Large Language Model (LLM) agents executing multi-step, long-horizon workflows frequently suffer from five compounding reliability failures: (1) *false completion acceptance*, where an agent fabricates or miscalculates outputs yet claims success; (2) *goal drift during replanning*, where revised plans silently omit original requirements; (3) *redundant recomputation*, where full replanning repeats already-verified subtasks; (4) *crash-induced state loss*, where mid-run interruptions corrupt state or duplicate side effects; and (5) *inefficient static retry loops* that repeatedly retry permanent input or security errors. This paper presents **AAFLHT** (*AI Agents for Long-Horizon Tasks*), a local-first, evidence-gated orchestration framework engineered around open-weight local inference (`qwen2.5:7b` via Ollama). AAFLHT enforces strict zero-trust separation between planning, bounded execution, and deterministic read-only verification; pins caller-bound immutable acceptance contracts via pre-execution SHA-256 digests across four registered verifiable domains; persists trust-boundary memory and SHA-256-sealed checkpoints with an idempotent execution journal in SQLite WAL; and replaces naive retry loops with a 16-category deterministic failure classifier and dependency-aware selective replanning. In a 48-trial Phase-I controlled pilot ablation, AAFLHT reduced false completion acceptance from 75.0% (9/12) to 0.0% (0/12) while eliminating all 7 repeated completed subtasks observed under full replanning. In a 128-trial Phase-II multi-domain ablation across 8 configurations, full-stack Phase-II AAFLHT achieved 10/16 verified completions with 0 false acceptances, 2/2 crash-checkpoint recoveries, 0 repeated completed subtasks, and 0 wasted permanent retries (versus 10 wasted permanent retries under Phase-I static policy), reducing mean tool calls from 3.31 (full replanning) and 3.19 (Phase-I) to 2.62. A strictly separated live local `qwen2.5:7b` evaluation slice (3 tasks on an 8 GB VRAM laptop GPU) completed 2/2 revenue tasks (including custom column schemas) and safely terminated as `BLOCKED` on a structured JSON task after selective replanning with 0 false completions.

**Keywords:** Autonomous AI Agents, Long-Horizon Planning, Independent Verification, Selective Replanning, Crash Recovery, Failure Classification, Local LLM Reliability.

---

## I. Introduction

Autonomous tool-using LLM agents hold strong promise for multi-step data processing, document synthesis, and software maintenance workflows `[REF-NEEDED]`. However, deploying such agents—especially on consumer-grade local hardware running 7B-parameter quantized models—exposes severe reliability gaps. When an execution model is permitted to self-evaluate its own outputs, arithmetic slips, malformed schemas, or hallucinated citations regularly pass unchecked. When recovery is bolted on via full replanning, agents often discard previously completed steps or drop original user constraints during plan revision.

Rather than training a new foundation model, this work asks a systems-engineering research question:

> *How can an orchestration architecture around an existing local language model complete longer, multi-domain workflows while driving false completion acceptance toward zero, avoiding redundant recomputation, surviving mid-run crashes, and preventing wasted recovery loops?*

### Contributions
1. **Zero-Trust Evidence-Gated Architecture:** Strict separation of LLM-driven planning/execution from a read-only, zero-LLM `IndependentVerifier` anchored by caller-bound immutable goal contracts and SHA-256 input/output pinning across 4 verifiable domains (`revenue_v1`, `structured_json_v1`, `structured_doc_v1`, `controlled_code_v1`).
2. **Hierarchical Progressive Planning & Dependency-Aware Selective Replanning:** Supports milestone-to-subtask progressive refinement, DAG cycle/conflict validation, stable `requirement_id` preservation across plan revisions, and artifact-hash cascade invalidation.
3. **Trust-Boundary Memory & Durable Crash Recovery:** Per-run isolated SQLite WAL memory (`MemoryStore`) with 6 trust boundaries and artifact invalidation, paired with SHA-256 checkpoints, an idempotent side-effect `execution_journal`, and exclusive resume leases (`CheckpointManager`).
4. **16-Category Adaptive Failure Recovery & Anti-Poisoning Experience Reuse:** Deterministic `FailureClassifier` distinguishing transient, recoverable, permanent, and human-escalation errors, plus a verified-only procedural `ExperienceStore`.
5. **Reproducible Multi-Layer Empirical Evaluation:** Controlled 48-trial Phase-I and 128-trial Phase-II ablations strictly separated from genuine live local `qwen2.5:7b` trials, accompanied by an event-driven real-time visualization platform (`AAFLHT — Agent World`).

---

## II. Related Work *(Placeholder for Formal Literature Review)*

Prior literature spans chain-of-thought and ReAct-style interleaved reasoning-action loops `[REF-NEEDED]`, self-reflection and verbal reinforcement (`Reflexion`) `[REF-NEEDED]`, tree/graph search planning (`Tree-of-Thoughts`, `Plan-and-Solve`) `[REF-NEEDED]`, and durable workflow engines `[REF-NEEDED]`. Unlike self-reflection approaches that rely on the same stochastic LLM to judge correctness, AAFLHT prohibits LLM self-grading for state transitions and grounds every requirement promotion and memory promotion in deterministic independent verification evidence.

---

## III. System Architecture & Methodology

AAFLHT implements a single-writer canonical `Orchestrator` (`src/aaflht/orchestrator.py`) coordinating 16 modular subsystems:

1. **Immutable Goal Contracts (`schemas.py`, `verifier.py`):** Before planning begins, the caller binds a domain specification (`RevenueTaskSpec`, `StructuredJsonTaskSpec`, `StructuredDocTaskSpec`, or `ControlledCodeTaskSpec`). The verifier hashes pinned input artifacts with SHA-256 and `WorkspaceToolRegistry` locks pinned inputs read-only. Contract modifications are forbidden during autonomous planning and permitted only via audited `HumanDecision(decision="revise_contract")` increments (`contract_version`).
2. **Hierarchical Planner (`planner.py`):** Produces either flat DAG `TaskPlan` objects or progressive `MilestonePlan` → `MilestoneRefinement` expansions. Deterministic validators enforce workspace-relative lexical paths, DAG acyclicity (DFS), cross-milestone ordering, non-trivial verification rules (rejecting `file_exists`-only criteria), and conflict checks.
3. **Bounded Fresh-Context Executor (`executor.py`, `tools.py`):** Executes one ready subtask (or a disjoint-target parallel batch when `max_concurrency > 1`) in a fresh prompt context bounded by `max_steps_per_subtask` and global `BudgetController` limits using 8 allowlisted workspace tools (`decimal.Decimal` arithmetic, zero arbitrary shell). Every `ExecutionReport` is unconditionally persisted as `UNTRUSTED`.
4. **Independent Verifier & Sandbox (`verifier.py`, `domains.py`, `sandbox.py`):** Evaluates 7 deterministic check types plus domain-specific exact oracles (exact `Decimal` ledger/JSON aggregation, verbatim multi-doc quote citations, and external hidden-test code execution guarded by static AST import/builtin blocklists, scrubbed environments, `-I -B` subprocess isolation or Docker `--network none`, timeout kill, and output caps). Overall task completion requires passing `verify_goal_contract()`.
5. **Trust-Boundary Memory & Durable Checkpoints (`memory.py`, `checkpoint.py`):** Stores run-isolated memories across 4 layers and 6 trust boundaries; promotes records to `VERIFIED_FACT` only upon passing `VerificationEvidence`; invalidates linked memories upon disk hash changes. `CheckpointManager` persists SHA-256-verified snapshots and an idempotent side-effect journal (`INTENDED` → `STARTED` → `EXECUTED` → `VERIFIED` → `COMMITTED` / `UNKNOWN_OUTCOME`), using primary-key `resume_leases` to block concurrent duplicate resumes.
6. **16-Category Adaptive Failure Recovery (`policy.py`):** Classifies failures deterministically into 16 categories and dispatches across 11+ policy actions, immediately halting permanent input/security violations while applying backoff retries, selective replanning (preserving completed work by `subtask_id` and stable `requirement_id`), or human escalation (`APPROVAL_REQUIRED` / `CLARIFICATION_REQUIRED`) where appropriate.

---

## IV. Experimental Setup

All experiments were executed locally on a Windows 11 workstation (15.19 GB usable RAM, NVIDIA GeForce RTX 4070 Laptop GPU with 8 GB VRAM, Python 3.12.10, Ollama v0.40.23 running `qwen2.5:7b`).

### Experiment 1 — Phase-I Controlled Pilot Ablation (48 Trials)
- **Workload:** 12 synthetic datasets (`seed=42`: 9 `revenue_v1` CSVs, 3 `structured_json_v1` JSONs) × 4 configurations (`Baseline A` Unverified, `Baseline B` Verifier-Only, `Baseline C` Verifier + Full Replanning, `Proposed AAFLHT`).
- **Execution Mode:** `controlled_scripted_pilot` (deterministic fault injection driving the real AAFLHT engine).

### Experiment 2 — Phase-II Multi-Domain Controlled Ablation (128 Trials)
- **Workload:** 16 multi-domain tasks covering all 4 domains (`revenue_v1`, `structured_json_v1`, `structured_doc_v1`, `controlled_code_v1`), including clean runs, arithmetic/citation/code faults, selective-replan triggers, permanent input/security errors, and mid-run process crashes × 8 configurations (`A`, `B`, `C`, `D` Phase-I AAFLHT, `E` Full Phase-II AAFLHT, plus targeted ablations `E1` w/o Checkpoints, `E2` w/o Adaptive Policy, `E3` w/o Experience Reuse).
- **Execution Mode:** `controlled_scripted_phase2_ablation` (deterministic scripted drivers isolating architectural mechanisms).

### Experiment 3 — Genuine Live Local LLM Trial Slice (3 Tasks, Strictly Separated)
- **Workload:** 3 end-to-end tasks (`live_rev_01`, `live_rev_02_custom_cols`, `live_json_01`) executed with genuine stochastic local Ollama `qwen2.5:7b` inference with `MemoryStore`, `CheckpointManager`, `ModelRouter`, and `IndependentVerifier` enabled.

---

## V. Empirical Results

### A. Experiment 1 — Phase-I Controlled Pilot (48 Trials)

| Configuration | Trials | Claimed | Verified | False Accept | Detected | Recovered | Repeated Work | Avg Tools | Avg ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A: Unverified Execution | 12 | 12 | 3 | **9 (75.0%)** | 0/9 | 0 | 0 | 2.00 | 11.7 |
| B: Verifier Only (No Recovery) | 12 | 3 | 3 | **0 (0.0%)** | 9/9 | 0 | 0 | 2.00 | 105.5 |
| C: Verifier + Full Replanning | 12 | 10 | 10 | **0 (0.0%)** | 9/9 | 7 | **7** | 3.92 | 178.3 |
| **Proposed AAFLHT (Phase I)** | 12 | 10 | **10** | **0 (0.0%)** | **9/9** | **7** | **0** | **3.42** | 174.5 |

### B. Experiment 2 — Phase-II Multi-Domain Controlled Ablation (128 Trials)

| Configuration | Verified | False Accept | CP Recov | Repeated Work | Wasted Perm. Retries | Avg Tools | Avg LLM | Avg ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A: Unverified Execution | 5/16 | **9** | 0 | 0 | 0 | 1.94 | 3.88 | 48.8 |
| B: Verifier Only (No Recovery) | 3/16 | 0 | 0 | 0 | 0 | 1.94 | 4.81 | 144.6 |
| C: Verifier + Full Replanning | 8/16 | 0 | 0 | **2** | **10** | 3.31 | 7.94 | 253.9 |
| D: Phase-I AAFLHT (Selective Replan) | 8/16 | 0 | 0 | 0 | **10** | 3.19 | 7.69 | 173.9 |
| **E: Phase-II AAFLHT (Full Stack)** | **10/16** | **0** | **2** | **0** | **0** | **2.62** | **6.31** | 568.3 |
| Ablation E1: w/o Checkpoints | 8/16 | 0 | 0 | 0 | 0 | 2.50 | 6.06 | 171.9 |
| Ablation E2: w/o Adaptive Policy | 10/16 | 0 | 2 | 0 | **10** | 3.25 | 7.81 | 484.3 |
| Ablation E3: w/o Experience Reuse | 10/16 | 0 | 2 | 0 | 0 | 2.69 | 6.44 | 382.8 |

**Key Ablation Findings:**
1. **Zero False Completions:** Across all 112 verification-enabled Phase-II trials (`B` through `E3`), false acceptance remained `0`, compared to `9/16` (56.25%) in the unverified baseline (`A`).
2. **Crash Resilience (+12.5% Verified Success):** Comparing `E` (`10/16`) against `E1` (`8/16`) isolates the contribution of SQLite SHA-256 checkpoints and idempotent resume (`2/2` crash scenarios recovered cleanly).
3. **Eliminating Wasted Retries (-19.4% Tools, -19.2% LLM Calls):** Comparing `E` against `E2` (`w/o Adaptive Policy`) shows that 16-category failure classification reduced wasted permanent retries from `10` to `0`, cutting average tool calls from `3.25` to `2.62` and average LLM calls from `7.81` to `6.31`.
4. **Preserving Verified Progress:** Comparing `D`/`E` (`0` repeated completed subtasks) against `C` (`2` repeated completed subtasks) confirms selective replanning eliminates redundant execution of verified steps.
5. **Latency Overhead Trade-off:** Full Phase-II SQLite checkpointing/memory writes increased mean per-trial wall time in fast scripted runs (`568.3 ms` vs `173.9 ms` in Phase I); however, relative to live 7B LLM inference (`27–66 s` per task), durable persistence overhead is `< 2%`.

### C. Experiment 3 — Genuine Live Local `qwen2.5:7b` Trial Slice (3 Tasks)

| Task ID | Domain | Final Status | Plan | Tools | LLM Calls | Tokens | Checkpoints | Verified Memories | Duration |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `live_rev_01` | `revenue_v1` | **COMPLETED** | v1 | 2 | 5 | 7,254 | 4 | 2 | 28.38 s |
| `live_rev_02_custom_cols` | `revenue_v1` | **COMPLETED** | v1 | 2 | 5 | 7,103 | 4 | 2 | 27.61 s |
| `live_json_01` | `structured_json_v1` | **BLOCKED** | v2 | 7 | 12 | 17,719 | 4 | 3 | 65.66 s |

On genuine stochastic 7B inference, `qwen2.5:7b` completed 2/2 `revenue_v1` tasks (including non-default CSV column names) in ~28 s each with 4 checkpoints and 2 verified memories persisted. On `live_json_01`, the 7B model struggled to satisfy the `structured_json_v1` schema despite triggering 1 selective replan (`v1 → v2`); critically, AAFLHT's independent verifier rejected all invalid attempts and terminated cleanly as `BLOCKED` with **0 false completions**.

---

## VI. Threats to Validity & Limitations

1. **Internal Validity:** Experiments 1 and 2 use deterministic scripted drivers rather than live LLM inference to guarantee controlled fault/crash reproducibility across all 8 configurations. Consequently, their completion ratios reflect architectural recovery behavior under controlled failure modes rather than open-world LLM reasoning accuracy.
2. **External Validity:** Experiment 3 evaluates a single local 7B model (`qwen2.5:7b`) on 3 live tasks due to local GPU/time constraints. Larger live multi-model benchmarks (e.g., comparing 3B, 7B, 14B, and API models across ≥30 live tasks per domain) are required before claiming generalized live-model statistical significance.
3. **Construct Validity:** Deterministic verification guarantees apply strictly within the 4 formally specified domains (`revenue_v1`, `structured_json_v1`, `structured_doc_v1`, `controlled_code_v1`). Open-ended creative writing or arbitrary external web mutations cannot be reduced to deterministic exact oracles.
4. **Execution Isolation Validity:** On the evaluation host, Docker CLI (`28.5.1`) is installed but the Docker Desktop daemon was offline; therefore Domain 4 (`controlled_code_v1`) executed in `restricted_local_subprocess` mode (AST blocklist + env scrubbing + `-I -B` + timeout kill + output cap) rather than OS-level Linux container isolation. `ExecutionSandbox` fails closed whenever `require_container=True`.

---

## VII. Conclusion & Future Work

AAFLHT demonstrates that substantial gains in autonomous agent reliability—zero false completion acceptance across 160+ controlled trials and live runs, zero redundant work during selective replanning, zero wasted retries on permanent failures, and deterministic recovery from mid-run crashes—can be achieved through disciplined software reliability engineering around an existing local 7B language model. Future work will expand the live multi-model benchmark suite (with Docker Desktop container enforcement enabled), evaluate larger local/frontier models, and investigate formally verified tool contracts for multi-agent collaborative workflows.
