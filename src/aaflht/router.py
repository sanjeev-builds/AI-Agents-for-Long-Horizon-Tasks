"""
Phase II-F (Part B): Configurable Model Routing, Token/Request Accounting & Bounded Fallback.

Features:
  - Distinguishes deterministic (no-model), basic classification, standard planning,
    and complex recovery tiers.
  - Preserves `qwen2.5:7b` as the default local model; only routes to approved,
    available alternative models.
  - Tracks per-request model ID, inference latency, token usage (when reported by
    runtime), failure rates, and bounded fallback visibility.
  - Enforces optional `max_llm_requests` and `max_total_tokens` budgets.
"""

from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime
from enum import Enum
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from aaflht.llm_client import DEFAULT_OLLAMA_MODEL, LLMClientProtocol, LLMError, RuntimeBudgetExceeded
from aaflht.schemas import utc_now

T = TypeVar("T", bound=BaseModel)


class RoutingTier(str, Enum):
    DETERMINISTIC_NO_MODEL = "deterministic_no_model"
    BASIC_CLASSIFICATION = "basic_classification"
    STANDARD_PLANNING = "standard_planning"
    COMPLEX_RECOVERY = "complex_recovery"


class ModelRouteRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    route_id: str
    tier: RoutingTier
    requested_model: str
    selected_model: str
    fallback_used: bool = False
    reason: str
    duration_ms: float = Field(default=0.0, ge=0.0)
    prompt_tokens: int | None = None
    eval_tokens: int | None = None
    succeeded: bool
    error: str | None = None
    timestamp: datetime = Field(default_factory=utc_now)


class ModelRouter:
    """Drop-in `LLMClientProtocol` router with availability checks, telemetry & bounded fallback."""

    def __init__(
        self,
        *,
        clients: dict[str, LLMClientProtocol],
        default_model: str = DEFAULT_OLLAMA_MODEL,
        tier_preferences: dict[RoutingTier, list[str]] | None = None,
        max_llm_requests: int | None = None,
        max_total_tokens: int | None = None,
    ) -> None:
        if not clients:
            raise ValueError("ModelRouter requires at least one registered model client.")
        if default_model not in clients:
            raise ValueError(f"default_model '{default_model}' must be registered in clients.")
        self.clients = dict(clients)
        self.default_model = default_model
        self.tier_preferences = tier_preferences or {
            RoutingTier.BASIC_CLASSIFICATION: [default_model],
            RoutingTier.STANDARD_PLANNING: [default_model],
            RoutingTier.COMPLEX_RECOVERY: [default_model],
        }
        self.max_llm_requests = max_llm_requests
        self.max_total_tokens = max_total_tokens
        self._lock = threading.RLock()
        self._history: list[ModelRouteRecord] = []
        self._current_tier = RoutingTier.STANDARD_PLANNING
        self._total_requests = 0
        self._total_tokens = 0

    def set_tier(self, tier: RoutingTier) -> None:
        with self._lock:
            self._current_tier = tier

    def get_history(self) -> list[ModelRouteRecord]:
        with self._lock:
            return [r.model_copy(deep=True) for r in self._history]

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            total = len(self._history)
            failures = sum(1 for r in self._history if not r.succeeded)
            fallbacks = sum(1 for r in self._history if r.fallback_used)
            return {
                "default_model": self.default_model,
                "registered_models": sorted(self.clients.keys()),
                "total_requests": self._total_requests,
                "total_tokens": self._total_tokens,
                "failures": failures,
                "fallbacks": fallbacks,
                "failure_rate": round(failures / total, 4) if total else 0.0,
            }

    def _candidate_chain(self, tier: RoutingTier) -> list[str]:
        preferred = [m for m in self.tier_preferences.get(tier, []) if m in self.clients]
        if self.default_model not in preferred:
            preferred.append(self.default_model)
        return preferred

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
        tier: RoutingTier | None = None,
    ) -> T:
        with self._lock:
            eff_tier = tier or self._current_tier
            if eff_tier == RoutingTier.DETERMINISTIC_NO_MODEL:
                raise ValueError("Tier DETERMINISTIC_NO_MODEL should not invoke an LLM.")
            if self.max_llm_requests is not None and self._total_requests >= self.max_llm_requests:
                raise RuntimeBudgetExceeded(
                    f"ModelRouter LLM request budget exceeded ({self._total_requests} >= {self.max_llm_requests})."
                )
            if self.max_total_tokens is not None and self._total_tokens >= self.max_total_tokens:
                raise RuntimeBudgetExceeded(
                    f"ModelRouter token budget exceeded ({self._total_tokens} >= {self.max_total_tokens})."
                )
            candidates = self._candidate_chain(eff_tier)

        primary = candidates[0]
        last_exc: Exception | None = None
        for idx, model_name in enumerate(candidates):
            client = self.clients[model_name]
            started = time.monotonic()
            try:
                result = client.generate_structured(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=response_model,
                    temperature=temperature,
                )
                dur_ms = round((time.monotonic() - started) * 1000.0, 2)
                usage = getattr(client, "last_usage", None) or {}
                p_tok = usage.get("prompt_eval_count")
                e_tok = usage.get("eval_count")
                rec = ModelRouteRecord(
                    route_id=f"rt_{uuid.uuid4().hex[:12]}",
                    tier=eff_tier,
                    requested_model=primary,
                    selected_model=model_name,
                    fallback_used=(idx > 0),
                    reason=(
                        f"Routed {eff_tier.value} to primary model '{model_name}'."
                        if idx == 0
                        else f"Bounded fallback from '{primary}' to approved model '{model_name}'."
                    ),
                    duration_ms=dur_ms,
                    prompt_tokens=int(p_tok) if isinstance(p_tok, int) else None,
                    eval_tokens=int(e_tok) if isinstance(e_tok, int) else None,
                    succeeded=True,
                )
                with self._lock:
                    self._history.append(rec)
                    self._total_requests += 1
                    self._total_tokens += (rec.prompt_tokens or 0) + (rec.eval_tokens or 0)
                return result
            except Exception as exc:
                dur_ms = round((time.monotonic() - started) * 1000.0, 2)
                last_exc = exc
                rec = ModelRouteRecord(
                    route_id=f"rt_{uuid.uuid4().hex[:12]}",
                    tier=eff_tier,
                    requested_model=primary,
                    selected_model=model_name,
                    fallback_used=(idx > 0),
                    reason=f"Model '{model_name}' failed for tier {eff_tier.value}.",
                    duration_ms=dur_ms,
                    succeeded=False,
                    error=f"{type(exc).__name__}: {exc}",
                )
                with self._lock:
                    self._history.append(rec)
                    self._total_requests += 1
                if isinstance(exc, RuntimeBudgetExceeded):
                    raise
                if self.max_llm_requests is not None and self._total_requests >= self.max_llm_requests:
                    break
        assert last_exc is not None
        raise LLMError(f"All routed models {candidates} failed: {last_exc}") from last_exc
