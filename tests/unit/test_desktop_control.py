"""Unit tests for native Windows screen capture guards and safe desktop control."""

from __future__ import annotations

import asyncio

from aura_core.agent.screen_agent import analyze_entire_screen
from aura_core.device.windows.desktop_control import (
    is_sensitive_window,
    norm_to_pixel,
    perform_desktop_hotkey,
)
from aura_core.os_adapter.stubs import LinuxAdapter


def test_norm_to_pixel_clamps_bounds() -> None:
    assert norm_to_pixel(0, 0, 1920, 1080) == (0, 0)
    assert norm_to_pixel(500, 500, 1920, 1080) == (960, 540)
    assert norm_to_pixel(1500, -100, 1920, 1080) == (1919, 0)


def test_sensitive_window_privacy_guard() -> None:
    assert is_sensitive_window("Bitwarden - Chrome") is True
    assert is_sensitive_window("HDFC NetBanking - Edge") is True
    assert is_sensitive_window("New Tab - Incognito", "chrome") is True
    assert is_sensitive_window("Device Manager", "mmc") is False
    assert is_sensitive_window("AURA — AI Reliability", "msedge") is False


def test_dangerous_hotkeys_blocked() -> None:
    res = perform_desktop_hotkey("alt+f4")
    assert res["ok"] is False
    assert "allowlist" in res["error"]

    res2 = perform_desktop_hotkey("win+r")
    assert res2["ok"] is False


def test_analyze_screen_blocks_sensitive_window_before_capture() -> None:
    class _SensitiveAdapter(LinuxAdapter):
        def get_active_window_title(self):
            return {"ok": True, "title": "1Password Vault", "process": "1Password"}

    out = asyncio.run(
        analyze_entire_screen(
            "Analyze my entire screen",
            os_adapter=_SensitiveAdapter(),
            plugin_manager=None,
        )
    )
    assert out["ok"] is False
    assert out["blocked_privacy"] is True
    assert "privacy" in out["error"].lower()
