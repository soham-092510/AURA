"""Optional OpenAI-compatible cloud provider adapter.

Inactive unless both an API key is configured AND privacy policy + per-request consent allow cloud calls.
"""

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


class OpenAICompatibleProvider(LLMProvider):
    is_local = False

    def __init__(
        self,
        *,
        provider_name: str = "openai-compatible",
        base_url: str = "https://api.openai.com/v1",
        api_key: str = "",
        default_model: str = "gpt-4o-mini",
    ) -> None:
        self.provider_name = provider_name
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key.strip()
        self.default_model = default_model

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
                    notes="Not configured (set AURA_CLOUD_API_KEY and AURA_ALLOW_CLOUD_MODELS=true).",
                )
            ]
        return [
            ModelInfo(
                name=self.default_model,
                provider=self.provider_name,
                is_local=False,
                available=True,
                notes="Configured; requires explicit per-request cloud consent.",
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
            raise ModelProviderError(
                "Cloud model provider is not configured. Set AURA_CLOUD_API_KEY first."
            )

        payload: dict[str, object] = {
            "model": model or self.default_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException as exc:
            raise ModelProviderError(
                f"Cloud provider timed out after {timeout:.0f}s."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise ModelProviderError(
                f"Cloud provider returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelProviderError(
                "Could not reach configured cloud model endpoint."
            ) from exc

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        choices = data.get("choices") or []
        if not choices:
            raise ModelProviderError("Cloud provider returned an empty choices list.")
        content = (choices[0].get("message") or {}).get("content", "")
        usage = data.get("usage") or {}

        return NormalizedLLMResponse(
            content=content,
            model=data.get("model") or model,
            provider=self.provider_name,
            is_local=False,
            latency_ms=latency_ms,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
        )
