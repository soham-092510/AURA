"""Evidence-grounded contradiction, numeric mismatch, and polarity checker."""

from __future__ import annotations

import re
from dataclasses import dataclass

from aura_core.knowledge.retrieval import tokenize
from aura_core.schemas.claims import VerificationStatus
from aura_core.schemas.evidence import EvidenceItem, SourceType

_NEGATION_WORDS = {
    "not", "no", "never", "none", "neither", "nor", "cannot", "cant", "can't",
    "won't", "wont", "don't", "dont", "doesn't", "doesnt", "didn't", "didnt",
    "isn't", "isnt", "aren't", "arent", "wasn't", "wasnt", "weren't", "werent",
    "without", "false", "incorrect", "unlikely", "failed", "unable", "forbidden",
    "prohibited", "disabled", "deprecated", "unsupported",
}

_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%?\b")


@dataclass(slots=True)
class ComparisonResult:
    status: VerificationStatus
    confidence: float
    rationale: str
    best_evidence: EvidenceItem
    suggested_correction: str | None = None


def _has_negation(text: str) -> bool:
    tokens = re.findall(r"[a-z']+|[0-9]+", text.lower())
    return any(t in _NEGATION_WORDS for t in tokens)


def _extract_numbers(text: str) -> list[str]:
    return _NUMBER_RE.findall(text.replace(",", ""))


def _relevant_sentences(passage: str, claim_text: str) -> list[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", passage) if s.strip()]
    if not sentences:
        return [passage]
    claim_tokens = set(tokenize(claim_text))
    if not claim_tokens:
        return sentences[:1]

    scored: list[tuple[float, str]] = []
    for sent in sentences:
        sent_tokens = set(tokenize(sent))
        overlap = len(claim_tokens & sent_tokens) / max(len(claim_tokens), 1)
        if overlap > 0:
            scored.append((overlap, sent))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in scored[:2]] if scored else sentences[:1]


def _check_absolute_conflict(claim_text: str, sentence: str) -> bool:
    c_low = claim_text.lower()
    s_low = sentence.lower()
    if "always" in c_low and re.search(r"\b(not always|never|rarely|sometimes slower|often slower|does not always|cannot always)\b", s_low):
        return True
    if "never" in c_low and re.search(r"\b(always|often|sometimes|usually|frequently)\b", s_low):
        return True
    return False


def compare_claim_to_evidence(
    claim_text: str,
    evidence_items: list[EvidenceItem],
) -> ComparisonResult | None:
    """Compare an atomic claim against retrieved evidence passages honestly.

    Returns None if no evidence item has sufficient overlap to judge the claim.
    """
    if not evidence_items:
        return None

    claim_tokens = set(tokenize(claim_text))
    claim_numbers = _extract_numbers(claim_text)
    claim_neg = _has_negation(claim_text)

    if not claim_tokens:
        return None

    best_support: ComparisonResult | None = None
    best_conflict: ComparisonResult | None = None

    for item in evidence_items:
        sentences = _relevant_sentences(item.passage, claim_text)
        for sent in sentences:
            sent_tokens = set(tokenize(sent))
            # Compare excluding pure digits for entity/topic overlap
            c_words = {t for t in claim_tokens if not t.isdigit()}
            s_words = {t for t in sent_tokens if not t.isdigit()}
            if not c_words:
                continue
            shared_words = c_words & s_words
            word_overlap = len(shared_words) / len(c_words)
            full_overlap = len(claim_tokens & sent_tokens) / len(claim_tokens)

            if word_overlap < 0.45 and full_overlap < 0.5:
                continue

            is_history = item.source_type == SourceType.CONVERSATION_HISTORY
            conflict_status = (
                VerificationStatus.CONTEXT_CONFLICT
                if is_history
                else VerificationStatus.CONTRADICTED
            )

            sent_numbers = _extract_numbers(sent)
            sent_neg = _has_negation(sent)

            # 1. Absolute claim vs hedge/counter-claim
            if _check_absolute_conflict(claim_text, sent) and word_overlap >= 0.45:
                conf = round(min(0.92, 0.58 + 0.35 * word_overlap), 2)
                result = ComparisonResult(
                    status=conflict_status,
                    confidence=conf,
                    rationale=f"Absolute claim conflicts with {item.source_name} ({item.location}): \"{sent}\"",
                    best_evidence=item,
                    suggested_correction=f"According to {item.source_name} ({item.location}): {sent}",
                )
                if best_conflict is None or result.confidence > best_conflict.confidence:
                    best_conflict = result
                continue

            # 2. Numeric / year mismatch on same topic
            if claim_numbers and sent_numbers and word_overlap >= 0.50:
                c_nums = set(claim_numbers)
                s_nums = set(sent_numbers)
                if not (c_nums <= s_nums):
                    conf = round(min(0.92, 0.60 + 0.32 * word_overlap), 2)
                    result = ComparisonResult(
                        status=conflict_status,
                        confidence=conf,
                        rationale=(
                            f"Numeric/date mismatch against {item.source_name} ({item.location}). "
                            f"Claim cites {sorted(c_nums)} but source states {sorted(s_nums)}: \"{sent}\""
                        ),
                        best_evidence=item,
                        suggested_correction=f"According to {item.source_name} ({item.location}): {sent}",
                    )
                    if best_conflict is None or result.confidence > best_conflict.confidence:
                        best_conflict = result
                    continue

            # 3. Negation polarity conflict
            if claim_neg != sent_neg and word_overlap >= 0.55:
                conf = round(min(0.88, 0.52 + 0.35 * word_overlap), 2)
                result = ComparisonResult(
                    status=conflict_status,
                    confidence=conf,
                    rationale=(
                        f"Negation/polarity conflict with {item.source_name} ({item.location}): \"{sent}\""
                    ),
                    best_evidence=item,
                    suggested_correction=f"According to {item.source_name} ({item.location}): {sent}",
                )
                if best_conflict is None or result.confidence > best_conflict.confidence:
                    best_conflict = result
                continue

            # 4. Direct lexical + numeric support
            numbers_ok = (not claim_numbers) or (set(claim_numbers) <= set(sent_numbers))
            if full_overlap >= 0.65 and claim_neg == sent_neg and numbers_ok:
                conf = round(min(0.90, 0.50 + 0.40 * full_overlap), 2)
                result = ComparisonResult(
                    status=VerificationStatus.SUPPORTED,
                    confidence=conf,
                    rationale=f"Supported by {item.source_name} ({item.location}): \"{sent}\"",
                    best_evidence=item,
                )
                if best_support is None or result.confidence > best_support.confidence:
                    best_support = result

    # Conflicts take precedence over weak matches so we never hide contradictions
    if best_conflict is not None:
        return best_conflict
    return best_support
