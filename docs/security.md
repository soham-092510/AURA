# AURA Security & Privacy Policy (v0.1)

## Privacy Defaults (Local-First)

- `AURA_ALLOW_CLOUD_MODELS=false` by default: cloud routes are rejected with HTTP `403` and logged to `audit_logs` as `BLOCKED_POLICY`.
- Even when enabled, `AURA_REQUIRE_CLOUD_CONSENT=true` requires explicit per-request consent (`cloud_consent=true`).
- Private documents, chunks, reports, and audit logs live strictly in local SQLite (`data/local/aura.db`) and `data/documents/`.

## Implemented Security Controls

1. **Zero code execution:** Math checks use a bounded Python AST evaluator allowing only arithmetic operators and `sqrt`/`abs`/`round`/`pow` (exponent cap `100`). Code claims use `ast.parse()` only.
2. **Safe file uploads:** Strict extension allowlist (`.txt`, `.md`, `.markdown`, `.pdf`), size limit (`AURA_MAX_UPLOAD_MB`), filename sanitization, and generated storage IDs (`doc_<hex>.<ext>`) preventing path traversal.
3. **Secret redaction:** Logs redact API keys (`sk-*`, `AIza*`, `ghp_*`), Bearer tokens, and inline `password=`/`secret=`/`api_key=` assignments.
4. **Error safety:** Unhandled exceptions return a generic JSON error with `request_id`; stack traces are never returned to clients.
5. **Security headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `X-Request-ID`.

## Known Security Gaps (Future Work)

- No user authentication/RBAC yet (intended for localhost single-user deployment in v0.1).
- No TLS termination built in (use a reverse proxy if ever exposed beyond `127.0.0.1`).
- No rate limiting middleware yet.
