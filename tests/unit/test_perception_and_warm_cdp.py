"""Unit tests for adaptive perception core, DPI mapping, capture registry, and UIA cache."""

from __future__ import annotations

import asyncio

from aura_core.execution.browser_engine import WarmCDPSession
from aura_core.execution.windows_engine import (
    _CONTROLS_CACHE,
    invalidate_uia_cache,
)
from aura_core.perception import (
    AdaptiveFrameScheduler,
    CaptureMode,
    DpiCoordinateMapper,
    FrameDiffDetector,
    MonitorInfo,
    list_capture_backends,
)


def test_adaptive_frame_scheduler_ramp_and_decay() -> None:
    sched = AdaptiveFrameScheduler(
        idle_fps=3.0,
        interactive_fps=12.0,
        high_activity_fps=24.0,
        interactive_hold_s=2.0,
        high_hold_s=0.8,
    )
    assert sched.mode == CaptureMode.IDLE
    assert sched.target_fps == 3.0

    # Small frame change -> INTERACTIVE
    assert sched.update(frame_changed=True, change_ratio=0.02, now=1.0) == CaptureMode.INTERACTIVE
    assert sched.target_fps == 12.0

    # Agent acting or big change -> HIGH_ACTIVITY
    assert sched.update(agent_acting=True, now=1.2) == CaptureMode.HIGH_ACTIVITY
    assert sched.target_fps == 24.0

    # After high_hold_s -> decays to INTERACTIVE
    assert sched.update(now=2.1) == CaptureMode.INTERACTIVE

    # After interactive_hold_s -> decays back to IDLE
    assert sched.update(now=4.5) == CaptureMode.IDLE


def test_frame_diff_detector_identifies_static_and_dirty_roi() -> None:
    w, h = 160, 120
    frame_a = bytearray(w * h * 4)
    det = FrameDiffDetector(cols=8, rows=6)

    first = det.compare(frame_a, w, h, channels=4)
    assert first.changed is True
    assert first.change_ratio == 1.0

    same = det.compare(frame_a, w, h, channels=4)
    assert same.changed is False
    assert same.dirty_regions == []

    # Paint a localized patch in the lower-right area
    frame_b = bytearray(frame_a)
    for y in range(60, 100):
        off = (y * w + 100) * 4
        frame_b[off : off + 80] = b"\xee" * 80
    dirty = det.compare(frame_b, w, h, channels=4)
    assert dirty.changed is True
    assert len(dirty.dirty_regions) == 1
    roi = dirty.dirty_regions[0]
    assert roi.left >= 80 and roi.top >= 40
    assert roi.width > 0 and roi.height > 0


def test_dpi_coordinate_mapper_multimonitor_roundtrip() -> None:
    mon = MonitorInfo(monitor_id="mon2", left=1920, top=0, width=1920, height=1080, dpi_scale=1.25, primary=False)
    mapper = DpiCoordinateMapper(mon)
    px, py = mapper.norm_to_pixel(500, 500)
    assert 2878 <= px <= 2882
    assert 538 <= py <= 542
    nx, ny = mapper.pixel_to_norm(px, py)
    assert 498.0 <= nx <= 502.0
    assert 498.0 <= ny <= 502.0
    lx, ly = mapper.logical_to_physical(100, 200)
    assert (lx, ly) == (125, 250)


def test_capture_backends_honest_reporting() -> None:
    backends = list_capture_backends()
    ids = {b["id"] for b in backends}
    assert {"windows_graphics_capture", "dxgi_desktop_duplication", "gdi_bitblt"}.issubset(ids)


def test_uia_cache_invalidation_and_cold_warm_cdp_eval() -> None:
    _CONTROLS_CACHE[("notepad", 50)] = (1.0, {"ok": True, "controls": []})
    invalidate_uia_cache()
    assert len(_CONTROLS_CACHE) == 0

    sess = WarmCDPSession()
    res = asyncio.run(sess.eval_current("1+1"))
    assert res["ok"] is False
