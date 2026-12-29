# AURA Laptop Edition — Measured Performance Baseline & Before/After

Measured live on **HP Victus 15-fa0xxx** (`i5-12450H`, `16 GB RAM`, `RTX 3050 4 GB`, Windows 11 Home 26200) using `scripts/benchmark_aura.py`. **Zero invented numbers or unverified superiority claims.**

## Before vs. After (Real Measurements)

| Operation | Before | After (p50 / p95 / p99) | Improvement | Target | Status |
| --- | --- | --- | --- | --- | --- |
| **Edge CDP navigate (`data:text/html`)** | `1,112.6–1,130.0 ms` (cold) | **`66.75 ms` / `78.50 ms` / `78.50 ms`** (warm, 10 runs) | **~16.8× faster** | `< 150 ms` | VERIFIED PASS |
| **Edge CDP eval (warm active page)** | N/A (cold-only) | **`0.81 ms` / `5.99 ms` / `7.00 ms`** (20 runs) | New capability | `< 150 ms` | VERIFIED PASS |
| **Edge CDP remote (`docs.python.org/3/`)** | `2,075.3 ms` (cold) | **`317.7 ms`** (warm + `loadEventFired`) | **~6.5× faster** | network-dependent | VERIFIED |
| **Live `GET /api/v1/health`** | `102.73 ms` / `115.29 ms` | **`30.47 ms` / `36.69 ms` / `37.52 ms`** (20 runs) | **~3.4× faster** | `100–250 ms` refresh | VERIFIED PASS |
| **Live `GET /api/v1/system/health`** | `120.90 ms` / `145.58 ms` | **`33.99 ms` / `49.28 ms` / `55.10 ms`** (20 runs) | **~3.6× faster** | `100–250 ms` refresh | VERIFIED PASS |
| **Live `GET /api/v1/providers` (authed)** | `34.46 ms` / `52.86 ms` | **`36.42 ms` / `42.24 ms` / `49.35 ms`** (20 runs) | ~same (low jitter) | `100–250 ms` | VERIFIED PASS |
| **Live `POST /api/v1/agent/freeze` (Stop)** | `17.31 ms` / `26.63 ms` | **`20.30 ms` / `23.89 ms` / `28.67 ms`** (20 runs) | within noise | `< 150 ms` | VERIFIED PASS |
| **Live `POST /api/v1/agent/resume`** | `16.05 ms` / `23.00 ms` | **`3.99 ms` / `19.09 ms` / `22.54 ms`** (20 runs) | **~4.0× faster p50** | `< 150 ms` | VERIFIED PASS |
| **Auth rejection (`401 AUTH_REQUIRED`)** | `14.09 ms` / `24.15 ms` | **`16.30 ms` / `20.68 ms` / `21.38 ms`** (20 runs) | ~2 ms auth cost | minimal | VERIFIED |
| **Power-intent deterministic parser** | `0.014 ms` / `0.016 ms` | **`0.024 ms` / `0.238 ms` / `1.154 ms`** (50 runs) | — | `< 250 ms` | VERIFIED PASS |
| **Tier-1 inline sensitive-window guard** | `0.002 ms` / `0.003 ms` | **`0.004 ms` / `0.005 ms` / `0.028 ms`** (50 runs) | — | fast inline | VERIFIED PASS |
| **Tier-1 inline prompt-injection guard** | `0.021 ms` / `0.027 ms` | **`0.016 ms` / `0.023 ms` / `0.179 ms`** (50 runs) | — | fast inline | VERIFIED PASS |
| **Hardware kill switch (`>15 px` delta)** | `0.001 ms` / `0.001 ms` | **`0.001 ms` / `0.001 ms` / `0.023 ms`** (50 runs) | — | `< 10 ms` | VERIFIED PASS |
| **720p pure-stdlib `FrameDiffDetector`** | Not implemented | **static `0.264 ms` / `0.375 ms`**, **ROI `0.232 ms` / `0.485 ms`** | New capability | real-time local | VERIFIED |
| **UIA `list_open_windows` (cold → warm TTL)** | `486.9 ms` (no cache) | **cold `432.54 ms`**, **cached `0.001 ms` / `0.003 ms`** | Cache hit instant | avoid tree re-walk | VERIFIED |

*Note: UIA `list_open_windows` returns `windows_count=0` in the isolated background tool shell; test with active desktop windows from a normal interactive session before claiming real-app UIA timings.*

## Not Yet Measurable / Not Installed (Honest Status)
| Metric | Current Status | Blocker / Next Step |
| --- | --- | --- |
| **Streaming voice ASR/TTS & barge-in (`< 150 ms`)** | `NOT_IMPLEMENTED` | `faster_whisper`, `sounddevice`, `pyttsx3` are not installed in `.venv` (keep weights on `D:` when approved). |
| **Continuous DXGI / WGC capture (`15–30 FPS`)** | `NOT_INSTALLED` | `dxcam` and `windows-capture` are not installed in `.venv`. `aura_core/perception/adaptive.py` is ready for drop-in integration. |
| **GDI `BitBlt` live capture latency** | `UNVERIFIED_IN_BG_SHELL` | Returns `Win32 error 6` in isolated background tool shell. |
| **OpenAI Skydive head-to-head comparison** | `NOT_MEASURED` | Requires identical task suite on comparable hardware; zero superiority claim made. |

## Reproduce Benchmarks
```powershell
D:\Projects\AURA\.venv\Scripts\python.exe scripts\benchmark_aura.py --json-out D:\caches\tmp\aura_bench.json
```

## Storage & Resource Constraints
- `C:` free space: **`~1.9 GB` (`WARNING`)** — never install heavyweight models, browser binaries, or caches on `C:`.
- `D:` free space: **`~169 GB` (`OK`)** — use `D:\caches\` for Edge CDP profiles, temp files, and future model weights.
