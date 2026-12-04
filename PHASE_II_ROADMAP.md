# Phase II roadmap

The original deep audit deferred these features. Subsequent
[goal-contract remediation](GOAL_CONTRACT_REMEDIATION.md) implemented the bounded
revenue_v1 contract and resolved U01/U02. The remaining proposals below are future
work; item 1 now means generalizing the working pattern to other domains.

## 1. Immutable goal-level contracts

Extend the implemented revenue contract pattern. Supply caller-validated output paths,
schemas, semantic checks, source identities/hashes, rounding and freshness policy
independently of model plans. Persist contract identity/version. Plans may refine
steps but cannot remove obligations. Final completion rechecks all obligations,
including after replanning. Bind workspace and verified artifact bytes explicitly
instead of guessing roots or trusting output metadata.

Gate: source-only plans, irrelevant output, omitted requirements, renamed subtasks,
weakened replans and mutations between verification/commit all fail closed. Do not
make keyword heuristics the authority for user intent.

## 2. Stronger state durability

Define supported writer/readers and revision semantics. Use transactional storage
or OS locks/CAS, retain exclusive initialization, and make state/event publication
coherent through a journal/outbox. Specify fsync and filesystem guarantees.

Gate: real multi-process mutation, stale writes, truncated state, disk/write failures
and process death at commit boundaries preserve or explicitly reject state. Atomic
rename alone is not power-loss-safe journaling.

## 3. Genuine crash resume

Persist in-flight attempt/tool intent before side effects, outcomes and verified
artifact identities afterward. Define idempotency keys. On restart reconcile
intent/outcome/evidence, reverify completed contracts and retry only safe unfinished
effects. Record interruptions without inventing outcomes.

Gate: kill/restart real subprocesses during planning, file writes, verification and
commit; demonstrate no duplicate destructive effects, coherent history, bounded
retries and retained verified progress. Reject incompatible contracts/configuration.

## 4. Full resource accounting

Track selected tools separately from infrastructure listings, verifier reads,
hashing, state/log I/O, model requests/tokens and input/output bytes. Define strict
versus cooperative limits. Add isolated cancellable workers only where strict
deadlines justify them; publish outputs transactionally.

Gate: zero/exact/over-limit cases during plan/retry/replan/tool/verification; interrupted
operations retain accounting and cannot commit success after exceeding strict limits.

## 5. More domains and longer horizons

Introduce explicit verifier interfaces and contracts per domain, starting with
schema-constrained transformations, then multi-file workflows. Specify evidence for
subjective outputs rather than executor self-grading. Separate data from instructions
and restrict immutable-input writes. Add dependency graphs when tasks require them.

Increase horizon systematically: more dependent requirements, delayed failures,
changing context and reuse of verified progress. Record model digest, prompts,
workspace and budget configuration. Each domain must pass earlier contract and
durability gates before scaling.

## 6. Comparative evaluation

Freeze datasets/contracts, model digest, prompts, budgets and hardware. Compare
direct execution, plan-and-execute without independent verification, and the full
verification/memory/replanning loop under comparable resources. Add ablations for
verified memory and selective replanning. Use held-out tasks and repeated live
trials; distinguish scripted control tests from model-quality experiments.

Measure contract success, false completion, false rejection, recovery after faults,
preserved work, resume correctness, cost, latency, resource overshoot and failure
classes. Publish denominators, confidence intervals and domain/horizon variation.
Do not claim benchmark superiority or a reliability percentage before experiments.

## 7. Maintainable packaging

After correctness gates pass: lock dependencies, record model metadata, document
OS/filesystem assumptions, add lightweight CI with explicit live-test availability,
standardize error contracts/trust labels, consolidate diagnostics into assertions,
and clean stale comments/imports separately from release fixes. UI, distributed or
multi-agent machinery and performance optimization require measured justification.
