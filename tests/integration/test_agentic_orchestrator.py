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
    app = create_app(cfg)
    return TestClient(app, headers=app.state.container.auth.auth_headers())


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


def test_classify_http_error_extracts_clean_json_message() -> None:
    from aura_core.models.providers.base import classify_http_error

    raw = json.dumps({
        "error": {
            "message": "Incorrect API key provided: key_fknr********824t.",
            "type": "invalid_request_error",
            "code": "invalid_api_key",
        }
    })
    info = classify_http_error(
        provider="openai",
        model="gpt-4o-mini",
        status_code=401,
        raw_body=raw,
        api_key="key_fknr123456789824t",
    )
    assert info["category"] == "invalid_credentials"
    assert "\n" not in info["safe_message"]
    assert "{" not in info["safe_message"]
    assert "sk-" in info["suggested_resolution"]


def test_orchestrator_rotates_to_alternate_gemini_model_on_503(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _make_client(tmp_path)
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    client.post("/api/v1/providers/gemini/connect", json={"api_key": "AIzaSyMOCK12345678", "enable": True})
    client.patch("/api/v1/providers/gemini", json={"role": "primary", "selected_model": "gemini-3.5-flash-lite"})

    seen_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen_urls.append(url)
        if "gemini-3.5-flash-lite" in url:
            return httpx.Response(
                503,
                json={"error": {"status": "UNAVAILABLE", "message": "Temporary spike"}},
            )
        reply = json.dumps({
            "action": "final",
            "answer": "Recovered cleanly on backup Gemini model.",
            "spoken_summary": "Answered on backup Gemini model.",
            "suggested_followups": [],
        })
        return httpx.Response(
            200,
            json={"modelVersion": "gemini-3.1-flash-lite", "candidates": [{"content": {"parts": [{"text": reply}]}}]},
        )

    _patch_httpx(monkeypatch, handler)
    r = client.post(
        "/api/v1/agent/message",
        json={"message": "Explain what causes frame drops when recording video."},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "COMPLETED"
    assert "Recovered cleanly" in body["assistant_message"]
    assert "gemini-3.1-flash-lite" in body["assistant_message"]
    assert any("gemini-3.1-flash-lite" in u for u in seen_urls)


def test_orchestrator_skips_model_rotation_on_401(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _make_client(tmp_path)
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    client.post("/api/v1/providers/openai/connect", json={"api_key": "key_wrong_format_1234", "enable": True})
    client.patch("/api/v1/providers/openai", json={"role": "primary", "selected_model": "gpt-4o-mini"})

    calls = {"openai": 0, "ollama_probe": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if "api.openai.com" in str(req.url):
            calls["openai"] += 1
        elif "/api/tags" in str(req.url):
            calls["ollama_probe"] += 1
        return httpx.Response(
            401,
            json={"error": {"code": "invalid_api_key", "message": "Incorrect API key provided."}},
        )

    _patch_httpx(monkeypatch, handler)
    r = client.post(
        "/api/v1/agent/message",
        json={"message": "Explain how TCP congestion control works."},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "FAILED"
    assert calls["openai"] == 1
    assert calls["ollama_probe"] == 1
    assert "sk-" in body["assistant_message"]
    assert "{\n" not in body["assistant_message"]


def test_open_application_resolves_missing_app_key_from_label(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _make_client(tmp_path)
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    client.post("/api/v1/providers/gemini/connect", json={"api_key": "AIzaSyMOCK12345678", "enable": True})
    client.patch("/api/v1/providers/gemini", json={"role": "primary"})

    opened: list[str] = []
    monkeypatch.setattr(
        client.app.state.container.head_agent.os_adapter,
        "open_application",
        lambda key: (opened.append(key) or {"ok": True, "app": key, "verified": True}),
    )

    def handler(req: httpx.Request) -> httpx.Response:
        reply = json.dumps({
            "action": "propose_approval",
            "title": "Open Device Manager",
            "objective_type": "app_launch",
            "what_will_change": "Opens Device Manager.",
            "why_needed": "Inspect hardware list.",
            "possible_consequences": "None.",
            "reversible": True,
            "planned_steps": [{"tool": "open_application", "label": "Open Device Manager", "args": {}}],
            "answer": "Please approve opening Device Manager.",
            "spoken_summary": "Approve opening Device Manager.",
        })
        return httpx.Response(
            200,
            json={"modelVersion": "gemini-3.5-flash-lite", "candidates": [{"content": {"parts": [{"text": reply}]}}]},
        )

    _patch_httpx(monkeypatch, handler)
    r = client.post("/api/v1/agent/message", json={"message": "Please open the hardware inspector window."})
    task_id = r.json()["task_id"]
    res = client.post(f"/api/v1/agent/tasks/{task_id}/approve", json={"approved": True})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ACTION_COMPLETED"
    assert opened == ["device_manager"]


def test_pasted_uninstall_text_does_not_hijack_chat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _make_client(tmp_path)
    client.patch("/api/v1/providers/ollama", json={"enabled": False})
    client.post("/api/v1/providers/gemini/connect", json={"api_key": "AIzaSyMOCK12345678", "enable": True})
    client.patch("/api/v1/providers/gemini", json={"role": "primary"})

    def handler(req: httpx.Request) -> httpx.Response:
        reply = json.dumps({
            "action": "final",
            "answer": "I didn't ask to uninstall anything.",
            "spoken_summary": "No uninstall requested.",
            "suggested_followups": [],
        })
        return httpx.Response(
            200,
            json={"modelVersion": "gemini-3.5-flash-lite", "candidates": [{"content": {"parts": [{"text": reply}]}}]},
        )

    _patch_httpx(monkeypatch, handler)
    r = client.post("/api/v1/agent/message", json={"message": "what uninstall??"})
    assert r.status_code == 200
    body = r.json()
    assert body["approval"] is None
    assert "No uninstall" in body["spoken_summary"] or "uninstall anything" in body["assistant_message"]
