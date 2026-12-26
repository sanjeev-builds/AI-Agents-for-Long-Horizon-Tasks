# Results | 25 December 2026

## Live Qwen and Docker

The full configuration delivered three verified repairs across ten custom issues. It reproduced ten failures. Five of nine reached targets still failed on the last attempt. Four of four reached public regression suites passed. Three of four reached private suites passed. The expiry issue stopped before a candidate reached the target.

| Issue | Difficulty | Outcome | Executor calls | Qwen replies | Seconds |
|---|---|---|---:|---:|---:|
| discount | Simple | Verified | 11 | 1 | 17.140 |
| pages | Simple | Verified | 11 | 1 | 17.125 |
| inventory | Simple | Private rejection | 13 | 3 | 32.250 |
| config | Intermediate | Target failed | 13 | 3 | 25.500 |
| expiry | Intermediate | Protected test edit refused | 11 | 1 | 7.609 |
| serialize | Intermediate | Verified | 11 | 1 | 17.781 |
| date | Intermediate | Target failed | 13 | 3 | 27.187 |
| shipping | Complex | Target failed | 13 | 3 | 23.782 |
| dedupe | Complex | Target failed | 13 | 3 | 21.890 |
| invoice | Long horizon | Target failed | 19 | 3 | 31.594 |

Of 21 untrusted repair claims, 18 were rejected. One more model reply requested an unauthorized change and produced no claim. E recorded 128 executor calls, 22 model responses, 21,237 input and 1,514 output tokens, 12 replans and 36 retained stage instances. Seven blocked tasks reached three of four stages. Docker operations took 89.348 of 221.858 seconds across runs. This is measured check time, not the marginal cost versus removing verification.

## Main comparison with a conventional retry loop

L and E each ran once on the same ten case identities. L received only targeted feedback until external final scoring. E also checked regression and private behavior during repair. L delivered **4/10** and E delivered **3/10**. Discount, pages and serialization passed in both. Shipping passed in L alone. Neither configuration delivered the other six tasks.

| Metric | L | E |
|---|---:|---:|
| Reproduced | 10/10 | 10/10 |
| Target passed among reached issues | 6/10 | 4/9 |
| Regression passed among reached issues | 6/6 | 4/4 |
| Private passed among reached issues | 4/6 | 3/4 |
| Model replies | 18 | 22 |
| Executor tools | 124 | 128 |
| Input tokens | 14,808 | 21,237 |
| Output tokens | 1,224 | 1,514 |
| Local retries / replans | 8 / 0 | 0 / 12 |
| Container seconds | 87.532 | 89.348 |
| Total seconds | 180.141 | 221.858 |

The conventional loop produced six target-passing candidates. The final gate rejected inventory and expiry on private cases. A target-only stopping rule would have accepted two failures among those six. L made 18 proposal claims. Twelve were rejected in-loop and two by final scoring. The fact that E consumed 41.717 more seconds cannot be attributed to any one mechanism. No improvement in task success was observed. The two samples are small, unrandomized and run at different times.

## Matched exploratory subset

The denominators are two issues per row, discount and config. E is a subset of the preceding table. Do not count it twice.

| Arm | Verified | Replies | Executor calls | Replans | Repeated | Preserved | Runtime s | Docker s | Input + output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1/2 | 2 | 22 | 0 | 0 | 0 | 26.406 | 15.408 | 1366 + 150 |
| B | 2/2 | 2 | 22 | 0 | 0 | 0 | 34.124 | 23.078 | 1366 + 142 |
| C corrected | 1/2 | 4 | 44 | 2 | 6 | 0 | 43.437 | 22.610 | 2980 + 292 |
| D | 1/2 | 4 | 24 | 2 | 0 | 6 | 40.453 | 18.264 | 3557 + 308 |
| E | 1/2 | 4 | 24 | 2 | 0 | 6 | 42.640 | 19.203 | 3556 + 314 |

On config, C repeated six completed stage instances while D and E preserved six. All three failed. The repeated E proposal still treated explicit zero as absent. On invoice the model multiplied the sale quantity but retained a discount on a single unit. Inventory passed public tests and failed private cases. These examples show why final scoring and progress retention are distinct from generating the right repair.

## Separate evidence

The held-out receipt example selected test_refunds.py automatically, changed ledger.py, and passed targeted, full and private evaluation. It is excluded from the ten cases. The two scripted process experiments reproduced a rejected repair and recovered from a real child exit. The model did not generate those injected edits.

See [raw live trials](../../artifacts/phase3/live), [comparison](../../artifacts/phase3/comparison), [corrected C](../../artifacts/phase3/full-replay), [independent arithmetic](../../artifacts/phase3/recomputed.json) and [delivery replay](../../artifacts/phase3/all-deliveries.jsonl). Phase I and II results remain separate.

Across the 28 included benchmark observations (ten L, ten E and eight A through D), 12 deliveries were replayed in fresh containers. All 12 still passed. The held-out receipt delivery also passed a separate replay in the same file. Zero of those 12 benchmark deliveries failed this same-suite replay. This is a check for inconsistency and cannot exclude errors shared with the oracle.

## Separate follow-up on seven E failures

The revised interactive policy requested work orders after rejection and refused duplicate proposals. In this selected series, shipping was the only recovered issue. Config, inventory, invoice, date, dedupe and expiry remained blocked. The [independent reconstruction](../../artifacts/phase3/revision-audit.json) checked seven traces and replayed the shipping patch. Its first proposal clamped the subtotal but compared the original price. The next proposal used the inclusive threshold on the discounted subtotal. It took three model responses, 3,178 tokens, 13 executor calls, eight Docker checks and one replan. Invoice used 25 executor calls and five responses and remained unsolved. These data are excluded from the matched table because both selection and inference policy changed.

A [separate FastAPI process experiment](../../artifacts/phase3/live-crash3/result.json) recovered the live discount candidate without another model call or patch publication. This demonstrates one controlled interruption window.

The separate [local import trial](../../artifacts/phase3/staged-trial/events.jsonl) exercised the CLI staging and HTTP paths with shorter wording and three editable files. The candidate called refunded without importing it and later changed both checkout and ledger. Docker reported NameError twice. An intervening duplicate was rejected. The workflow stopped without delivery. An initial diagnostic mislabelled the runtime errors as assertion failures. Reclassification of 86 saved public checks changed six labels and zero pass or fail outcomes. Historical labels remain in the original logs.

The primary research question is unresolved. There is no reliable evidence of superiority, a significant effect, general software correctness or an isolated memory advantage. The small local model was capable of short exact edits and also repeated incorrect edits despite feedback.
