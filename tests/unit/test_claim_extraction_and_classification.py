"""Unit tests for claim extraction, classification, and LLM fallback."""

from __future__ import annotations

import pytest

from aura_core.config import Settings
from aura_core.models.gateway import ModelGateway
from aura_core.reliability.claim_classifier import classify_claim
from aura_core.reliability.claim_extractor import (
    deterministic_extract_claims,
    extract_claims,
)
from aura_core.schemas.claims import ClaimType
from tests.conftest import FakeLocalProvider


def test_deterministic_splits_compound_sentence() -> None:
    text = "Python was created by Guido van Rossum in 1991 and is always faster than C++."
    claims = deterministic_extract_claims(text)
    assert len(claims) >= 2
    assert any("Guido" in c.text for c in claims)
    assert any("faster than C++" in c.text for c in claims)


def test_classifier_categories() -> None:
    assert classify_claim("15% of 200 is 35.") == ClaimType.MATHEMATICAL
    assert classify_claim("```python\nprint(1)\n```") == ClaimType.PROGRAMMING
    assert classify_claim("I think dark mode is better than light mode.") == ClaimType.OPINION
    assert classify_claim("The market will likely double by 2035.") == ClaimType.PREDICTION
    assert classify_claim("Python was created in 1991.") == ClaimType.HISTORICAL
    assert classify_claim("POST /api/v1/verify returns status code 200.") == ClaimType.API_RELATED


@pytest.mark.asyncio
async def test_llm_extraction_json_and_malformed_fallback(tmp_settings: Settings) -> None:
    good_json = '{"claims": [{"text": "Earth orbits the Sun."}, {"text": "Water boils at 100 C."}]}'
    gw = ModelGateway(tmp_settings, local_provider=FakeLocalProvider(reply=good_json))
    claims, method, model, _, warnings = await extract_claims(
        "Earth orbits the Sun. Water boils at 100 C.",
        gateway=gw,
        use_llm=True,
    )
    assert method == "llm"
    assert model == "qwen2.5-coder:3b"
    assert len(claims) == 2
    assert warnings == []

    bad_gw = ModelGateway(tmp_settings, local_provider=FakeLocalProvider(reply="not json at all"))
    claims_fb, method_fb, _, _, warnings_fb = await extract_claims(
        "Python was created in 1991.",
        gateway=bad_gw,
        use_llm=True,
    )
    assert method_fb == "llm+fallback"
    assert len(claims_fb) == 1
    assert len(warnings_fb) == 1
