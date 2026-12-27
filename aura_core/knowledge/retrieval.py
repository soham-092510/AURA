"""Hybrid lexical BM25-inspired retrieval with full source provenance."""

from __future__ import annotations

import math
import re
from collections import Counter

from aura_core.schemas.evidence import DocumentChunk, EvidenceItem, SourceType

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "to", "for", "of", "with", "by", "from", "as",
    "into", "about", "like", "through", "after", "over", "between", "out",
    "against", "during", "without", "before", "under", "around", "among",
    "and", "or", "but", "if", "then", "else", "when", "where", "which",
    "that", "this", "these", "those", "it", "its", "he", "she", "they",
    "we", "you", "i", "their", "our", "your", "his", "her", "has", "have",
    "had", "do", "does", "did", "can", "could", "will", "would", "shall",
    "should", "may", "might", "must", "also", "very", "just", "only", "than",
    "so", "such", "both", "each", "more", "most", "other", "some", "any",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")


def tokenize(text: str, *, remove_stopwords: bool = True) -> list[str]:
    tokens = _TOKEN_RE.findall(text.lower())
    if not remove_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]


def _bigrams(tokens: list[str]) -> set[tuple[str, str]]:
    return set(zip(tokens, tokens[1:], strict=False)) if len(tokens) >= 2 else set()


def rank_passages(
    query: str,
    candidates: list[dict[str, object]],
    *,
    top_k: int = 3,
    min_score: float = 0.18,
) -> list[tuple[dict[str, object], float]]:
    """Score candidate passages using BM25 + bigram overlap + query coverage.

    Each candidate dict must have a 'text' key.
    """
    if not candidates:
        return []
    q_tokens = tokenize(query)
    if not q_tokens:
        return []
    q_set = set(q_tokens)
    q_bigrams = _bigrams(q_tokens)

    doc_tokens_list = [tokenize(str(c["text"])) for c in candidates]
    n_docs = len(doc_tokens_list)
    avgdl = sum(len(dt) for dt in doc_tokens_list) / max(n_docs, 1)

    df: Counter[str] = Counter()
    for dt in doc_tokens_list:
        for term in set(dt):
            df[term] += 1

    k1 = 1.5
    b = 0.75
    raw_scores: list[tuple[dict[str, object], float]] = []

    for cand, d_tokens in zip(candidates, doc_tokens_list, strict=True):
        if not d_tokens:
            continue
        tf = Counter(d_tokens)
        d_len = len(d_tokens)
        bm25 = 0.0
        for term in q_set:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
            denom = freq + k1 * (1.0 - b + b * (d_len / max(avgdl, 1.0)))
            bm25 += idf * ((freq * (k1 + 1.0)) / denom)

        coverage = len(q_set & set(d_tokens)) / max(len(q_set), 1)
        bigram_overlap = (
            len(q_bigrams & _bigrams(d_tokens)) / max(len(q_bigrams), 1)
            if q_bigrams
            else 0.0
        )
        # Normalize BM25 roughly into [0, 1] blended with coverage and bigram precision
        bm25_norm = 1.0 - math.exp(-bm25 / max(len(q_set) * 0.8, 1.0))
        score = round(0.40 * bm25_norm + 0.45 * coverage + 0.15 * bigram_overlap, 4)
        if score >= min_score and coverage >= 0.25:
            raw_scores.append((cand, min(score, 1.0)))

    raw_scores.sort(key=lambda item: item[1], reverse=True)
    return raw_scores[:top_k]


def split_into_passages(text: str, *, max_len: int = 450) -> list[str]:
    """Split user-supplied inline context text into focused passages for provenance."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text.strip()) if p.strip()]
    passages: list[str] = []
    for para in paragraphs:
        if len(para) <= max_len:
            passages.append(para)
        else:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            buf = ""
            for sent in sentences:
                if not buf:
                    buf = sent
                elif len(buf) + 1 + len(sent) <= max_len:
                    buf = f"{buf} {sent}"
                else:
                    passages.append(buf)
                    buf = sent
            if buf:
                passages.append(buf)
    return passages


def retrieve_from_chunks(
    claim_text: str,
    chunks: list[DocumentChunk],
    *,
    top_k: int = 3,
    min_score: float = 0.20,
) -> list[EvidenceItem]:
    candidates: list[dict[str, object]] = [
        {
            "text": c.text,
            "chunk": c,
        }
        for c in chunks
    ]
    ranked = rank_passages(claim_text, candidates, top_k=top_k, min_score=min_score)
    items: list[EvidenceItem] = []
    for idx, (cand, score) in enumerate(ranked, start=1):
        chunk = cand["chunk"]
        assert isinstance(chunk, DocumentChunk)
        loc = f"page {chunk.page_number}, chunk {chunk.chunk_index}" if chunk.page_number else f"chunk {chunk.chunk_index}"
        items.append(
            EvidenceItem(
                evidence_id=f"ev_doc_{idx}_{chunk.chunk_id[-6:]}",
                source_id=chunk.doc_id,
                source_type=SourceType.UPLOADED_DOCUMENT,
                source_name=chunk.filename,
                passage=chunk.text,
                location=loc,
                relevance_score=score,
                reliability_note="Retrieved from user-uploaded document using local lexical BM25 retrieval.",
            )
        )
    return items


def retrieve_from_inline_context(
    claim_text: str,
    context_text: str | None,
    *,
    top_k: int = 3,
    min_score: float = 0.20,
) -> list[EvidenceItem]:
    if not context_text or not context_text.strip():
        return []
    passages = split_into_passages(context_text)
    candidates = [{"text": p, "idx": i + 1} for i, p in enumerate(passages)]
    ranked = rank_passages(claim_text, candidates, top_k=top_k, min_score=min_score)
    items: list[EvidenceItem] = []
    for idx, (cand, score) in enumerate(ranked, start=1):
        p_idx = int(cand["idx"])  # type: ignore[arg-type]
        items.append(
            EvidenceItem(
                evidence_id=f"ev_ctx_{idx}_{p_idx}",
                source_id="user_context",
                source_type=SourceType.USER_CONTEXT,
                source_name="Supplied context",
                passage=str(cand["text"]),
                location=f"passage {p_idx}",
                relevance_score=score,
                reliability_note="Retrieved from context text provided in this verification request.",
            )
        )
    return items
