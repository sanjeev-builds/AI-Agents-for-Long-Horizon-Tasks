"""
Local Ollama HTTP Client for AAFLHT.

Why this module exists:
-----------------------
Our system relies on local LLM inference via Ollama (`http://localhost:11434`)
without paid external APIs or heavy frameworks (LangChain/LangGraph).
This module provides:
  1. A clean `LLMClientProtocol` interface so components (Planner, Executor)
     can be tested both with deterministic test doubles and with live Ollama models.
  2. `OllamaClient`: A lightweight `httpx`-based client that:
     - Checks local Ollama server reachability and available models (`GET /api/tags`).
     - Enforces structured JSON outputs using Ollama's JSON schema `format` parameter
       (`POST /api/chat`).
     - Enforces explicit network timeouts (Section 6 safety constraint).
     - Validates all LLM responses through Pydantic v2 before returning them to callers.
"""

from __future__ import annotations

import json
import time
from contextvars import ContextVar
import re
from typing import Any, Protocol, TypeVar
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

# Recommended models for NVIDIA GeForce RTX 4070 Laptop GPU (8 GB VRAM) + 16 GB RAM
DEFAULT_OLLAMA_MODEL = "qwen2.5:7b"
FALLBACK_LIGHTWEIGHT_MODEL = "qwen2.5:3b"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_TIMEOUT_SECONDS = 120.0
RUN_DEADLINE: ContextVar[float | None] = ContextVar("run_deadline", default=None)


class RuntimeBudgetExceeded(Exception):
    """The run deadline has expired."""


def remaining_timeout(default: float) -> float:
    deadline = RUN_DEADLINE.get()
    if deadline is None:
        return default
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise RuntimeBudgetExceeded("Runtime limit exceeded")
    return min(default, remaining)


class LLMError(Exception):
    """Base exception for LLM client failures."""


class LLMConnectionError(LLMError):
    """Raised when the local Ollama server cannot be reached or times out."""


class LLMModelNotFoundError(LLMError):
    """Raised when the requested model is not pulled in local Ollama."""


class LLMOutputValidationError(LLMError):
    """Raised when the LLM output is not valid JSON or fails Pydantic schema validation."""


class LLMClientProtocol(Protocol):
    """Protocol implemented by both `OllamaClient` and deterministic test clients."""

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        """Generate a response from the LLM and validate it against `response_model`."""
        ...


def extract_json_payload(raw_text: str) -> str:
    """
    Clean raw LLM text to extract the JSON object.

    Even when `format` is set, some models occasionally wrap output in
    ```json ... ``` markdown fences or include leading/trailing whitespace.
    """
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()

    # If there is leading prose before the first '{' and after the last '}'
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        return cleaned[first_brace : last_brace + 1]

    return cleaned


LOOPBACK_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1"})


def is_loopback_url(url: str) -> bool:
    """Return True only when `url` targets a verified local loopback host."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    host = (parsed.hostname or "").strip().lower()
    return parsed.scheme in ("http", "https") and host in LOOPBACK_HOSTS


class OllamaClient:
    """
    HTTP client for local Ollama inference (`http://localhost:11434`).

    For verified loopback base URLs (`localhost`, `127.0.0.1`, `::1`), uses
    `trust_env=False` so system/environment HTTP_PROXY variables do not
    misroute local daemon calls. Remote endpoints retain standard proxy
    resolution (`trust_env=True`).
    """

    def __init__(
        self,
        model: str = DEFAULT_OLLAMA_MODEL,
        base_url: str = DEFAULT_OLLAMA_BASE_URL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.last_usage: dict[str, int] | None = None

    def _trust_env_for_base_url(self) -> bool:
        """Disable proxy inheritance only for verified local loopback URLs."""
        return not is_loopback_url(self.base_url)

    def _create_http_client(self, timeout: float) -> httpx.Client:
        return httpx.Client(timeout=timeout, trust_env=self._trust_env_for_base_url())

    def list_local_models(self) -> list[str]:
        """
        Query `GET /api/tags` to inspect locally pulled Ollama models.
        Raises `LLMConnectionError` if the Ollama daemon is unreachable.
        """
        url = f"{self.base_url}/api/tags"
        try:
            with self._create_http_client(timeout=10.0) as client:
                response = client.get(url)
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise LLMConnectionError(
                f"Cannot reach local Ollama server at {self.base_url}. "
                f"Ensure Ollama is installed and running (`ollama serve`). Details: {exc}"
            ) from exc

        models = data.get("models", [])
        return [str(m.get("name", "")) for m in models if m.get("name")]

    def check_health(self, require_model: bool = True) -> dict[str, Any]:
        """
        Verify that the Ollama server is reachable and (optionally) that `self.model`
        is pulled locally.
        """
        available_models = self.list_local_models()
        model_available = any(
            m == self.model or m.startswith(f"{self.model}:")
            for m in available_models
        )
        if require_model and not model_available:
            raise LLMModelNotFoundError(
                f"Model '{self.model}' is not pulled in local Ollama. "
                f"Available models: {available_models}. "
                f"Run: `ollama pull {self.model}`"
            )
        return {
            "ollama_reachable": True,
            "configured_model": self.model,
            "model_available": model_available,
            "available_models": available_models,
        }

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        """
        Send a chat completion request to Ollama's `/api/chat` endpoint with
        JSON schema enforcement, and validate the output into `response_model`.
        """
        url = f"{self.base_url}/api/chat"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": response_model.model_json_schema(),
            "options": {
                "temperature": temperature,
            },
        }

        try:
            with self._create_http_client(timeout=remaining_timeout(self.timeout_seconds)) as client:
                response = client.post(url, json=payload)
                if response.status_code == 404:
                    raise LLMModelNotFoundError(
                        f"Ollama returned 404 for model '{self.model}'. "
                        f"Ensure the model is pulled via `ollama pull {self.model}`."
                    )
                response.raise_for_status()
                body = response.json()
        except LLMModelNotFoundError:
            raise
        except httpx.TimeoutException as exc:
            remaining_timeout(self.timeout_seconds)
            raise LLMConnectionError(
                f"Ollama request timed out after {self.timeout_seconds}s for model '{self.model}'."
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMConnectionError(
                f"HTTP error communicating with Ollama at {url}: {exc}"
            ) from exc
        except ValueError as exc:
            raise LLMOutputValidationError(
                f"Malformed JSON envelope from Ollama at {url}: {exc}"
            ) from exc

        remaining_timeout(self.timeout_seconds)
        if not isinstance(body, dict) or not isinstance(body.get("message"), dict):
            raise LLMOutputValidationError("Ollama response requires a message object.")
        usage: dict[str, int] = {}
        for key in ("prompt_eval_count", "eval_count", "total_duration"):
            val = body.get(key)
            if isinstance(val, int) and not isinstance(val, bool):
                usage[key] = val
        self.last_usage = usage or None
        raw_content = body["message"].get("content", "")
        if not isinstance(raw_content, str):
            raise LLMOutputValidationError("Ollama message content must be a string.")
        if not raw_content or not str(raw_content).strip():
            raise LLMOutputValidationError(
                "Ollama returned an empty message content for structured generation."
            )

        json_text = extract_json_payload(str(raw_content))

        try:
            parsed_json = json.loads(json_text)
        except json.JSONDecodeError as exc:
            raise LLMOutputValidationError(
                f"LLM output is not valid JSON: {exc}. Raw output: {raw_content!r}"
            ) from exc

        try:
            return response_model.model_validate(parsed_json)
        except ValidationError as exc:
            raise LLMOutputValidationError(
                f"LLM output failed Pydantic validation for {response_model.__name__}: {exc}"
            ) from exc

