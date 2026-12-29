"""Acceptance tests for AURA Head Agent & ChatGPT-style conversation persistence."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aura_core.agent.safe_files import (
    create_safe_folder,
    create_safe_text_file,
    list_safe_folder,
    resolve_safe_path,
)
from aura_core.config import Settings
from services.api.main import create_app


def test_safe_files_multistep_create_and_traversal_block(tmp_path: Path) -> None:
    folder = create_safe_folder("workspace_0", "AURA Projects", extra_roots=[tmp_path])
    assert folder["ok"] is True
    assert folder["verified"] is True

    readme = create_safe_text_file(
        "workspace_0",
        "AURA Projects/README.md",
        "# AURA Projects\nHello world.\n",
        extra_roots=[tmp_path],
    )
    assert readme["ok"] is True
    assert readme["verified"] is True

    listing = list_safe_folder("workspace_0", "AURA Projects", extra_roots=[tmp_path])
    assert listing["count"] == 1
    assert listing["items"][0]["name"] == "README.md"

    with pytest.raises(ValueError, match="traversal"):
        resolve_safe_path("workspace_0", "../../etc/passwd", extra_roots=[tmp_path])


def test_agent_conversation_continuity_and_honest_behaviors(tmp_settings: Settings) -> None:
    app = create_app(tmp_settings)
    client = TestClient(app, headers=app.state.container.auth.auth_headers())

    # 1. Create conversation & auto-title on first message
    c = client.post("/api/v1/conversations", json={"title": "New chat"})
    assert c.status_code == 200
    cid = c.json()["conversation_id"]

    # 2. Honest email handling (no Mail plugin page, no fake inbox read)
    mail = client.post(
        "/api/v1/agent/message",
        json={"conversation_id": cid, "message": "Find the latest email about my internship interview and summarise it."},
    )
    assert mail.status_code == 200
    assert "don't have access to your email" in mail.json()["assistant_message"].lower()
    assert mail.json()["verified"] is False

    # 3. Consequential folder + README request MUST wait for approval
    fold = client.post(
        "/api/v1/agent/message",
        json={
            "conversation_id": cid,
            "message": "Create a folder called AURA Test in Documents and create a README inside it.",
        },
    )
    assert fold.status_code == 200
    fbody = fold.json()
    assert fbody["status"] == "WAITING_APPROVAL"
    assert fbody["approval"]["status"] == "PENDING"
    assert len(fbody["approval"]["planned_steps"]) == 2
    tid = fbody["task_id"]

    # 4. Reject approval -> cancels cleanly with zero disk changes
    rej = client.post(f"/api/v1/agent/tasks/{tid}/approve", json={"approved": False})
    assert rej.status_code == 200
    assert rej.json()["status"] == "CANCELLED"

    # 5. Cancelled task cannot be re-approved later
    retry = client.post(f"/api/v1/agent/tasks/{tid}/approve", json={"approved": True})
    assert retry.status_code == 409

    # 6. Uninstall always requires permission
    un = client.post(
        "/api/v1/agent/message",
        json={"conversation_id": cid, "message": "Uninstall Spotify"},
    )
    assert un.status_code == 200
    assert un.json()["status"] == "WAITING_APPROVAL"
    assert un.json()["approval"]["reversible"] is False

    # 7. Math/verification works right inside the single chat
    ver = client.post(
        "/api/v1/agent/message",
        json={"conversation_id": cid, "message": "Check this answer: 15% of 200 is 35."},
    )
    assert ver.status_code == 200
    assert ver.json()["verified"] is True
    assert "30" in ver.json()["assistant_message"]

    # 8. Code analysis works right inside the single chat
    code = client.post(
        "/api/v1/agent/message",
        json={"conversation_id": cid, "message": "Find the bug in this code:\n```python\ndef f(x=[]):\n    return eval(x)\n```"},
    )
    assert code.status_code == 200
    assert "eval" in code.json()["assistant_message"].lower()

    # 9. Search, rename, reload, delete conversation
    found = client.get("/api/v1/conversations?q=internship")
    assert found.status_code == 200
    assert any(x["conversation_id"] == cid for x in found.json())

    ren = client.patch(f"/api/v1/conversations/{cid}", json={"title": "Renamed Chat"})
    assert ren.status_code == 200

    reloaded = client.get(f"/api/v1/conversations/{cid}")
    assert reloaded.status_code == 200
    assert reloaded.json()["conversation"]["title"] == "Renamed Chat"
    assert len(reloaded.json()["messages"]) >= 8

    dl = client.delete(f"/api/v1/conversations/{cid}")
    assert dl.status_code == 200
    assert client.get(f"/api/v1/conversations/{cid}").status_code == 404
