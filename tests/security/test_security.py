"""Security tests: AST injection prevention, upload validation, cloud policy enforcement, headers."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from aura_core.config import Settings
from aura_core.reliability.deterministic_checks import safe_eval_arithmetic
from services.api.main import create_app


@pytest.mark.parametrize(
    "payload",
    [
        "__import__('os').system('echo pwn')",
        "open('secret.txt').read()",
        "(lambda: 1)()",
        "2 ** 1000000",
        "().__class__.__base__.__subclasses__()",
    ],
)
def test_safe_eval_rejects_code_injection_and_dos(payload: str) -> None:
    with pytest.raises(ValueError):
        safe_eval_arithmetic(payload)


def test_upload_rejects_disallowed_extension_and_empty_file(tmp_settings: Settings) -> None:
    app = create_app(tmp_settings)
    client = TestClient(app, headers=app.state.container.auth.auth_headers())

    bad_ext = client.post(
        "/api/v1/documents/upload",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    empty = client.post(
        "/api/v1/documents/upload",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty.status_code == 400


def test_cloud_chat_blocked_by_default_and_security_headers_present(tmp_settings: Settings) -> None:
    app = create_app(tmp_settings)
    client = TestClient(app, headers=app.state.container.auth.auth_headers())

    resp = client.post(
        "/api/v1/chat",
        json={"message": "Secret data", "use_cloud": True, "cloud_consent": True},
    )
    assert resp.status_code == 403
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("X-Request-ID")


def test_404_missing_report_has_no_stack_trace(tmp_settings: Settings) -> None:
    app = create_app(tmp_settings)
    client = TestClient(app, headers=app.state.container.auth.auth_headers())
    resp = client.get("/api/v1/reports/rep_doesnotexist")
    assert resp.status_code == 404
    assert "Traceback" not in resp.text
