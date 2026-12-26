# AAFLHT — Final Repository Cleanup & SEE Validation Report

**Date:** 27 December 2026  
**Project:** AI Agents for Long Horizon Tasks (`AAFLHT — Agent World`)  
**Student:** Sanjeev Kumar (`R23EA106`) · B.Tech CSE (AI & ML), REVA University (Individual Major Project)  
**Problem Statement:** `CAIML_Nimrita_Koul_3_PS_212` · **Faculty Guide:** Dr. Shashikala N · **Centre Lead:** Dr. Nimrita Koul  
**External Recoverable Backup:** `C:\Users\Sanjeev\Desktop\STACK\AAFLHT_CLEANUP_BACKUP_20261227\`  
**Verdict:** **PASS — CLEAN, VERIFIED & READY FOR SEE DEMONSTRATION**

---

## 1. Before-and-After Repository Structure

### Before Cleanup (`3,203 files · 96.48 MB` excl. `.git` & `node_modules`)
- **39 Markdown files** scattered directly at the repository root (mixing current guides with 23 superseded Phase-I/II/III audits, trackers, and roadmaps).
- **17 subdirectories** inside `artifacts/` (`2,209 files · 46.79 MB`), mixing essential live Phase-III benchmark data with 12 historical audit runs, failed browser QA retries (`browser1`–`browser6`), duplicate `.zip` checkpoints, and superseded UI captures.
- **162 files** inside `docs/` (`10.74 MB`), including duplicate PNG copies of `docs/diagrams/`, `docs/review/ppt_evidence.zip`, and 7 superseded Phase-I root markdown files.
- **1,273 excess exact duplicate file copies (`10.71 MB`)** plus `~10 MB` of Python `__pycache__`, `.pytest_cache`, `artifacts/pytest_tmp`, and empty temp directories.

### After Cleanup (`1,960 files · 46.60 MB` incl. rebuilt `frontend/dist`; `38.75 MB` excl. build output)

```text
AAFLHT/
├── src/aaflht/                        # Frozen core engine (18 modules, 0.91 MB)
├── api/                               # Frozen FastAPI + SSE + Repository Studio API (7 modules, 0.09 MB)
├── frontend/                          # React 18 + TypeScript + Phaser/3D Agent World (all 44 src files proven active)
├── tests/                             # Automated test suite (192 offline + 3 live Ollama pytest tests)
├── audit-round2/                      # Required pytest tmp_path plugin configured in pyproject.toml
├── benchmarks/                        # Phase I, Phase II & Phase III benchmark harnesses & datasets (34 files)
├── scripts/                           # Demo runners, crash-recovery scripts & updated archive verifier (8 files)
├── examples/                          # Canonical sample CSV/JSON inputs & reference logs (5 files)
├── artifacts/                         # Verified Phase III & Phase II evidence + current Agent World 4.0 captures (14.17 MB)
│   ├── phase3/                        # Live trials, comparison, full-replay, loop, heldout, revision, live-crash3, recovery2, probes1, staged-trial, browser7
│   ├── agent-world-4/                 # Primary desktop UI captures & scale.json
│   ├── phase2-adversarial-audit-20261224/
│   └── phase2-evidence/
├── docs/                              # Cleanly organized active documentation (38 files, 2.98 MB)
│   ├── architecture/                  # SYSTEM_ARCHITECTURE, SOFTWARE_MAINTENANCE_WORKFLOW, LONG_HORIZON_MEMORY_AND_RECOVERY, SECURITY_AND_SANDBOX_DESIGN, IMPLEMENTATION_REFERENCE_MAP, FRONTEND_COMPONENT_GUIDE
│   ├── research/                      # BENCHMARK_METHODOLOGY, FINAL_RESEARCH_RESULTS, RESEARCH_MANUSCRIPT_PHASE_III, LIMITATIONS_AND_FUTURE_WORK
│   ├── evaluation/                    # FINAL_REQUIREMENT_TRACEABILITY, FINAL_PHASE_III_ENGINEERING_AUDIT, PHASE_III_BASELINE_AUDIT, PHASE_III_REQUIREMENT_TRACEABILITY, VIVA_PREPARATION_GUIDE
│   └── diagrams/                      # Canonical Mermaid (.mmd) and rendered (.png/.svg) diagrams
├── academic/                          # Unpacked SEE documentation evidence package (239 files, 10.97 MB; untracked)
├── workspace/                         # Runtime workspace (.gitkeep, repository_imports, api_runs)
├── demo_run.py                        # Standalone CLI demo (imported by tests)
├── start_aaflht.ps1                   # Windows launcher
├── pyproject.toml                     # Python package & pytest configuration
├── README.md                          # Simplified, concise examiner-ready README
├── FINAL_DEMONSTRATION_GUIDE.md       # Single concise live + offline SEE demonstration guide
└── FINAL_REPOSITORY_CLEANUP_REPORT.md # This report
```

---

## 2. File Inventory & Cleanup Classification

| Classification | Count / Footprint | Disposition |
|---|---:|---|
| Essential production backend (`src/aaflht/`, `api/`) | `42 files · 1.00 MB` | **Preserved untouched** |
| Active frontend (`frontend/src/`, `public/`, `tests/`, `tools/`, configs) | `61 files · 5.98 MB` | **Preserved untouched** (0 abandoned files found across all 44 `frontend/src/` modules) |
| Automated tests & pytest plugin (`tests/`, `audit-round2/`) | `23 files · 0.26 MB` | **Preserved untouched** (`audit-round2/fixture_round2.py` restored after pytest validation caught `pyproject.toml` dependency) |
| Benchmarks, scripts, examples & entrypoints | `50 files · 0.34 MB` | **Preserved** (`scripts/check_phase3_archive.py` updated to support archived backup & relocated docs) |
| Essential Phase III & Phase II evidence (`artifacts/`) | `1,252 files · 14.17 MB` | **Preserved intact** (directly serves `GET /api/v1/benchmarks/software`, `recalculate.py`, and audit links) |
| Active technical, research & evaluation docs | `15 files` | **Relocated cleanly** from root into `docs/{architecture,research,evaluation}/` with all 57 relative links updated |
| Historical audits, failed QA runs, duplicate zips, `workspace/demo_runs/` | `1,208 files · 48.60 MB` | **Archived** (moved to `..\AAFLHT_CLEANUP_BACKUP_20261227\archived_items\`, SHA-256 verified prior to removal) |
| Reproducible caches & empty temp directories | `87 files · 9.85 MB` | **Deleted safely** (`__pycache__`, `.pytest_cache`, `artifacts/pytest_tmp`, empty temp dirs, stale `frontend/dist` & `tsconfig.tsbuildinfo` rebuilt in validation) |

---

## 3. Exact List of Removed, Archived & Relocated Items

### A. Safely Deleted (Strictly Reproducible Caches & Empty Directories — `87 files · 9.85 MB`)
- All Python bytecode caches (`__pycache__/`, `api/__pycache__/`, `src/aaflht/__pycache__/`, `tests/__pycache__/`, `audit-round2/__pycache__/`, plus nested `__pycache__/` in archived backups)
- `.pytest_cache/` (`5 files`)
- `artifacts/pytest_tmp/` (`33 files · 1.15 MB`)
- `.audit-run-20261112/` (`0 files`, empty leftover folder)
- `workspace/pytest-resume-20261113/` (`0 files`, empty leftover folder)
- Pre-cleanup `frontend/dist/` (`7.85 MB`) and `frontend/tsconfig.tsbuildinfo` *(freshly rebuilt and verified during post-cleanup `npm run build`)*

### B. Archived to External Backup (`..\AAFLHT_CLEANUP_BACKUP_20261227\archived_items\` — `100%` SHA-256 Verified)
1. **Historical demo runs (Condition 1):** `workspace/demo_runs/` (`120 files · 0.55 MB`) — archived rather than deleted because model-generated runs may not be identically reproducible.
2. **Duplicate submission archive:** `academic/AAFLHT_R23EA106_SEE_Documentation_Evidence.zip` (`8.34 MB`) — exact zip copy of unpacked `academic/SEE_DOCUMENTATION_EVIDENCE/`.
3. **Redundant historical `.zip` snapshots:** `artifacts/checkpoints/` (`6.95 MB`) and `artifacts/phase3/before.zip` (`3.77 MB` — still verified via `ZipFile.testzip()` by `scripts/check_phase3_archive.py`).
4. **Iterative / failed browser QA & dev logs:** `artifacts/phase3/browser1`–`browser6` + `browser1–6.log` (`4.70 MB`), `artifacts/phase3/{live-crash, live-crash2, recovery1, smoke1, smoke1-input, cache_runtime.py}` and verbose dev server logs (`api*.log`, `vite*.log`, `baseline-*.log`, `phase3-*.log`, `unit1.log`, `index.log`, `docker.txt`, `smoke1.log`, `recover1.log`, `live-crash*.log`, `heldout-repeat.log`, `diagnostic-before/after/replay`, `final-build/live/offline/ui.log`, `release-*.log`). *(Note: `status.txt`, `final-check-offline.log`, `final-check-live.log`, and `heldout-repeat/` were retained in `artifacts/phase3/` to preserve 100% live links in `FINAL_PHASE_III_ENGINEERING_AUDIT.md`.)*
5. **Superseded UI captures:** `artifacts/agent-world-3/` (`3.08 MB`), `artifacts/agent-world-4/{debug.png, 1024-*.png, 390-*.png}` (`~3.8 MB`), and `artifacts/frontend-redesign/` (`2.93 MB`).
6. **Historical Phase I / early Phase II audit folders:** `artifacts/{audit-20261114-current, audit-see-20261204, audit-status-20261224, audit_logs_20261112, audit_runs, dev-execution-20261204, historical_demo_runs, phase2-baseline-backup-20261224, see-release-20261224}` (`6.32 MB · 724 files`).
7. **Duplicate review & superseded docs:** `docs/review/` (`6.83 MB`, incl. `ppt_evidence.zip` and duplicate diagram PNGs), `docs/phase2/` (`0.98 MB`), `docs/development/`, 7 superseded Phase-I `docs/*.md` files, and 21 superseded root markdown files (`AUDIT_AAFLHT_*`, `DEMO_COMMANDS_NOTES.md`, `FINAL_ENGINEERING_AUDIT.md`, `FINAL_PHASE_II_*`, `FINAL_PRE_REVIEW_CHECK.md`, `FINAL_SEE_RELEASE_REPORT.md`, `FRONTEND_DESIGN_SYSTEM.md`, `FRONTEND_FINAL_QA_REPORT.md`, `FRONTEND_REDESIGN_TRACKER.md`, `FRONTEND_UX_AUDIT.md`, `GOAL_CONTRACT_REMEDIATION.md`, `PHASE_II_*`, `PHASE_III_EXECUTION_TRACKER.md`, `PHASE_III_MASTER_PLAN.md`, `PRESENTATION_GUIDE.md`, `RELEASE_READINESS.md`).

### C. Relocated Active Documentation (Root → `docs/`)
- `docs/architecture/`: `SYSTEM_ARCHITECTURE.md`, `SOFTWARE_MAINTENANCE_WORKFLOW.md`, `LONG_HORIZON_MEMORY_AND_RECOVERY.md`, `SECURITY_AND_SANDBOX_DESIGN.md`, `IMPLEMENTATION_REFERENCE_MAP.md`, `FRONTEND_COMPONENT_GUIDE.md`
- `docs/research/`: `BENCHMARK_METHODOLOGY.md`, `FINAL_RESEARCH_RESULTS.md`, `RESEARCH_MANUSCRIPT_PHASE_III.md`, `LIMITATIONS_AND_FUTURE_WORK.md`
- `docs/evaluation/`: `FINAL_REQUIREMENT_TRACEABILITY.md`, `FINAL_PHASE_III_ENGINEERING_AUDIT.md`, `PHASE_III_BASELINE_AUDIT.md`, `PHASE_III_REQUIREMENT_TRACEABILITY.md`, `VIVA_PREPARATION_GUIDE.md`

---

## 4. Storage Reclaimed

- **Pre-cleanup active workspace (excl. `.git` & `node_modules`):** `3,203 files · 96.48 MB`
- **Gross bytes cleaned/archived during execution:** `58.75 MB` (`48.91 MB` archived + `9.85 MB` reproducible caches deleted)
- **Post-cleanup active workspace (incl. freshly rebuilt `7.85 MB` `frontend/dist` & `0.31 MB` retained audit links):** `1,960 files · 46.60 MB` (**`49.88 MB` net reduction**, **51.7% smaller**, **`1,243` fewer clutter files**, and **`39 → 3`** root Markdown files).

---

## 5. Regression Caught & Restored During Validation (Condition 9)

During post-cleanup offline `pytest` execution, pytest failed with `ModuleNotFoundError: No module named 'fixture_round2'` because `pyproject.toml` specifies `pythonpath = ["src", "audit-round2"]` and `addopts = "-v -p fixture_round2 -p no:cacheprovider"`. Per Condition 9, `audit-round2/fixture_round2.py` was immediately restored byte-for-byte from `AAFLHT_CLEANUP_BACKUP_20261227\archived_items\audit-round2\fixture_round2.py`, after which all **195/195** Python tests passed without modification.

---

## 6. Post-Cleanup Validation Results (vs. Engineering Baseline)

| Validation Suite | Reported Baseline | Post-Cleanup Result | Status & Evidence |
|---|---:|---:|---|
| **Offline Python Test Suite** | `192 passed` | **`192 passed`** (`3 deselected`, `65.38 s`) | **PASS** (exact baseline match) |
| **Live Ollama Integration Tests (`qwen2.5:7b`)** | `3 passed` | **`3 passed`** (`192 deselected`, `55.47 s`) | **PASS** (genuine live Ollama) |
| **Frontend Vitest Suite** | `25 passed` | **`25 passed`** (`6` test files, `1.97 s`) | **PASS** (exact baseline match) |
| **Frontend TypeScript + Vite Prod Build** | `0 errors` | **`0 errors`** (`1,617` modules, `5.96 s`) | **PASS** (`index`: `154.27 kB`, lazy `OrbitLab`/`vendor-phaser`) |
| **Phase-III Benchmark Recalculation** | `exit 0` | **`exit 0`** (`E`: `3/10`, `L`: `4/10`, `0` false completions) | **PASS** (`benchmarks/phase3/recalculate.py artifacts/phase3`) |
| **Archive & `before.zip` Integrity Check** | `exit 0` | **`exit 0`** (`2,360/2,363` SHA-256 verified + `before.zip` OK) | **PASS** (`scripts/check_phase3_archive.py`) |
| **Docker Fault-Rejection, Selective Replanning & Real Process Crash Recovery** | `completed` | **`PASS`** (`19.67 s`, `regression_rejected: true`, `3` stages preserved, `pid 183356 -> 184216`, `publications: 1`, `duplicate_resume_rejected: true`) | **PASS** (`benchmarks/phase3/recovery.py` with Docker `28.5.1`) |
| **FastAPI v1 Live Endpoints (`:8138`)** | `200 OK` | **`200 OK`** (`ollama_available: true`, `docker_available: true`, `28` verified software rows) | **PASS** |
| **Real Chrome QA + Live Docker Repository Studio (`discount`)** | `0 errors` | **`PASS`** (`23.45 s`, `run_93a7e41dd18a40f5`, `verified_patch: true`, `4/4` stages, `7` evidence entries, `0` console/HTTP errors, `0` overflow at `1440` & `390`) | **PASS** |
| **Markdown & Image Link Audit** | — | **`89 / 89` local links valid (`0` broken)** | **PASS** (checked across root & `docs/**/*.md`) |

---

## 7. Updated Documentation & Demonstration Entrypoints

- **Simplified Examiner-Ready README:** [`README.md`](README.md)
- **Unified SEE Demonstration Guide (Live + Offline Fallback):** [`FINAL_DEMONSTRATION_GUIDE.md`](FINAL_DEMONSTRATION_GUIDE.md)
- **Live Validation Evidence (External):** `C:\Users\Sanjeev\Desktop\STACK\AAFLHT_CLEANUP_BACKUP_20261227\post_cleanup_validation\live_validation_report.json`

---

## 8. Backup & Restoration Instructions

Before any file was removed or relocated, a full SHA-256 manifest (`3,203 files · 96.48 MB`) and independently verified copy of all `1,264` archived/pre-cleanup files (`49.02 MB`, `0` hash mismatches) were written outside the repository at:

`C:\Users\Sanjeev\Desktop\STACK\AAFLHT_CLEANUP_BACKUP_20261227\`

### Contents of External Backup
- `pre_cleanup_manifest_sha256.json` — Complete pre-cleanup SHA-256 inventory.
- `archived_items/` — Byte-for-byte mirror of every archived file and directory (including `workspace/demo_runs/`, `artifacts/phase3/before.zip`, `academic/AAFLHT_R23EA106_SEE_Documentation_Evidence.zip`, and all superseded audits/QA artifacts).
- `pre_cleanup_originals/` — Exact pre-cleanup copies of `README.md`, `FINAL_DEMONSTRATION_GUIDE.md`, `scripts/check_phase3_archive.py`, and all relocated docs.
- `cleanup_execution_log.json` — Complete timestamped audit log of every archived, relocated, and deleted item.
- `restore_backup.ps1` — One-command PowerShell restore utility.

### How to Restore
```powershell
# Restore all archived files back into the repository:
powershell -ExecutionPolicy Bypass -File "C:\Users\Sanjeev\Desktop\STACK\AAFLHT_CLEANUP_BACKUP_20261227\restore_backup.ps1"

# Restore archived files AND revert modified README / guide / script back to pre-cleanup originals:
powershell -ExecutionPolicy Bypass -File "C:\Users\Sanjeev\Desktop\STACK\AAFLHT_CLEANUP_BACKUP_20261227\restore_backup.ps1" -RestoreModifiedOriginals
```

---

## 9. Remaining Risks & Limitations

1. **External Backup Dependency for Full Historical Manifest Verification:** `scripts/check_phase3_archive.py` resolves archived historical snapshots (including `before.zip`) against `../AAFLHT_CLEANUP_BACKUP_20261227/` by default (configurable via `--backup-dir`). If the repository is copied to another machine without the sibling backup folder, active Phase-III evidence still validates via `benchmarks/phase3/recalculate.py artifacts/phase3`.
2. **Untracked `academic/` Directory:** `academic/SEE_DOCUMENTATION_EVIDENCE/` remains intentionally untracked in Git on disk for university submission packaging.
3. **Bounded Demonstrator Scope:** Live Python code repair requires Docker Desktop running with `aaflht-runner:offline-311` and local Ollama serving `qwen2.5:7b`; FastAPI must remain bound to loopback (`127.0.0.1`). Full research limits remain documented in [`docs/research/LIMITATIONS_AND_FUTURE_WORK.md`](docs/research/LIMITATIONS_AND_FUTURE_WORK.md).
