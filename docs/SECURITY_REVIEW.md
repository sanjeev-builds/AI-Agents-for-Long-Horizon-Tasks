# AAFLHT — Application Security Review (Phase 12)

**Scope:** Controlled local academic execution platform (`src/aaflht/`, `api/`, `frontend/`). Not intended for unauthenticated public internet exposure.

| Threat Vector | Status | Defense Implemented | Verification Evidence |
|---|---|---|---|
| Path traversal & symlink escape | **Mitigated** | Lexical validation (`planner.py:129`) + physical `Path.resolve().is_relative_to()` (`tools.py:120`) + server-generated run IDs & opaque `artifact_id` downloads (`api/run_manager.py`) | `test_workspace_boundary_blocks_path_traversal_and_absolute_paths`, `test_api_security_rejects_bad_extensions_and_path_traversal` |
| Arbitrary shell / code execution | **Mitigated** | Strict 8-tool allowlist in `WorkspaceToolRegistry`; zero `subprocess`, `os.system`, `eval`, `exec` | `test_tool_registry_rejects_unpermitted_tools_and_invalid_arguments` |
| Source input overwrite (B11) | **Mitigated (Defense-in-Depth)** | `WorkspaceToolRegistry.protect_read_only_path()` blocks writes to pinned inputs + `IndependentVerifier` SHA-256 verification catches any external tampering | `test_b11_pinned_source_and_internal_files_cannot_be_overwritten`, Scenario 6 (`input_integrity_protection`) |
| Internal state/log tampering via tools | **Mitigated** | `tools.py` denies read/write on `task_state.json` & `events.jsonl`; `TaskStateStore` enforces cooperative `caller_role="orchestrator"` on ALL mutating methods including `mark_failed()` (B06) | `test_b06_*`, `test_b11_*`, `test_only_orchestrator_may_mutate_state` |
| File upload abuse | **Mitigated** | 2 MB `MAX_UPLOAD_BYTES` limit, strict `.csv`/`.json` extension allowlist per domain, server-controlled fixed filenames (`sales.csv`, `records.json`) | `api/run_manager.py`, `test_api_security_rejects_bad_extensions_and_path_traversal` |
| Loopback proxy leakage (B02) | **Mitigated** | `OllamaClient` disables proxy inheritance (`trust_env=False`) strictly for verified loopback hosts (`localhost`, `127.0.0.1`, `::1`); remote endpoints retain `trust_env=True` | `test_b02_*` + 3/3 live Ollama tests |
| CORS & binding | **Mitigated** | Uvicorn binds `127.0.0.1:8000`; explicit localhost CORS allowlist in `api/main.py` | `api/main.py` |
| XSS in goal / artifact preview | **Mitigated** | React escapes all JSX text & `<pre>` previews by default; zero `dangerouslySetInnerHTML` used anywhere in `frontend/src/` | Code audit of `frontend/src/` |
| Prompt injection via uploaded CSV/JSON | **Partially Mitigated** | Untrusted file content cannot bypass immutable contracts (`RevenueTaskContract` / `StructuredJsonTaskContract`) or deterministic Decimal verification, but could induce wasted tool calls within `ExecutionBudget` | Architectural boundary; documented in `KNOWN_LIMITATIONS.md` |
| Same-process isolation | **Documented Limitation** | Single Python process; not OS container/sandbox isolation against hostile host code | Documented for Phase II |
