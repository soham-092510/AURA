"""Adaptive real-time desktop perception primitives (frame diff, ROI, DPI, capture registry)."""

from aura_core.perception.adaptive import (
    MODE_TARGET_FPS,
    AdaptiveFrameScheduler,
    CaptureMode,
    DpiCoordinateMapper,
    FrameDiffDetector,
    FrameDiffResult,
    MonitorInfo,
    Region,
    list_capture_backends,
)

__all__ = [
    "MODE_TARGET_FPS",
    "AdaptiveFrameScheduler",
    "CaptureMode",
    "DpiCoordinateMapper",
    "FrameDiffDetector",
    "FrameDiffResult",
    "MonitorInfo",
    "Region",
    "list_capture_backends",
]
