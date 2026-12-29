"""Integration tests for FastAPI endpoints end-to-end."""

from __future__ import annotations

from fastapi.testclient import TestClient

from aura_core.config import Settings
from aura_core.models.gateway import ModelGateway
from aura_core.reliability.pipeline import ReliabilityPipeline
from services.api.main import create_app
from tests.conftest import FakeLocalProvider


def _make_client(tmp_settings: Settings, *, reachable: bool = True) -> TestClient:
    app = create_app(tmp_settings)
    fake = FakeLocalProvider(reply="Verified local assistant answer.", reachable=reachable)
    container = app.state.container
    container.gateway = ModelGateway(tmp_settings, local_provider=fake, audit_sink=container.store.save_audit)
    container.pipeline = ReliabilityPipeline(store=container.store, gateway=container.gateway)
    return TestClient(app, headers=container.auth.auth_headers())


def test_full_api_lifecycle(tmp_settings: Settings) -> None:
    client = _make_client(tmp_settings)

    # 1. Health & models & privacy
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["capabilities"]["live_web_search"] is False

    m = client.get("/api/v1/models")
    assert m.status_code == 200
    assert m.json()["ollama_reachable"] is True

    p = client.get("/api/v1/privacy")
    assert p.status_code == 200
    assert p.json()["local_only"] is True

    # 2. Chat
    chat = client.post("/api/v1/chat", json={"message": "Hello AURA"})
    assert chat.status_code == 200
    assert chat.json()["is_local"] is True
    assert "Verified local assistant" in chat.json()["reply"]

    # 3. Upload document
    upload = client.post(
        "/api/v1/documents/upload",
        files={"file": ("release_notes.txt", b"Project Orion launches in 2027 with 4 cores.", "text/plain")},
    )
    assert upload.status_code == 200
    doc_id = upload.json()["doc_id"]

    # 4. Verify claim against uploaded doc + math
    verify = client.post(
        "/api/v1/verify",
        json={
            "answer_text": "Project Orion launches in 2029 with 4 cores. 10 * 5 = 50.",
            "doc_ids": [doc_id],
            "use_llm": False,
        },
    )
    assert verify.status_code == 200
    body = verify.json()
    assert body["counts"]["CONTRADICTED"] == 1
    assert body["counts"]["SUPPORTED"] == 1
    report_id = body["report_id"]

    # 5. Retrieve saved report & list
    rep = client.get(f"/api/v1/reports/{report_id}")
    assert rep.status_code == 200
    assert rep.json()["report_id"] == report_id

    reps = client.get("/api/v1/reports")
    assert reps.status_code == 200
    assert any(r["report_id"] == report_id for r in reps.json())

    # 6. Delete document
    deleted = client.delete(f"/api/v1/documents/{doc_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    # 7. Audit log populated
    audit = client.get("/api/v1/audit")
    assert audit.status_code == 200
    assert len(audit.json()["entries"]) >= 3


def test_extract_and_check_endpoints(tmp_settings: Settings) -> None:
    client = _make_client(tmp_settings)
    ext = client.post("/api/v1/claims/extract", json={"text": "2 + 2 = 4.", "use_llm": False})
    assert ext.status_code == 200
    assert len(ext.json()["claims"]) == 1

    chk = client.post("/api/v1/claims/check", json={"claim_text": "2 + 2 = 5."})
    assert chk.status_code == 200
    assert chk.json()["status"] == "CONTRADICTED"
