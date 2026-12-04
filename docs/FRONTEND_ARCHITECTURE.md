# AAFLHT — Agent World Frontend Architecture

## 1. Technology Stack (`frontend/`)
- **UI Framework:** React 18 + TypeScript 5.6 + Vite 5 + Tailwind CSS 3.4 + Lucide Icons
- **2D Pixel-Art Engine:** Phaser.js 3.87 (`pixelArt: true`, `antialias: false`, nearest-neighbor crisp scaling)
- **Testing:** Vitest 2.1 (`frontend/src/state/eventReducer.test.ts`)

## 2. Authoritative State & SSE Architecture
- **Single Source of Truth:** FastAPI backend (`/api/v1/runs/{run_id}`, `/verification`, `/events`, `/stream`).
- **Event Reducer (`frontend/src/state/eventReducer.ts`):** Pure, deterministic reducer that deduplicates by `seq`, sorts out-of-order arrivals, differentiates `RETRY` (same `plan_version`) from `REPLAN` (incremented `plan_version` + `preservedSubtasks`), and never allows the UI to fabricate completion.
- **Reconnection & Persistence:** Stores active `run_id` in `localStorage`; on page reload, fetches persisted state + events (`after_seq=0`) and resumes SSE from `after_seq=lastSeq` without triggering duplicate runs.
- **Visual Playback Separation:** Animation speed (`0.75x–4x`), Play/Pause, Step, Replay, Skip-to-Latest, and Reduced Motion affect **only** visual playback, while the top bar displays the authoritative backend status.

## 3. Animated Agent World (`frontend/src/game/`)
- **Procedural 16-bit Pixel-Art Factory (`pixelArtFactory.ts`):** Generates original 32×40 scientist/engineer sprites (3 animation frames per character: idle, walk-L, walk-R, distinct palettes, visors, shadows) and 8 distinct 28×28 package icons (`plan_doc`, `dataset_crate`, `untrusted_folder`, `verified_seal`, `rejected_folder`, `revised_blueprint`, `evidence_file`, `preserved_archive`).
- **8 Interconnected Laboratory Workstations (`AgentWorldScene.ts`):** Planner Room, Orchestrator Hub, Executor Lab, Independent Verifier, State & Evidence Vault, Recovery & Replan Room, Budget Monitor, Audit Log Terminal.
- **Corridor Waypoint Navigation:** Characters exit room doorways onto the central `DATA & EVIDENCE BUS` corridor (`y = 280`) and walk along orthogonal tracks to target doorways — never clipping through desks or walls.
- **Interactive Inspection:** Clicking any workstation or character selects it in the side-by-side `EngineeringInspector` (`Verifier`, `Plan / Replan`, `Station`, `Artifacts`, `Log` tabs).
