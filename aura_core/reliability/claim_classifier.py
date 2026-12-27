"""Deterministic claim classification across AURA's 14 claim categories."""

from __future__ import annotations

import re

from aura_core.schemas.claims import ClaimType

_OPINION_PATTERNS = re.compile(
    r"\b(i think|i believe|in my opinion|arguably|best|worst|should probably|better than|prefer|beautiful|ugly|amazing|terrible|great|awful)\b",
    re.I,
)
_PREDICTION_PATTERNS = re.compile(
    r"\b(will probably|will likely|expected to|by 20[3-9]\d|in the future|is going to|predict|forecast|may eventually|might become)\b",
    re.I,
)
_MATH_PATTERN = re.compile(
    r"(?:\d+(?:\.\d+)?\s*(?:[\+\-\*\/\^%×÷]|plus|minus|times|divided by|percent of|%\s+of)\s*\d+)|"
    r"\bsqrt\s*\(\s*\d+|\bequals?\s+-?\d+|\bis\s+(?:greater|less)\s+than\s+-?\d+",
    re.I,
)
_CODE_PATTERN = re.compile(
    r"```|(?:\bdef\s+\w+\s*\(|\bclass\s+\w+\s*[:\(]|\bimport\s+\w+|\bfrom\s+\w+\s+import\b|\bprint\s*\()",
    re.I,
)
_API_PATTERN = re.compile(
    r"\b(endpoint|rest api|graphql|http\s*(?:get|post|put|delete|patch)|/api/|status code\s*\d{3}|oauth|webhook|sdk|mcp server|json-rpc)\b",
    re.I,
)
_CAUSAL_PATTERN = re.compile(
    r"\b(because|causes?|caused by|leads? to|results? in|therefore|due to|consequently|as a result)\b",
    re.I,
)
_LOGICAL_PATTERN = re.compile(
    r"\b(if\b.+\bthen|all\s+\w+\s+are|every\s+\w+\s+is|implies|contradicts|necessarily|must be true)\b",
    re.I,
)
_HISTORICAL_PATTERN = re.compile(
    r"\b(created in|founded in|released in|born in|invented in|discovered in|built in|occurred in|happened in|in\s+(?:1[0-9]{3}|20[0-2][0-9]))\b",
    re.I,
)
_TEMPORAL_PATTERN = re.compile(
    r"\b(currently|today|yesterday|last year|this year|now|recent(?:ly)?|latest|as of|since\s+\d{4})\b",
    re.I,
)
_DOC_PATTERN = re.compile(
    r"\b(according to the (?:document|pdf|file|report|paper|contract)|the document states|uploaded file|page\s+\d+|section\s+\d+)\b",
    re.I,
)
_CONTEXT_PATTERN = re.compile(
    r"\b(earlier you said|as mentioned earlier|previously stated|in our conversation|you told me)\b",
    re.I,
)
_NUMBER_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|percent|km|gb|mb|ms|s|kg|usd|\$|€|₹|million|billion|thousand)?\b", re.I)


def classify_claim(text: str) -> ClaimType:
    """Classify an atomic claim using deterministic rules (fast, reproducible, zero hallucination)."""
    cleaned = text.strip()
    if not cleaned:
        return ClaimType.UNVERIFIABLE

    if _CODE_PATTERN.search(cleaned):
        return ClaimType.PROGRAMMING
    if _MATH_PATTERN.search(cleaned):
        return ClaimType.MATHEMATICAL
    if _API_PATTERN.search(cleaned):
        return ClaimType.API_RELATED
    if _DOC_PATTERN.search(cleaned):
        return ClaimType.DOCUMENT_DERIVED
    if _CONTEXT_PATTERN.search(cleaned):
        return ClaimType.CONTEXT_DEPENDENT
    if _PREDICTION_PATTERNS.search(cleaned):
        return ClaimType.PREDICTION
    if _OPINION_PATTERNS.search(cleaned) and not _NUMBER_PATTERN.search(cleaned):
        return ClaimType.OPINION
    if _HISTORICAL_PATTERN.search(cleaned):
        return ClaimType.HISTORICAL
    if _TEMPORAL_PATTERN.search(cleaned):
        return ClaimType.TEMPORAL
    if _CAUSAL_PATTERN.search(cleaned):
        return ClaimType.CAUSAL
    if _LOGICAL_PATTERN.search(cleaned):
        return ClaimType.LOGICAL
    if _NUMBER_PATTERN.search(cleaned):
        return ClaimType.NUMERICAL
    return ClaimType.FACTUAL
