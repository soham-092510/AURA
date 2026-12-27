"""Atomic claim extraction with optional LLM assistance and deterministic fallback."""

from __future__ import annotations

import json
import logging
import re
import time

from aura_core.models.gateway import ModelGateway
from aura_core.models.providers.base import NormalizedMessage
from aura_core.reliability.claim_classifier import classify_claim
from aura_core.schemas.claims import AtomicClaim, ClaimType

logger = logging.getLogger(__name__)

_EXTRACTION_SYSTEM_PROMPT = """You are AURA's atomic claim extractor.
Break the input text into short, self-contained atomic claims.
Preserve every factual assertion, number, date, calculation, and comparison.
Do NOT invent new facts, do NOT verify or judge them, and do NOT answer questions.
Respond ONLY with valid JSON matching this schema:
{"claims": [{"text": "atomic claim text", "source_span": "original sentence"}]}
"""

_VALID_TYPES = {ct.value for ct in ClaimType}

_PRONOUN_START_RE = re.compile(r"^(it|they|he|she|this|that)\s+", re.I)
_COMPOUND_VERB_SPLIT_RE = re.compile(
    r"\s+and\s+(?=(?:is|are|was|were|has|have|had|will|can|always|never|does|did|runs|uses|supports|exceeds|equals|costs|takes|was\s+created|was\s+released)\b)",
    re.I,
)


def _extract_subject_prefix(clause: str) -> str | None:
    """Capture a short leading subject phrase so split clauses stay self-contained."""
    words = clause.strip().split()
    if len(words) < 3:
        return None
    # Stop before common verb markers
    verb_markers = {
        "is", "are", "was", "were", "has", "have", "had", "can", "will",
        "created", "released", "founded", "built", "runs", "uses", "equals",
    }
    subj_words: list[str] = []
    for w in words[:6]:
        if w.lower().rstrip(".,;:") in verb_markers:
            break
        subj_words.append(w)
    if subj_words:
        return " ".join(subj_words)
    return None


def deterministic_extract_claims(text: str) -> list[AtomicClaim]:
    """Split text into clean, atomic claims without requiring an LLM."""
    raw = text.strip()
    if not raw:
        return []

    # Preserve fenced code blocks as single programming claims
    code_blocks: list[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        idx = len(code_blocks)
        code_blocks.append(match.group(0).strip())
        return f"\n__AURA_CODE_BLOCK_{idx}__\n"

    text_no_code = re.sub(r"```[\s\S]*?```", _stash_code, raw)

    # Split into sentences/bullets/lines
    segments: list[str] = []
    for line in text_no_code.splitlines():
        line = re.sub(r"^\s*(?:[-*•]+|\d+[\.\)])\s+", "", line).strip()
        if not line:
            continue
        if line.startswith("__AURA_CODE_BLOCK_") and line.endswith("__"):
            segments.append(line)
            continue
        for sent in re.split(r"(?<=[.!?])\s+|;\s+", line):
            s = sent.strip()
            if s:
                segments.append(s)

    claims: list[AtomicClaim] = []
    counter = 1

    for seg in segments:
        code_match = re.fullmatch(r"__AURA_CODE_BLOCK_(\d+)__", seg)
        if code_match:
            block = code_blocks[int(code_match.group(1))]
            claims.append(
                AtomicClaim(
                    claim_id=f"C{counter}",
                    text=block,
                    claim_type=ClaimType.PROGRAMMING,
                    source_span=block[:200],
                    extraction_method="deterministic",
                )
            )
            counter += 1
            continue

        # Attempt safe compound split on " and <verb> "
        parts = [p.strip(" ,.") for p in _COMPOUND_VERB_SPLIT_RE.split(seg) if p.strip(" ,.")]
        if len(parts) > 1:
            subject = _extract_subject_prefix(parts[0])
            for idx, part in enumerate(parts):
                if idx > 0 and subject and not _PRONOUN_START_RE.match(part):
                    candidate = f"{subject} {part}."
                else:
                    candidate = part if part.endswith((".", "!", "?")) else f"{part}."
                claims.append(
                    AtomicClaim(
                        claim_id=f"C{counter}",
                        text=candidate,
                        claim_type=classify_claim(candidate),
                        source_span=seg,
                        extraction_method="deterministic",
                    )
                )
                counter += 1
        else:
            candidate = seg if seg.endswith((".", "!", "?")) or "=" in seg else f"{seg}."
            if len(candidate) < 4:
                continue
            claims.append(
                AtomicClaim(
                    claim_id=f"C{counter}",
                    text=candidate,
                    claim_type=classify_claim(candidate),
                    source_span=seg,
                    extraction_method="deterministic",
                )
            )
            counter += 1

    return claims[:50]


def _parse_llm_claims_json(raw_json: str, original_text: str) -> list[AtomicClaim]:
    """Strictly parse and validate JSON claim list from an LLM response."""
    cleaned = raw_json.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I).strip()

    data = json.loads(cleaned)
    raw_items = data.get("claims") if isinstance(data, dict) else data
    if not isinstance(raw_items, list):
        raise ValueError("LLM output JSON did not contain a 'claims' list.")

    claims: list[AtomicClaim] = []
    for idx, item in enumerate(raw_items[:50], start=1):
        if isinstance(item, str):
            text = item.strip()
            span = original_text[:200]
            claim_type = classify_claim(text)
        elif isinstance(item, dict):
            text = str(item.get("text") or "").strip()
            span = str(item.get("source_span") or original_text[:200]).strip()
            raw_type = str(item.get("claim_type") or "").upper()
            claim_type = ClaimType(raw_type) if raw_type in _VALID_TYPES else classify_claim(text)
        else:
            continue

        if len(text) < 3:
            continue
        claims.append(
            AtomicClaim(
                claim_id=f"C{idx}",
                text=text,
                claim_type=claim_type,
                source_span=span,
                extraction_method="llm",
            )
        )
    if not claims:
        raise ValueError("LLM returned zero usable claims.")
    return claims


async def extract_claims(
    text: str,
    *,
    gateway: ModelGateway | None = None,
    use_llm: bool = True,
    requested_model: str | None = None,
    use_cloud: bool = False,
    cloud_consent: bool = False,
) -> tuple[list[AtomicClaim], str, str | None, float, list[str]]:
    """Extract atomic claims using local/configured LLM with reliable deterministic fallback.

    Returns (claims, method, model_used, latency_ms, warnings).
    """
    start = time.perf_counter()
    warnings: list[str] = []

    if use_llm and gateway is not None:
        try:
            resp, _ = await gateway.chat(
                [
                    NormalizedMessage(role="system", content=_EXTRACTION_SYSTEM_PROMPT),
                    NormalizedMessage(role="user", content=text),
                ],
                requested_model=requested_model,
                use_cloud=use_cloud,
                cloud_consent=cloud_consent,
                temperature=0.0,
                json_mode=True,
            )
            claims = _parse_llm_claims_json(resp.content, text)
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return claims, "llm", resp.model, latency_ms, warnings
        except Exception as exc:
            msg = f"LLM claim extraction unavailable ({type(exc).__name__}); used deterministic fallback extractor."
            logger.warning("%s Detail: %s", msg, exc)
            warnings.append(msg)

    claims = deterministic_extract_claims(text)
    method = "llm+fallback" if (use_llm and gateway is not None and warnings) else "deterministic"
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return claims, method, None, latency_ms, warnings
