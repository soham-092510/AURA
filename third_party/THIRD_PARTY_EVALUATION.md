# Third-Party Open-Source Computer-Use Evaluation (Honest Status)

> **Sandbox note (2026-12-27):** Outbound `git clone` in this environment failed with `SEC_E_UNTRUSTED_ROOT` (TLS proxy certificate). Per security guidelines, TLS verification was **not** bypassed, so **no external repositories were cloned or copied into AURA**. No third-party source code is vendored in this build.

## Candidate Repositories to Clone Locally (Outside Sandbox)

Run these commands from `D:\Projects\AURA` in a standard terminal if you want to evaluate them side by side:

```powershell
mkdir third_party -Force
git clone --depth 1 https://github.com/walidboulanouar/freefall.git third_party/freefall
git clone --depth 1 https://github.com/microsoft/Hybrid-Computer-Use.git third_party/Hybrid-Computer-Use
git clone --depth 1 https://github.com/vercel-labs/agent-desktop.git third_party/agent-desktop
git clone --depth 1 https://github.com/ThinkFlowLab/openSkydive.git third_party/openSkydive
```

## Architectural Takeaways Adopted Cleanly (Original AURA Code)

Without copying any external code, AURA implements these public real-time engineering principles directly inside `aura_core/agent/`:

1. **Separated fast stop/decision path from main planner** (`interrupt_manager.py`): `"STOP"` / `"WAIT"` / `"PAUSE"` / `"FREEZE"` never wait for the LLM.
2. **Parallel independent read-only checks in `TURBO` mode** (`head_agent.py`): concurrent CPU/RAM/GPU/disk + camera + network + device probes via `asyncio.gather(asyncio.to_thread(...))`.
3. **Hybrid native-API-first interaction hierarchy**: OS APIs (CIM/WMI/PnP/Event Logs) and safe filesystem APIs before visual screenshots.
4. **Visible 1.0s → 0.0s post-stop freeze confirmation** (`FreezeOverlay.tsx`): immediate halt first, real-time elapsed countdown confirmation, stays paused until user resumes.

## Next Integration Step (Recommended)

Once cloned locally in your terminal, **Microsoft Hybrid Computer Use (MIT)** is the primary candidate to evaluate as AURA's optional Windows UI Automation MCP driver behind `aura_core/os_adapter/windows.py`, with **Vercel `agent-desktop` (Apache 2.0)** as the Linux Wayland alternative. Never run two desktop drivers against the same mouse/keyboard simultaneously.
