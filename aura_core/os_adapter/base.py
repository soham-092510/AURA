"""Cross-platform OSAdapter interface and structured DeviceProfile schema."""

from __future__ import annotations

import platform
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DeviceProfile(BaseModel):
    os_name: str
    os_version: str
    manufacturer: str = "Unknown"
    model: str = "Unknown"
    cpu_name: str = "Unknown"
    cpu_cores: int | None = None
    cpu_threads: int | None = None
    ram_total_gb: float | None = None
    gpu_name: str = "Unknown"
    gpu_vram_mib: float | None = None
    bios_version: str | None = None
    storage_summary: list[dict[str, Any]] = Field(default_factory=list)
    capabilities: dict[str, bool] = Field(default_factory=dict)
    collected_at: datetime = Field(default_factory=utc_now)


class OSAdapter(ABC):
    platform_id: str

    @abstractmethod
    def detect_device_profile(self) -> DeviceProfile:
        """Collect supported hardware/OS specs read-only."""

    @abstractmethod
    def get_active_window_title(self) -> dict[str, Any]:
        """Return currently focused window title/process."""

    @abstractmethod
    def capture_screen(self, output_dir: Path) -> dict[str, Any]:
        """Capture authorised screenshot locally."""

    @abstractmethod
    def open_application(self, app_key: str) -> dict[str, Any]:
        """Launch an allowlisted desktop application."""

    @abstractmethod
    def find_installed_app(self, query: str) -> list[dict[str, Any]]:
        """Read-only search for installed applications."""


def get_os_adapter() -> OSAdapter:
    sys_name = platform.system().lower()
    if sys_name == "windows":
        from aura_core.os_adapter.windows import WindowsAdapter

        return WindowsAdapter()
    if sys_name == "darwin":
        from aura_core.os_adapter.stubs import MacOSAdapter

        return MacOSAdapter()
    from aura_core.os_adapter.stubs import LinuxAdapter

    return LinuxAdapter()
