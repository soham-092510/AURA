"""Secret and sensitive-data redaction for logs, errors, and stored records."""

from __future__ import annotations

import re

_REDACTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{16,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "[REDACTED_TOKEN]"),
    (
        re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\._\-]{16,}"),
        r"\1[REDACTED_TOKEN]",
    ),
    (
        re.compile(
            r"(?i)\b(api[_\-]?key|secret|password|passwd|access[_\-]?token)\s*[:=]\s*['\"]?([^\s'\"]{6,})['\"]?"
        ),
        r"\1=[REDACTED]",
    ),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
]


def redact_text(text: str, *, redact_emails: bool = False) -> str:
    """Redact credentials, tokens, and optionally email addresses from text."""
    if not text:
        return text
    result = text
    for idx, (pattern, replacement) in enumerate(_REDACTION_PATTERNS):
        if idx == len(_REDACTION_PATTERNS) - 1 and not redact_emails:
            continue
        result = pattern.sub(replacement, result)
    return result
