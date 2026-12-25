# AAFLHT — Agent World 2.0: Frontend Component & Architecture Guide

**Project:** AI Agents for Long Horizon Tasks (`AAFLHT — Agent World 2.0`)  
**Author:** Sanjeev Kumar (`R23EA106`), B.Tech CSE (AI & ML), REVA University (Individual Major Project)  
**Stack:** React 18 · TypeScript 5 · Vite 5 · Tailwind CSS 3 · Phaser 3 · Lucide Icons (Zero additional npm packages added)  
**Backend Integration:** Frozen FastAPI REST + Server-Sent Events (`/api/v1/*`)

---

## 1. Directory Structure (`frontend/src/`)

```text
frontend/src/
├── main.tsx                           # React root mount
├── index.css                          # Dark/Light CSS custom properties, typography, focus-visible & reduced-motion rules
├── types.ts                           # Strict TypeScript interfaces matching frozen /api/v1/* contracts
├── api.ts                             # Typed HTTP client + ApiError wrapper for all /api/v1/* routes
├── App.tsx                            # Global 8-page shell, sidebar + mobile drawer, SSE subscription, Theme/Toast/Confirm orchestration
├── state/
│   ├── eventReducer.ts                # Pure deterministic LogEntryEvent -> AnimationStep & DerivedRunProjection reducer
│   ├── eventReducer.test.ts           # 4 Vitest unit tests (event ordering, retry/replan mapping, preserved subtasks)
│   ├── activeRunStorage.ts            # N02 stale localStorage recovery (only clears on confirmed 404, preserves transient 5xx errors)
│   ├── activeRunStorage.test.ts       # 3 Vitest unit tests (404 clearing vs 500/network retention)
│   ├── metrics.ts                     # Pure Command Centre KPI aggregation, RFC 4180 CSV serializer, theme storage helpers
│   └── metrics.test.ts                # 4 Vitest unit tests (KPI math, empty-state nulls, CSV escaping, theme storage)
├── game/
│   ├── stations.ts                    # Pure zero-Phaser metadata for the 8 laboratory workstations (enables true lazy chunking)
│   ├── pixelArtFactory.ts             # Procedural 4-frame character sprites & 8 distinguishable 28x28 artifact package textures
│   └── AgentWorldScene.ts             # Phaser 3 Scene (960x590 lab, room props, 34px non-overlapping headers, corridor routing, zoom/pan)
└── components/
    ├── ui/
    │   └── Primitives.tsx             # StatusBadge, EmptyState, SectionCard, ConfirmDialog (ARIA/Esc), ToastContainer (aria-live)
    ├── CommandCentreView.tsx          # Page 1: Executive overview, KPIs, Active Workflow Spotlight, Runtime & 4-Domain readiness
    ├── AgentWorldCanvas.tsx           # Page 2a (React.lazy): Phaser viewport wrapper, playback vs execution controls, fullscreen & zoom
    ├── EngineeringInspector.tsx       # Page 2b: 10-tab wrapped live inspector (Overview..Log), HITL banner & artifact downloads
    ├── WorkflowStudioView.tsx         # Page 3: Zero-dependency keyboard-accessible SVG DAG + Side-by-Side Selective Replan Diff
    ├── MemoryExplorerView.tsx         # Page 4: Strict per-run 4-layer memory cards, trust/search filters & SHA-256 lineage panel
    ├── RecoveryCentreView.tsx         # Page 5: Checkpoint timeline, deterministic failure policy badges, idempotent journal & HITL
    ├── ResearchAnalyticsView.tsx      # Page 6: SVG axis charts, 128-trial ablation, separated live qwen2.5:7b slice, CSV/JSON export
    ├── RunHistoryView.tsx             # Page 7: Searchable/filterable run archive + side artifact preview & opaque download links
    ├── SettingsView.tsx               # Page 8: Dark/Light toggle, Individual Project architecture card & fail-closed sandbox readout
    ├── NewRunPanel.tsx                # Guided 3-step Create Workflow wizard + live file/contract preview + built-in scenarios
    └── PresentationView.tsx           # Dedicated projector/viva mode (5-stage pipeline ribbon, large Phaser canvas, concise evidence)
```

---

## 2. State, Data Flow & Backend Authority

AAFLHT enforces strict separation between **authoritative backend state** and **read-only frontend presentation**:

```mermaid
flowchart LR
    API["Frozen FastAPI (/api/v1/*)"] -->|REST JSON| APP["App.tsx State Coordinator"]
    API -->|SSE /stream?after_seq=N| RED["reduceRunEvents()"]
    RED -->|DerivedRunProjection| AW["AgentWorldCanvas (Lazy Phaser)"]
    RED --> WS["WorkflowStudioView (SVG DAG)"]
    RED --> PV["PresentationView"]
    APP -->|RunDetail + Verification| EI["EngineeringInspector (10 Tabs)"]
    APP -->|Hierarchy / Memory / Checkpoints / Recovery| PAGES["Memory / Recovery / Command Centre / History"]
    APP -->|Benchmarks + Capabilities| LAB["ResearchLab / Settings / NewRunPanel"]
```

1. **Single Authoritative Source:** The frontend never computes ground-truth verification verdicts or overrides backend state. Every status badge (`completed`, `untrusted`, `blocked`, `budget_exceeded`, `paused`, `cancelled`) originates directly from FastAPI `/api/v1/runs/{id}` and `/verification`.
2. **SSE Catch-Up + Live Streaming:** When `selectedRunId` changes, `App.tsx` loads authoritative snapshots via `Promise.all([getRunDetail, getRunVerification, getRunHierarchy, getRunMemory, getRunCheckpoints, getRunRecovery])`, fetches persisted events via `getRunEvents(id, 0)`, feeds them through pure `reduceRunEvents()`, and subscribes to `/api/v1/runs/{id}/stream?after_seq={lastSeq}` for live updates until terminal completion.
3. **Stale Run Recovery (`N02`):** `reconcileRunFetchError` clears `localStorage` **only** when the backend confirms HTTP `404`; transient `500`/network errors surface an accessible `role="alert"` banner with a `Retry Connection` button without hiding failures.

---

## 3. Code-Splitting & Phaser Lifecycle

To avoid downloading Phaser 3 (~1.48 MB minified) when reviewing metrics, DAGs, memory, or research tables:

- **`frontend/src/game/stations.ts`** isolates static workstation metadata (`STATIONS`, `StationMeta`, `LAB_WIDTH`, `LAB_HEIGHT`) with **zero `phaser` import**.
- **`frontend/src/components/EngineeringInspector.tsx`** imports only `stations.ts`, breaking the static link between the main app shell and Phaser.
- **`frontend/src/App.tsx`** and **`PresentationView.tsx`** load `AgentWorldCanvas` dynamically via `React.lazy(() => import('./components/AgentWorldCanvas'))` inside `<Suspense>`.
- **`frontend/vite.config.ts`** splits `vendor-phaser`, `vendor-react`, and `vendor-icons` cleanly via `manualChunks`.
- **Result:** Initial page load (`index.html` preloads) dropped from **1,739 kB** to **344.83 kB** (**92.38 kB gzipped** — an **80.2% reduction**). `AgentWorldCanvas` unmounts cleanly via `game.destroy(true)` on route switch to prevent WebGL/Canvas memory leaks.

---

## 4. Component-to-API Reference Matrix

| Component | Primary Frozen API Endpoints | Key Interactive Capabilities |
|---|---|---|
| `CommandCentreView` | `/runs`, `/runs/{id}`, `/recovery`, `/model/status`, `/system/capabilities`, `/benchmarks/phase2` | Pure deterministic KPIs (`computeCommandCentreMetrics`), active spotlight, fail-closed Docker card, direct jumps |
| `AgentWorldCanvas` | Fed via `DerivedRunProjection` from `/events` + `/stream` | 8-room Phaser 3 lab, pause/step/replay/speed visual controls, camera wheel zoom/pan/fit, fullscreen (`Esc`), guarded `Cancel`/`Resume` |
| `EngineeringInspector` | `/runs/{id}`, `/verification`, `/hierarchy`, `/memory`, `/checkpoints`, `/recovery`, `/artifacts/{aid}` | 2-row wrapped 10-tab inspector (`Overview`..`Log`), live HITL decision submission, opaque secure artifact downloads |
| `WorkflowStudioView` | `/runs/{id}`, `/hierarchy`, `/verification`, `projection.planHistory` | Interactive SVG DAG (wheel/button zoom, drag pan, keyboard `Enter`/`Space` node selection), side-by-side Plan v1 vs v2 diff (`PRESERVED` / `REVISED`) |
| `MemoryExplorerView` | `/runs/{id}`, `/memory`, `/verification` | Per-run isolation banner, 4 clickable layers (`Working`, `Episodic`, `Semantic`, `Procedural`), trust/search filter, Requirement & Artifact lineage |
| `RecoveryCentreView` | `/runs/{id}`, `/checkpoints`, `/recovery`, `/resume`, `/cancel`, `/interventions` | SHA-256 checkpoint cards, deterministic policy decision badges (`PROCEED`, `LOCAL RETRY / REPAIR`, `SELECTIVE REPLAN`, `HUMAN ESCALATION`, `PERMANENT / BUDGET STOP`), idempotent execution journal |
| `ResearchAnalyticsView` | `/benchmarks`, `/benchmarks/phase2` | Interactive SVG bar chart (8 metrics, config toggles), strictly separated Phase-II 128-trial ablation vs Live `qwen2.5:7b` slice vs Phase-I 48-trial pilot, RFC 4180 CSV & JSON export |
| `RunHistoryView` | `/runs`, `/runs/{id}`, `/verification`, `/checkpoints`, `/artifacts/{aid}` | Search + domain/mode/status filters, side evidence & file preview, quick jumps to Lab/DAG/Memory/Recovery |
| `NewRunPanel` | `/domains`, `/model/status`, `/system/capabilities`, `POST /runs` | 4-domain picker (`controlled_code_v1` explicitly `DISABLED — FAIL-CLOSED` without Docker; `structured_doc_v1` honestly `CORE / CLI ONLY`), CSV/JSON upload & live preview, live immutable contract JSON preview |
| `PresentationView` | Reuses live `App.tsx` state + `POST /runs` via scenario buttons | Projector layout, 5-stage `PLAN → EXECUTE → VERIFY → REMEMBER → SELECTIVE REPLAN` ribbon, historical pass/reject counters, `Esc` exit |
| `SettingsView` | `/health`, `/model/status`, `/system/capabilities` | Dark/Light theme persistence (`aaflht_theme_mode`), Individual Project attribution, raw capability & fail-closed sandbox JSON |

---

## 5. Accessibility, Theme & Testing Conventions

- **Themes:** CSS variables in `frontend/src/index.css` switch cleanly between dark-first (`:root`) and accessible high-contrast light mode (`:root[data-theme='light']`), persisted under `localStorage['aaflht_theme_mode']`.
- **Keyboard & ARIA:** Skip-to-content link, `:focus-visible` focus rings, `aria-current="page"`, `role="dialog"` + `aria-modal="true"` + `Escape` dismissal for ConfirmDialog & Mobile Drawer, `aria-live="polite"` toasts, `role="alert"` backend error banner, keyboard-selectable SVG DAG nodes (`role="button"`, `tabIndex={0}`), and `prefers-reduced-motion` support across CSS and Phaser.
- **Verification Commands:**
  - Unit tests: `cd frontend; npm test` (`11/11` Vitest tests)
  - Type-check & production build: `cd frontend; npm run build` (`tsc -b && vite build`)
  - Launch full stack locally: `.\start_aaflht.ps1` (or `.\start_aaflht.ps1 -Offline`)
