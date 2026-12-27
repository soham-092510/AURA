"""Test fixtures for AURA v0.1."""

from __future__ import annotations

from pathlib import Path

import pytest

from aura_core.config import Settings
from aura_core.models.providers.base import LLMProvider, NormalizedLLMResponse, NormalizedMessage
from aura_core.schemas.reports import ModelInfo


class FakeLocalProvider(LLMProvider):
    provider_name = "fake-local"
    is_local = True

    def __init__(self, reply: str = "Mock local response.", reachable: bool = True) -> None:
        self.reply = reply
        self.reachable = reachable
        self.calls: list[tuple[list[NormalizedMessage], str, bool]] = []

    async def list_models(self) -> list[ModelInfo]:
        if not self.reachable:
            return []
        return [
            ModelInfo(
                name="qwen2.5-coder:3b",
                provider=self.provider_name,
                is_local=True,
                available=True,
            )
        ]

    async def health_check(self) -> tuple[bool, int]:
        return (self.reachable, 1 if self.reachable else 0)

    async def chat(
        self,
        messages: list[NormalizedMessage],
        model: str,
        *,
        temperature: float = 0.2,
        json_mode: bool = False,
        timeout: float = 60.0,
    ) -> NormalizedLLMResponse:
        self.calls.append((messages, model, json_mode))
        return NormalizedLLMResponse(
            content=self.reply,
            model=model,
            provider=self.provider_name,
            is_local=True,
            latency_ms=4.2,
        )


@pytest.fixture
def tmp_settings(tmp_path: Path) -> Settings:
    cfg = Settings(
        env="test",
        data_dir=tmp_path / "data_local",
        upload_dir=tmp_path / "data_docs",
        allow_cloud_models=False,
        cloud_api_key="",
    )
    cfg.ensure_dirs()
    return cfg
