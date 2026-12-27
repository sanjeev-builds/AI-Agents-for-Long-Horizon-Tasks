# Five-minute demonstration

Use the original workstation for live execution. The ZIP supports a fully recorded walkthrough. The commands below are rehearsal instructions for a future demonstration. They were not used to start another repair during collection.

## Before the examiner arrives

Prepare tabs for Studio, the [discount screen](screenshots/10-verified-discount-diff.png), [inventory trace](raw_results/live/E-inventory/events.jsonl), [shipping trace](raw_results/revision/shipping/events.jsonl), [restart result](raw_results/live-crash3/result.json) and [comparison](benchmark_charts/01-comparison.svg). Use a local text viewer for JSONL. Each line corresponds to seq in these records.

From the repository root in PowerShell, check the existing services and runner.

~~~powershell
docker version
docker image inspect aaflht-runner:offline-311 --format '{{.Id}}'
ollama list
~~~

Look for the Linux engine, image beginning sha256:0be92e3d24f3 and qwen2.5:7b. If the runner or model is unavailable, use the recorded route. Do not install, rebuild or weaken isolation during the presentation.

For live mode use separate terminals from the checkout root. Keep both services on loopback.

~~~powershell
$env:PYTHONPATH = 'src'
python -B -m uvicorn api.main:app --host 127.0.0.1 --port 8138
~~~

~~~powershell
Set-Location frontend
npm.cmd run dev -- --mode qa --port 5188 --strictPort
~~~

Open http://127.0.0.1:5188. The QA proxy points to 8138. Use only an approved example. The application creates a new local run. Do not apply any patch to the original source.

## Presentation sequence

| Time | Action | What to say or check |
|---|---|---|
| 0:00–0:35 | Open Repository Studio → New repair if needed. Select discount | “A discount should decrease the price. I need a reproducible failure and a patch that preserves other behavior.” |
| 0:35–1:10 | Confirm Docker and start once. Note the new run identity or status | “The contract fixes the target, scope, original snapshot and evaluator.” Prior evidence below the launch form may belong to a previous run |
| 1:10–1:55 | Show Imports, Changes and Evidence. Expand the baseline check | “The test fails first. A successful run must show target, regression and private passes.” If blocked, explain the actual failure and switch to labelled records |
| 1:55–2:30 | Open Agent World → Present. Move the timeline and leave Present before sidebar navigation | “This timeline is playback. The latest snapshot is separate.” Show the verified patch only when the current run actually has one |
| 2:30–3:05 | Announce recorded evidence. Open inventory lines 52–54 | “The target and regression passed. Private values disagreed with the host. A normal exit was insufficient.” |
| 3:05–3:45 | Open recorded shipping 49, 52, 57, 59, 65 and 68–75 | “A rejected edit left three valid stages. The revision used discounted subtotal and an inclusive threshold.” This is the selected follow-up |
| 3:45–4:20 | Show live-crash3 result and [events](raw_results/live-crash3/runs/run_99a9dca57bf44328/events.jsonl) 49–61 | “Two processes, one publication, one reply and eleven tools. State survived. The journal was reconciled.” No process termination is needed on stage |
| 4:20–5:00 | Open Research Lab and the paired chart | “L delivered four, E three. E also used more tokens and time. The evidence supports rejection and recovery mechanisms. The comparative hypothesis remains open.” |

## Offline or blocked route

Announce “I am showing a recorded run from 25 December 2026.” Use images 08 → 09 → 10 → 11 → 12. For a second example open [receipt events](raw_results/heldout/transfer/events.jsonl) at 23, 62 and 68–77, then the [accepted patch](raw_results/heldout/transfer/verified.patch). Continue with inventory, shipping, restart and the chart. If the current run fails or remains pending, keep that outcome visible and name the recorded example separately.

For the shorter internship demo use the first two minutes, the inventory contrast and one authentic personal reflection. When finished, stop only the demo servers you started. Preserve run outputs.
