"""Local Ollama provider adapter using HTTPX."""

from __future__ import annotations

import logging
import time

import httpx

from aura_core.models.providers.base import (
    LLMProvider,
    ModelProviderError,
    NormalizedLLMResponse,
    NormalizedMessage,
)
from aura_core.schemas.reports import ModelInfo

logger = logging.getLogger(__name__)


class OllamaProvider(LLMProvider):
    provider_name = "ollama"
    is_local = True

    def __init__(self, base_url: str = "http://127.0.0.1:11434") -> None:
        self.base_url = base_url.rstrip("/")

    async def list_models(self) -> list[ModelInfo]:
        try:
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.warning("Ollama unreachable during list_models: %s", exc)
            return []

        models: list[ModelInfo] = []
        for entry in data.get("models", []):
            name = entry.get("name") or entry.get("model")
            if not name:
                continue
            models.append(
                ModelInfo(
                    name=name,
                    provider=self.provider_name,
                    is_local=True,
                    available=True,
                    size_bytes=entry.get("size"),
                    modified_at=entry.get("modified_at"),
                )
            )
        return models

    async def health_check(self) -> tuple[bool, int]:
        try:
            async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                return True, len(data.get("models", []))
        except Exception:
            return False, 0

    async def chat(
        self,
        messages: list[NormalizedMessage],
        model: str,
        *,
        temperature: float = 0.2,
        json_mode: bool = False,
        timeout: float = 60.0,
    ) -> NormalizedLLMResponse:
        payload: dict[str, object] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {"temperature": temperature},
        }
        if json_mode:
            payload["format"] = "json"

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException as exc:
            raise ModelProviderError(
                f"Ollama request timed out after {timeout:.0f}s for model '{model}'."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise ModelProviderError(
                f"Ollama returned HTTP {exc.response.status_code} for model '{model}'."
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelProviderError(
                f"Could not connect to local Ollama server at {self.base_url}."
            ) from exc

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        message_obj = data.get("message") or {}
        content = message_obj.get("content", "")
        if not isinstance(content, str):
            content = str(content)

        return NormalizedLLMResponse(
            content=content,
            model=data.get("model") or model,
            provider=self.provider_name,
            is_local=True,
            latency_ms=latency_ms,
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
        )
