# Risk Mitigation, Monitoring, and Management (RMMM) Plan
## AURA — Autonomous Universal Reasoning & Action (v0.1)

**Team:** Soham Haridas Gaikwad (Leader, 2024800030), Sanika Gangane (2024800031), Rutuja Kadam (2024800051)  
**Department:** Computer Science & Engineering, S.P.I.T., Mumbai

---

## 1. Purpose
This document identifies technical, security, privacy, hardware, and operational risks across AURA's development and deployment, ranks them by likelihood and impact, and documents the concrete mitigation, monitoring, and contingency mechanisms actually implemented in the codebase.

## 2. Risk Assessment Matrix

| Risk ID | Risk Description | Category | Likelihood | Impact | Severity | Status |
|---|---|---|---|---|---|---|
| R-01 | LLM returns fabricated facts, citations, or math errors | Reliability | High | High | Critical | Mitigated (deterministic checks + provenance) |
| R-02 | API key leakage via SQLite, logs, URLs, browser storage, or Git | Security | Medium | Critical | Critical | Mitigated (DPAPI + `x-goog-api-key` + redaction + `.gitignore`) |
| R-03 | Deprecated / retired cloud model silently breaks chat (e.g., `gemini-2.0-flash` HTTP 404) | Availability | High | High | Critical | Mitigated (4-stage real test + model discovery + fallback) |
| R-04 | Agent falsely reports problem solved after merely opening an app | Trust / Safety | High | High | Critical | Mitigated (`ACTION_COMPLETED` vs `PARTIALLY_RESOLVED` + re-check) |
| R-05 | Destructive or unauthorized OS/file actions triggered by prompt or model | Safety | Medium | Critical | Critical | Mitigated (allowlist + ApprovalCard + P0–P5 levels) |
| R-06 | Prompt injection embedded in uploaded files or external text | Security | Medium | High | High | Mitigated (heuristic scanner + untrusted-data framing) |
| R-07 | Software cannot resolve physical hardware fault (HP Victus Error 45) | Hardware | High | Medium | High | Controlled (honest hardware limit + BIOS/cable guidance) |
| R-08 | Critically low free RAM (<1 GB) / low `C:` disk space (<7 GB) | Performance | High | Medium | High | Mitigated (caches/DB on `D:`, fast deterministic path) |
| R-09 | Loopback HTTP proxy intercepts local Ollama calls (`HTTP 400`) | Environment | Medium | Medium | Medium | Mitigated (`trust_env=False` in `OllamaProvider`) |
| R-10 | Outbound corporate/sandbox TLS blocks `git push` or cloning (`SEC_E_UNTRUSTED_ROOT`) | Operations | Medium | Low | Medium | Documented (TLS never bypassed; manual host push) |
| R-11 | Overclaiming accuracy on small handcrafted evaluation set | Academic | Medium | High | High | Mitigated (explicit 40-item seed disclaimer) |

---

## 3. Detailed Mitigation, Monitoring, and Contingency Plans

### R-01 — LLM Hallucinations and Incorrect Reasoning
- **Mitigation:** Decompose responses into atomic claims (`claim_extractor.py`). Verify arithmetic and Python syntax deterministically (`deterministic_checks.py`). Check document passages and conversation history with exact provenance (`evidence_retriever.py`, `contradiction_checker.py`). Apply 6-state honest verdicts including `INSUFFICIENT_EVIDENCE`.
- **Monitoring:** Track report verdict counts in SQLite (`reports` table) and run `evaluation/run_benchmark.py`.
- **Contingency:** When evidence is absent, explicitly return `INSUFFICIENT_EVIDENCE` or `UNVERIFIABLE` rather than fabricating support.

### R-02 — API Key Exposure
- **Mitigation:** Encrypt stored keys using Windows DPAPI (`aura_core/security/credentials.py`). Never store raw keys in SQLite (`provider_connections`), browser `localStorage`, or Git (`.gitignore` excludes `.env`, `data/local/*`, `*.db`, `*.key`, `*.pem`). Transmit Gemini keys using the `x-goog-api-key` HTTP header rather than URL query parameters. Scrub secrets with `redact_secrets()` before error display.
- **Monitoring:** Automated unit test `test_mask_key_never_exposes_raw_secret` and `test_credential_store_roundtrip_and_delete`, plus Git staging checks prior to commits.
- **Contingency:** Users can delete any stored key in one click from **Models & Keys**, immediately disabling the cloud plugin.

### R-03 — Retired Models & Opaque Provider Failures
- **Mitigation:** Run a 4-stage live connection test (`credentials` -> `authenticated / model discovery` -> `model_available` -> `generation_successful`). Classify every HTTP status (`401/403`, `404`, `429`, `400`, `5xx`, timeout) into structured errors with remediation hints. Default Gemini to verified `gemini-3.5-flash-lite`.
- **Monitoring:** Persist `last_status`, `last_error`, and `last_tested_at` in `provider_connections`.
- **Contingency:** Automatically fall back to the next enabled healthy provider (disclosed clearly in the reply), or keep all deterministic diagnostic tools running with zero LLMs active.

### R-04 — False Success Reporting ("Fake Verification")
- **Mitigation:** Separate `ACTION_COMPLETED` (tool/app launched) from `RESOLVED_VERIFIED` (objective independently checked). For `camera_repair` tasks, `resolve_approval()` automatically re-runs `collect_camera_diagnostics()`.
- **Monitoring:** Regression test `test_opening_device_manager_never_claims_camera_fixed` enforces that Error 45 produces `PARTIALLY_RESOLVED` with `verified=False`.
- **Contingency:** When video frame capture is unavailable, explicitly ask the user to verify video output inside the Windows Camera app.

### R-05 — Unauthorized Computer or File Modification
- **Mitigation:** Enforce explicit allowlist (`ALLOWLISTED_APPS` in `windows.py`). Restrict file operations to scoped user directories (`safe_files.py`). Require explicit user approval via `ApprovalCard` before creating files/folders, launching apps, or reviewing uninstalls. Provide instant zero-LLM `STOP` / `FREEZE` interception.
- **Monitoring:** Every approved or rejected consequential operation writes an `AuditEntry` into SQLite `audit_logs`.
- **Contingency:** Users can click **Cancel** or say **Stop** immediately; tasks transition to `CANCELLED` or `FROZEN` safely.

### R-06 — Prompt Injection & Untrusted Content
- **Mitigation:** Scan attached text using `aura_core/security/injection.py` and treat document contents strictly as untrusted data rather than instructions.
- **Monitoring:** High-risk findings append a visible warning step in `What I checked`.
- **Contingency:** Refuse embedded requests attempting to bypass approval gates or reveal credentials.

### R-07 — Physical Hardware Faults (HP Victus Error 45)
- **Mitigation:** Never blindly uninstall drivers or edit the Windows registry when `Problem = 45` and `Present = false`. Present ranked risk/reversibility comparisons (`SolutionComparison`).
- **Monitoring:** Re-enumerate live PnP status whenever the user asks *"have you solved?"* or *"check again"*.
- **Contingency:** Guide the user to physical kill-switch/Fn hotkey, BIOS (`F10 -> Integrated Camera`), Device Manager hardware scan, or authorized service center inspection for loose display-lid USB ribbon cables.

### R-08 — Local Resource Pressure (Low RAM / Low `C:` Disk)
- **Mitigation:** Keep virtualenvs, npm caches, temp files, and SQLite DBs on `D:`. Keep deterministic diagnostic handlers fast and independent of heavy LLM loading.
- **Monitoring:** Live `system_health.py` tracks RAM %, top processes, drive free space, GPU temp, and SMART counters.
- **Contingency:** Recommend closing memory-heavy tabs or routing chat to a lightweight cloud model (`gemini-3.5-flash-lite`, ~1 s latency, zero local VRAM).

### R-09 — Loopback Proxy Misrouting
- **Mitigation:** Pass `trust_env=False` in `OllamaProvider` so environment `HTTP_PROXY`/`HTTPS_PROXY` variables never intercept `127.0.0.1:11434`.
- **Monitoring:** `/api/v1/health` reports live `ollama_reachable` status continuously.

### R-10 — Sandbox TLS Verification Errors
- **Mitigation:** Never disable SSL verification or bypass certificate checks. Commit cleanly locally and provide exact host PowerShell commands (`git push -u origin main`).

### R-11 — Benchmark Validity & Transparency
- **Mitigation:** Explicitly label the 40-item evaluation dataset (`evaluation/datasets/reliability_seed.jsonl`) as a small handcrafted seed benchmark rather than an external academic leaderboard score.

---

## 4. Residual Risks & Future Controls
1. Native Windows desktop packaging (Tauri/Electron) is required for real system-tray minimization and global hotkeys.
2. Personal voice cloning requires an encrypted local/consent-gated neural TTS engine and explicit informed consent before implementation.
3. Expanded external benchmarks (e.g., FEVER, TruthfulQA, HaluEval, OSWorld subsets) are planned for v0.2 evaluation.
