"""Strict allowlisted execution manager (zero arbitrary model-generated commands).

Only pre-audited action types can execute, and ONLY after explicit user approval.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

from aura_core.device.windows.camera import collect_camera_diagnostics
from aura_core.device.windows.runner import is_windows


def execute_allowlisted_action(action_type: str, *, dry_run: bool = True) -> dict[str, Any]:
    """Execute a pre-audited safe action or return a deterministic dry-run preview."""
    if dry_run:
        return {
            "executed": False,
            "dry_run": True,
            "status": "DRY_RUN_COMPLETE",
            "message": f"Dry-run completed for '{action_type}'. No system changes were made.",
        }

    if action_type == "rerun_camera_readonly_probe":
        result = collect_camera_diagnostics()
        return {
            "executed": True,
            "dry_run": False,
            "status": "VERIFIED_READONLY",
            "message": "Re-ran read-only camera diagnostic probe.",
            "verification_snapshot": {
                "pnp_device_count": len(result.get("layers", {}).get("pnp_enumeration", {}).get("devices", [])),
                "platform_supported": result.get("platform_supported", False),
            },
        }

    if action_type == "flush_dns_cache":
        if not is_windows():
            return {
                "executed": False,
                "dry_run": False,
                "status": "UNSUPPORTED_OS",
                "message": "ipconfig /flushdns is only supported on Windows.",
            }
        ipconfig = shutil.which("ipconfig") or "ipconfig"
        proc = subprocess.run(
            [ipconfig, "/flushdns"],
            capture_output=True,
            text=True,
            timeout=8.0,
            check=False,
        )
        ok = proc.returncode == 0
        return {
            "executed": True,
            "dry_run": False,
            "status": "SUCCESS" if ok else "FAILED",
            "message": (proc.stdout or proc.stderr or "").strip()[:400],
        }

    if action_type == "open_camera_privacy_settings":
        if not is_windows():
            return {
                "executed": False,
                "dry_run": False,
                "status": "UNSUPPORTED_OS",
                "message": "Windows Settings deep-link requires Windows.",
            }
        subprocess.Popen(["cmd", "/c", "start", "", "ms-settings:privacy-webcam"])
        return {
            "executed": True,
            "dry_run": False,
            "status": "SUCCESS",
            "message": "Opened Windows Camera Privacy settings for manual review.",
        }

    # Moderate/High-risk actions are intentionally NOT auto-executed in v0.1
    return {
        "executed": False,
        "dry_run": False,
        "status": "BLOCKED_MANUAL_ONLY",
        "message": (
            f"Action '{action_type}' requires manual Administrator review and is intentionally "
            "blocked from automatic execution in AURA v0.1."
        ),
    }
