"""AI reliability endpoints: claim extraction, single-claim check, and full verification."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from aura_core.models.router import PrivacyPolicyError
from aura_core.reliability.claim_classifier import classify_claim
from aura_core.reliability.claim_extractor import extract_claims
from aura_core.reliability.evidence_retriever import retrieve_evidence_for_claim
from aura_core.reliability.verdict_engine import evaluate_claim
from aura_core.schemas.claims import AtomicClaim, ClaimVerification
from aura_core.schemas.reports import (
    ClaimCheckRequest,
    ClaimExtractRequest,
    ClaimExtractResponse,
    VerificationReport,
    VerifyRequest,
)
from services.api.dependencies import AppContainer

router = APIRouter(tags=["reliability"])


@router.post("/claims/extract", response_model=ClaimExtractResponse)
async def api_extract_claims(
    payload: ClaimExtractRequest, request: Request
) -> ClaimExtractResponse:
    c: AppContainer = request.app.state.container
    claims, method, model_used, latency_ms, warnings = await extract_claims(
        payload.text,
        gateway=c.gateway,
        use_llm=payload.use_llm,
        requested_model=payload.model,
        use_cloud=payload.use_cloud,
        cloud_consent=payload.cloud_consent,
    )
    return ClaimExtractResponse(
        claims=claims,
        extraction_method=method,
        model_used=model_used,
        latency_ms=latency_ms,
        warnings=warnings,
    )


@router.post("/claims/check", response_model=ClaimVerification)
async def api_check_claim(
    payload: ClaimCheckRequest, request: Request
) -> ClaimVerification:
    c: AppContainer = request.app.state.container
    claim = AtomicClaim(
        claim_id="C1",
        text=payload.claim_text.strip(),
        claim_type=classify_claim(payload.claim_text),
        source_span=payload.claim_text.strip(),
        extraction_method="user_supplied",
    )
    evidence = retrieve_evidence_for_claim(
        claim.text,
        store=c.store,
        doc_ids=payload.doc_ids,
        context_text=payload.context_text,
        conversation_history=payload.conversation_history,
    )
    return evaluate_claim(claim, evidence)


@router.post("/verify", response_model=VerificationReport)
async def api_verify(payload: VerifyRequest, request: Request) -> VerificationReport:
    c: AppContainer = request.app.state.container
    try:
        return await c.pipeline.verify(payload)
    except PrivacyPolicyError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
