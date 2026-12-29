"""Acceptance tests for deterministic Windows power control (safely mocked — never powers off PC!)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from aura_core.config import Settings
from aura_core.execution.power_engine import (
    execute_power_action,
    is_explicit_power_confirmation,
    parse_power_intent,
)
from services.api.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        data_dir=tmp_path / "local",
        upload_dir=tmp_path / "uploads",
        ollama_base_url="http://127.0.0.1:1",
    )
    app = create_app(cfg)
    return TestClient(app, headers=app.state.container.auth.auth_headers())


def test_parse_all_power_commands_and_delays() -> None:
    p1 = parse_power_intent("AURA, shut down my laptop.")
    assert p1 is not None and p1.action == "shutdown" and p1.delay_seconds == 15 and p1.requires_confirmation

    p2 = parse_power_intent("Turn off my laptop in 30 seconds.")
    assert p2 is not None and p2.action == "shutdown" and p2.delay_seconds == 30

    p3 = parse_power_intent("Restart my laptop in 2 minutes")
    assert p3 is not None and p3.action == "restart" and p3.delay_seconds == 120

    p4 = parse_power_intent("Put my laptop to sleep.")
    assert p4 is not None and p4.action == "sleep"

    p5 = parse_power_intent("Hibernate my laptop.")
    assert p5 is not None and p5.action == "hibernate"

    p6 = parse_power_intent("Cancel the scheduled shutdown.")
    assert p6 is not None and p6.action == "cancel_shutdown" and not p6.requires_confirmation

    p7 = parse_power_intent("AURA, stop the shutdown.")
    assert p7 is not None and p7.action == "cancel_shutdown"

    p8 = parse_power_intent("Sign out of Windows")
    assert p8 is not None and p8.action == "sign_out"


def test_ambiguous_or_negative_speech_never_triggers_power() -> None:
    for phrase in [
        "maybe shut down my laptop later",
        "don't shut down my laptop",
        "my laptop shut down yesterday randomly",
        "should I restart my laptop?",
        "how to hibernate windows 11",
        "what is sleep mode?",
        "yeah ok sure",
    ]:
        assert parse_power_intent(phrase) is None, f"Should NOT match: {phrase}"


def test_explicit_confirmation_must_match_exact_action() -> None:
    assert is_explicit_power_confirmation("Yes, shut it down", "shutdown") is True
    assert is_explicit_power_confirmation("Confirm shutdown", "shutdown") is True
    assert is_explicit_power_confirmation("Yes, restart it", "shutdown") is False  # wrong action!
    assert is_explicit_power_confirmation("yeah sure", "shutdown") is False  # ambiguous!
    assert is_explicit_power_confirmation("no don't shut it down", "shutdown") is False
    assert is_explicit_power_confirmation("Yes, hibernate it", "hibernate") is True


def test_execute_power_action_uses_allowlisted_argv_and_honest_status() -> None:
    fake_ok = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
    with patch("aura_core.execution.power_engine.is_windows", return_value=True), patch(
        "aura_core.execution.power_engine.subprocess.run", return_value=fake_ok
    ) as mock_run:
        res = execute_power_action("shutdown", delay_seconds=30)
        assert res["ok"] is True
        assert res["command_accepted"] is True
        assert res["initiation_state"] == "initiated"
        assert res["power_off_verifiable"] is False
        argv = mock_run.call_args.args[0]
        assert argv[1:] == ["/s", "/t", "30"]

        res_h = execute_power_action("hibernate")
        assert res_h["ok"] is True
        assert mock_run.call_args.args[0][1:] == ["/h"]

        res_c = execute_power_action("cancel_shutdown")
        assert res_c["ok"] is True
        assert res_c["initiation_state"] == "cancelled"
        assert mock_run.call_args.args[0][1:] == ["/a"]


def test_offline_power_shutdown_confirmation_and_cancel_via_api(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    # ZERO LLM providers configured — deterministic local path must work offline!
    r = client.post("/api/v1/agent/message", json={"message": "Turn off my laptop in 30 seconds."})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "WAITING_APPROVAL"
    assert body["verified"] is False
    assert body["approval"]["objective_type"] == "system_power"
    assert body["approval"]["planned_steps"][0]["args"]["delay_seconds"] == 30
    tid = body["task_id"]

    # Mock actual Windows shutdown execution cleanly
    with patch("aura_core.execution.power_engine.subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        res_app = client.post(f"/api/v1/agent/tasks/{tid}/approve", json={"approved": True})
        assert res_app.status_code == 200
        abody = res_app.json()
        assert abody["status"] == "ACTION_COMPLETED"
        assert abody["verified"] is False  # cannot verify actual power-off from same session!

        # Cancel scheduled shutdown
        res_cancel = client.post("/api/v1/agent/message", json={"message": "Cancel the scheduled shutdown."})
        assert res_cancel.status_code == 200
        cbody = res_cancel.json()
        assert cbody["status"] == "COMPLETED"
        assert any(s["tool"] == "cancel_shutdown" for s in cbody["steps"])
