# Faculty demonstration guide

Open PowerShell at C:\Users\Sanjeev\Desktop\STACK\AAFLHT. Use a fresh output directory each time. Scripts refuse to overwrite earlier trials.

## Preflight

```powershell
$env:PYTHONPATH = 'src'
$demo = "artifacts/phase3/demo-" + (Get-Date -Format yyyyMMdd-HHmmss)
docker desktop start
docker version
docker image inspect aaflht-runner:offline-311 --format '{{.Id}}'
ollama list
```

The measured runner ID begins with sha256:0be92e3d24f3. The machine has Python 3.12, local qwen2.5:7b, frontend dependencies and a Python 3.11.15/pytest 9.1.1 Docker runtime. If the runner is absent, stop the live demonstration. The launcher does not pull anything. A portable recipe is in benchmarks/phase3/Dockerfile for a separately approved setup. A rebuilt image is a different experimental environment.

## Launch the application

Use separate terminals for the API and UI. The following pair avoids the previously occupied development ports.

```powershell
$env:PYTHONPATH='src'
python -B -m uvicorn api.main:app --host 127.0.0.1 --port 8138
```

```powershell
Set-Location frontend
npm.cmd run dev -- --mode qa --port 5188 --strictPort
```

Open [Agent World](http://127.0.0.1:5188). Choose Repository Studio. If a previous run is selected, choose New repair. Start the discount case. Wait for the verified patch link. Inspect Changes, Imports, Evidence and the Docker checks. Open Agent World and select Present. The timeline follows recorded events. Exit presentation before using sidebar navigation. Existing data-domain rehearsal remains under New Workflow.

## Demo 1 | Live local repair

```powershell
python -B benchmarks/phase3/transfer.py "$demo/heldout"
Get-Content "$demo/heldout/transfer/verified.patch"
```

Ask faculty what should happen when a customer receives a refund. Show the failing value, the service-to-ledger dependency, the one-line edit, three public passes and private verdict. The original recorded run is artifacts/phase3/heldout/transfer. A rerun can fail. If no patch appears, inspect events.jsonl and task_state.json. Never substitute an older patch for the output of the current run.

For a new local task, prepare a small authorized Python folder, one public failing test and a separate UTF-8 JSON suite. The suite names a function accepting JSON positional arguments and lists pairs of arguments and expected return values. See the transfer generator. Use the following command to stage the supplied example without modifying its source.

```powershell
python -B scripts/repository_task.py artifacts/phase3/heldout/returns artifacts/phase3/heldout/acceptance.json --issue "Refunds must reduce the receipt balance. Preserve validation and formatting." --target test_refunds.py --allow ledger.py checkout.py returns.py
```

Refresh Repository Studio and choose the printed local key. This shorter issue and narrower editable scope differ from the transfer demonstration. An observed API trial reached a NameError and was blocked. Use it to explain why a new run needs its own evidence. To run directly, append --run "$demo/local". Staging persists a filtered copy under workspace/repository_imports. Review source for credentials first. Never stage the private suite inside the source folder.

## Demo 2 | A live incorrect repair and recovery

Read [the recorded shipping trace](../raw_results/revision/shipping/events.jsonl). Compare events 49 and 65. The first change clamps negative totals but still grants free shipping using the original price. Event 52 rejects the candidate. Event 57 preserves three milestones. The revision applies the inclusive threshold to the discounted subtotal. Events 68 through 75 contain two rounds of successful checks. This happened during a separate exploratory rerun. A fresh model run may differ.

## Demo 3 | A real process interruption

```powershell
python -B -m scripts.repository_crash "$demo/live-crash"
Get-Content "$demo/live-crash/result.json"
```

A dedicated FastAPI test process exits immediately after the first model-generated candidate is published. A fresh process calls the resume endpoint. Show both PIDs, the candidate digest, a single publication and the refusal to resume again. This is deliberate fault injection using real inference and Docker. If Qwen fails to publish, the experiment fails.

## Controlled alternatives for demos 2 and 3

```powershell
python -B benchmarks/phase3/recovery.py "$demo/recovery"
Get-Content "$demo/recovery/results.json"
```

The fault run deliberately submits a constant answer. Show target success, regression rejection, the three preserved IDs and the corrected delivery. The crash run deliberately terminates a dedicated child after publication. Compare the process IDs and candidate hashes and show the journal_reconciled_verified event. No student or unrelated process is killed. Both use scripted proposals and real Docker checks.

## Demo 4 | Audit the results

```powershell
python -B benchmarks/phase3/recalculate.py artifacts/phase3
python -B benchmarks/phase3/audit_delivery.py artifacts/phase3 "$demo-deliveries.jsonl"
```

Recalculation is offline. On the original workstation, before new builds, run `python -B scripts/check_phase3_archive.py` to compare local files with the frozen inventory. The inventory includes a local backup and generated files. Later builds and edits can change their hashes. Delivery replay needs the local runner. Research Lab separates software results from earlier domains. Show the rejected inventory case and contrast C and D on config. Keep one-proposal and conventional-loop results distinct.

## Repeat the experiment in a new tree

```powershell
python -B benchmarks/phase3/run.py "$demo/live" --cases 9 4 1 7 2 3 5 6 8 0
python -B benchmarks/phase3/run.py "$demo/comparison" --configs ABCD --cases 4 0
python -B benchmarks/phase3/run.py "$demo/full-replay" --configs C --cases 4 0
python -B benchmarks/phase3/run.py "$demo/loop" --configs L --cases 9 4 1 7 2 3 5 6 8 0
python -B benchmarks/phase3/recalculate.py $demo
# Separate post-hoc series. The audit requires the original list of seven E failures.
python -B benchmarks/phase3/revision.py "$demo/revision"
python -B benchmarks/phase3/audit_revision.py artifacts/phase3
```

The separate full-replay root reproduces the corrected analysis layout. The first C pair is excluded by convention. To audit the new deliveries also run Demo 1 under that same $demo root. Never pool the corrected and historical C records.

## Validation

```powershell
python -B -m pytest -m "not live_llm"
python -B -m pytest -m live_llm
python -B scripts/verify_repository_sandbox.py "$demo/probes"
Set-Location frontend
npm.cmd test
npm.cmd run build
node tests/repository.mjs "qa-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

Run the browser test with the QA servers active. It starts a real discount trial. Run the sandbox cleanup check without other repository containers active.

## Offline fallback

Open [the recorded walkthrough](../raw_results/RECORDED_WALKTHROUGH.md), [the captured interface](../screenshots/10-verified-discount-diff.png) and [the results](FINAL_RESEARCH_RESULTS.md). Label these recorded evidence. No live inference or execution occurs while reading them.
