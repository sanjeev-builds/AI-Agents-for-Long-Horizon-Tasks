"""Versioned FastAPI routes (`/api/v1/*`) for AAFLHT Agent World."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from aaflht.llm_client import DEFAULT_OLLAMA_MODEL, LLMError, OllamaClient
from api.models import (
    ArtifactItem,
    DomainKind,
    DomainsResponse,
    ExecutionMode,
    HealthResponse,
    ModelStatusResponse,
    RunDetailResponse,
    RunSummary,
)
from api.run_manager import MetadataStorageError, RunManager
from api.scenarios import BUILT_IN_SCENARIOS, SUPPORTED_DOMAINS

BENCHMARK_SUMMARY_PATH = Path("benchmarks") / "results" / "latest_summary.json"


def build_router(manager: RunManager) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["aaflht-v1"])

    @router.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            active_runs=manager.active_count,
            total_runs=len(manager.list_runs()),
        )

    @router.get("/model/status", response_model=ModelStatusResponse)
    def model_status() -> ModelStatusResponse:
        client = OllamaClient(model=DEFAULT_OLLAMA_MODEL)
        try:
            info = client.check_health(require_model=False)
            return ModelStatusResponse(
                ollama_reachable=bool(info["ollama_reachable"]),
                configured_model=str(info["configured_model"]),
                model_available=bool(info["model_available"]),
                available_models=list(info["available_models"]),
            )
        except LLMError as exc:
            return ModelStatusResponse(
                ollama_reachable=False,
                configured_model=DEFAULT_OLLAMA_MODEL,
                model_available=False,
                available_models=[],
                error=str(exc),
            )

    @router.get("/domains", response_model=DomainsResponse)
    def domains() -> DomainsResponse:
        return DomainsResponse(domains=SUPPORTED_DOMAINS, scenarios=BUILT_IN_SCENARIOS)

    @router.post("/runs", response_model=RunSummary, status_code=201)
    async def create_run(
        domain: DomainKind = Form("revenue_v1"),
        user_goal: str = Form(""),
        execution_mode: ExecutionMode = Form("offline_demo"),
        scenario_id: str | None = Form(None),
        date_column: str = Form("date"),
        amount_column: str = Form("revenue"),
        group_by_field: str = Form("category"),
        value_field: str = Form("amount"),
        max_rounds: int = Form(10, ge=1, le=25),
        max_tool_calls: int = Form(25, ge=0, le=100),
        max_retries_per_subtask: int = Form(1, ge=0, le=5),
        max_replans: int = Form(2, ge=0, le=5),
        max_runtime_seconds: float = Form(180.0, gt=1.0, le=600.0),
        file: UploadFile | None = File(None),
    ) -> RunSummary:
        uploaded_bytes: bytes | None = None
        uploaded_filename: str | None = None
        if file is not None and file.filename:
            uploaded_filename = Path(file.filename).name
            uploaded_bytes = await file.read()
        try:
            return manager.create_and_start_run(
                domain=domain,
                user_goal=user_goal,
                execution_mode=execution_mode,
                scenario_id=scenario_id or None,
                uploaded_bytes=uploaded_bytes,
                uploaded_filename=uploaded_filename,
                date_column=date_column,
                amount_column=amount_column,
                group_by_field=group_by_field,
                value_field=value_field,
                max_rounds=max_rounds,
                max_tool_calls=max_tool_calls,
                max_retries_per_subtask=max_retries_per_subtask,
                max_replans=max_replans,
                max_runtime_seconds=max_runtime_seconds,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except MetadataStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.get("/runs", response_model=list[RunSummary])
    def list_runs() -> list[RunSummary]:
        return manager.list_runs()

    @router.get("/runs/{run_id}", response_model=RunDetailResponse)
    def get_run(run_id: str) -> RunDetailResponse:
        try:
            detail = manager.get_run_detail(run_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except MetadataStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if detail is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
        return detail

    @router.get("/runs/{run_id}/events")
    def get_events(run_id: str, after_seq: int = Query(0, ge=0)) -> dict[str, Any]:
        try:
            if manager.get_run_detail(run_id) is None:
                raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
            events = manager.get_events(run_id, after_seq=after_seq)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except MetadataStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {"run_id": run_id, "count": len(events), "events": events}

    @router.get("/runs/{run_id}/stream")
    async def stream_run_events(
        run_id: str,
        request: Request,
        after_seq: int = Query(0, ge=0),
        last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    ) -> StreamingResponse:
        effective_after = after_seq
        if last_event_id and last_event_id.isdigit():
            effective_after = max(effective_after, int(last_event_id))
        try:
            if manager.get_run_detail(run_id) is None:
                raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except MetadataStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        async def _generator():
            async for chunk in manager.stream_events(run_id, after_seq=effective_after):
                if await request.is_disconnected():
                    break
                yield chunk

        return StreamingResponse(
            _generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.get("/runs/{run_id}/artifacts", response_model=list[ArtifactItem])
    def list_artifacts(run_id: str) -> list[ArtifactItem]:
        try:
            if manager.get_run_detail(run_id) is None:
                raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
            return manager.list_artifacts(run_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except MetadataStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.get("/runs/{run_id}/artifacts/{artifact_id}")
    def download_artifact(run_id: str, artifact_id: str) -> FileResponse:
        try:
            resolved = manager.resolve_artifact_file(run_id, artifact_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except MetadataStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if resolved is None:
            raise HTTPException(status_code=404, detail="Artifact not found.")
        fpath, item = resolved
        return FileResponse(
            path=str(fpath),
            media_type=item.content_type,
            filename=Path(item.path).name,
        )

    @router.get("/runs/{run_id}/verification")
    def get_verification(run_id: str) -> dict[str, Any]:
        try:
            report = manager.get_verification_report(run_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except MetadataStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if report is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
        return report

    @router.get("/benchmarks")
    def get_benchmarks() -> dict[str, Any]:
        if not BENCHMARK_SUMMARY_PATH.exists():
            return {
                "available": False,
                "message": "No measured benchmark results available.",
                "summary": None,
                "trials": [],
            }
        try:
            data = json.loads(BENCHMARK_SUMMARY_PATH.read_text(encoding="utf-8"))
            return {"available": True, **data}
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to read benchmark results: {exc}") from exc

    return router
