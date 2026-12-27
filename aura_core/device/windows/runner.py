"""Safe, read-only PowerShell JSON runner for Windows diagnostics.

Never runs arbitrary user- or model-generated commands. Only fixed internal
read-only inspection scripts are passed by trusted collector modules.
"""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
from typing import Any


def is_windows() -> bool:
    return platform.system().lower() == "windows"


def run_readonly_powershell_json(script: str, *, timeout: float = 12.0) -> tuple[bool, Any, str | None]:
    """Execute a fixed read-only PowerShell snippet returning parsed JSON."""
    if not is_windows():
        return False, None, "Windows diagnostic collectors are only available on Windows hosts."
    ps_exe = shutil.which("powershell") or "powershell"
    wrapped = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
        f"{script}"
    )
    try:
        proc = subprocess.run(
            [ps_exe, "-NoProfile", "-NonInteractive", "-Command", wrapped],
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, None, f"Read-only PowerShell check timed out after {timeout:.0f}s."
    except OSError as exc:
        return False, None, f"Failed to invoke PowerShell: {type(exc).__name__}"

    stdout = (proc.stdout or "").strip()
    if not stdout:
        if proc.returncode != 0:
            return False, None, (proc.stderr or f"Exit code {proc.returncode}").strip()[:300]
        return True, None, None

    try:
        return True, json.loads(stdout), None
    except json.JSONDecodeError:
        return False, stdout[:500], "PowerShell returned non-JSON output."


def as_list(data: Any) -> list[dict[str, Any]]:
    if data is None:
        return []
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        return [data]
    return []
