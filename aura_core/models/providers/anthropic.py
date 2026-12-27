"""Optional Anthropic Claude API adapter (inactive unless API key + policy + consent)."""

from __future__ import annotations

import time

import httpx

from aura_core.models.providers.base import (
    LLMProvider,
    ModelProviderError,
    NormalizedLLMResponse,
    NormalizedMessage,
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
        default_model: str = "claude-3-5-sonnet-latest",
    ) -> None:
        self._api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model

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
                    "Configured; requires AURA_ALLOW_CLOUD_MODELS=true and per-request consent."
                    if self.is_configured
                    else "Not configured (set AURA_ANTHROPIC_API_KEY)."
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
        if not self.is_configured:
            raise ModelProviderError("Anthropic provider is not configured.")
        system_parts = [m.content for m in messages if m.role == "system"]
        user_messages = [
            {"role": m.role, "content": m.content}
            for m in messages
            if m.role in ("user", "assistant")
        ]
        payload: dict[str, object] = {
            "model": model or self.default_model,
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
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/v1/messages", json=payload, headers=headers
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise ModelProviderError(f"Anthropic API request failed: {type(exc).__name__}") from exc

        blocks = data.get("content") or []
        text = "".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict))
        usage = data.get("usage") or {}
        return NormalizedLLMResponse(
            content=text,
            model=data.get("model") or model,
            provider=self.provider_name,
            is_local=False,
            latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
            prompt_tokens=usage.get("input_tokens"),
            completion_tokens=usage.get("output_tokens"),
        )
