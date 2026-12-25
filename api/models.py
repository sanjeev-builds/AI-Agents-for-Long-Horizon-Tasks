"""Pydantic API models for AAFLHT Agent World."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ExecutionMode = Literal["live", "offline_demo", "controlled_failure", "historical_replay"]
DomainKind = Literal["revenue_v1", "structured_json_v1"]


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    service: str = "AAFLHT Agent World API"
    version: str = "0.1.0"
    active_runs: int = 0
    total_runs: int = 0


class ModelStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ollama_reachable: bool
    configured_model: str
    model_available: bool
    available_models: list[str] = Field(default_factory=list)
    error: str | None = None


class ScenarioInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    domain: DomainKind
    mode: ExecutionMode
    description: str
    demonstrates: list[str]


class DomainInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: DomainKind
    name: str
    description: str
    accepted_extensions: list[str]
    default_input_file: str
    default_output_file: str
    parameters: list[dict[str, str]]


class DomainsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domains: list[DomainInfo]
    scenarios: list[ScenarioInfo]


class ArtifactItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_id: str
    path: str
    produced_by_subtask: str
    verified: bool
    is_contract_output: bool
    sha256_hash: str | None = None
    size_bytes: int | None = None
    content_type: str = "application/octet-stream"
    preview: str | None = None


class RunSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    task_id: str
    domain: Literal['revenue_v1', 'structured_json_v1', 'repository_maintenance_v1']
    execution_mode: ExecutionMode
    scenario_id: str | None = None
    user_goal: str
    run_status: Literal[
        "queued",
        "running",
        "interrupted",
        "paused",
        "clarification_required",
        "approval_required",
        "completed",
        "blocked",
        "budget_exceeded",
        "cancelled",
        "failed",
    ]
    overall_status: str | None = None
    model_name: str | None = None
    plan_version: int = 0
    total_rounds: int = 0
    total_tool_calls: int = 0
    replan_count: int = 0
    verified_requirements: int = 0
    total_requirements: int = 0
    created_at: datetime
    completed_at: datetime | None = None
    elapsed_seconds: float | None = None
    error: str | None = None


class RunDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    meta: RunSummary
    state: dict[str, Any] | None = None
    artifacts: list[ArtifactItem] = Field(default_factory=list)
    event_count: int = 0
    is_historical_replay: bool = False


class HumanDecisionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intervention_id: str = Field(..., min_length=1)
    decision: Literal["approve", "reject", "clarify", "cancel"]
    response_text: str = Field(default="")
    actor: str = Field(default="user", min_length=1)


class ResumeRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_unknown_action: Literal["retry", "abort"] | None = None


class CancelRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="Cancelled via API")
