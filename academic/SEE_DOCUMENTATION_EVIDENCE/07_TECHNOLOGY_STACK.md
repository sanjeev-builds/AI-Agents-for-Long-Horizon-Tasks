# Development and evaluation environment

Inspected on 26 December 2026 IST. Host metadata describes this installation. The runner records describe the measured image. Exact host patch versions at every older trial cannot be inferred from the current installation.

| Layer | Observed version or capacity | Reason for use |
|---|---|---|
| Computer | Model 82WM, AMD Ryzen 7 7745HX with Radeon Graphics, 8 cores, 16 logical processors | Local service, containers and instrumentation |
| RAM | Two 8 GiB modules, reported speed 5600, 15,926,300 KiB OS-visible | Keep physical installation separate from visible and Docker allocations |
| GPU | NVIDIA GeForce RTX 4070 Laptop GPU, 8,188 MiB, driver 617.71 | Supports local inference. Per-trial GPU utilization unmeasured |
| OS | Microsoft Windows 11 Home Single Language 10.0.26300 | PowerShell workstation with a Linux Docker runtime |
| Git | 2.55.0.windows.3 | Local provenance and version history |
| Python | CPython 3.12.10 64-bit, SQLite 3.49.1 | AST inspection, deterministic checks and durable local data |
| Python package | aaflht 0.1.0 declared, Python ≥3.11 | Reusable engine with optional API and development extras |
| Validation and transport | Pydantic 2.13.5, HTTPX 0.28.1 | Typed contracts and HTTP model adapter |
| Service | FastAPI 0.165.1, Uvicorn 0.54.0, python-multipart 0.0.32 | Typed local API, upload parsing and event streams |
| Tests | pytest 9.1.1, pluggy 1.6.0 in recorded session | Marked live and offline suites |
| Ollama | 0.40.23, qwen2.5:7b, local ID 845dbda0ea48, listed size 4.7 GB | Structured edits without a hosted service. Temperature 0 in matched trials |
| Docker | Client and engine 28.5.1, CLI build e180ab8 | Fresh disposable checks with a fixed image |
| Recorded engine | 16 CPUs and 7,895,965,696 bytes memory reported in baseline audit and docker.txt | Engine allocation differs from per-container limits |
| Runner | aaflht-runner:offline-311, Python 3.11.15, GCC 14.2.0, pytest 9.1.1, pluggy 1.6.0, Pygments 2.21.0, iniconfig 2.3.0, packaging 26.3 | Dedicated local runner. A rebuilt Dockerfile may produce another identity |
| Web toolchain | Node.js 24.19.0, npm 11.17.0, TypeScript 5.9.3, Vite 5.4.21, @vitejs/plugin-react 4.7.0 | Typed UI builds and local API proxy |
| UI | React and react-dom 18.3.1, Phaser 3.90.0, three 0.180.0, lucide-react 0.460.0 | Views, agent scene, OrbitLab and icons |
| Styles | Tailwind CSS 3.4.19, PostCSS 8.5.34, Autoprefixer 10.7.1 | CSS generation and compatibility |
| Type packages | @types/react 18.3.32, @types/react-dom 18.3.7, @types/three 0.180.0 | Type checks |
| Browser QA | Chrome 159.0.8154.113 currently installed, playwright-core 1.56.1, Vitest 2.1.9, axe-core 4.10.3 | Browser script and state tests. Presence of axe-core does not certify accessibility |

Current image inspection and the recorded trial image match exactly.

`sha256:0be92e3d24f37b7c603e3021cbf2e83edb5a7c2af0665eb17775295d0590291c`

The version ranges in package manifests are installation constraints. Installed versions above come from Python distribution metadata and frontend/node_modules package manifests. No package directory is included. CIM, nvidia-smi, browser file metadata and local CLI queries supplied host details. See [runner log](raw_results/runtime.log) and [probe log](raw_results/probes1.log).
