# Phase III baseline | 25 December 2026

Sanjeev Kumar, R23EA106 • Individual major project • REVA University • CAIML_Nimrita_Koul_3_PS_212

Branch dev/agent-world-phase1, HEAD 09ba192. Extensive tracked edits and untracked Phase II files predate this work. No project AGENTS.md found in accessible source paths. No Git writes. See artifacts/phase3/status.txt and manifest.json (945 hashes). before.zip contains 187 source, build metadata, benchmark and documentation files including untracked work. For rollback, extract separately, compare hashes and restore only reviewed paths. Workspace runs, dependencies, ignored files and historical artifact trees are outside this source archive. One old workspace directory was inaccessible.

## Fresh observations

The filtered pytest logs in artifacts/phase3 show 157 offline passes in 45.62 seconds and three live Ollama passes in 54.15 seconds for CSV planning, execution and orchestration. Vitest counted 24 tests across five files. The restricted shell failed Vite config resolution. The baseline-retry logs show success outside it, including a production build in 7.04 seconds. The README's 152 and earlier UI counts are stale. No Python repair follows from these counts.

Windows reported 15,926,300 KiB visible RAM and 3,325,104 KiB free at inspection. RTX 4070 Laptop GPU reported 8,188 MiB total and 7,411 free. Ollama listed qwen2.5:7b 845dbda0ea48. Docker CLI 28.5.1 initially lacked a running Linux engine. After Docker Desktop startup the engine reported 28.5.1, 16 CPUs and 7,895,965,696 bytes. No dedicated Python runner was installed. The managed shell also denies direct Docker pipe access.

## Source audit

- The Phase II master plan, architecture, tracker and engineering audit describe an earlier fallback. The later adversarial audit and ExecutionSandbox enforce Docker for generated code. The fixture-only subprocess is explicit. Docker output is buffered before truncation and the legacy command permits implicit pulls. The single module shares a process with its checker.
- Planner and Orchestrator implement progressive refinement, dependency ordering and retries. WorkspaceToolRegistry focuses on data files. The existing domain binds an external test file but lacks a repository baseline, reproduction obligation and multi-file patch transaction.
- TaskStateStore rehashes known artifacts on load. CheckpointManager uses SQLite journals and resume leases. ContextBuilder bounds retrieved memories. ExperienceStore admits verified outcomes. None by themselves bind a Python source tree to a regression result.
- FailureClassifier and ModelRouter handle failure categories and routing. EventLogger appends JSONL. RunManager manages threads, metadata, persisted state and streams. The React app already has playback, workflow, recovery, research and presentation views, selected-run guards and Phaser. Missing evidence includes a repository view and an independently verified software diff.
- The Phase II manuscript has placeholder related work. The pilot and phase2 runners use controlled drivers alongside distinct live scripts. Preserve the older failed slice and post-fix evidence separately. No software success rate was established at baseline.
