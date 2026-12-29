"""Provider-independent ModelGateway coordinating routing, execution, and audit logging."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from aura_core.config import Settings
from aura_core.models.providers.anthropic import AnthropicProvider
from aura_core.models.providers.base import (
    LLMProvider,
    NormalizedLLMResponse,
    NormalizedMessage,
)
from aura_core.models.providers.gemini import GeminiProvider
from aura_core.models.providers.ollama import OllamaProvider
from aura_core.models.providers.openai_compat import OpenAICompatibleProvider
from aura_core.models.router import ModelRouter, PrivacyPolicyError, RoutingDecision
from aura_core.schemas.permissions import AuditEntry, PermissionLevel, PrivacyClassification
from aura_core.schemas.reports import ModelInfo

logger = logging.getLogger(__name__)


class ModelGateway:
    def __init__(
        self,
        settings: Settings,
        local_provider: LLMProvider | None = None,
        cloud_provider: OpenAICompatibleProvider | None = None,
        audit_sink: Any | None = None,
    ) -> None:
        self.settings = settings
        self.local_provider: LLMProvider = local_provider or OllamaProvider(
            settings.ollama_base_url
        )
        self.cloud_provider: OpenAICompatibleProvider = cloud_provider or OpenAICompatibleProvider(
            provider_name=settings.cloud_provider_name,
            base_url=settings.cloud_base_url,
            api_key=settings.cloud_api_key,
            default_model=settings.cloud_model,
        )
        self.anthropic_provider = AnthropicProvider(
            api_key=settings.anthropic_api_key,
            default_model=settings.anthropic_model,
        )
        self.gemini_provider = GeminiProvider(
            api_key=settings.gemini_api_key,
            default_model=settings.gemini_model,
        )
        self.router = ModelRouter(settings)
        self._audit_sink = audit_sink

    def _record_audit(self, entry: AuditEntry) -> None:
        if self._audit_sink is not None:
            try:
                self._audit_sink(entry)
            except Exception as exc:
                logger.warning("Audit sink write failed (%s)", type(exc).__name__)

    async def health(self) -> tuple[bool, int]:
        return await self.local_provider.health_check()

    async def list_models(self) -> tuple[bool, list[ModelInfo]]:
        local_reachable, _ = await self.local_provider.health_check()
        models: list[ModelInfo] = []
        if local_reachable:
            models.extend(await self.local_provider.list_models())
        else:
            models.append(
                ModelInfo(
                    name=self.settings.default_local_model,
                    provider=self.local_provider.provider_name,
                    is_local=True,
                    available=False,
                    notes=f"Local Ollama server unreachable at {self.settings.ollama_base_url}.",
                )
            )
        models.extend(await self.cloud_provider.list_models())
        models.extend(await self.anthropic_provider.list_models())
        models.extend(await self.gemini_provider.list_models())
        return local_reachable, models

    async def chat(
        self,
        messages: list[NormalizedMessage],
        *,
        requested_model: str | None = None,
        use_cloud: bool = False,
        cloud_consent: bool = False,
        privacy: PrivacyClassification = PrivacyClassification.PRIVATE,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> tuple[NormalizedLLMResponse, RoutingDecision]:
        available_local: list[str] = []
        if not use_cloud:
            local_models = await self.local_provider.list_models()
            available_local = [m.name for m in local_models if m.available]

        try:
            decision = self.router.select(
                requested_model=requested_model,
                use_cloud=use_cloud,
                cloud_consent=cloud_consent,
                privacy=privacy,
                available_local_models=available_local or None,
            )
        except PrivacyPolicyError as exc:
            self._record_audit(
                AuditEntry(
                    audit_id=f"aud_{uuid.uuid4().hex[:12]}",
                    permission_level=PermissionLevel.P3_EXTERNAL_CLOUD,
                    action="model_gateway.chat",
                    purpose="Route LLM request",
                    affected_system="model_router",
                    decision="BLOCKED_POLICY",
                    outcome="SKIPPED",
                    details={"reason": str(exc), "privacy": privacy.value},
                )
            )
            raise

        provider: LLMProvider = (
            self.cloud_provider if decision.provider_kind == "cloud" else self.local_provider
        )
        perm = (
            PermissionLevel.P3_EXTERNAL_CLOUD
            if decision.provider_kind == "cloud"
            else PermissionLevel.P0_PUBLIC_CHAT
        )

        resp = await provider.chat(
            messages,
            decision.model,
            temperature=temperature,
            json_mode=json_mode,
            timeout=self.settings.model_timeout_seconds,
        )
        self._record_audit(
            AuditEntry(
                audit_id=f"aud_{uuid.uuid4().hex[:12]}",
                permission_level=perm,
                action="model_gateway.chat",
                purpose=f"LLM completion via {resp.provider}:{resp.model}",
                affected_system=resp.provider,
                decision="ALLOWED",
                outcome="SUCCESS",
                details={
                    "model": resp.model,
                    "is_local": resp.is_local,
                    "latency_ms": resp.latency_ms,
                },
            )
        )
        return resp, decision
