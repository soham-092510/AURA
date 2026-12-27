"""Evidence retrieval orchestrator combining documents, context, and conversation history."""

from __future__ import annotations

from aura_core.knowledge.retrieval import (
    rank_passages,
    retrieve_from_chunks,
    retrieve_from_inline_context,
)
from aura_core.memory.store import AuraStore
from aura_core.schemas.evidence import EvidenceItem, SourceType
from aura_core.schemas.reports import ChatMessage


def retrieve_evidence_for_claim(
    claim_text: str,
    *,
    store: AuraStore | None = None,
    doc_ids: list[str] | None = None,
    context_text: str | None = None,
    conversation_history: list[ChatMessage] | None = None,
    top_k_per_source: int = 3,
) -> list[EvidenceItem]:
    """Retrieve grounded evidence passages without inventing anything."""
    evidence: list[EvidenceItem] = []

    if context_text and context_text.strip():
        evidence.extend(
            retrieve_from_inline_context(
                claim_text,
                context_text,
                top_k=top_k_per_source,
            )
        )

    if store is not None:
        chunks = store.get_chunks(doc_ids=doc_ids)
        if chunks:
            evidence.extend(
                retrieve_from_chunks(
                    claim_text,
                    chunks,
                    top_k=top_k_per_source,
                )
            )

    if conversation_history:
        candidates = [
            {"text": msg.content, "turn": idx + 1, "role": msg.role}
            for idx, msg in enumerate(conversation_history)
            if msg.content.strip()
        ]
        ranked = rank_passages(claim_text, candidates, top_k=top_k_per_source, min_score=0.20)
        for idx, (cand, score) in enumerate(ranked, start=1):
            turn = cand["turn"]
            role = cand["role"]
            evidence.append(
                EvidenceItem(
                    evidence_id=f"ev_hist_{idx}_{turn}",
                    source_id="conversation_history",
                    source_type=SourceType.CONVERSATION_HISTORY,
                    source_name=f"Conversation history ({role})",
                    passage=str(cand["text"]),
                    location=f"turn {turn}",
                    relevance_score=score,
                    reliability_note="Earlier statement in the supplied conversation history.",
                )
            )

    evidence.sort(key=lambda e: e.relevance_score, reverse=True)
    return evidence
