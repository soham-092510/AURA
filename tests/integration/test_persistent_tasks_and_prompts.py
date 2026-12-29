"""Integration tests for Persistent Task Memory (crash/reboot resume) & Antigravity prompt generator."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from aura_core.config import Settings
from aura_core.memory.task_checkpoints import TASK_STATES, PersistentTaskStore
from services.api.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        data_dir=tmp_path / "local",
        upload_dir=tmp_path / "uploads",
        ollama_base_url="http://127.0.0.1:1",
    )
    app = create_app(cfg)
    return TestClient(app, headers=app.state.container.auth.auth_headers())


def test_checkpoint_survives_simulated_crash_with_idempotency_and_fresh_approval(tmp_path: Path) -> None:
    db_file = tmp_path / "local" / "aura.db"
    # Session 1: save diagnostic evidence + completed action + pending approval before restart
    store1 = PersistentTaskStore(db_file)
    t = store1.save_checkpoint(
        original_request="Fix HP Victus camera after EC reset",
        state="WAITING_FOR_RESTART",
        evidence={"pnp_devices": [], "frame_server": "Stopped"},
        hypotheses=["Disconnected cable", "EC bus hang"],
        completed_action={"idempotency_key": "diag_cam_v1", "action": "diagnose_camera"},
        pending_approval={"action": "restart_laptop", "delay_s": 15},
        next_planned_action="Re-enumerate camera hardware after reboot",
        restart_reason="Physical EC power-drain reset",
    )
    tid = t["task_id"]
    # Attempt duplicate completed_action -> must NOT duplicate!
    t2 = store1.save_checkpoint(
        task_id=tid,
        original_request="Fix HP Victus camera after EC reset",
        state="SYSTEM_OFFLINE",
        completed_action={"idempotency_key": "diag_cam_v1", "action": "diagnose_camera"},
    )
    assert len(t2["completed_actions"]) == 1
    assert t2["checkpoint_count"] == 2

    # Simulate unexpected crash / reboot: open a BRAND-NEW store object from disk
    del store1
    store2 = PersistentTaskStore(db_file)
    resumed = store2.resume_after_restart(tid, fresh_evidence={"pnp_devices_after_boot": []})
    assert resumed["ok"] is True
    assert resumed["skipped_completed_keys"] == ["diag_cam_v1"]
    assert resumed["requires_fresh_approval"] is True
    assert resumed["task"]["state"] == "RESUMING"
    assert resumed["task"]["needs_fresh_approval"] is True
    assert "post_restart_evidence" in resumed["task"]["evidence"]

    timeline = store2.get_task_timeline(tid)
    assert [e["state"] for e in timeline] == ["WAITING_FOR_RESTART", "SYSTEM_OFFLINE", "RESUMING"]


def test_all_18_task_states_supported(tmp_path: Path) -> None:
    store = PersistentTaskStore(tmp_path / "states.db")
    assert len(TASK_STATES) == 18
    tid = None
    for st in TASK_STATES:
        row = store.save_checkpoint(task_id=tid, original_request="Lifecycle test", state=st)
        tid = row["task_id"]
        assert row["state"] == st


def test_antigravity_prompt_generator_and_checkpoint_api_end_to_end(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    # 1. Save & list checkpoint via API
    cr = client.post(
        "/api/v1/checkpoints",
        json={
            "original_request": "Diagnose camera & survive reboot",
            "state": "WAITING_FOR_RESTART",
            "completed_action": {"idempotency_key": "check_pnp_1", "action": "diagnose_camera"},
            "next_planned_action": "Recheck PnP after login",
        },
    )
    assert cr.status_code == 200
    tid = cr.json()["task_id"]

    resumable = client.get("/api/v1/checkpoints?resumable=true").json()
    assert any(x["task_id"] == tid for x in resumable)

    # 2. Resume via API
    rr = client.post(f"/api/v1/checkpoints/{tid}/resume", json={"fresh_evidence": {"boot_ok": True}})
    assert rr.status_code == 200
    assert rr.json()["skipped_completed_keys"] == ["check_pnp_1"]

    # 3. Generate repo-grounded Antigravity prompt (works deterministically offline too!)
    pr = client.post(
        "/api/v1/prompts/antigravity",
        json={"idea": "Add continuous adaptive DXGI screen diffing with zero disk writes"},
    )
    assert pr.status_code == 200
    pbody = pr.json()
    assert pbody["ok"] is True
    assert "aura_core/" in pbody["generated_prompt"]
    assert "D:" in pbody["generated_prompt"]

    # 4. Verify prompt history persisted in SQLite
    hist = client.get("/api/v1/prompts/history").json()
    assert len(hist) == 1
    assert hist[0]["prompt_id"] == pbody["prompt_id"]
