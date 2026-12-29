"""OS-protected local credential storage for AURA model provider API keys.

Security rules:
- On Windows, keys are encrypted with Windows DPAPI (CryptProtectData), bound to the
  current Windows user account. No plaintext keys touch SQLite, logs, API responses,
  or browser localStorage.
- On non-Windows hosts without a native keyring, keys are stored only in-memory for
  the session unless explicitly provided via environment variables (never written in
  plaintext to disk silently).
- Raw API keys are NEVER returned by any getter meant for API serialization; use
  `mask_key()` for UI display.
"""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import json
import logging
import os
import platform
import threading
from pathlib import Path

logger = logging.getLogger(__name__)


def mask_key(api_key: str) -> str:
    """Return a non-reversible masked preview such as 'sk-••••a1b2'."""
    raw = api_key.strip()
    if not raw:
        return ""
    if len(raw) <= 8:
        return "•" * min(len(raw), 6)
    prefix = raw[:3] if raw[2:3] in ("-", "_") else raw[:2]
    return f"{prefix}••••{raw[-4:]}"


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _dpapi_supported() -> bool:
    return platform.system().lower() == "windows"


def _dpapi_encrypt(plaintext: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    blob_in = _DataBlob(len(plaintext), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DataBlob()
    ok = crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        "AURA_PROVIDER_KEY",
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptProtectData failed.")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _dpapi_decrypt(ciphertext: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    blob_in = _DataBlob(len(ciphertext), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DataBlob()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptUnprotectData failed.")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


class CredentialStore:
    """Thread-safe DPAPI-backed store for provider API keys."""

    def __init__(self, vault_path: Path) -> None:
        self.vault_path = Path(vault_path)
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._session_only: dict[str, str] = {}

    @property
    def backend_name(self) -> str:
        return "windows_dpapi" if _dpapi_supported() else "memory_only"

    def _read_vault(self) -> dict[str, str]:
        if not _dpapi_supported() or not self.vault_path.exists():
            return {}
        try:
            raw = json.loads(self.vault_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return {str(k): str(v) for k, v in raw.items()}
        except Exception:
            return {}
        return {}

    def _write_vault(self, data: dict[str, str]) -> None:
        if not _dpapi_supported():
            return
        tmp = self.vault_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError as exc:
            logger.debug("Could not chmod DPAPI vault temp file (%s)", type(exc).__name__)
        tmp.replace(self.vault_path)

    def set_key(self, provider_id: str, api_key: str) -> str:
        clean = api_key.strip()
        if not clean:
            raise ValueError("API key cannot be empty.")
        if len(clean) > 512:
            raise ValueError("API key exceeds maximum allowed length.")
        pid = provider_id.strip().lower()
        with self._lock:
            if _dpapi_supported():
                vault = self._read_vault()
                encrypted = _dpapi_encrypt(clean.encode("utf-8"))
                vault[pid] = base64.b64encode(encrypted).decode("ascii")
                self._write_vault(vault)
            else:
                self._session_only[pid] = clean
        return self.backend_name

    def get_key(self, provider_id: str, *, env_fallback: str = "") -> tuple[str, str]:
        """Return (api_key, source) where source is 'windows_dpapi' | 'memory_only' | 'env' | 'none'."""
        pid = provider_id.strip().lower()
        with self._lock:
            if _dpapi_supported():
                vault = self._read_vault()
                blob_b64 = vault.get(pid)
                if blob_b64:
                    try:
                        dec = _dpapi_decrypt(base64.b64decode(blob_b64)).decode("utf-8")
                        if dec.strip():
                            return dec.strip(), "windows_dpapi"
                    except Exception as exc:
                        logger.warning("DPAPI decrypt failed for provider '%s' (%s)", pid, type(exc).__name__)
            elif pid in self._session_only:
                return self._session_only[pid], "memory_only"
        fallback = env_fallback.strip()
        if fallback:
            return fallback, "env"
        return "", "none"

    def delete_key(self, provider_id: str) -> bool:
        pid = provider_id.strip().lower()
        removed = False
        with self._lock:
            if _dpapi_supported():
                vault = self._read_vault()
                if pid in vault:
                    del vault[pid]
                    self._write_vault(vault)
                    removed = True
            if pid in self._session_only:
                del self._session_only[pid]
                removed = True
        return removed

    def status(self, provider_id: str, *, env_fallback: str = "") -> dict[str, object]:
        key, source = self.get_key(provider_id, env_fallback=env_fallback)
        return {
            "has_key": bool(key),
            "key_mask": mask_key(key) if key else "",
            "key_source": source,
            "storage_backend": self.backend_name,
        }
