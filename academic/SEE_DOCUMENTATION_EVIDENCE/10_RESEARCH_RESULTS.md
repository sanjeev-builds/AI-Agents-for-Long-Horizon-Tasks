# Research evidence and results

**Question.** On matched local software issues, does adding verified progress retention, memory, checkpoints and adaptive replanning to a local repair workflow improve independently accepted deliveries relative to a targeted-feedback loop? Secondary outcomes are private rejection, repeated work, restart behavior, tokens and time.

**Finding.** In the observed ten pairs the conventional loop delivered four repairs. AAFLHT delivered three, used 6,719 more tokens and took 41.717 more seconds. No superiority was demonstrated. The clearest contributions are observable decisions about incorrect work and recovery after a specified interruption.

## Protocol

The version 1.0 [case generator](code_snippets/cases.py.txt) creates ten authored Python snapshots. Each includes an issue, faulty source, a public reproducer, an existing regression and separate private examples. Public tests typically call a service importing the implementation. Invoice adds billing, pricing and dispatch. Difficulty labels describe design intent. No external GitHub sample or SWE-bench run is represented.

Each arm started fresh with the same issue text, initial manifest, suite, image, qwen2.5:7b and temperature 0. Both used deterministic navigation, four milestones, an isolated runner, up to 300 seconds and 40 executor calls. At most three patch opportunities were allowed. L received targeted feedback with up to two retries and external final evaluation. E evaluated more behavior during repair and allowed two replans with run-local memory, checkpoints and adaptive policy. The common final evaluator also applies to L. Only proposals used inference in this comparison. L was added later, and the run order was not randomized.

The primary metric is independently verified terminal completions divided by **all** issues assigned to that arm. A candidate can pass the target, then fail private acceptance. The checks dictionary records the last result reached for each phase. A missing phase is unreached. Token total sums prompt_eval_count and eval_count across repair_attempt events. Elapsed time sums recorded per-trial seconds measured after build_run. Timings are stored observations, not reconstructable wall-clock reruns. Tool counts and Docker invocations are distinct. Retained and repeated units are stage instances across revision events.

## Paired live comparison · 25 December 2026

| Measure | L · conventional | E · AAFLHT |
|---|---:|---:|
| Reproduced baseline | 10/10 | 10/10 |
| Target passed among reached | 6/10 | 4/9 |
| Regression passed among reached | 6/6 | 4/4 |
| Private passed among reached | 4/6 | 3/4 |
| Accepted among all assigned | 4/10 | 3/10 |
| Prompt + output | 14,808 + 1,224 | 21,237 + 1,514 |
| Total tokens | 16,032 | 22,751 |
| Model replies / executor calls | 18 / 124 | 22 / 128 |
| Retries / replans | 8 / 0 | 0 / 12 |
| Recorded check seconds | 87.532 | 89.348 |
| Total seconds | 180.141 | 221.858 |

[Comparison](benchmark_charts/01-comparison.svg) · [Outcome matrix](benchmark_charts/02-outcomes.svg) · [Gates](benchmark_charts/03-gates.svg) · [Editable source data](benchmark_charts/paired-trials.csv)

| Issue | L verdict | E verdict | L / E tokens | L / E seconds |
|---|---|---|---:|---:|
| discount | Verified | Verified | 770 / 902 | 13.657 / 17.140 |
| pages | Verified | Verified | 728 / 871 | 13.703 / 17.125 |
| serialize | Verified | Verified | 794 / 928 | 14.500 / 17.781 |
| shipping | Verified | Target failed | 810 / 3,009 | 16.109 / 23.782 |
| inventory | Private rejection | Private rejection | 706 / 2,796 | 13.781 / 32.250 |
| expiry | Private rejection | Protected edit refused | 721 / 860 | 15.453 / 7.609 |
| config | Target failed | Target failed | 2,505 / 2,968 | 24.407 / 25.500 |
| date | Target failed | Target failed | 2,718 / 3,391 | 21.796 / 27.187 |
| dedupe | Target failed | Target failed | 2,531 / 2,976 | 20.750 / 21.890 |
| invoice | Target failed | Target failed | 3,749 / 4,050 | 25.985 / 31.594 |

L had 18 proposal claims, 12 intermediate rejections and two further private failures at final scoring. Inventory and expiry show the consequence of stopping at public success. E had 21 claims and 18 rejections. One extra response attempted a protected edit. The inventory private process returned normally but its outputs did not match the host oracle. E retained 36 stage instances across 12 replans. This did not make the repeated proposals correct.

## Smaller live comparison

Discount and config only. E is already counted above. Original C observations from comparison/C-* were excluded because completed state was silently reused. Corrected C comes from full-replay/C-*.

| Arm | Intervention | Verified | Tools | Repeated / preserved | Tokens | Seconds |
|---|---|---:|---:|---:|---:|---:|
| A | One proposal | 1/2 | 22 | 0 / 0 | 1,516 | 26.406 |
| B | Local retries after full checks | 2/2 | 22 | 0 / 0 | 1,508 | 34.124 |
| C | Corrected full rebuild | 1/2 | 44 | 6 / 0 | 3,272 | 43.437 |
| D | Selective reuse with memory | 1/2 | 24 | 0 / 6 | 3,865 | 40.453 |
| E | D plus journal and adaptive policy | 1/2 | 24 | 0 / 6 | 3,870 | 42.640 |

Config still failed in C, D and E. D used fewer executor calls than C while consuming more tokens. B solved both on its first attempts, so retries cannot explain its result. [Recorded delivery replay](raw_results/all-deliveries.jsonl) accepted 12/12 benchmark patches from the 28 included observations plus one separate receipt patch. A same-suite replay can detect inconsistency but cannot find every oracle error.

## Separate live evidence outside those denominators

- **Receipt transfer.** [Trace](raw_results/heldout/transfer/events.jsonl) event 23 compares 11.50 with expected 8.50. The index selected test_refunds.py. One 3,289-character context, 1,383 prompt tokens and 61 output tokens yielded a [ledger patch](raw_results/heldout/transfer/verified.patch) changing addition to subtraction. Events 68–70 and 73–75 passed twice, including three public tests. Nineteen executor calls and seven Docker invocations occurred. The repeat delivered the same diff. The separate [database summary](raw_results/transfer-persistence.json) shows four verified semantic memories, one procedural record, nine checkpoints and four committed journal entries.
- **Revised policy.** A [selected follow-up](raw_results/revision-audit.json) revisited the seven E failures with an extra work-order request and duplicate suppression. Only shipping succeeded. [Events](raw_results/revision/shipping/events.jsonl) 49 and 52 show an incomplete clamp and failed target. Event 57 retained explore, reproduce and investigate. Event 59 added a work order. The [next edit](raw_results/revision/shipping/verified.patch) at 65 used subtotal ≥ 100. Two check rounds passed. Three replies used 3,178 tokens, 13 executor calls and eight Docker runs. This 1/7 cannot be added to E.
- **Staged import.** Shorter wording and narrower scope led to a missing name, a rejected duplicate and a failed two-file candidate. No verified patch. Six historical diagnostic labels changed across 86 stored checks with no changed verdict.
- **Live model and controlled termination.** [Process record](raw_results/live-crash3/result.json) and [events](raw_results/live-crash3/runs/run_99a9dca57bf44328/events.jsonl) show PID 118256 exiting at publication with code 74 and PID 148244 completing. Event 49 published, 50 resumed from surviving state, 51 recovered one tool call, 52–54 rechecked, 55 reconciled the journal, 60 recorded the same output digest as result.json and 61 completed. One reply, one publication, eleven tools and duplicate resume refused. FastAPI TestClient ran inside each process. Browser continuity was not tested.

## Controlled and historical records

The [scripted Docker fault trace](raw_results/recovery2/fault/events.jsonl) deliberately passed a target then failed public regression at 53. Three stages survived and completion occurred at 75. The separate scripted crash used exit 73 with equal before/after hashes. These edits came from a driver. The older [Phase II ablation](raw_results/historical_scripted/phase2_ablation_summary.json) used 16 tasks across four domains and eight configurations, 128 scripted trials. Its E_phase2_aaflht verified 10/16 in that design. The older 48-trial synthetic study, CSV demos and Ollama integration checks are outside the software pilot. No arm labels or counts should be pooled across these designs.

## Reproducibility and threats

After extraction run `python -B raw_results/audit.py` from this package. The portable check binds event hashes, usage, outcomes, pair identities, case tables, replay patch hashes and live restart counts to the packaged rows. In the original checkout `python -B benchmarks/phase3/recalculate.py artifacts/phase3` additionally checks workspace trees, pointers and patch digests. The latter was run read-only and matched [freeze-recalculated.json](raw_results/freeze-recalculated.json). The archived logs retain the original diagnostic labels.

Single model, ten authored pairs, one observation per arm, uncontrolled cache/host load, visible public tests and bundled mechanisms prevent causal and broad comparative conclusions. The author also designed the evaluator. Private inputs enter the candidate process. Finite examples do not establish correctness for every input. One successful publication window cannot support a general crash-safety claim. The successful receipt had only one model turn. These constraints motivate repeated, externally reviewed tasks with isolated interventions.
