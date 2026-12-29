"""Google Gemini API adapter with structured error classification and bounded retries."""

from __future__ import annotations

import asyncio
import logging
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

logger = logging.getLogger(__name__)


def _extract_google_error_message(resp: httpx.Response, api_key: str) -> str:
    try:
        data = resp.json()
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict):
            msg = str(err.get("message") or "")
            status = str(err.get("status") or "")
            combined = f"{status}: {msg}".strip(": ") if msg else status
            return redact_secrets(combined, (api_key,))
    except Exception as exc:
        logger.debug("Gemini error JSON parse fallback (%s)", type(exc).__name__)
    return redact_secrets(resp.text[:400], (api_key,))


def _extract_gemini_text(data: dict[str, Any]) -> str:
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        # Check promptFeedback block reason
        fb = data.get("promptFeedback")
        if isinstance(fb, dict) and fb.get("blockReason"):
            raise ModelProviderError(
                f"Gemini blocked the prompt: {fb.get('blockReason')}",
                provider="gemini",
                category=ERROR_MALFORMED_RESPONSE,
                suggested_resolution="Rephrase your request or switch to another model.",
            )
        raise ModelProviderError(
            "Gemini returned no candidates in response.",
            provider="gemini",
            category=ERROR_MALFORMED_RESPONSE,
            suggested_resolution="Retry or select a different Gemini model.",
        )
    content_obj = candidates[0].get("content") or {}
    parts = content_obj.get("parts") or []
    texts = [str(p.get("text", "")) for p in parts if isinstance(p, dict) and "text" in p]
    return "".join(texts).strip()


def _normalize_gemini_contents(messages: list[NormalizedMessage]) -> tuple[list[str], list[dict[str, Any]]]:
    """Ensure Gemini-valid alternating user/model turns and non-empty contents."""
    system_parts: list[str] = []
    contents: list[dict[str, Any]] = []
    for m in messages:
        if m.role == "system":
            if m.content.strip():
                system_parts.append(m.content)
            continue
        role = "model" if m.role == "assistant" else "user"
        text = m.content if m.content.strip() else " "
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"].append({"text": text})
        else:
            contents.append({"role": role, "parts": [{"text": text}]})
    if not contents:
        contents.append({"role": "user", "parts": [{"text": "Hello"}]})
    return system_parts, contents


class GeminiProvider(LLMProvider):
    provider_name = "gemini"
    is_local = False

    def __init__(
        self,
        *,
        api_key: str = "",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        default_model: str = "gemini-3.5-flash-lite",
        max_retries: int = 1,
        trust_env: bool = True,
    ) -> None:
        self._api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model.removeprefix("models/")
        self.max_retries = max(0, min(max_retries, 3))
        self.trust_env = trust_env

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
                    else "Not configured (add your Gemini API key in Models & Keys)."
                ),
            )
        ]

    async def discover_chat_models(self, *, timeout: float = 12.0) -> list[str]:
        if not self.is_configured:
            raise ModelProviderError(
                "Gemini API key is not configured.",
                provider=self.provider_name,
                model=self.default_model,
                category=ERROR_INVALID_CREDENTIALS,
                suggested_resolution="Add your Gemini API key in Models & Keys.",
            )
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=self.trust_env) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers={"x-goog-api-key": self._api_key},
                )
        except httpx.TimeoutException as exc:
            raise ModelProviderError(
                f"Gemini model discovery timed out after {timeout:.0f}s.",
                provider=self.provider_name,
                model=self.default_model,
                category=ERROR_TIMEOUT,
                retryable=True,
                suggested_resolution="Check your internet connection and retry.",
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelProviderError(
                redact_secrets(f"Gemini network error: {type(exc).__name__}", (self._api_key,)),
                provider=self.provider_name,
                model=self.default_model,
                category=ERROR_NETWORK,
                retryable=True,
                suggested_resolution="Check network/firewall/TLS access to generativelanguage.googleapis.com.",
            ) from exc

        if resp.status_code != 200:
            body_msg = _extract_google_error_message(resp, self._api_key)
            info = classify_http_error(
                provider="Google Gemini",
                model=self.default_model,
                status_code=resp.status_code,
                raw_body=body_msg,
                api_key=self._api_key,
            )
            raise ModelProviderError(
                info["safe_message"],
                provider=self.provider_name,
                model=self.default_model,
                category=info["category"],
                http_status=resp.status_code,
                retryable=info["retryable"],
                suggested_resolution=info["suggested_resolution"],
            )

        try:
            data = resp.json()
        except Exception as exc:
            raise ModelProviderError(
                "Gemini /models returned invalid JSON.",
                provider=self.provider_name,
                model=self.default_model,
                category=ERROR_MALFORMED_RESPONSE,
            ) from exc

        items = data.get("models") if isinstance(data, dict) else []
        chat_models: list[str] = []
        skip_tokens = ("tts", "image", "audio", "robotics", "computer", "embedding", "veo", "imagen", "banana")
        for m in items or []:
            if not isinstance(m, dict):
                continue
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            name = str(m.get("name") or "").removeprefix("models/")
            if not name or any(tok in name.lower() for tok in skip_tokens):
                continue
            chat_models.append(name)
        return chat_models

    async def health_check(self) -> tuple[bool, int]:
        return (self.is_configured, 1 if self.is_configured else 0)

    async def chat(
        self,
        messages: list[NormalizedMessage],
        model: str,
        *,
        temperature: float = 0.2,
        json_mode: bool = False,
        timeout: float = 30.0,
    ) -> NormalizedLLMResponse:
        if not self.is_configured:
            raise ModelProviderError(
                "Gemini provider is not configured.",
                provider=self.provider_name,
                model=model or self.default_model,
                category=ERROR_INVALID_CREDENTIALS,
                suggested_resolution="Add your Gemini API key in Models & Keys.",
            )

        chosen = (model or self.default_model).removeprefix("models/").strip()
        system_parts, contents = _normalize_gemini_contents(messages)
        gen_cfg: dict[str, Any] = {"temperature": temperature}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {"contents": contents, "generationConfig": gen_cfg}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

        attempt = 0
        while True:
            start = time.perf_counter()
            try:
                async with httpx.AsyncClient(timeout=timeout, trust_env=self.trust_env) as client:
                    resp = await client.post(
                        f"{self.base_url}/models/{chosen}:generateContent",
                        headers={"x-goog-api-key": self._api_key, "Content-Type": "application/json"},
                        json=payload,
                    )
            except httpx.TimeoutException as exc:
                err = ModelProviderError(
                    f"Gemini request timed out after {timeout:.0f}s (model: {chosen}).",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_TIMEOUT,
                    retryable=True,
                    suggested_resolution="Retry shortly or select a faster Flash/Lite model.",
                )
                if attempt < self.max_retries:
                    attempt += 1
                    await asyncio.sleep(0.6 * attempt)
                    continue
                raise err from exc
            except httpx.HTTPError as exc:
                raise ModelProviderError(
                    redact_secrets(f"Gemini network error: {type(exc).__name__}", (self._api_key,)),
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_NETWORK,
                    retryable=True,
                    suggested_resolution="Check internet/proxy/TLS connectivity to Google Gemini API.",
                ) from exc

            if resp.status_code != 200:
                body_msg = _extract_google_error_message(resp, self._api_key)
                info = classify_http_error(
                    provider="Google Gemini",
                    model=chosen,
                    status_code=resp.status_code,
                    raw_body=body_msg,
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
                # Bounded retry ONLY for transient retryable errors (never 401/403/404!)
                if err.retryable and attempt < self.max_retries:
                    attempt += 1
                    await asyncio.sleep(0.8 * attempt)
                    continue
                raise err

            try:
                data = resp.json()
            except Exception as exc:
                raise ModelProviderError(
                    "Gemini returned malformed JSON.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_MALFORMED_RESPONSE,
                    http_status=resp.status_code,
                ) from exc

            text = _extract_gemini_text(data)
            if not text:
                raise ModelProviderError(
                    "Gemini returned an empty response.",
                    provider=self.provider_name,
                    model=chosen,
                    category=ERROR_MALFORMED_RESPONSE,
                    http_status=resp.status_code,
                    suggested_resolution="Try again or pick another Gemini model.",
                )
            usage = data.get("usageMetadata") or {}
            return NormalizedLLMResponse(
                content=text,
                model=str(data.get("modelVersion") or chosen),
                provider=self.provider_name,
                is_local=False,
                latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
                prompt_tokens=usage.get("promptTokenCount"),
                completion_tokens=usage.get("candidatesTokenCount"),
            )

    async def analyze_image(
        self,
        prompt: str,
        image_b64: str,
        *,
        mime_type: str = "image/jpeg",
        model: str | None = None,
        system_prompt: str | None = None,
        json_mode: bool = False,
        timeout: float = 24.0,
    ) -> NormalizedLLMResponse:
        """Analyze a screenshot or image with Gemini multimodal vision (inlineData)."""
        if not self.is_configured:
            raise ModelProviderError(
                "Gemini API key is not configured.",
                provider=self.provider_name,
                model=model or self.default_model,
                category=ERROR_INVALID_CREDENTIALS,
                suggested_resolution="Add your Gemini API key in Models & Keys.",
            )
        chosen = (model or self.default_model).removeprefix("models/").strip()
        gen_cfg: dict[str, Any] = {"temperature": 0.2}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
        payload: dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {"inlineData": {"mimeType": mime_type, "data": image_b64}},
                    ],
                }
            ],
            "generationConfig": gen_cfg,
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=self.trust_env) as client:
                resp = await client.post(
                    f"{self.base_url}/models/{chosen}:generateContent",
                    headers={"x-goog-api-key": self._api_key, "Content-Type": "application/json"},
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ModelProviderError(
                f"Gemini vision timed out after {timeout:.0f}s (model: {chosen}).",
                provider=self.provider_name,
                model=chosen,
                category=ERROR_TIMEOUT,
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelProviderError(
                redact_secrets(f"Gemini vision network error: {type(exc).__name__}", (self._api_key,)),
                provider=self.provider_name,
                model=chosen,
                category=ERROR_NETWORK,
                retryable=True,
            ) from exc

        if resp.status_code != 200:
            body_msg = _extract_google_error_message(resp, self._api_key)
            info = classify_http_error(
                provider="Google Gemini",
                model=chosen,
                status_code=resp.status_code,
                raw_body=body_msg,
                api_key=self._api_key,
            )
            raise ModelProviderError(
                info["safe_message"],
                provider=self.provider_name,
                model=chosen,
                category=info["category"],
                http_status=resp.status_code,
                retryable=info["retryable"],
                suggested_resolution=info["suggested_resolution"],
            )

        try:
            data = resp.json()
        except Exception as exc:
            raise ModelProviderError(
                "Gemini vision returned malformed JSON.",
                provider=self.provider_name,
                model=chosen,
                category=ERROR_MALFORMED_RESPONSE,
            ) from exc

        text = _extract_gemini_text(data)
        usage = data.get("usageMetadata") or {}
        return NormalizedLLMResponse(
            content=text,
            model=str(data.get("modelVersion") or chosen),
            provider=self.provider_name,
            is_local=False,
            latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
            prompt_tokens=usage.get("promptTokenCount"),
            completion_tokens=usage.get("candidatesTokenCount"),
        )
