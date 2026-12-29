"""Phase 1A tests: per-launch loopback API auth, storage preflight, and honest system health."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from aura_core.config import Settings
from aura_core.security.local_auth import TOKEN_HEADER, LocalSessionAuth
from aura_core.security.storage_guard import check_storage_preflight
from services.api.main import create_app


def _make_cfg(tmp_path: Path) -> Settings:
    return Settings(
        env="test",
        data_dir=tmp_path / "local",
        upload_dir=tmp_path / "uploads",
        ollama_base_url="http://127.0.0.1:1",
    )


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("POST", "/api/v1/agent/message", {"message": "hello"}),
        ("POST", "/api/v1/execution/browser/open", {"url": "https://example.com"}),
        ("POST", "/api/v1/execution/power/cancel", {}),
        ("POST", "/api/v1/checkpoints/startup-toggle", {"enabled": False}),
        ("GET", "/api/v1/providers", None),
        ("GET", "/api/v1/system/health", None),
    ],
)
def test_protected_routes_reject_unauthenticated_and_wrong_token(
    tmp_path: Path,
    method: str,
    path: str,
    payload: dict[str, object] | None,
) -> None:
    app = create_app(_make_cfg(tmp_path))
    anon = TestClient(app)

    r_missing = anon.request(method, path, json=payload) if payload is not None else anon.request(method, path)
    assert r_missing.status_code == 401
    assert r_missing.json()["code"] == "AUTH_REQUIRED"
    assert r_missing.headers.get("X-Request-ID")

    r_wrong = (
        anon.request(method, path, json=payload, headers={TOKEN_HEADER: "wrong-token-value"})
        if payload is not None
        else anon.request(method, path, headers={TOKEN_HEADER: "wrong-token-value"})
    )
    assert r_wrong.status_code == 401
    assert r_wrong.json()["code"] == "AUTH_INVALID"


def test_public_health_and_authenticated_system_health_and_token_rotation(tmp_path: Path) -> None:
    app1 = create_app(_make_cfg(tmp_path / "a"))
    app2 = create_app(_make_cfg(tmp_path / "b"))

    tok1 = app1.state.container.auth.auth_headers()[TOKEN_HEADER]
    tok2 = app2.state.container.auth.auth_headers()[TOKEN_HEADER]
    assert tok1 != tok2
    assert len(tok1) >= 40

    anon1 = TestClient(app1)
    pub = anon1.get("/api/v1/health")
    assert pub.status_code == 200
    assert tok1 not in pub.text

    authed = TestClient(app1, headers=app1.state.container.auth.auth_headers())
    prov = authed.get("/api/v1/providers")
    assert prov.status_code == 200

    sh = authed.get("/api/v1/system/health")
    assert sh.status_code == 200
    body = sh.json()
    assert body["auth"]["enabled"] is True
    assert body["database"]["ok"] is True
    assert tok1 not in sh.text
    assert body["engines"]["gdi_bitblt_capture"] == "unverified_in_bg_shell"


def test_token_file_written_when_persisted(tmp_path: Path) -> None:
    tok_path = tmp_path / ".session_token"
    auth = LocalSessionAuth(tok_path, enabled=True, persist_file=True)
    assert tok_path.exists()
    stored = tok_path.read_text(encoding="utf-8").strip()
    assert auth.verify(stored) is True
    assert auth.verify("not-the-token") is False
    assert auth.verify(None) is False


def test_storage_preflight_thresholds(tmp_path: Path) -> None:
    with patch("aura_core.security.storage_guard.get_drive_free_mb", return_value=120.0):
        res = check_storage_preflight(tmp_path, required_mb=250.0, warn_below_mb=2048.0)
        assert res["ok"] is False
        assert res["severity"] == "BLOCKED"

    with patch("aura_core.security.storage_guard.get_drive_free_mb", return_value=1024.0):
        res = check_storage_preflight(tmp_path, required_mb=250.0, warn_below_mb=2048.0)
        assert res["ok"] is True
        assert res["severity"] == "WARNING"

    with patch("aura_core.security.storage_guard.get_drive_free_mb", return_value=50000.0):
        res = check_storage_preflight(tmp_path, required_mb=250.0, warn_below_mb=2048.0)
        assert res["ok"] is True
        assert res["severity"] == "OK"


def test_system_health_provider_status_counts_distinguish_states(tmp_path: Path) -> None:
    app = create_app(_make_cfg(tmp_path))
    pm = app.state.container.plugin_manager
    pm.record_runtime_status("gemini", status="connected_working", error=None)
    pm.record_runtime_status("openai", status="invalid_credentials", error="HTTP 401")

    authed = TestClient(app, headers=app.state.container.auth.auth_headers())
    sh = authed.get("/api/v1/system/health")
    assert sh.status_code == 200
    counts = sh.json()["providers"]["counts"]
    assert counts.get("connected_working", 0) == 1
    assert counts.get("invalid_credentials", 0) == 1
    assert counts.get("not_configured", 0) >= 1
