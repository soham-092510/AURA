"""Adaptive continuous desktop perception core (zero external dependencies).

Provides the real-time perception primitives designed so DXGI Desktop Duplication
(`dxcam`) and Windows Graphics Capture (`windows-capture`) plug straight in with
zero rewrite of the agent or safety pipeline:

- `CaptureMode` (`IDLE` 3 FPS, `INTERACTIVE` 12 FPS, `HIGH_ACTIVITY` 24 FPS)
- `AdaptiveFrameScheduler` (ramps FPS immediately on change/input, decays smoothly when idle)
- `FrameDiffDetector` (fast pure-stdlib tile-hash + dirty ROI bounding-box detector)
- `MonitorInfo` & `DpiCoordinateMapper` (multi-monitor, DPI-aware normalized `0..1000` mapping)
- `list_capture_backends()` (honest runtime availability report without fake claims)
"""

from __future__ import annotations

import hashlib
import importlib.util
import platform
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any


class CaptureMode(str, Enum):
    IDLE = "idle"
    INTERACTIVE = "interactive"
    HIGH_ACTIVITY = "high_activity"


MODE_TARGET_FPS: dict[CaptureMode, float] = {
    CaptureMode.IDLE: 3.0,            # target band: 2–5 FPS
    CaptureMode.INTERACTIVE: 12.0,    # target band: 8–15 FPS
    CaptureMode.HIGH_ACTIVITY: 24.0,  # target band: 15–30 FPS
}


@dataclass(frozen=True)
class Region:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)


@dataclass(frozen=True)
class FrameDiffResult:
    changed: bool
    change_ratio: float
    changed_tiles: int
    total_tiles: int
    dirty_regions: list[Region]
    elapsed_ms: float


class AdaptiveFrameScheduler:
    """Dynamically adjusts capture rate based on frame changes and user/agent activity."""

    def __init__(
        self,
        *,
        idle_fps: float = 3.0,
        interactive_fps: float = 12.0,
        high_activity_fps: float = 24.0,
        interactive_hold_s: float = 2.0,
        high_hold_s: float = 0.8,
    ) -> None:
        self._fps_map = {
            CaptureMode.IDLE: idle_fps,
            CaptureMode.INTERACTIVE: interactive_fps,
            CaptureMode.HIGH_ACTIVITY: high_activity_fps,
        }
        self._interactive_hold_s = interactive_hold_s
        self._high_hold_s = high_hold_s
        self.mode: CaptureMode = CaptureMode.IDLE
        self._last_change_ts: float = 0.0
        self._last_burst_ts: float = 0.0

    @property
    def target_fps(self) -> float:
        return self._fps_map[self.mode]

    @property
    def interval_ms(self) -> float:
        return round(1000.0 / max(0.5, self.target_fps), 2)

    def update(
        self,
        *,
        frame_changed: bool = False,
        change_ratio: float = 0.0,
        agent_acting: bool = False,
        now: float | None = None,
    ) -> CaptureMode:
        ts = time.monotonic() if now is None else now
        if agent_acting or change_ratio >= 0.12:
            self._last_burst_ts = ts
            self._last_change_ts = ts
            self.mode = CaptureMode.HIGH_ACTIVITY
        elif frame_changed:
            self._last_change_ts = ts
            if (ts - self._last_burst_ts) >= self._high_hold_s:
                self.mode = CaptureMode.INTERACTIVE
        elif self.mode == CaptureMode.HIGH_ACTIVITY and (ts - self._last_burst_ts) >= self._high_hold_s:
            self.mode = CaptureMode.INTERACTIVE
        elif self.mode == CaptureMode.INTERACTIVE and (ts - self._last_change_ts) >= self._interactive_hold_s:
            self.mode = CaptureMode.IDLE
        return self.mode


class FrameDiffDetector:
    """Fast pure-stdlib tile-grid frame differencer with dirty-ROI bounding box output."""

    def __init__(self, *, cols: int = 8, rows: int = 6, change_threshold: float = 0.005) -> None:
        self._cols = max(1, cols)
        self._rows = max(1, rows)
        self._change_threshold = change_threshold
        self._prev_hashes: list[bytes] | None = None
        self._prev_dims: tuple[int, int, int] | None = None

    def reset(self) -> None:
        self._prev_hashes = None
        self._prev_dims = None

    def compare(self, buf: bytes | memoryview, width: int, height: int, *, channels: int = 4) -> FrameDiffResult:
        """Compare a raw tightly-packed RGB/BGRA buffer against the previous frame."""
        t0 = time.perf_counter()
        view = memoryview(buf)
        expected = width * height * channels
        if width <= 0 or height <= 0 or channels <= 0 or len(view) < expected:
            return FrameDiffResult(
                changed=True,
                change_ratio=1.0,
                changed_tiles=self._cols * self._rows,
                total_tiles=self._cols * self._rows,
                dirty_regions=[Region(0, 0, max(0, width), max(0, height))],
                elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        tile_w = max(1, width // self._cols)
        tile_h = max(1, height // self._rows)
        stride = width * channels
        # Sample sparse horizontal bands inside each tile so 1080p checks stay sub-millisecond in pure Python
        hashes: list[bytes] = []
        for r in range(self._rows):
            y0 = r * tile_h
            y1 = height if r == self._rows - 1 else (r + 1) * tile_h
            mid_ys = (y0, (y0 + y1) // 2, max(y0, y1 - 1))
            for c in range(self._cols):
                x0 = c * tile_w * channels
                x1 = stride if c == self._cols - 1 else (c + 1) * tile_w * channels
                h = hashlib.blake2b(digest_size=8)
                for yy in mid_ys:
                    row_off = yy * stride
                    h.update(view[row_off + x0 : row_off + x1])
                hashes.append(h.digest())

        total = len(hashes)
        dims = (width, height, channels)
        if self._prev_hashes is None or self._prev_dims != dims or len(self._prev_hashes) != total:
            self._prev_hashes = hashes
            self._prev_dims = dims
            return FrameDiffResult(
                changed=True,
                change_ratio=1.0,
                changed_tiles=total,
                total_tiles=total,
                dirty_regions=[Region(0, 0, width, height)],
                elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        changed_tiles = 0
        min_x, min_y = width, height
        max_x, max_y = 0, 0
        for idx, cur in enumerate(hashes):
            if cur != self._prev_hashes[idx]:
                changed_tiles += 1
                r, c = divmod(idx, self._cols)
                lx = c * tile_w
                ty = r * tile_h
                rx = width if c == self._cols - 1 else (c + 1) * tile_w
                by = height if r == self._rows - 1 else (r + 1) * tile_h
                min_x = min(min_x, lx)
                min_y = min(min_y, ty)
                max_x = max(max_x, rx)
                max_y = max(max_y, by)

        self._prev_hashes = hashes
        ratio = changed_tiles / float(total)
        changed = changed_tiles > 0 and ratio >= self._change_threshold
        regions = [Region(min_x, min_y, max_x, max_y)] if changed else []
        return FrameDiffResult(
            changed=changed,
            change_ratio=round(ratio, 4),
            changed_tiles=changed_tiles,
            total_tiles=total,
            dirty_regions=regions,
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )


@dataclass(frozen=True)
class MonitorInfo:
    monitor_id: str
    left: int
    top: int
    width: int
    height: int
    dpi_scale: float = 1.0
    primary: bool = True


class DpiCoordinateMapper:
    """DPI-aware multi-monitor coordinate converter between normalized (0..1000) and pixels."""

    def __init__(self, monitor: MonitorInfo) -> None:
        self.monitor = monitor

    def norm_to_pixel(self, nx: float, ny: float) -> tuple[int, int]:
        cx = max(0.0, min(1000.0, float(nx)))
        cy = max(0.0, min(1000.0, float(ny)))
        px = self.monitor.left + int(round((cx / 1000.0) * max(1, self.monitor.width - 1)))
        py = self.monitor.top + int(round((cy / 1000.0) * max(1, self.monitor.height - 1)))
        return px, py

    def pixel_to_norm(self, px: float, py: float) -> tuple[float, float]:
        nx = ((float(px) - self.monitor.left) / max(1.0, float(self.monitor.width - 1))) * 1000.0
        ny = ((float(py) - self.monitor.top) / max(1.0, float(self.monitor.height - 1))) * 1000.0
        return round(max(0.0, min(1000.0, nx)), 2), round(max(0.0, min(1000.0, ny)), 2)

    def logical_to_physical(self, lx: float, ly: float) -> tuple[int, int]:
        s = max(0.5, self.monitor.dpi_scale)
        return int(round(lx * s)), int(round(ly * s))


def list_capture_backends() -> list[dict[str, Any]]:
    """Honest runtime availability report for desktop capture backends."""
    is_win = platform.system().lower() == "windows"
    has_wgc = importlib.util.find_spec("windows_capture") is not None
    has_dxgi = importlib.util.find_spec("dxcam") is not None
    return [
        {
            "id": "windows_graphics_capture",
            "available": is_win and has_wgc,
            "package": "windows-capture",
            "target_fps_range": "15-30 FPS",
            "notes": "Preferred low-overhead Windows 10/11 capture when installed." if has_wgc else "Not installed in venv.",
        },
        {
            "id": "dxgi_desktop_duplication",
            "available": is_win and has_dxgi,
            "package": "dxcam",
            "target_fps_range": "15-30 FPS",
            "notes": "GPU-accelerated DXGI Desktop Duplication when installed." if has_dxgi else "Not installed in venv.",
        },
        {
            "id": "gdi_bitblt",
            "available": is_win,
            "package": "stdlib ctypes",
            "target_fps_range": "2-10 FPS",
            "notes": "Built-in fallback in desktop_control.py (unverified in isolated bg shell).",
        },
    ]
