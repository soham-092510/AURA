"""Unit tests for ModelRouter local-first privacy policy and secret redaction."""

from __future__ import annotations

import pytest

from aura_core.config import Settings
from aura_core.models.router import ModelRouter, PrivacyPolicyError
from aura_core.schemas.permissions import PrivacyClassification
from aura_core.security.redaction import redact_text


def test_router_defaults_to_local() -> None:
    router = ModelRouter(Settings(allow_cloud_models=False, cloud_api_key=""))
    dec = router.select(available_local_models=["qwen2.5-coder:3b"])
    assert dec.is_local is True
    assert dec.provider_kind == "local"
    assert dec.model == "qwen2.5-coder:3b"


def test_router_blocks_cloud_when_disabled() -> None:
    router = ModelRouter(Settings(allow_cloud_models=False, cloud_api_key="sk-test1234567890123456"))
    with pytest.raises(PrivacyPolicyError, match="disabled"):
        router.select(use_cloud=True, cloud_consent=True)


def test_router_blocks_cloud_without_consent() -> None:
    router = ModelRouter(
        Settings(
            allow_cloud_models=True,
            require_cloud_consent=True,
            cloud_api_key="sk-test1234567890123456",
        )
    )
    with pytest.raises(PrivacyPolicyError, match="consent"):
        router.select(use_cloud=True, cloud_consent=False, privacy=PrivacyClassification.PRIVATE)

    allowed = router.select(
        use_cloud=True, cloud_consent=True, privacy=PrivacyClassification.PUBLIC
    )
    assert allowed.is_local is False
    assert allowed.provider_kind == "cloud"


def test_redaction_strips_keys_and_passwords() -> None:
    raw = "key=sk-1234567890abcdefghijklmnop password=SuperSecretValue123 Bearer abcdefghijklmnopqrstuvwx"
    red = redact_text(raw)
    assert "sk-1234567890" not in red
    assert "SuperSecretValue123" not in red
    assert "abcdefghijklmnopqrstuvwx" not in red
    assert "[REDACTED" in red
