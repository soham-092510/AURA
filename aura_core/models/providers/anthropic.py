"""Optional Anthropic Claude API adapter with structured error classification."""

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


class AnthropicProvider(LLMProvider):
    provider_name = "anthropic"
    is_local = False

    def __init__(
        self,
        *,
        api_key: str = "",
        base_url: str = "https://api.anthropic.com",
        default_model: str = "claude-sonnet-4-20250514",
        max_retries: int = 1,
    ) -> None:
        self._api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.max_retries = max(0, min(max_retries, 3))

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def list_models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                name=self.default_model,
                provider=self.provider_name,
                is_local=False,
                available=self.is_configured,
                notes=(
                    "Configured; test generation before relying on this model."
                    if self.is_configured
                    else "Not configured (add your Anthropic API key in Models & Keys)."
                ),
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
                "Anthropic provider is not configured.",
                provider=self.provider_name,
                model=chosen,
                category=ERROR_INVALID_CREDENTIALS,
                suggested_resolution="Add your Anthropic API key in Models & Keys.",
            )
        system_parts = [m.content for m in messages if m.role == "system"]
        user_messages = [
            {"role": m.role, "content": m.content}
            for m in messages
            if m.role in ("user", "assistant")
        ] or [{"role": "user", "content": "Hello"}]
        payload: dict[str, Any] = {
            "model": chosen,
            "max_tokens": 1024,
            "temperature": temperature,
            "messages": user_messages,
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)

        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

        attempt = 0
        while True:
            start = time.perf_counter()
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.post(
                        f"{self.base_url}/v1/messages", json=payload, headers=headers
                    )
            except httpx.TimeoutException as exc:
                err = ModelProviderError(
                    f"Anthropic timed out after {timeout:.0f}s.",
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
                    redact_secrets(f"Anthropic network error: {type(exc).__name__}", (self._api_key,)),
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_NETWORK,
                    retryable=True,
                ) from exc

            if resp.status_code != 200:
                info = classify_http_error(
                    provider="Anthropic Claude",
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
                    "Anthropic returned malformed JSON.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_MALFORMED_RESPONSE,
                ) from exc

            blocks = data.get("content") or []
            text = "".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict)).strip()
            if not text:
                raise ModelProviderError(
                    "Anthropic returned an empty response.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_MALFORMED_RESPONSE,
                )
            usage = data.get("usage") or {}
            return NormalizedLLMResponse(
                content=text,
                model=data.get("model") or chosen,
                provider=self.provider_name,
                is_local=False,
                latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
                prompt_tokens=usage.get("input_tokens"),
                completion_tokens=usage.get("output_tokens"),
            )
