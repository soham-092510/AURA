"""Disk-space awareness & storage preflight checks (never deletes user files)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any


def get_drive_free_mb(path: Path) -> float | None:
    """Return free megabytes for the volume containing `path`, or None if unavailable."""
    try:
        target = path if path.exists() else path.parent
        while not target.exists() and target != target.parent:
            target = target.parent
        usage = shutil.disk_usage(target)
        return round(usage.free / (1024 * 1024), 1)
    except OSError:
        return None


def preferred_cache_root(*, fallback: Path | None = None) -> Path:
    """Prefer `D:\\caches` when available to protect low-space `C:`; never assumes `D:` exists."""
    d_root = Path("D:\\")
    if d_root.exists():
        free_d = get_drive_free_mb(d_root)
        if free_d is not None and free_d >= 512.0:
            return d_root / "caches"
    return (fallback or (Path.home() / ".aura_cache")).resolve()


def check_storage_preflight(
    target_path: Path,
    *,
    required_mb: float = 250.0,
    warn_below_mb: float = 2048.0,
) -> dict[str, Any]:
    """Check whether `target_path` has enough free disk space before downloads/writes."""
    free_mb = get_drive_free_mb(target_path)
    if free_mb is None:
        return {
            "ok": False,
            "severity": "UNKNOWN",
            "path": str(target_path),
            "free_mb": None,
            "required_mb": required_mb,
            "message": f"Could not inspect free disk space for {target_path}.",
        }
    if free_mb < required_mb:
        return {
            "ok": False,
            "severity": "BLOCKED",
            "path": str(target_path),
            "free_mb": free_mb,
            "required_mb": required_mb,
            "message": (
                f"Insufficient disk space at {target_path} ({free_mb:.0f} MB free, "
                f"{required_mb:.0f} MB required). Choose a drive with more space (e.g. D:)."
            ),
        }
    if free_mb < warn_below_mb:
        return {
            "ok": True,
            "severity": "WARNING",
            "path": str(target_path),
            "free_mb": free_mb,
            "required_mb": required_mb,
            "message": (
                f"Low disk space at {target_path} ({free_mb:.0f} MB free). "
                "Avoid storing large models or caches on this drive."
            ),
        }
    return {
        "ok": True,
        "severity": "OK",
        "path": str(target_path),
        "free_mb": free_mb,
        "required_mb": required_mb,
        "message": f"Disk space healthy ({free_mb:.0f} MB free).",
    }
