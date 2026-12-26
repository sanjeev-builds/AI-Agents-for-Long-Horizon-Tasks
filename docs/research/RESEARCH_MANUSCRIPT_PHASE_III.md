# Evidence-gated software repair with a local language model: a multi-module pilot study

**Sanjeev Kumar**  
School of Computer Science and Engineering, REVA University, Bengaluru, India  
R23EA106 · B.Tech CSE (Artificial Intelligence and Machine Learning) · 2026–27  
Individual project manuscript draft · CAIML_Nimrita_Koul_3_PS_212  
Faculty Guide Dr. Shashikala N · Centre Lead Dr. Nimrita Koul

## Abstract

A coding agent must decide whether a proposed edit resolves an issue without breaking existing behavior. This pilot evaluates a local Python maintenance system that separates edit proposals from acceptance, preserves verified progress and records restartable state. We use ten custom multi-module issues, one local model and a common external evaluator. The proposed configuration delivered three verified patches. A conventional targeted-feedback loop delivered four. Two of the six target-passing candidates in the latter configuration failed additional private checks. A smaller comparison demonstrated less repeated work after selective replanning, without improving the number of solved tasks. Controlled process termination also demonstrated recovery after patch publication. The findings support the feasibility of specific safeguards. They do not establish a general reliability advantage.

**Index terms** — software maintenance, agent evaluation, regression testing, persistent state, local inference.

## I. Problem and questions

A long task involves dependent actions whose evidence can become stale. For example, a test may pass before a change to an imported module. The central research question is whether hierarchical planning, immutable contracts, independent checks, memory, checkpoints and selective replanning improve issue resolution over a conventional model loop. Secondary questions concern false completion, repeated work, restart behavior, cost and small-model failure modes.

We distinguish three outcomes. A proposal is an untrusted edit. An accepted delivery passes the prescribed checks. A correct general implementation would satisfy all intended behaviors, including untested ones. This study measures the first two.

## II. Related work

ReAct [1] studies the interaction of reasoning and actions in language-model agents. Reflexion [2] studies feedback expressed in language and retained for subsequent attempts. These precedents motivate tool interaction and persistent feedback. In AAFLHT, verifier evidence and untrusted observations have distinct storage roles.

SWE-bench [3] frames repository maintenance through real issues and associated code changes. SWE-agent [4] studies how interfaces for navigating, editing and testing code affect agent performance. The present project uses a deliberately smaller environment with fixed operations, filtered Python snapshots and a local 7B model. It does not reproduce the scale, task distribution or results of those studies. The integration and pilot measurements are the scope of the contribution.

## III. System

The existing orchestrator binds an issue, allowed files, baseline manifest, test target, private suite digest, image ID and execution limits. Four milestones cover exploration, reproduction, investigation and repair. A static index connects local imports and ranks source excerpts. A bounded JSON prompt contains the issue, selected public code, recent feedback and, where enabled, memory summaries. A local qwen2.5:7b response specifies exact source replacements.

Candidate publication uses a new generation and a single pointer change. No model action can request a host shell. Fresh, network-disabled containers run targeted and public regression tests. Private input arguments are supplied to a separate runner. Expected results remain outside the candidate process. The verifier compares outputs and recomputes hashes. The state store prevents a successful executor report from committing goal completion directly.

The controller can retain verified obligations during plan revision. A SQLite journal records incomplete actions. If a worker dies after publication, recovery rechecks the candidate before retrying the edit. The full implementation is mapped in [the reference guide](../architecture/IMPLEMENTATION_REFERENCE_MAP.md).

## IV. Method

Each generated issue has an initial multi-module snapshot, a public reproducer, a public regression and private input/output cases. We ran the full configuration E and the targeted-feedback loop L once each on all ten issues. L shares the safety harness and final evaluator. It can retry failed targeted checks without persistent memory retrieval, new plans or checkpoints. Both configurations used temperature zero, the same local model, a 300-second budget, 40 executor calls and at most three proposal opportunities. Tool scheduling was deterministic. Only patch generation was model-driven.

Four additional configurations used two common issues each. A allowed one proposal. B allowed local retries after full verification. C rebuilt the plan after failure. D preserved verified work and used run-local memory. The first C implementation inadvertently reloaded completed tasks. Both affected observations were retained and excluded from the analysis. The corrected C condition was run again. Controlled fault injection and restart experiments used scripted patches and genuine containers. They are reported separately.

Primary outcome is the number of independently accepted deliveries divided by all included issues. Additional observations include rejected claims, tool calls, tokens, time, repeated stages and process reconciliation. [The protocol](BENCHMARK_METHODOLOGY.md) defines denominators and exclusions.

## V. Results

| Observation over ten cases | L | E |
|---|---:|---:|
| Baseline failures reproduced | 10 | 10 |
| Verified issues | 4 | 3 |
| Model replies | 18 | 22 |
| Total input and output tokens | 16,032 | 22,751 |
| Executor calls | 124 | 128 |
| Elapsed seconds | 180.141 | 221.858 |

Both configurations repaired discount calculation, pagination and serialization. Only L repaired shipping. In L, six issues reached a passing target and regression, but two failed the private checks. This directly illustrates the risk of stopping at visible test success. In E, 18 of 21 candidate success claims were rejected. One attempted change to a protected test was refused before a candidate was accepted for evaluation.

In the two-case comparison, corrected C repeated six verified stages and D preserved six. Each solved one issue. This observation separates saved work from improved repair accuracy. B solved both cases on its first proposals. The design cannot credit retries for this outcome.

A separate transfer example selected the refund test, corrected the sign in a ledger computation and passed a three-test public suite and private evaluation. A separate scripted worker exited after publication. The replacement process checked the same candidate digest and completed without republishing it. A further process experiment used an actual Qwen edit and two FastAPI application processes with an in-process HTTP test client. It completed with one publication and eleven recorded tools. These demonstrations are outside the primary sample.

After the comparison, we added a separate model request for a structured revision after rejection and disallowed exact duplicate proposals. We reran the seven E failures. Only shipping completed. Its first change kept the incorrect price comparison. The second used the discounted subtotal and the inclusive threshold. This exploratory series has a selected sample and a different inference budget. It cannot be pooled with E.

## VI. Interpretation and threats to validity

No reliability advantage was measured for E. The system spent more time and tokens and solved one fewer issue. Configuration changed several mechanisms at once. Trial order, model caching, host workload and nondeterminism were uncontrolled. The observed differences do not identify causal effects. In particular, no isolated quantitative conclusion follows for memory, checkpointing or adaptive retry avoidance.

The generated tasks share structure and are author-selected. An external evaluator can still share mistakes with the benchmark designer. Passing finite public and private cases cannot establish general correctness. Private inputs are visible during evaluation. Public test execution can be affected by adversarial code. The recovery experiments cover one failure window using scripted and model-generated edits. The successful receipt example includes many deterministic operations and a single model call. It provides limited evidence about prolonged model reasoning.

## VII. Reproducibility and conclusion

The [demonstration guide](../../FINAL_DEMONSTRATION_GUIDE.md) gives the Windows commands. The [results](FINAL_RESEARCH_RESULTS.md) link raw observations, failed runs, independently recalculated summaries and a replay of delivered patches. Earlier CSV, JSON and document demonstrations are excluded from software success counts.

The pilot demonstrates a functioning bounded software maintenance workflow and evidence-based rejection. Improving diagnosis after repeated failures, collecting external tasks and running repeated matched trials are necessary before making broader claims.

## References

[1] S. Yao et al., “ReAct: Synergizing Reasoning and Acting in Language Models,” arXiv:2210.03629, 2022, revised 2023. [Author record](https://arxiv.org/abs/2210.03629).

[2] N. Shinn, F. Cassano, A. Gopinath, K. Narasimhan and S. Yao, “Reflexion: Language Agents with Verbal Reinforcement Learning,” Advances in Neural Information Processing Systems, 2023. [Conference proceedings](https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html).

[3] C. E. Jimenez et al., “SWE-bench: Can Language Models Resolve Real-World GitHub Issues?” arXiv:2310.06770, 2023, revised 2024. [Author record](https://arxiv.org/abs/2310.06770).

[4] J. Yang et al., “SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering,” Advances in Neural Information Processing Systems, 2024. [Conference proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/5a7c947568c1b1328ccc5230172e1e7c-Abstract-Conference.html).
