"""Per-launch ephemeral loopback session authentication for AURA's local API.

Security design (single-user local-first Windows desktop app):
- Generates a fresh 256-bit random token (`secrets.token_urlsafe(32)`) on every backend launch.
- Writes it strictly to a current-user-only bootstrap file (`data/local/.session_token`),
  restricting NTFS ACLs via `icacls` on Windows (and chmod 0600 on POSIX).
- Vite dev proxy & native AURA Capsule read this file locally and attach `X-AURA-Token`.
  The token NEVER enters browser JavaScript bundles, localStorage, cookies, URLs, or logs.
- Constant-time comparison via `hmac.compare_digest`.

Honest limitation:
- A local process running as the SAME Windows user account with filesystem read access to
  `data/local/.session_token` could still read the file (standard OS same-user boundary).
  This blocks cross-origin browser abuse, sandboxed processes, and other OS users.
"""

from __future__ import annotations

import hmac
import logging
import os
import platform
import secrets
import shutil
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

TOKEN_HEADER = "X-AURA-Token"


def _restrict_file_to_current_user(path: Path) -> None:
    """Apply restrictive owner-only permissions on the bootstrap token file."""
    if platform.system().lower() == "windows":
        user = os.environ.get("USERNAME") or ""
        icacls = shutil.which("icacls")
        if user and icacls:
            try:
                subprocess.run(
                    [icacls, str(path), "/inheritance:r", "/grant:r", f"{user}:(R,W)"],
                    capture_output=True,
                    timeout=5.0,
                    check=False,
                )
            except Exception as exc:
                logger.warning("Could not tighten ACL on session token file: %s", type(exc).__name__)
    else:
        try:
            os.chmod(path, 0o600)
        except OSError as exc:
            logger.warning("Could not chmod session token file: %s", type(exc).__name__)


class LocalSessionAuth:
    """Manages an ephemeral per-launch API session token."""

    def __init__(self, token_path: Path, *, enabled: bool = True, persist_file: bool = True) -> None:
        self.token_path = Path(token_path)
        self.enabled = enabled
        self._token = secrets.token_urlsafe(32)
        if persist_file and enabled:
            self.write_token_file()

    def write_token_file(self) -> None:
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        self.token_path.write_text(self._token, encoding="utf-8")
        _restrict_file_to_current_user(self.token_path)

    def verify(self, presented: str | None) -> bool:
        """Constant-time validation of the presented `X-AURA-Token` header."""
        if not self.enabled:
            return True
        if not presented:
            return False
        return hmac.compare_digest(presented.strip(), self._token)

    def auth_headers(self) -> dict[str, str]:
        """Helper for trusted local tests / same-process clients."""
        return {TOKEN_HEADER: self._token}
