"""
FastAPI Application Entry Point for AAFLHT — Agent World.

Binds to loopback by default (`127.0.0.1:8000`) with explicit local CORS allowlist.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import build_router
from api.run_manager import RunManager

ALLOWED_LOCAL_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]


def create_app(runs_root: str | Path = Path("workspace") / "api_runs") -> FastAPI:
    manager = RunManager(runs_root=runs_root)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        manager.shutdown()

    app = FastAPI(
        title="AAFLHT — Agent World API",
        description="Evidence-Gated Agentic AI Execution and Reliability Platform",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.run_manager = manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_LOCAL_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Last-Event-ID"],
    )

    app.include_router(build_router(manager))
    return app


app = create_app()
