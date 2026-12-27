"""Provider-independent LLM interface and normalized response types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from aura_core.schemas.reports import ModelInfo


class ModelProviderError(RuntimeError):
    """Raised when a model provider fails or is unreachable."""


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
