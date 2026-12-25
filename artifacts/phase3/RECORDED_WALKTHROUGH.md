# Recorded walkthrough | offline evidence

This file replays recorded observations only. No model or test process is running.

## 1. Qwen and Docker, receipt calculation

### heldout/transfer

| Sequence | Event | Observation |
|---|---|---|
| 15 | verification_completed | PASS Indexed test_refunds.py, test_sales.py, checkout.py, sales.py, validation.py |
| 23 | repository_check | baseline assertion failure in 2.25 s |
| 24 | verification_completed | PASS assertion failure |
| 58 | verification_completed | PASS Indexed test_refunds.py, test_sales.py, checkout.py, sales.py, validation.py |
| 62 | repair_attempt | Structured edit proposal |
| 65 | candidate_published | ledger.py patch 9151ff5feb368766 |
| 68 | repository_check | target pass in 2.406 s |
| 69 | repository_check | regression pass in 2.047 s |
| 70 | repository_check | private pass in 1.032 s |
| 71 | verification_completed | PASS reproduced, target, regression, private, snapshot |
| 73 | repository_check | target pass in 2.484 s |
| 74 | repository_check | regression pass in 1.937 s |
| 75 | repository_check | private pass in 1.031 s |
| 77 | task_completed | completed |

```diff
--- a/ledger.py
+++ b/ledger.py
@@ -1,4 +1,4 @@
 from sales import sold
 from returns import refunded
 def balance(rows):
-    return sold(rows) + refunded(rows)
+    return sold(rows) - refunded(rows)
```

## 2. Controlled incorrect proposal, real regression

### recovery2/fault

| Sequence | Event | Observation |
|---|---|---|
| 15 | verification_completed | PASS Indexed rules.py, test_existing.py, test_issue.py, service.py, notes.py |
| 23 | repository_check | baseline assertion failure in 2.172 s |
| 24 | verification_completed | PASS assertion failure |
| 42 | verification_completed | PASS Indexed rules.py, test_existing.py, test_issue.py, service.py, notes.py |
| 46 | repair_attempt | Structured edit proposal |
| 49 | candidate_published | rules.py patch 39568b3be842ca1b |
| 52 | repository_check | target pass in 2.078 s |
| 53 | repository_check | regression assertion failure in 2.156 s |
| 54 | verification_completed | FAIL reproduced, target, regression assertion failure |
| 58 | replan_applied | v2 preserved explore, reproduce, investigate |
| 60 | repair_attempt | Structured edit proposal |
| 63 | candidate_published | rules.py patch 0046f8829710e018 |
| 66 | repository_check | target pass in 2.344 s |
| 67 | repository_check | regression pass in 2.265 s |
| 68 | repository_check | private pass in 1.578 s |
| 69 | verification_completed | PASS reproduced, target, regression, private, snapshot |
| 71 | repository_check | target pass in 2.375 s |
| 72 | repository_check | regression pass in 2.125 s |
| 73 | repository_check | private pass in 1.078 s |
| 75 | task_completed | completed |

## 3. Scripted patch, actual process exit, fresh restart

### recovery2/crash

| Sequence | Event | Observation |
|---|---|---|
| 15 | verification_completed | PASS Indexed rules.py, test_existing.py, test_issue.py, service.py, notes.py |
| 23 | repository_check | baseline assertion failure in 2.203 s |
| 24 | verification_completed | PASS assertion failure |
| 42 | verification_completed | PASS Indexed rules.py, test_existing.py, test_issue.py, service.py, notes.py |
| 46 | repair_attempt | Structured edit proposal |
| 49 | candidate_published | rules.py patch 0046f8829710e018 |
| 51 | repository_check | target pass in 2.688 s |
| 52 | repository_check | regression pass in 1.937 s |
| 53 | repository_check | private pass in 0.953 s |
| 54 | journal_reconciled_verified | repair |
| 56 | repository_check | target pass in 2.297 s |
| 57 | repository_check | regression pass in 1.859 s |
| 58 | repository_check | private pass in 0.938 s |
| 60 | task_completed | completed |

## 4. Live public success and private rejection

### live/E-inventory

| Sequence | Event | Observation |
|---|---|---|
| 15 | verification_completed | PASS Indexed rules.py, notes.py, service.py, test_existing.py, test_issue.py |
| 23 | repository_check | baseline assertion failure in 1.859 s |
| 24 | verification_completed | PASS assertion failure |
| 42 | verification_completed | PASS Indexed rules.py, notes.py, service.py, test_existing.py, test_issue.py |
| 46 | repair_attempt | Structured edit proposal |
| 49 | candidate_published | rules.py patch 1c11067d71959933 |
| 52 | repository_check | target pass in 1.938 s |
| 53 | repository_check | regression pass in 2.078 s |
| 54 | repository_check | private private rejection in 0.906 s |
| 55 | verification_completed | FAIL reproduced, target, regression, private private rejection |
| 59 | replan_applied | v2 preserved explore, reproduce, investigate |
| 61 | repair_attempt | Structured edit proposal |
| 64 | candidate_published | rules.py patch 1c11067d71959933 |
| 67 | repository_check | target pass in 1.844 s |
| 68 | repository_check | regression pass in 1.766 s |
| 69 | repository_check | private private rejection in 0.922 s |
| 70 | verification_completed | FAIL reproduced, target, regression, private private rejection |
| 74 | replan_applied | v3 preserved explore, reproduce, investigate |
| 76 | repair_attempt | Structured edit proposal |
| 79 | candidate_published | rules.py patch 1c11067d71959933 |
| 82 | repository_check | target pass in 1.891 s |
| 83 | repository_check | regression pass in 1.766 s |
| 84 | repository_check | private private rejection in 0.922 s |
| 85 | verification_completed | FAIL reproduced, target, regression, private private rejection |
| 87 | task_blocked | blocked |

## 5. Recorded live shipping correction

Open [the event log](revision/shipping/events.jsonl) and [the final patch](revision/shipping/verified.patch).

| Sequence | What to show |
|---|---|
| 23 | Baseline assertion failure |
| 49, 52 | Clamp introduced, wrong price threshold retained, target still fails |
| 57, 59 | Explore, reproduce and investigate preserved. Model issues a revised work order |
| 65 | Comparison changed to subtotal >= 100 |
| 68 to 70 and 73 to 75 | Target, regression and private checks pass twice |
| 77 | Goal completed |

## 6. Recorded process interruption with a live edit

Open [the process record](live-crash3/result.json) and [the events](live-crash3/runs/run_99a9dca57bf44328/events.jsonl). Event 49 publishes the discount patch. The experiment deliberately exits the worker here. Events 52 to 54 show fresh checks after restart. Event 55 reconciles the journal. The final verification runs again before completion at event 61. A second resume was refused.

See [the comparison](../../FINAL_RESEARCH_RESULTS.md).
