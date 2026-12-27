"""Privacy-aware hybrid model router (local-first default)."""

from __future__ import annotations

from dataclasses import dataclass

from aura_core.config import Settings
from aura_core.schemas.permissions import PrivacyClassification


class PrivacyPolicyError(PermissionError):
    """Raised when a requested model route violates privacy or consent policy."""


@dataclass(slots=True)
class RoutingDecision:
    provider_kind: str  # "local" | "cloud"
    model: str
    reason: str
    is_local: bool


class ModelRouter:
    """Selects local vs cloud provider strictly enforcing privacy & consent rules."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def select(
        self,
        *,
        requested_model: str | None = None,
        use_cloud: bool = False,
        cloud_consent: bool = False,
        privacy: PrivacyClassification = PrivacyClassification.PRIVATE,
        available_local_models: list[str] | None = None,
    ) -> RoutingDecision:
        if use_cloud:
            if not self.settings.allow_cloud_models:
                raise PrivacyPolicyError(
                    "Cloud models are disabled by AURA local-first policy (AURA_ALLOW_CLOUD_MODELS=false)."
                )
            if not self.settings.cloud_configured:
                raise PrivacyPolicyError(
                    "Cloud model requested, but no cloud API key is configured."
                )
            if self.settings.require_cloud_consent and not cloud_consent:
                raise PrivacyPolicyError(
                    f"Cloud transmission for {privacy.value} content requires explicit user consent (cloud_consent=true)."
                )
            if privacy == PrivacyClassification.SENSITIVE and not cloud_consent:
                raise PrivacyPolicyError(
                    "Sensitive content cannot be transmitted to cloud providers."
                )
            return RoutingDecision(
                provider_kind="cloud",
                model=requested_model or self.settings.cloud_model,
                reason="Explicit cloud route requested with active policy permission and user consent.",
                is_local=False,
            )

        # Default: local-first via Ollama
        chosen = requested_model or self.settings.default_local_model
        if available_local_models and chosen not in available_local_models:
            fallback = available_local_models[0]
            return RoutingDecision(
                provider_kind="local",
                model=fallback,
                reason=(
                    f"Local-first policy; requested local model '{chosen}' not installed, "
                    f"selected available local model '{fallback}'."
                ),
                is_local=True,
            )

        return RoutingDecision(
            provider_kind="local",
            model=chosen,
            reason=f"Local-first policy for {privacy.value} content (stays on device).",
            is_local=True,
        )
