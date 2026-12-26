# Experimental protocol | software suite 1.0

## Question

How often does the full configuration repair a bounded Python issue, and what cost or rework accompanies evidence checks? The second question is exploratory. There is no pre-registered comparative hypothesis test.

## Unit and population

Each trial pairs an issue, initial tree, suite, configuration and fresh run directory. benchmarks/phase3/cases.py generates ten small repositories. A public reproducer and an existing regression import a service which calls the faulty implementation. A separate table of input/expected-output pairs evaluates the service outside the candidate process. The invoice case adds billing, pricing and dispatch dependencies. Labels represent design complexity. They are not empirical difficulty scores. Tests were authored separately from the model's patches by the benchmark designer. There was no independent external annotation or blinded review.

The planner and model have no access to fixture-generation files. Only the selected tree enters Docker and only selected excerpts and diagnostic data reach Ollama. Public assertions are intentionally visible. Do not use these open fixtures to claim resistance to training contamination.

## Configurations

| ID | Change relative to common workflow | Sampling |
|---|---|---|
| L | Conventional single-agent repair loop with targeted feedback, up to two retries and external final scoring | All ten |
| A | Single model proposal, external scoring, no retry | discount and config |
| B | Same gate, up to two local retries, no replan | Same pair |
| C | Rebuild all four obligations on replan | Same pair |
| D | Preserve completed work on replan, run-local memory | Same pair |
| E | Add durable journal and adaptive policy to D | All ten, including the pair |

L was added after the initial analysis to give a conventional feedback loop the same three proposal opportunities. It shares the deterministic intake, hierarchy, isolated tools, state file and independent final evaluator. It lacks trusted memory retrieval, replanning and checkpoints. The stored rejected_claims field counts intermediate rejections only. For L, also count terminal failures after the target passed. L and E ran at different times. The prompts differ because E includes retrieved memory.

A is a single-proposal proxy. It does not implement an unrestricted conventional coding loop. All arms retain the independent scorer and fixed workflow for safety. This design cannot estimate the causal effect of removing verification. The pair was selected after seeing E outcomes. B happened to succeed on its first proposal for both cases. Its result cannot be credited to retries. C initially failed to discard completed obligations after an internal disk reload. The two original C trials are retained but excluded. The rerun in full-replay uses explicit full replay after reload. A, B and D remain from comparison.

The common model was local qwen2.5:7b, ID 845dbda0ea48, temperature 0. Ollama reported 4,096 context tokens. No random seed was pinned. Every trial used 300 seconds, 40 executor calls, up to 14 rounds, one worker and a maximum of three proposal opportunities except A. The same image ID, baseline digest, issue and private suite identity were compared for matched cases. Model cache state, other host activity and trial order were uncontrolled.

## Measures

- Verified issue success divides terminal completed deliveries passing the contract by included trials. Reproduction divides baseline failures by trials. Target, regression and private pass fractions use reached trials, with unreached stages reported separately. Per-stage figures use the last observed check at that stage.
- Rejected proposals count failed repair verifications after an executor claim. Final false completion means a delivered patch that fails re-evaluation against the same suite. A zero count cannot rule out latent defects. The trial-level false_completion field is only an internal consistency check. Use all-deliveries.jsonl for the post-hoc check.
- Tool calls count executor records. Docker checks are separate. Model responses and tokens use successful Ollama structured replies and usage fields. Missing/failed transport calls are not imputed. Context is measured in characters. Patch size is UTF-8 diff bytes. Runtime starts just before run_task. Verification seconds sum container execution times, including reproduction. They exclude some host-side verifier costs.
- Partial completion counts distinct successful stages. Preservation counts each retained obligation per replan, including a second retention of the same stage. Repetition counts already completed stages performed again. Unauthorized attempts count denied writes. Permanent retry waste and actual crash recovery lack a broad matched sample. The controlled recovery driver measures process IDs, lease exclusion, candidate digests and publication count separately.

## Reproduction and exclusions

Use FINAL_DEMONSTRATION_GUIDE.md. Each root has dataset.json, inputs, per-run trial.json, issue.json, events.jsonl, task_state.json, snapshots and summary.json. SQLite exists where enabled. recalculate.py checks trial membership, uniqueness, event sequence, usage, hashes and summary arithmetic. audit_delivery.py runs new Docker checks against accepted trees without invoking the planner or reusing the completion decision. These checks share runner code and test data. They are not independent ground truth beyond those cases.

The smoke run, UI exercises, held-out transfer example, crash experiments, earlier data domains and discarded C trials are excluded from the primary ten-case sample. No SWE-bench dataset was downloaded.

## Post-hoc revision experiment

After the matched comparisons, revision.py ran a new workflow on the seven E failures. It enables one structured amendment before each subsequent proposal. It also rejects verbatim duplicate edits. It retains three proposal opportunities but can spend up to two additional model calls on amendments. The issue set was selected using observed failures. audit_revision.py reconstructs each observation from events, compares the source hashes, issue, image and suite with E and replays successful deliveries. It requires the original cohort. The revision results are never added to an arm of the main comparison. The interactive API and repository_task CLI enable revisions by default. The benchmark driver retains the original policy for reproducibility.
