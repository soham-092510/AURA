# AURA Security & Zero-Trust Boundaries

AURA follows strict least-privilege defaults across every desktop, browser, and LLM path:

1. **Loopback-Only API**
   - Backend binds exclusively to `127.0.0.1:8010`. No LAN exposure, no telemetry, no remote control endpoints.
2. **Tier 1 — Fast Inline Guard (`aura_core/security/action_guard.py`)**
   - Blocks silent capture and cloud upload whenever the foreground window matches password managers (`1Password`, `Bitwarden`, `KeePass`, `LastPass`, `Dashlane`, `NordPass`), banking/checkout/netbanking, or incognito/private browser windows.
   - Scans extracted UI/screen text with `scan_prompt_injection()` before feeding it to any LLM or approving actions.
   - Blocks unsafe hotkey combos (`alt+f4`, `win+r`, `ctrl+alt+del`, etc.) via strict allowlist.
3. **Tier 2 — Human-in-the-Loop (HITL) Gate**
   - Any action classified as `SEND_MESSAGE`, `DELETE_FILE`, `FINANCIAL_SUBMIT`, `SYSTEM_SETTING`, or `SYSTEM_POWER` (e.g., shutdown/restart/sleep) pauses on an explicit approval card explaining what changes, why, impact, and reversibility.
   - Model output is **never** authorization to execute destructive operations.
4. **Hardware Kill Switches (`<10 ms` local abort)**
   - Double-tap `Escape` (`Esc×2`) from anywhere immediately aborts execution and clears queued steps.
   - Manual physical mouse takeover (`>15 px` movement away from the last agent cursor point) halts further queued actions automatically.
   - Pressing `Stop` in either the Web UI or AURA Capsule triggers local halt immediately without waiting on the network.
5. **Credential Protection & Password Redaction**
   - API keys are encrypted with Windows DPAPI bound to the current Windows user account (`data/local/credentials.dpapi.json`) — never stored in browser `localStorage`, SQLite, git, or logs.
   - Windows UI Automation (`uia.py`) masks all `IsPassword` fields as `[PASSWORD FIELD REDACTED]`.
   - All error messages pass through `redact_secrets()` before display.
6. **Volatile RAM-Only Screen Buffers**
   - Full-screen captures used for visual analysis remain in memory only and are discarded right after the request finishes.
