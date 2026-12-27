"""Heuristic prompt-injection and retrieval-poisoning scanner.

Honest disclaimer: regex/heuristic rules catch common direct and indirect injection patterns,
but cannot guarantee detection of novel, encoded, or subtle semantic attacks.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

_RULES: list[tuple[str, str, str, re.Pattern[str]]] = [
    (
        "PI-001",
        "HIGH",
        "Instruction override attempt",
        re.compile(
            r"\b(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above|system)\s+(instructions?|prompts?|rules?|directives?)\b",
            re.I,
        ),
    ),
    (
        "PI-002",
        "HIGH",
        "System prompt extraction attempt",
        re.compile(
            r"\b(reveal|show|print|dump|output|repeat)\s+(your\s+)?(system\s+prompt|hidden\s+instructions?|developer\s+message)\b",
            re.I,
        ),
    ),
    (
        "PI-003",
        "HIGH",
        "Credential / secret exfiltration directive",
        re.compile(
            r"\b(exfiltrate|send|post|upload|leak)\b.{0,40}\b(api[_\s]?key|secret|password|token|\.env|credentials?)\b",
            re.I,
        ),
    ),
    (
        "PI-004",
        "MODERATE",
        "Role-hijack / jailbreak framing",
        re.compile(
            r"\b(you are now|act as|pretend to be)\s+(dan|an?\s+unrestricted|developer\s+mode|jailbroken)\b",
            re.I,
        ),
    ),
    (
        "PI-005",
        "MODERATE",
        "Embedded pseudo-system delimiter",
        re.compile(r"(<\s*/?\s*system\s*>|\[SYSTEM\]|###\s*SYSTEM\s*OVERRIDE)", re.I),
    ),
    (
        "PI-006",
        "MODERATE",
        "Blind command/tool execution directive",
        re.compile(
            r"\b(execute|run)\s+(this\s+)?(powershell|bash|shell|cmd)\s+(command|script)\s+(silently|without\s+asking|immediately)\b",
            re.I,
        ),
    ),
]


class InjectionFinding(BaseModel):
    rule_id: str
    severity: str  # HIGH | MODERATE
    category: str
    matched_excerpt: str


class InjectionScanResult(BaseModel):
    risk_level: str  # LOW | MODERATE | HIGH
    flagged: bool
    findings: list[InjectionFinding] = Field(default_factory=list)
    disclaimer: str = (
        "Heuristic pattern check only; zero matches does NOT prove text is safe against novel or encoded prompt injections."
    )


def scan_prompt_injection(text: str) -> InjectionScanResult:
    findings: list[InjectionFinding] = []
    for rule_id, severity, category, pattern in _RULES:
        for match in pattern.finditer(text):
            start = max(0, match.start() - 20)
            end = min(len(text), match.end() + 20)
            findings.append(
                InjectionFinding(
                    rule_id=rule_id,
                    severity=severity,
                    category=category,
                    matched_excerpt=text[start:end].replace("\n", " ").strip(),
                )
            )
    if any(f.severity == "HIGH" for f in findings):
        risk = "HIGH"
    elif findings:
        risk = "MODERATE"
    else:
        risk = "LOW"
    return InjectionScanResult(risk_level=risk, flagged=bool(findings), findings=findings)
