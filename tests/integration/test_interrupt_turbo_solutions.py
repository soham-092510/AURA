"""Tests for AURA InterruptManager, Freeze state, Autonomy/Turbo, Solution Comparison, and cross-domain routing."""

from __future__ import annotations

from fastapi.testclient import TestClient

from aura_core.agent.interrupt_manager import (
    AutonomyLevel,
    is_stop_command,
    parse_autonomy_command,
)
from aura_core.agent.solutions import compare_camera_solutions, compare_performance_solutions
from aura_core.config import Settings
from services.api.main import create_app


def test_stop_command_detection() -> None:
    for phrase in ("STOP", "stop it", "Hey AURA, stop everything!", "Wait", "pause", "Freeze!", "cancel that"):
        assert is_stop_command(phrase) is True
    for normal in ("What are my laptop specs?", "Why does my video stop playing?"):
        assert is_stop_command(normal) is False


def test_autonomy_command_parsing() -> None:
    assert parse_autonomy_command("Turn on turbo mode") == AutonomyLevel.TURBO
    assert parse_autonomy_command("Disable turbo") == AutonomyLevel.GUIDED
    assert parse_autonomy_command("Ask me before every change") == AutonomyLevel.STRICT
    assert parse_autonomy_command("Use trusted mode") == AutonomyLevel.TRUSTED


def test_solution_comparisons_honest() -> None:
    perf = compare_performance_solutions(ram_used_pct=96.0, low_disk_drive="C:")
    assert any(o.recommended for o in perf.options)
    assert len(perf.options) >= 2

    cam = compare_camera_solutions(is_phantom_45=True)
    rec = next(o for o in cam.options if o.recommended)
    assert "kill-switch" in rec.title.lower() or "bios" in rec.title.lower()


def test_api_freeze_resume_turbo_and_cross_domain(tmp_settings: Settings) -> None:
    app = create_app(tmp_settings)
    client = TestClient(app, headers=app.state.container.auth.auth_headers())

    # 1. Freeze endpoint immediately sets frozen=True
    fz = client.post("/api/v1/agent/freeze", json={"command": "STOP"})
    assert fz.status_code == 200
    assert fz.json()["frozen"] is True
    assert fz.json()["frozen_at_epoch_ms"] > 0

    st = client.get("/api/v1/agent/state")
    assert st.status_code == 200
    assert st.json()["frozen"] is True

    # 2. Resume clears frozen
    rs = client.post("/api/v1/agent/resume")
    assert rs.status_code == 200
    assert rs.json()["frozen"] is False

    # 3. Turbo toggle via natural language
    t_on = client.post("/api/v1/agent/message", json={"message": "Switch to turbo mode"})
    assert t_on.status_code == 200
    assert t_on.json()["autonomy_level"] == "TURBO"
    assert "turbo" in t_on.json()["assistant_message"].lower()

    # 4. STOP command through chat triggers immediate FROZEN state
    stp = client.post("/api/v1/agent/message", json={"message": "Stop!"})
    assert stp.status_code == 200
    assert stp.json()["status"] == "FROZEN"
    assert stp.json()["frozen"] is True

    # 5. Cross-domain server/mobile honest routing + SolutionComparison
    srv = client.post("/api/v1/agent/message", json={"message": "My Kubernetes server CPU is spiking"})
    assert srv.status_code == 200
    assert srv.json()["verified"] is False
    assert srv.json()["solution_comparison"] is not None
    assert len(srv.json()["solution_comparison"]["options"]) >= 2

    mob = client.post("/api/v1/agent/message", json={"message": "My Android phone battery is draining fast"})
    assert mob.status_code == 200
    assert "mobile" in mob.json()["assistant_message"].lower()
    assert mob.json()["verified"] is False
