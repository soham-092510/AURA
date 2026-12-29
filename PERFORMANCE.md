# AURA Laptop Edition — Measured Performance Baseline

Measured live on **HP Victus 15-fa0xxx** (`i5-12450H`, `16 GB RAM`, `RTX 3050 4 GB`, Windows 11 Home 26200) using `scripts/benchmark_aura.py` and live runtime probes. **Zero invented multipliers.**

| Operation | Runs | p50 | p95 / Range | Notes |
| --- | --- | --- | --- | --- |
| **Deterministic power-intent parser** | 50 | `0.014 ms` | `0.016 ms` | Zero LLM dependency (`shutdown`/`restart`/`sleep`/`hibernate`/`sign_out`/`cancel`). |
| **Tier-1 inline sensitive-window guard** | 50 | `0.002 ms` | `0.003 ms` | Blocks `1Password`, `Bitwarden`, banking, incognito. |
| **Tier-1 inline prompt-injection guard** | 50 | `0.021 ms` | `0.027 ms` | Regex heuristic scan before LLM/action dispatch. |
| **Hardware kill switch (`>15 px` mouse delta)** | 50 | `0.001 ms` | `0.001 ms` | Synchronous abort check; `< 10 ms` target easily met. |
| **Live Edge CDP DOM load (`docs.python.org/3/`)** | 2 | `2,651 ms` | `2,444–2,858 ms` | Cold `msedge.exe` launch + navigate + DOM extract + clean exit. |
| **Live Gemini (`gemini-3.1-flash-lite`)** | 1 | `612 ms` | — | Fastest verified cloud model. |
| **Live Gemini (`gemini-3.5-flash-lite`)** | 1 | `1,226 ms` | — | Default primary cloud model with auto-fallback to `3.1-flash-lite` on `503`. |
| **Live Windows camera PnP diagnostic** | 1 | `12,880 ms` | — | Full multi-layer PowerShell PnP/driver/service/privacy/event check. |

## Reproduce Benchmarks
```powershell
D:\Projects\AURA\.venv\Scripts\python.exe scripts\benchmark_aura.py
```

## Honest Notes
- No claim of matching OpenAI Skydive's proprietary `17×–26×` server-side video streaming benchmarks.
- `C:` drive has only **`1.8 GB` free** — keep all caches, browser profiles, and future voice weights strictly on **`D:`** (`169 GB` free).
