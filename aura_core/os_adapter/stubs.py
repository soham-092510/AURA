"""Honest macOS and Linux OSAdapter stubs (platform support not yet implemented/tested)."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Any

from aura_core.os_adapter.base import DeviceProfile, OSAdapter


class _UnsupportedAdapter(OSAdapter):
    def detect_device_profile(self) -> DeviceProfile:
        return DeviceProfile(
            os_name=platform.system(),
            os_version=platform.version(),
            cpu_name=platform.processor() or "Unknown",
            capabilities={
                "device_profile": True,
                "active_window": False,
                "screen_capture": False,
                "open_app": False,
                "camera_deep_diagnostics": False,
            },
        )

    def get_active_window_title(self) -> dict[str, Any]:
        return {
            "supported": False,
            "error": f"Active window inspection is not yet implemented for {self.platform_id}.",
        }

    def capture_screen(self, output_dir: Path) -> dict[str, Any]:
        return {
            "supported": False,
            "error": f"Screen capture adapter is not yet implemented for {self.platform_id}.",
        }

    def open_application(self, app_key: str) -> dict[str, Any]:
        return {
            "supported": False,
            "error": f"Application launching is not yet implemented for {self.platform_id}.",
        }

    def find_installed_app(self, query: str) -> list[dict[str, Any]]:
        return []


class MacOSAdapter(_UnsupportedAdapter):
    platform_id = "macos"


class LinuxAdapter(_UnsupportedAdapter):
    platform_id = "linux"
