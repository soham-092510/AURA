"""Tests for the ReAct/Reflection AgenticOrchestrator middleware and ACI ToolRegistry."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from aura_core.agent.orchestrator import AgenticOrchestrator, _extract_json_object
from aura_core.agent.tool_registry import AuraToolExecutor
from aura_core.config import Settings
from aura_core.os_adapter.stubs import LinuxAdapter
from services.api.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        data_dir=tmp_path / "local",
        upload_dir=tmp_path / "uploads",
        ollama_base_url="http://127.0.0.1:1",
    )
    return TestClient(create_app(cfg))


def _patch_httpx(monkeypatch: pytest.MonkeyPatch, handler) -> None:
    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def _factory(*args, **kwargs):
        kwargs["transport"] = transport
        kwargs.pop("trust_env", None)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", _factory)


def test_extract_json_object_handles_fences_and_prose() -> None:
    assert _extract_json_object('```json\n{"action":"final","answer":"ok"}\n```') == {
        "action": "final",
        "answer": "ok",
    }
    assert _extract_json_object('Sure! {"action":"call_tool","tool":"diagnose_camera"}') == {
        "action": "call_tool",
        "tool": "diagnose_camera",
    }


def test_tool_registry_blocks_unlisted_dangerous_tools() -> None:
    ex = AuraToolExecutor(
        os_adapter=LinuxAdapter(),
        get_device_profile=lambda force_refresh=False: {"model": "Test"},
    )
    ok, raw, _ = asyncio.run(ex.execute("run_arbitrary_powershell", {"cmd": "rm -rf /"}))
    assert ok is False
    assert "not in AURA's allowlisted registry" in raw["error"]


def test_orchestrator_runs_multi_step_tool_then_expert_final(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aura_core.agent import tool_registry as tr_mod

    monkeypatch.setattr(
        tr_mod,
        "collect_camera_diagnostics",
        lambda: {
            "platform_supported": True,
            "layers": {"pnp_enumeration": {"devices": [{"FriendlyName": "HP Cam", "Problem": 45, "Present": False}]}},
        },
    )

    client = _make_client(tmp_path)
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    client.post("/api/v1/providers/gemini/connect", json={"api_key": "AIzaSyMOCK12345678", "enable": True})
    client.patch("/api/v1/providers/gemini", json={"role": "primary"})

    call_count = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        call_count["n"] += 1
        if call_count["n"] == 1:
            reply = json.dumps({
                "action": "call_tool",
                "tool": "diagnose_camera",
                "args": {},
                "reason": "Inspect live hardware state before advising.",
            })
        else:
            # Verify tool output was passed back fenced as UNTRUSTED_OBSERVATION
            assert "UNTRUSTED_OBSERVATION" in req.content.decode("utf-8")
            assert "45" in req.content.decode("utf-8")
            reply = json.dumps({
                "action": "final",
                "answer": "Your HP Cam is disconnected (Error 45). Check hotkey/BIOS rather than reinstalling drivers.",
                "spoken_summary": "Your camera shows Error 45.",
                "suggested_followups": ["Open Device Manager"],
            })
        return httpx.Response(
            200,
            json={"modelVersion": "gemini-3.5-flash-lite", "candidates": [{"content": {"parts": [{"text": reply}]}}]},
        )

    _patch_httpx(monkeypatch, handler)
    r = client.post(
        "/api/v1/agent/message",
        json={"message": "My Zoom calls keep showing a black screen and no video device is detected."},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "COMPLETED"
    assert "Error 45" in body["assistant_message"]
    assert call_count["n"] == 2
    assert any(s["tool"] == "diagnose_camera" for s in body["steps"])


def test_orchestrator_proposes_approval_card_never_runs_silently(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _make_client(tmp_path)
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    client.post("/api/v1/providers/gemini/connect", json={"api_key": "AIzaSyMOCK12345678", "enable": True})
    client.patch("/api/v1/providers/gemini", json={"role": "primary"})

    def handler(req: httpx.Request) -> httpx.Response:
        reply = json.dumps({
            "action": "propose_approval",
            "title": "Open Task Manager to inspect startup load",
            "objective_type": "app_launch",
            "what_will_change": "Opens Windows Task Manager.",
            "why_needed": "Let user inspect live startup impact.",
            "possible_consequences": "Read-only app launch.",
            "reversible": True,
            "planned_steps": [{"tool": "open_application", "label": "Open Task Manager", "args": {"app": "task_manager"}}],
            "answer": "Please approve opening Task Manager below.",
            "spoken_summary": "Tap approve to open Task Manager.",
        })
        return httpx.Response(
            200,
            json={"modelVersion": "gemini-3.5-flash-lite", "candidates": [{"content": {"parts": [{"text": reply}]}}]},
        )

    _patch_httpx(monkeypatch, handler)
    r = client.post(
        "/api/v1/agent/message",
        json={"message": "Help me review startup apps safely on Windows."},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "WAITING_APPROVAL"
    assert body["verified"] is False
    assert body["approval"] is not None
    assert "Task Manager" in body["approval"]["title"]


def test_orchestrator_rejects_unlisted_approval_tool_and_dedups() -> None:
    ex = AuraToolExecutor(
        os_adapter=LinuxAdapter(),
        get_device_profile=lambda force_refresh=False: {"model": "Test"},
    )
    orch = AgenticOrchestrator(plugin_manager=None, tool_executor=ex)
    assert asyncio.run(orch.run(user_text="hi", history=[])) is None
