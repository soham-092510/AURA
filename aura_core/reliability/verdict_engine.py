"""Verdict engine combining deterministic checks and evidence comparison honestly."""

from __future__ import annotations

from aura_core.reliability.contradiction_checker import compare_claim_to_evidence
from aura_core.reliability.deterministic_checks import (
    check_math_claim,
    check_python_syntax_claim,
)
from aura_core.schemas.claims import (
    AtomicClaim,
    ClaimType,
    ClaimVerification,
    VerificationStatus,
)
from aura_core.schemas.evidence import EvidenceItem


def evaluate_claim(claim: AtomicClaim, evidence: list[EvidenceItem]) -> ClaimVerification:
    """Assign an honest, evidence-grounded verdict to a single atomic claim.

    Core rule: Absence of contradictory evidence is NEVER treated as SUPPORTED.
    """
    # 1. Deterministic Python syntax verification
    if claim.claim_type == ClaimType.PROGRAMMING:
        code_res = check_python_syntax_claim(claim.text)
        if code_res is not None:
            return ClaimVerification(
                claim=claim,
                status=code_res.status,
                confidence=code_res.confidence,
                method=code_res.method,
                rationale=code_res.rationale,
                evidence=[code_res.evidence] + evidence[:2],
                suggested_correction=code_res.suggested_correction,
            )

    # 2. Deterministic AST math verification
    math_res = check_math_claim(claim.text)
    if math_res is not None:
        return ClaimVerification(
            claim=claim,
            status=math_res.status,
            confidence=math_res.confidence,
            method=math_res.method,
            rationale=math_res.rationale,
            evidence=[math_res.evidence] + evidence[:2],
            suggested_correction=math_res.suggested_correction,
        )

    # 3. Evidence comparison against documents, supplied context, and conversation history
    if evidence:
        comp = compare_claim_to_evidence(claim.text, evidence)
        if comp is not None:
            source_kind = (
                "conversation_comparison"
                if comp.status == VerificationStatus.CONTEXT_CONFLICT
                else "document_context_comparison"
            )
            return ClaimVerification(
                claim=claim,
                status=comp.status,
                confidence=comp.confidence,
                method=source_kind,
                rationale=comp.rationale,
                evidence=evidence[:4],
                suggested_correction=comp.suggested_correction,
            )

    # 4. Opinions and predictions cannot be verified as factual statements
    if claim.claim_type == ClaimType.OPINION:
        return ClaimVerification(
            claim=claim,
            status=VerificationStatus.NOT_APPLICABLE,
            confidence=0.80,
            method="claim_type_gate",
            rationale="Statement is classified as a subjective opinion rather than a verifiable factual claim.",
            evidence=evidence[:2],
        )

    if claim.claim_type == ClaimType.PREDICTION:
        return ClaimVerification(
            claim=claim,
            status=VerificationStatus.UNVERIFIABLE,
            confidence=0.80,
            method="claim_type_gate",
            rationale="Statement is a future prediction and cannot be verified against present evidence.",
            evidence=evidence[:2],
        )

    # 5. Honest abstention when no matching evidence exists
    rationale = (
        "No sufficiently matching supporting or contradicting passage was found in the supplied context, "
        "conversation history, or uploaded documents. Lack of contradiction does not prove this claim is true."
        if evidence
        else "No evidence sources (documents, supplied context, conversation history, or deterministic tools) "
        "were available to verify this claim. External live web search is not enabled in AURA v0.1."
    )
    return ClaimVerification(
        claim=claim,
        status=VerificationStatus.INSUFFICIENT_EVIDENCE,
        confidence=0.0,
        method="abstained_no_evidence",
        rationale=rationale,
        evidence=evidence[:3],
    )
