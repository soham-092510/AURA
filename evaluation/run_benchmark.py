"""Honest, runnable evaluation benchmark for AURA's Reliability Engine.

Computes REAL measured metrics on evaluation/datasets/reliability_seed.jsonl
(40 manually curated seed cases out of the long-term 500-example target).
Zero fabricated numbers.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

from aura_core.reliability.claim_classifier import classify_claim
from aura_core.reliability.evidence_retriever import retrieve_evidence_for_claim
from aura_core.reliability.verdict_engine import evaluate_claim
from aura_core.schemas.claims import AtomicClaim, VerificationStatus
from aura_core.schemas.reports import ChatMessage

SEED_DATASET_PATH = Path(__file__).parent / "datasets" / "reliability_seed.jsonl"


def run_seed_benchmark(dataset_path: Path | None = None) -> dict[str, Any]:
    path = dataset_path or SEED_DATASET_PATH
    if not path.exists():
        raise FileNotFoundError(f"Benchmark dataset not found: {path}")

    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    start = time.perf_counter()
    results: list[dict[str, Any]] = []
    exact_matches = 0
    per_category: dict[str, dict[str, int]] = {}

    # Binary error-detection metrics: positive = CONTRADICTED or CONTEXT_CONFLICT
    tp = fp = tn = fn = 0

    for row in rows:
        expected = str(row["expected"])
        claim = AtomicClaim(
            claim_id=str(row["id"]),
            text=str(row["claim"]),
            claim_type=classify_claim(str(row["claim"])),
            extraction_method="benchmark_seed",
        )
        history = [ChatMessage(role=m["role"], content=m["content"]) for m in row.get("history", [])]
        evidence = retrieve_evidence_for_claim(
            claim.text,
            context_text=row.get("context"),
            conversation_history=history,
        )
        verdict = evaluate_claim(claim, evidence)
        predicted = verdict.status.value
        matched = predicted == expected
        if matched:
            exact_matches += 1

        cat = str(row.get("category", "unknown"))
        bucket = per_category.setdefault(cat, {"total": 0, "correct": 0})
        bucket["total"] += 1
        if matched:
            bucket["correct"] += 1

        exp_pos = expected in (VerificationStatus.CONTRADICTED.value, VerificationStatus.CONTEXT_CONFLICT.value)
        pred_pos = predicted in (VerificationStatus.CONTRADICTED.value, VerificationStatus.CONTEXT_CONFLICT.value)
        if exp_pos and pred_pos:
            tp += 1
        elif not exp_pos and pred_pos:
            fp += 1
        elif not exp_pos and not pred_pos:
            tn += 1
        else:
            fn += 1

        results.append(
            {
                "id": row["id"],
                "category": cat,
                "expected": expected,
                "predicted": predicted,
                "matched": matched,
                "method": verdict.method,
            }
        )

    total = len(rows)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    expected_dist = Counter(r["expected"] for r in results)
    return {
        "dataset_name": "reliability_seed.jsonl",
        "dataset_progress": f"{total} / 500 target examples",
        "total_cases": total,
        "exact_matches": exact_matches,
        "exact_match_accuracy": round(exact_matches / max(total, 1), 4),
        "conflict_detection": {
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "false_positive_rate": round(fpr, 4),
            "false_negative_rate": round(fnr, 4),
        },
        "expected_distribution": dict(expected_dist),
        "per_category": per_category,
        "latency_ms": elapsed_ms,
        "failures": [r for r in results if not r["matched"]],
        "disclaimer": (
            "Seed benchmark only (40 handcrafted deterministic/lexical cases). "
            "Performance on real-world open-ended hallucinations, subtle paraphrases, and OCR PDFs will be lower "
            "and must be evaluated separately once the 500-example dataset is complete."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_seed_benchmark(), indent=2))
