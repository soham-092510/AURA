"""Provider-independent LLM interface, normalized response types, and structured errors."""

from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from aura_core.schemas.reports import ModelInfo

logger = logging.getLogger(__name__)

# Error categories (never collapse everything into a bare message!)
ERROR_INVALID_CREDENTIALS = "invalid_credentials"
ERROR_UNSUPPORTED_MODEL = "unsupported_model"
ERROR_RATE_LIMITED = "rate_limited"
ERROR_QUOTA_BILLING = "quota_billing"
ERROR_TIMEOUT = "timeout"
ERROR_NETWORK = "network_error"
ERROR_MALFORMED_RESPONSE = "malformed_response"
ERROR_PROVIDER_UNAVAILABLE = "provider_unavailable"
ERROR_BAD_REQUEST = "bad_request"
ERROR_UNKNOWN = "unknown_error"


def redact_secrets(text: str, extra_secrets: tuple[str, ...] = ()) -> str:
    """Scrub API keys, bearer tokens, and query-param credentials from any error string."""
    out = str(text or "")
    for sec in extra_secrets:
        if sec and len(sec) >= 6:
            out = out.replace(sec, "[REDACTED]")
    out = re.sub(r"(?i)(key|api_key|token|authorization)=([^&\s\"']+)", r"\1=[REDACTED]", out)
    out = re.sub(r"(?i)bearer\s+[A-Za-z0-9._\-+/=]{8,}", "Bearer [REDACTED]", out)
    out = re.sub(r"\b(?:sk-[A-Za-z0-9_\-]{12,}|AIza[0-9A-Za-z_\-]{16,}|AQ\.[0-9A-Za-z_\-]{12,})\b", "[REDACTED]", out)
    return out.strip()


def _extract_clean_error_message(raw_body: str, api_key: str = "") -> str:
    """Extract a readable 1-line error message from JSON provider error envelopes."""
    text = str(raw_body or "").strip()
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                err = data.get("error")
                if isinstance(err, dict):
                    msg = str(err.get("message") or "").strip()
                    status = str(err.get("status") or err.get("code") or "").strip()
                    if msg:
                        text = f"{status}: {msg}".strip(": ") if status and status.lower() not in msg.lower() else msg
                elif isinstance(err, str) and err.strip():
                    text = err.strip()
                elif data.get("message"):
                    text = str(data["message"]).strip()
        except Exception as exc:
            logger.debug("Provider error JSON decode fallback (%s)", type(exc).__name__)
    # Collapse excess whitespace/newlines so chat error lines stay crisp and readable
    text = re.sub(r"\s+", " ", text).strip()
    return redact_secrets(text[:360], (api_key,))


def classify_http_error(
    *,
    provider: str,
    model: str,
    status_code: int,
    raw_body: str,
    api_key: str = "",
) -> dict[str, Any]:
    """Map an HTTP status + provider JSON body into a safe structured error dictionary."""
    safe_body = _extract_clean_error_message(raw_body, api_key)
    low = safe_body.lower()

    if status_code in (401, 403):
        if "billing" in low or "quota" in low:
            return {
                "category": ERROR_QUOTA_BILLING,
                "retryable": False,
                "safe_message": safe_body or f"HTTP {status_code}: quota or billing issue.",
                "suggested_resolution": f"Check billing/quota limits on your {provider} dashboard.",
            }
        resolution = f"Verify your {provider} API key is valid and enabled for this API."
        if "openai" in provider.lower() and api_key and not api_key.startswith("sk-"):
            resolution = (
                "Your saved OpenAI key doesn't start with 'sk-'. Replace it with a real OpenAI key "
                "from platform.openai.com/api-keys, or turn OpenAI OFF in Models & Keys."
            )
        return {
            "category": ERROR_INVALID_CREDENTIALS,
            "retryable": False,
            "safe_message": safe_body or f"HTTP {status_code}: authentication rejected.",
            "suggested_resolution": resolution,
        }

    if status_code == 404:
        return {
            "category": ERROR_UNSUPPORTED_MODEL,
            "retryable": False,
            "safe_message": safe_body or f"HTTP 404: model '{model}' was not found or is deprecated.",
            "suggested_resolution": "Click 'Test' in Models & Keys to discover supported models, then select a current model.",
        }

    if status_code == 429:
        is_rate_limit = "rate limit" in low or "rate_limit" in low or "requests per" in low or "too many requests" in low
        is_quota = (not is_rate_limit) and ("quota" in low or "billing" in low or "credit" in low)
        return {
            "category": ERROR_QUOTA_BILLING if is_quota else ERROR_RATE_LIMITED,
            "retryable": not is_quota,
            "safe_message": safe_body or "HTTP 429: rate limit or quota reached.",
            "suggested_resolution": (
                f"Check quota/billing on your {provider} account or switch to another enabled model."
                if is_quota
                else "Wait a moment and retry, or switch to another enabled model."
            ),
        }

    if status_code == 400:
        if "api key" in low or "api_key_invalid" in low or "invalid key" in low:
            return {
                "category": ERROR_INVALID_CREDENTIALS,
                "retryable": False,
                "safe_message": safe_body or "HTTP 400: API key rejected.",
                "suggested_resolution": f"Re-enter a valid {provider} API key in Models & Keys.",
            }
        if "model" in low and ("not found" in low or "not supported" in low or "deprecated" in low):
            return {
                "category": ERROR_UNSUPPORTED_MODEL,
                "retryable": False,
                "safe_message": safe_body or f"HTTP 400: model '{model}' is not supported.",
                "suggested_resolution": "Select a supported model from the live model list in Models & Keys.",
            }
        return {
            "category": ERROR_BAD_REQUEST,
            "retryable": False,
            "safe_message": safe_body or "HTTP 400: invalid request payload.",
            "suggested_resolution": "Verify the endpoint URL, model name, and provider settings.",
        }

    if status_code in (500, 502, 503, 504):
        return {
            "category": ERROR_PROVIDER_UNAVAILABLE,
            "retryable": True,
            "safe_message": safe_body or f"HTTP {status_code}: provider temporarily unavailable.",
            "suggested_resolution": "Retry shortly or fall back to another enabled model.",
        }

    return {
        "category": ERROR_UNKNOWN,
        "retryable": False,
        "safe_message": safe_body or f"HTTP {status_code} error.",
        "suggested_resolution": "Inspect the error details and verify your provider settings.",
    }


class ModelProviderError(RuntimeError):
    """Structured, redacted error raised when a model provider fails."""

    def __init__(
        self,
        message: str,
        *,
        provider: str = "unknown",
        model: str = "",
        category: str = ERROR_UNKNOWN,
        http_status: int | None = None,
        safe_message: str | None = None,
        retryable: bool = False,
        suggested_resolution: str = "",
    ) -> None:
        self.provider = provider
        self.model = model
        self.category = category
        self.http_status = http_status
        self.safe_message = redact_secrets(safe_message or message)
        self.retryable = retryable
        self.suggested_resolution = suggested_resolution
        super().__init__(self.safe_message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "category": self.category,
            "http_status": self.http_status,
            "safe_message": self.safe_message,
            "retryable": self.retryable,
            "suggested_resolution": self.suggested_resolution,
        }


@dataclass(slots=True)
class NormalizedMessage:
    role: str
    content: str


@dataclass(slots=True)
class NormalizedLLMResponse:
    content: str
    model: str
    provider: str
    is_local: bool
    latency_ms: float
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    raw_meta: dict[str, Any] = field(default_factory=dict)


class LLMProvider(ABC):
    """Common interface for all local and cloud model providers."""

    provider_name: str
    is_local: bool

    @abstractmethod
    async def list_models(self) -> list[ModelInfo]:
        """Return available models from this provider."""

    @abstractmethod
    async def health_check(self) -> tuple[bool, int]:
        """Return (reachable, model_count)."""

    @abstractmethod
    async def chat(
        self,
        messages: list[NormalizedMessage],
        model: str,
        *,
        temperature: float = 0.2,
        json_mode: bool = False,
        timeout: float = 60.0,
    ) -> NormalizedLLMResponse:
        """Execute a normalized chat completion."""
