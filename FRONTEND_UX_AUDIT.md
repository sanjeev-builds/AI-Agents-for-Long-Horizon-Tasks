# AAFLHT — Agent World 2.0: Frontend UX & Technical Audit (Stage UI-0)

- **Audit Date:** 24 December 2026
- **Project:** AI Agents for Long Horizon Tasks (`AAFLHT — Agent World`) — Individual Major Project by Sanjeev Kumar (`R23EA106`), REVA University
- **Backend Baseline:** Certified Phase-II Frozen Baseline (`160/160` Python tests PASS, `4/4` post-fix live Ollama `qwen2.5:7b` PASS; Docker Desktop unavailable -> `controlled_code_v1` untrusted execution fail-closed)
- **Baseline Screenshots:** `artifacts/frontend-redesign/before/before_01_agent_world.png` through `before_08_mobile_390.png`
- **Baseline Frontend Metrics:** `7/7` Vitest PASS, `1,739.23 kB` monolithic JS bundle (`413.21 kB` gzip; Vite chunk-size warning triggered because Phaser 3.87 is eagerly bundled with `App.tsx`).

---

## 1. Real Frozen Backend API Inventory (Ground Truth for UI Design)

Every redesigned view is strictly bound to existing frozen endpoints in `api/routes.py` (no backend edits, zero fabricated data):

| Endpoint | Verified Response Data Available to UI |
|---|---|
| `GET /api/v1/health` | `status`, `service`, `version`, `active_runs`, `total_runs` |
| `GET /api/v1/model/status` | `ollama_reachable`, `configured_model`, `model_available`, `available_models`, `error` |
| `GET /api/v1/domains` | Runnable API domains (`revenue_v1`, `structured_json_v1`) + 7 genuine controlled scenarios (`normal_success`, `false_success_retry`, `selective_replanning`, `unrecoverable_failure`, `input_integrity_protection`, `goal_drift_u02`, `structured_json_success`) |
| `GET /api/v1/system/capabilities` | All 4 `DomainRegistry` descriptors (`revenue_v1`, `structured_json_v1`, `structured_doc_v1`, `controlled_code_v1`), `sandbox` (`docker_available`, `untrusted_code_execution_enabled`, `isolation_mode`, `details`), and 8 Phase-II capability flags |
| `GET /api/v1/runs` | Array of `RunSummary` (`run_id`, `domain`, `execution_mode`, `scenario_id`, `user_goal`, `run_status`, `plan_version`, `total_rounds`, `total_tool_calls`, `replan_count`, `verified_requirements`, `total_requirements`, `created_at`, `completed_at`, `elapsed_seconds`, `error`) |
| `POST /api/v1/runs` | Multipart form creation with optional file upload, column/field params, budget params, execution mode, scenario ID |
| `GET /api/v1/runs/{id}` | Full `RunDetailResponse` (`meta`, raw `state`, `artifacts` with opaque `artifact_id` & `sha256_hash` & `preview`, `event_count`, `is_historical_replay`) |
| `GET /api/v1/runs/{id}/events` & `/stream` | Sequenced `schema_version="1.0"` JSONL events & live SSE stream (`Last-Event-ID` / `?after_seq=`) |
| `GET /api/v1/runs/{id}/verification` | `acceptance_contract`, `goal_verification`, per-requirement `acceptance_criteria`, `verification_history`, `attempt_history`, `artifacts` |
| `GET /api/v1/runs/{id}/artifacts/{artifact_id}` | Secure opaque artifact download |
| `GET /api/v1/runs/{id}/hierarchy` | `plan_version`, `contract_version`, `milestones`, `requirements`, `edges` (`subtask_dependency`, `artifact_dependency`) |
| `GET /api/v1/runs/{id}/memory` | Per-run `records` (`memory_id`, `category`, `trust_level`, `content`, `provenance`, `verified`, `invalidated`, `invalidation_reason`, `created_at`) |
| `GET /api/v1/runs/{id}/checkpoints` | SHA-256 `checkpoints` (`seq`, `plan_version`, `active_subtask_id`, `state_sha256`, `artifact_hashes`, `budget_snapshot`) + `journal` (`idempotency_key`, `subtask_id`, `attempt`, `side_effect_kind`, `status`) |
| `GET /api/v1/runs/{id}/recovery` | `pending_intervention`, `human_decisions`, `contract_version`, `contract_revisions`, `recovery_decisions` (`action`, `reason`, `failure_record`, `backoff_seconds`), `model_routing` (`stats`, `history`) |
| `POST /api/v1/runs/{id}/resume`, `/interventions`, `/cancel` | Safe guarded execution controls (`409` duplicate lease protected) |
| `GET /api/v1/benchmarks` | Phase-I 48-trial pilot `summary` AND `trials` raw rows |
| `GET /api/v1/benchmarks/phase2` | Phase-II 128-trial ablation `summary` + historical live `qwen2.5:7b` slice (`results`) |

*Honest Frozen-API Gap Noted:* `/api/v1/benchmarks/phase2` serves `phase2_ablation_summary.json` (summary table) and historical `live_llm_slice.json`, while the post-fix live validation (`live_validation_post_fix.json`) and Phase-II raw trial list (`phase2_ablation_raw_trials.json`) live in repository audit artifacts rather than a separate API route. Per Section 19 (Backend Freeze), we do NOT alter `api/routes.py`; instead, Research Lab displays all API-served datasets dynamically and clearly documents the post-fix adversarial audit evidence path without fabricating API responses.

---

## 2. Visual & UX Findings from Live Before-Screenshots

| Area | Screenshot Evidence | Observed Defect | Redesign Action |
|---|---|---|---|
| **Mobile Header Clipping** | `before_08_mobile_390.png` | Fixed `h-14` header overflows vertically at `390×844`, clipping `"AAFLHT — Agent World"` at the top edge. | Replace fixed height with responsive min-height + mobile nav drawer & compact bar. |
| **Phaser Room Header Collisions** | `before_01_agent_world.png` | `STATE & EVIDENCE VAULT` overlaps `Single Writer + SHA`; `statusBanner` clips vertically at bottom edge of canvas. | Separate room title (top-left) and compact badge subtitle (second line inside header strip); raise status bar padding cleanly. |
| **Phaser Interactivity & Props** | `before_01_agent_world.png` | No zoom in/out, pan, fit-to-view, or fullscreen toggle; all 6 major rooms reuse identical generic desk geometry. | Add room-specific pixel-art furniture, 6 distinct sprites with idle breathing + work animations, 8 distinguishable packages, camera zoom/pan/fit + expanded fullscreen modal. |
| **Inspector Tab Overflow** | `before_01_agent_world.png` | 7 inspector tabs silently clip right-side tabs (`DAG/Routing`, `Station`, `Artifacts`, `Log`) without scroll affordance. | Redesign `EngineeringInspector` 2.0 with clean wrapped 2-row compact pill strip or dropdown + collapsible inspector toggle. |
| **Missing Dedicated Ops Pages** | `before_03_overview.png`, `before_04_run_history.png` | Hierarchy DAG, Memory Layers, and Fault Recovery are buried inside a narrow 4-column sidebar inspector; Overview & Run History have large empty areas and no search/filters. | Promote to full-width dedicated pages: **Command Centre**, **Workflow Studio** (interactive SVG DAG + selective replan diff), **Memory Explorer** (4 layers + linkage view), **Recovery Centre** (checkpoint timeline + failure breakdown), and searchable **Run History & Evidence**. |
| **New Task Clarity & Safety** | `before_02_new_task.png` | Only 2 domains shown in a `<select>`; no input file preview, no contract preview, no disabled/fail-closed indicator for `controlled_code_v1` without Docker, no collapsible advanced budgets. | Build guided 4-step workflow builder displaying all 4 registered domains, live input & contract preview, collapsible budget panel, and explicit **DISABLED (Fail-Closed)** card for untrusted code when Docker is offline. |
| **Research Lab Interactivity** | `before_05_research.png` | Static HTML bar rows only; no metric selector, no configuration filtering, no raw trial inspection table, no CSV/JSON export. | Build interactive Research Lab with metric switcher, config toggles, crisp SVG axis-labeled charts, filterable Phase-I raw trial table, honest methodology/limitations panel, and real JSON/CSV export. |
| **Presentation Mode** | `before_01_agent_world.png` | Clicking `Present` only hides the left sidebar without adapting layout, pipeline clarity, or demo switcher. | Build dedicated Presentation Mode with large canvas, horizontal pipeline stepper (`PLAN → EXECUTE → VERIFY → REMEMBER → REPLAN`), live verification/preserved-progress highlights, and genuine demo switcher. |
| **Accessibility & Theme** | All screenshots | Dark-only theme, no toast notifications, no confirmation dialogs on destructive actions (`Cancel` / `Resume`), minimal `:focus-visible` states. | Add restrained dark-first + accessible light theme toggle, global Toast & ConfirmDialog primitives, keyboard focus outlines, and `prefers-reduced-motion`. |
| **Bundle Performance** | `npm run build` | Single `1,739 kB` chunk loads Phaser 3 even on Command Centre / Research Lab / Run History. | Code-split `AgentWorldCanvas` via `React.lazy` + Vite `manualChunks` (`vendor-phaser`, `vendor-react`, `vendor-icons`). |
