"""End-to-end AURA v0.1 AI Reliability Pipeline.

Shared by BOTH the FastAPI REST API (Standalone App) and the MCP Companion Server.
"""

from __future__ import annotations

import time
import uuid
from collections import Counter

from aura_core.memory.store import AuraStore
from aura_core.models.gateway import ModelGateway
from aura_core.reliability.claim_extractor import extract_claims
from aura_core.reliability.evidence_retriever import retrieve_evidence_for_claim
from aura_core.reliability.response_reviser import revise_response
from aura_core.reliability.verdict_engine import evaluate_claim
from aura_core.schemas.claims import ClaimVerification, VerificationStatus
from aura_core.schemas.permissions import AuditEntry, PermissionLevel
from aura_core.schemas.reports import VerificationReport, VerifyRequest


def compute_overall_status(counts: dict[VerificationStatus, int]) -> str:
    if counts.get(VerificationStatus.CONTRADICTED, 0) > 0:
        return "ISSUES_FOUND"
    if counts.get(VerificationStatus.CONTEXT_CONFLICT, 0) > 0:
        return "CONTEXT_CONFLICT_FOUND"
    supported = counts.get(VerificationStatus.SUPPORTED, 0)
    insufficient = counts.get(VerificationStatus.INSUFFICIENT_EVIDENCE, 0)
    unverifiable = counts.get(VerificationStatus.UNVERIFIABLE, 0)
    if supported > 0 and insufficient == 0 and unverifiable == 0:
        return "ALL_CHECKABLE_SUPPORTED"
    if supported > 0:
        return "PARTIALLY_SUPPORTED"
    if insufficient > 0 or unverifiable > 0:
        return "INSUFFICIENT_EVIDENCE"
    return "NO_CHECKABLE_CLAIMS"


class ReliabilityPipeline:
    def __init__(self, *, store: AuraStore, gateway: ModelGateway) -> None:
        self.store = store
        self.gateway = gateway

    async def verify(self, request: VerifyRequest) -> VerificationReport:
        start = time.perf_counter()
        claims, extraction_method, model_used, _ext_ms, warnings = await extract_claims(
            request.answer_text,
            gateway=self.gateway,
            use_llm=request.use_llm,
            requested_model=request.model,
            use_cloud=request.use_cloud,
            cloud_consent=request.cloud_consent,
        )

        verifications: list[ClaimVerification] = []
        sources_seen: set[str] = set()

        for claim in claims:
            evidence = retrieve_evidence_for_claim(
                claim.text,
                store=self.store,
                doc_ids=request.doc_ids,
                context_text=request.context_text,
                conversation_history=request.conversation_history,
            )
            verdict = evaluate_claim(claim, evidence)
            verifications.append(verdict)
            for ev in verdict.evidence:
                sources_seen.add(ev.source_name)

        counter = Counter(v.status for v in verifications)
        counts: dict[VerificationStatus, int] = {
            status: counter.get(status, 0) for status in VerificationStatus
        }
        overall_status = compute_overall_status(counts)
        revised_answer, revision_notes = revise_response(verifications)

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        report = VerificationReport(
            report_id=f"rep_{uuid.uuid4().hex[:12]}",
            question=request.question,
            original_answer=request.answer_text,
            revised_answer=revised_answer,
            revision_notes=revision_notes,
            claims=verifications,
            counts=counts,
            overall_status=overall_status,
            extraction_method=extraction_method,
            model_used=model_used,
            provider=self.gateway.local_provider.provider_name if (model_used and not request.use_cloud) else None,
            is_local=not request.use_cloud,
            sources_consulted=sorted(sources_seen),
            latency_ms=latency_ms,
            warnings=warnings,
        )
        self.store.save_report(report)
        self.store.save_audit(
            AuditEntry(
                audit_id=f"aud_{uuid.uuid4().hex[:12]}",
                permission_level=(
                    PermissionLevel.P3_EXTERNAL_CLOUD
                    if request.use_cloud
                    else PermissionLevel.P1_READ_SUPPLIED
                ),
                action="reliability.verify",
                purpose="Verify AI-generated answer claims against grounded evidence",
                affected_system="aura_reliability_engine",
                decision="ALLOWED",
                outcome="SUCCESS",
                details={
                    "report_id": report.report_id,
                    "overall_status": report.overall_status,
                    "claims_count": len(claims),
                    "extraction_method": extraction_method,
                },
            )
        )
        return report
