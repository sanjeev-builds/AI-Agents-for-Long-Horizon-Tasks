# AAFLHT — Agent World

**AI Agents for Long Horizon Tasks**  
Sanjeev Kumar · R23EA106 · Individual Major Project  
B.Tech CSE (Artificial Intelligence and Machine Learning) · REVA University · 2026–27  
Problem statement CAIML_Nimrita_Koul_3_PS_212  
Faculty Guide Dr. Shashikala N · Centre Lead Dr. Nimrita Koul

## What works today

Agent World takes an approved local Python snapshot and an issue, ranks relevant code, reproduces a failing public test and asks local Qwen for exact edits. The existing orchestrator schedules milestones and keeps the original contract. Fresh Docker containers check the target, regression suite and private cases. Only an independently accepted candidate produces a verified patch. Review and apply it separately. The original folder stays untouched.

**This is a bounded research demonstrator.** On ten generated issues, AAFLHT delivered three verified repairs and a conventional targeted-feedback loop delivered four. Both reproduced all ten failures. Two of the conventional loop's six target-passing candidates failed private evaluation. [Read the results and exclusions](FINAL_RESEARCH_RESULTS.md) before drawing conclusions.

[Engineering audit](FINAL_PHASE_III_ENGINEERING_AUDIT.md) · [Requirements and gates](FINAL_REQUIREMENT_TRACEABILITY.md) · [Faculty guide](FINAL_DEMONSTRATION_GUIDE.md) · [Recorded evidence](artifacts/phase3/RECORDED_WALKTHROUGH.md)

![Repository Studio showing a verified discount patch](artifacts/phase3/browser7/patch.png)

## Run on the measured Windows workstation

Use PowerShell from the project root. Python dependencies are described in pyproject.toml including the api and dev extras. The frontend uses the packages in frontend/package-lock.json. The recorded environment already has these dependencies, Chrome, Docker Desktop, Ollama with qwen2.5:7b and a dedicated Linux image. No paid service is required.

```powershell
$env:PYTHONPATH = 'src'
docker version
docker image inspect aaflht-runner:offline-311 --format '{{.Id}}'
ollama list
python -B -m uvicorn api.main:app --host 127.0.0.1 --port 8138
```

Open a second PowerShell window at the project root.

```powershell
Set-Location frontend
npm.cmd run dev -- --mode qa --port 5188 --strictPort
```

Open [Agent World](http://127.0.0.1:5188) and select **Repository Studio**. Start the discount case and inspect the public failure, diff, imports, final evidence and container output. Select **Agent World → Present** for the projector. The original launcher `.\start_aaflht.ps1` uses ports 8000 and 5173. The offline option `.\start_aaflht.ps1 -Offline` supports controlled data demonstrations. Use [the recorded walkthrough](artifacts/phase3/RECORDED_WALKTHROUGH.md) for software repair without running a model.

If Docker is stopped, start Docker Desktop and wait for the Linux engine. If the local image or model is missing, stop the live demonstration. The [sandbox notes](SECURITY_AND_SANDBOX_DESIGN.md) explain the cached image and portability limits. The repository runner never falls back to executing candidate Python on Windows.

## Reproduce a repair

```powershell
$env:PYTHONPATH = 'src'
$demo = "artifacts/phase3/demo-" + (Get-Date -Format yyyyMMdd-HHmmss)
python -B benchmarks/phase3/transfer.py "$demo/heldout"
Get-Content "$demo/heldout/transfer/verified.patch"
```

A blocked execution may have no patch. Inspect events.jsonl and task_state.json in the new run directory. See [the demonstration guide](FINAL_DEMONSTRATION_GUIDE.md) for approved local imports, fault injection, real process termination, fresh-process recovery, comparison trials and replay. The interactive workflow requests a short revised work order after rejection. The original comparison uses a fixed policy without that extra call.

Only import a reviewed, non-sensitive Python export with public tests and a separate private JSON suite. Imports are filtered and size limited. The browser selects a registered key. The API is a local development service without multi-user authentication. Keep it on loopback. Logs, source copies and SQLite files can contain private project material.

## Validation

```powershell
python -B -m pytest -m "not live_llm"
python -B -m pytest -m live_llm
python -B benchmarks/phase3/recalculate.py artifacts/phase3
Set-Location frontend
npm.cmd test
npm.cmd run build
```

The live pytest marker exercises older Ollama integrations. The separate software experiments use real Qwen responses and Docker. Scripted fixtures and browser QA are excluded from the matched research sample.

## Navigate the project

- [Architecture](SYSTEM_ARCHITECTURE.md), [workflow](SOFTWARE_MAINTENANCE_WORKFLOW.md), [memory and recovery](LONG_HORIZON_MEMORY_AND_RECOVERY.md) and [implementation map](IMPLEMENTATION_REFERENCE_MAP.md)
- [Protocol](BENCHMARK_METHODOLOGY.md), [results](FINAL_RESEARCH_RESULTS.md), [manuscript draft](RESEARCH_MANUSCRIPT_PHASE_III.md) and [limitations](LIMITATIONS_AND_FUTURE_WORK.md)
- [Viva questions](VIVA_PREPARATION_GUIDE.md), [baseline audit](PHASE_III_BASELINE_AUDIT.md) and [execution tracker](PHASE_III_EXECUTION_TRACKER.md)
- [Archived Phase II README](docs/phase2/README_20261224.md) for earlier CSV, JSON, document and controlled-module demonstrations. Its paths and counts refer to the earlier project root and snapshot.
