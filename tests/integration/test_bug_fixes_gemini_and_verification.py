"""Automated regression suite for Bug 1–7 (Gemini structured errors, real test, fallback, honest verification)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from aura_core.config import Settings
from aura_core.models.providers.base import (
    ERROR_INVALID_CREDENTIALS,
    ERROR_MALFORMED_RESPONSE,
    ERROR_QUOTA_BILLING,
    ERROR_RATE_LIMITED,
    ERROR_TIMEOUT,
    ERROR_UNSUPPORTED_MODEL,
    ModelProviderError,
    NormalizedMessage,
    redact_secrets,
)
from aura_core.models.providers.gemini import GeminiProvider
from services.api.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        data_dir=tmp_path / "local",
        upload_dir=tmp_path / "uploads",
        ollama_base_url="http://127.0.0.1:1",
    )
    app = create_app(cfg)
    return TestClient(app, headers=app.state.container.auth.auth_headers())


def _patch_httpx_async_client(monkeypatch: pytest.MonkeyPatch, handler) -> None:
    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def _factory(*args, **kwargs):
        kwargs["transport"] = transport
        kwargs.pop("trust_env", None)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", _factory)


def test_secret_redaction_helper() -> None:
    raw = "Error calling https://example.com?key=AIzaSyTESTKEY1234567890&foo=1 Bearer AQ.ABCDEF1234567890"
    cleaned = redact_secrets(raw)
    assert "AIzaSyTESTKEY1234567890" not in cleaned
    assert "AQ.ABCDEF1234567890" not in cleaned
    assert "[REDACTED]" in cleaned


def test_gemini_valid_response_parses_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "modelVersion": "gemini-3.5-flash-lite",
                "candidates": [{"content": {"parts": [{"text": "Hello from Gemini!"}]}}],
                "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 4},
            },
        )

    _patch_httpx_async_client(monkeypatch, handler)
    prov = GeminiProvider(api_key="test-key-123456", default_model="gemini-3.5-flash-lite", max_retries=0)
    resp = asyncio.run(prov.chat([NormalizedMessage(role="user", content="Hi")], "gemini-3.5-flash-lite"))
    assert resp.content == "Hello from Gemini!"
    assert resp.model == "gemini-3.5-flash-lite"
    assert resp.prompt_tokens == 5


@pytest.mark.parametrize(
    ("status_code", "body", "expected_cat", "expected_retry"),
    [
        (401, {"error": {"status": "UNAUTHENTICATED", "message": "API key not valid"}}, ERROR_INVALID_CREDENTIALS, False),
        (404, {"error": {"status": "NOT_FOUND", "message": "models/gemini-2.0-flash is no longer available"}}, ERROR_UNSUPPORTED_MODEL, False),
        (429, {"error": {"status": "RESOURCE_EXHAUSTED", "message": "Rate limit exceeded"}}, ERROR_RATE_LIMITED, True),
        (429, {"error": {"status": "RESOURCE_EXHAUSTED", "message": "Quota exceeded for billing account"}}, ERROR_QUOTA_BILLING, False),
    ],
)
def test_gemini_structured_http_error_classification(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
    body: dict,
    expected_cat: str,
    expected_retry: bool,
) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=body)

    _patch_httpx_async_client(monkeypatch, handler)
    prov = GeminiProvider(api_key="AIzaSySECRETKEY999999", default_model="gemini-2.0-flash", max_retries=0)
    with pytest.raises(ModelProviderError) as exc_info:
        asyncio.run(prov.chat([NormalizedMessage(role="user", content="Hi")], "gemini-2.0-flash"))
    err = exc_info.value
    assert err.category == expected_cat
    assert err.http_status == status_code
    assert err.retryable is expected_retry
    assert "AIzaSySECRETKEY999999" not in err.safe_message
    assert err.suggested_resolution


def test_gemini_timeout_classified_as_retryable(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    _patch_httpx_async_client(monkeypatch, handler)
    prov = GeminiProvider(api_key="k-12345678", default_model="gemini-3.5-flash-lite", max_retries=0)
    with pytest.raises(ModelProviderError) as exc_info:
        asyncio.run(prov.chat([NormalizedMessage(role="user", content="Hi")], "gemini-3.5-flash-lite"))
    assert exc_info.value.category == ERROR_TIMEOUT
    assert exc_info.value.retryable is True


def test_gemini_malformed_response_raises_structured_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"candidates": []})

    _patch_httpx_async_client(monkeypatch, handler)
    prov = GeminiProvider(api_key="k-12345678", default_model="gemini-3.5-flash-lite", max_retries=0)
    with pytest.raises(ModelProviderError) as exc_info:
        asyncio.run(prov.chat([NormalizedMessage(role="user", content="Hi")], "gemini-3.5-flash-lite"))
    assert exc_info.value.category == ERROR_MALFORMED_RESPONSE


def test_deterministic_diagnostics_work_with_all_models_disabled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aura_core.agent import head_agent as ha_mod

    monkeypatch.setattr(
        ha_mod,
        "collect_camera_diagnostics",
        lambda: {
            "platform_supported": True,
            "layers": {
                "pnp_enumeration": {"ok": True, "devices": [{"FriendlyName": "HP Wide Vision HD Camera", "Status": "Unknown", "Problem": 45, "Present": False}]},
                "services": {"ok": True, "services": []},
                "privacy_permissions": {"ok": True, "data": {"hkcu_consent": "Allow"}},
            },
        },
    )
    client = _make_client(tmp_path)
    # Turn OFF Ollama (and no cloud keys added -> ZERO models enabled!)
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    r = client.post("/api/v1/agent/message", json={"message": "Check my camera"})
    assert r.status_code == 200
    assert "Error 45" in r.json()["assistant_message"]
    assert r.json()["verified"] is True


def test_opening_device_manager_never_claims_camera_fixed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aura_core.agent import head_agent as ha_mod

    cam_state = {"problem": 45, "present": False}

    def _fake_cam():
        return {
            "platform_supported": True,
            "layers": {
                "pnp_enumeration": {
                    "ok": True,
                    "devices": [
                        {
                            "FriendlyName": "HP Wide Vision HD Camera",
                            "Status": "Unknown" if cam_state["problem"] == 45 else "OK",
                            "Problem": cam_state["problem"],
                            "Present": cam_state["present"],
                        }
                    ],
                },
                "services": {"ok": True, "services": []},
                "privacy_permissions": {"ok": True, "data": {"hkcu_consent": "Allow"}},
            },
        }

    monkeypatch.setattr(ha_mod, "collect_camera_diagnostics", _fake_cam)
    client = _make_client(tmp_path)
    app = client.app
    monkeypatch.setattr(
        app.state.container.head_agent.os_adapter,
        "open_application",
        lambda name: {"ok": True, "app": name, "verified": True},
    )

    m1 = client.post("/api/v1/agent/message", json={"message": "My camera isn't working. Diagnose it."}).json()
    cid = m1["conversation_id"]
    m2 = client.post(
        "/api/v1/agent/message",
        json={"conversation_id": cid, "message": "please fix this without harming my laptop"},
    ).json()
    assert m2["status"] == "WAITING_APPROVAL"
    tid = m2["task_id"]

    # Case A: Approve while Error 45 STILL persists -> must NOT say "Done and verified!"
    ap = client.post(f"/api/v1/agent/tasks/{tid}/approve", json={"approved": True}).json()
    assert ap["status"] == "PARTIALLY_RESOLVED"
    assert ap["verified"] is False
    assert "NOT fixed yet" in ap["assistant_message"]
    assert "Done and verified!" not in ap["assistant_message"]

    # Case B: User asks "have you solved??" -> live re-check still reports Error 45 honestly
    m3 = client.post("/api/v1/agent/message", json={"conversation_id": cid, "message": "have you solved??"}).json()
    assert "NOT solved yet" in m3["assistant_message"]

    # Case C: Hardware reappears -> re-check reports detected, still honest about video stream!
    cam_state["problem"] = 0
    cam_state["present"] = True
    m4 = client.post("/api/v1/agent/message", json={"conversation_id": cid, "message": "now check"}).json()
    assert "now detects your camera" in m4["assistant_message"]
    assert m4["status"] == "PARTIALLY_RESOLVED"


def test_plugin_manager_test_rejects_models_ok_when_generation_404(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "GET" and "/models" in str(req.url):
            return httpx.Response(
                200,
                json={"models": [{"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"]}]},
            )
        return httpx.Response(
            404,
            json={"error": {"status": "NOT_FOUND", "message": "models/gemini-2.0-flash is no longer available"}},
        )

    _patch_httpx_async_client(monkeypatch, handler)
    client = _make_client(tmp_path)
    client.post("/api/v1/providers/gemini/connect", json={"api_key": "AIzaSyFAKE12345678", "selected_model": "gemini-2.0-flash", "enable": True})
    res = client.post("/api/v1/providers/gemini/test").json()
    assert res["ok"] is False
    assert res["status"] == ERROR_UNSUPPORTED_MODEL
    assert res["error_detail"]["http_status"] == 404
    assert "gemini-3.5-flash-lite" in res["models"]


def test_fallback_provider_used_when_primary_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _make_client(tmp_path)
    pm = client.app.state.container.plugin_manager

    # Disable Ollama so fallback goes straight from Gemini -> OpenAI
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    # Configure gemini as primary failing with 404, and openai as fallback succeeding
    client.post("/api/v1/providers/gemini/connect", json={"api_key": "AIzaSyFAIL12345678", "selected_model": "gemini-2.0-flash", "enable": True})
    client.patch("/api/v1/providers/gemini", json={"role": "primary"})
    client.post("/api/v1/providers/openai/connect", json={"api_key": "sk-OK1234567890", "selected_model": "gpt-4o-mini", "enable": True})
    client.patch("/api/v1/providers/openai", json={"role": "fallback"})

    def handler(req: httpx.Request) -> httpx.Response:
        if "generativelanguage.googleapis.com" in str(req.url):
            return httpx.Response(404, json={"error": {"status": "NOT_FOUND", "message": "retired"}})
        return httpx.Response(
            200,
            json={"model": "gpt-4o-mini", "choices": [{"message": {"content": "Hello from fallback OpenAI!"}}]},
        )

    _patch_httpx_async_client(monkeypatch, handler)
    r = client.post("/api/v1/agent/message", json={"message": "Tell me a fun fact about oceans."})
    assert r.status_code == 200
    body = r.json()
    assert "Hello from fallback OpenAI!" in body["assistant_message"]
    assert "fallback model" in body["assistant_message"]
    assert body["verified"] is True
    assert pm.get_provider_state("gemini")["last_status"] == ERROR_UNSUPPORTED_MODEL
