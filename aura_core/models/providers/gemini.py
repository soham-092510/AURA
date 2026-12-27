"""Optional Google Gemini API adapter (inactive unless API key + policy + consent)."""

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


class GeminiProvider(LLMProvider):
    provider_name = "gemini"
    is_local = False

    def __init__(
        self,
        *,
        api_key: str = "",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        default_model: str = "gemini-2.0-flash",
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
                    else "Not configured (set AURA_GEMINI_API_KEY)."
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
            raise ModelProviderError("Gemini provider is not configured.")
        chosen = model or self.default_model
        system_parts = [m.content for m in messages if m.role == "system"]
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in messages
            if m.role in ("user", "assistant")
        ]
        gen_cfg: dict[str, object] = {"temperature": temperature}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"

        payload: dict[str, object] = {"contents": contents, "generationConfig": gen_cfg}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/models/{chosen}:generateContent",
                    params={"key": self._api_key},
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise ModelProviderError(f"Gemini API request failed: {type(exc).__name__}") from exc

        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        return NormalizedLLMResponse(
            content=text,
            model=chosen,
            provider=self.provider_name,
            is_local=False,
            latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
        )
