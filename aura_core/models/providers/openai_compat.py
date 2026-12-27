"""Optional OpenAI-compatible cloud provider adapter with structured error classification."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from aura_core.models.providers.base import (
    ERROR_INVALID_CREDENTIALS,
    ERROR_MALFORMED_RESPONSE,
    ERROR_NETWORK,
    ERROR_TIMEOUT,
    LLMProvider,
    ModelProviderError,
    NormalizedLLMResponse,
    NormalizedMessage,
    classify_http_error,
    redact_secrets,
)
from aura_core.schemas.reports import ModelInfo


class OpenAICompatibleProvider(LLMProvider):
    is_local = False

    def __init__(
        self,
        *,
        provider_name: str = "openai-compatible",
        base_url: str = "https://api.openai.com/v1",
        api_key: str = "",
        default_model: str = "gpt-4o-mini",
        max_retries: int = 1,
    ) -> None:
        self.provider_name = provider_name
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key.strip()
        self.default_model = default_model
        self.max_retries = max(0, min(max_retries, 3))

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key and self.base_url)

    async def list_models(self) -> list[ModelInfo]:
        if not self.is_configured:
            return [
                ModelInfo(
                    name=self.default_model,
                    provider=self.provider_name,
                    is_local=False,
                    available=False,
                    notes="Not configured (add API key in Models & Keys).",
                )
            ]
        return [
            ModelInfo(
                name=self.default_model,
                provider=self.provider_name,
                is_local=False,
                available=True,
                notes="Configured; test generation before relying on this model.",
            )
        ]

    async def health_check(self) -> tuple[bool, int]:
        return (self.is_configured, 1 if self.is_configured else 0)

    async def chat(
        self,
        messages: list[NormalizedMessage],
        model: str,
        *,
        temperature: float = 0.2,
        json_mode: bool = False,
        timeout: float = 60.0,
    ) -> NormalizedLLMResponse:
        chosen = model or self.default_model
        if not self.is_configured:
            raise ModelProviderError(
                f"{self.provider_name} is not configured.",
                provider=self.provider_name,
                model=chosen,
                category=ERROR_INVALID_CREDENTIALS,
                suggested_resolution="Add your API key in Models & Keys.",
            )

        payload: dict[str, Any] = {
            "model": chosen,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        trust_env = not self.base_url.startswith(("http://127.0.0.1", "http://localhost"))
        attempt = 0
        while True:
            start = time.perf_counter()
            try:
                async with httpx.AsyncClient(timeout=timeout, trust_env=trust_env) as client:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        headers=headers,
                    )
            except httpx.TimeoutException as exc:
                err = ModelProviderError(
                    f"{self.provider_name} timed out after {timeout:.0f}s.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_TIMEOUT,
                    retryable=True,
                )
                if attempt < self.max_retries:
                    attempt += 1
                    await asyncio.sleep(0.6 * attempt)
                    continue
                raise err from exc
            except httpx.HTTPError as exc:
                raise ModelProviderError(
                    redact_secrets(f"{self.provider_name} network error: {type(exc).__name__}", (self._api_key,)),
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_NETWORK,
                    retryable=True,
                ) from exc

            if resp.status_code != 200:
                info = classify_http_error(
                    provider=self.provider_name,
                    model=chosen,
                    status_code=resp.status_code,
                    raw_body=resp.text,
                    api_key=self._api_key,
                )
                err = ModelProviderError(
                    info["safe_message"],
                    provider=self.provider_name,
                    model=chosen,
                    category=info["category"],
                    http_status=resp.status_code,
                    retryable=info["retryable"],
                    suggested_resolution=info["suggested_resolution"],
                )
                if err.retryable and attempt < self.max_retries:
                    attempt += 1
                    await asyncio.sleep(0.8 * attempt)
                    continue
                raise err

            try:
                data = resp.json()
            except Exception as exc:
                raise ModelProviderError(
                    f"{self.provider_name} returned malformed JSON.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_MALFORMED_RESPONSE,
                ) from exc

            choices = data.get("choices") or []
            if not choices:
                raise ModelProviderError(
                    f"{self.provider_name} returned an empty choices list.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_MALFORMED_RESPONSE,
                )
            content = str((choices[0].get("message") or {}).get("content", "")).strip()
            if not content:
                raise ModelProviderError(
                    f"{self.provider_name} returned empty message content.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_MALFORMED_RESPONSE,
                )
            usage = data.get("usage") or {}
            return NormalizedLLMResponse(
                content=content,
                model=str(data.get("model") or chosen),
                provider=self.provider_name,
                is_local=False,
                latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
            )
