"""MACHINA — Honest time-series sensor anomaly & drift analyzer (user-supplied CSV/JSON telemetry).

Does NOT pretend to connect to live industrial PLCs or predict exact failure dates.
Computes statistical baselines, robust MAD z-score anomalies, linear drift slope,
and threshold-crossing warnings with explicit uncertainty disclosures.
"""

from __future__ import annotations

import math
import statistics
from typing import Any


def _median(values: list[float]) -> float:
    return float(statistics.median(values))


def _linear_slope(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    denom = sum((x - mx) ** 2 for x in xs)
    if denom == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / denom


def analyze_sensor_telemetry(
    *,
    machine_name: str,
    metric_name: str,
    unit: str,
    values: list[float],
    timestamps: list[str] | None = None,
    warning_threshold: float | None = None,
    z_threshold: float = 3.5,
) -> dict[str, Any]:
    clean = [float(v) for v in values if isinstance(v, int | float) and math.isfinite(float(v))]
    if len(clean) < 5:
        return {
            "machine_name": machine_name,
            "metric_name": metric_name,
            "unit": unit,
            "sample_count": len(clean),
            "status": "INSUFFICIENT_DATA",
            "error": "Provide at least 5 finite numeric telemetry readings to establish a baseline.",
        }

    mean_v = statistics.fmean(clean)
    stdev_v = statistics.stdev(clean) if len(clean) > 1 else 0.0
    med = _median(clean)
    abs_devs = [abs(v - med) for v in clean]
    mad = _median(abs_devs)

    # Robust modified z-score (Iglewicz & Hoaglin factor 0.6745)
    anomalies: list[dict[str, Any]] = []
    for idx, val in enumerate(clean):
        if mad > 1e-12:
            rz = 0.6745 * (val - med) / mad
        elif stdev_v > 1e-12:
            rz = (val - mean_v) / stdev_v
        else:
            rz = 0.0
        above_thresh = warning_threshold is not None and val >= warning_threshold
        if abs(rz) >= z_threshold or above_thresh:
            anomalies.append(
                {
                    "index": idx,
                    "timestamp": timestamps[idx] if (timestamps and idx < len(timestamps)) else f"t{idx}",
                    "value": round(val, 4),
                    "robust_z": round(rz, 2),
                    "reason": (
                        "threshold_exceeded"
                        if (above_thresh and abs(rz) < z_threshold)
                        else ("both" if above_thresh else "statistical_outlier")
                    ),
                }
            )

    xs = [float(i) for i in range(len(clean))]
    slope = _linear_slope(xs, clean)
    r_range = max(clean) - min(clean)
    drift_pct = ((clean[-1] - clean[0]) / max(abs(clean[0]), 1e-9)) * 100.0

    # Conservative RUL / crossing estimate ONLY when upward trend & threshold explicitly given
    crossing_estimate: str | None = None
    if warning_threshold is not None and slope > 0 and clean[-1] < warning_threshold and len(clean) >= 10:
        steps_low = (warning_threshold - clean[-1]) / (slope * 1.3)
        steps_high = (warning_threshold - clean[-1]) / (slope * 0.7)
        crossing_estimate = (
            f"Rough linear extrapolation (HIGH UNCERTAINTY): ~{int(max(1, steps_low))}–{int(max(2, steps_high))} "
            f"samples until reaching {warning_threshold} {unit} if current linear drift continues."
        )

    if any(a["reason"] in ("threshold_exceeded", "both") for a in anomalies):
        status = "THRESHOLD_ALERT"
    elif anomalies:
        status = "ANOMALIES_DETECTED"
    elif slope > 0 and r_range > 0 and drift_pct >= 15.0:
        status = "DRIFT_WARNING"
    else:
        status = "STABLE_BASELINE"

    return {
        "machine_name": machine_name,
        "metric_name": metric_name,
        "unit": unit,
        "sample_count": len(clean),
        "status": status,
        "baseline": {
            "mean": round(mean_v, 4),
            "median": round(med, 4),
            "stdev": round(stdev_v, 4),
            "mad": round(mad, 4),
            "min": round(min(clean), 4),
            "max": round(max(clean), 4),
            "slope_per_sample": round(slope, 5),
            "total_change_pct": round(drift_pct, 2),
        },
        "warning_threshold": warning_threshold,
        "z_threshold": z_threshold,
        "anomaly_count": len(anomalies),
        "anomalies": anomalies[:50],
        "series": [
            {
                "index": i,
                "label": timestamps[i] if (timestamps and i < len(timestamps)) else f"t{i}",
                "value": round(v, 4),
            }
            for i, v in enumerate(clean)
        ],
        "crossing_estimate": crossing_estimate,
        "uncertainty_note": (
            "Analysis performed on user-supplied telemetry (not a live industrial sensor bus). "
            "No exact failure date can be predicted from a single uncalibrated series."
        ),
    }
