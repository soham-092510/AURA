"""Deterministic evidence-grounded response reviser.

Preserves supported claims, corrects contradicted ones when evidence provides a correction,
explicitly qualifies uncertain claims, and never introduces ungrounded facts.
"""

from __future__ import annotations

from aura_core.schemas.claims import ClaimVerification, VerificationStatus


def revise_response(verifications: list[ClaimVerification]) -> tuple[str, list[str]]:
    """Build a revised response and transparent revision notes."""
    if not verifications:
        return "", ["No verifiable claims were extracted from the input text."]

    lines: list[str] = []
    notes: list[str] = []

    for v in verifications:
        cid = v.claim.claim_id
        if v.status == VerificationStatus.SUPPORTED:
            lines.append(v.claim.text)
        elif v.status in (VerificationStatus.CONTRADICTED, VerificationStatus.CONTEXT_CONFLICT):
            label = "Context conflict" if v.status == VerificationStatus.CONTEXT_CONFLICT else "Correction"
            if v.suggested_correction:
                lines.append(f"[{label} — {cid}] {v.suggested_correction}")
                notes.append(f"{cid}: Replaced contradicted claim using {v.method}.")
            else:
                lines.append(f"[Disputed — {cid}] {v.claim.text} ({v.rationale})")
                notes.append(f"{cid}: Flagged contradicted claim without inventing a replacement.")
        elif v.status == VerificationStatus.INSUFFICIENT_EVIDENCE:
            lines.append(f"[Unverified — {cid}] {v.claim.text}")
            notes.append(f"{cid}: Kept with explicit uncertainty marker (insufficient evidence).")
        elif v.status == VerificationStatus.UNVERIFIABLE:
            lines.append(f"[Unverifiable — {cid}] {v.claim.text}")
            notes.append(f"{cid}: Marked as unverifiable.")
        else:
            lines.append(v.claim.text)

    return "\n".join(lines), notes
