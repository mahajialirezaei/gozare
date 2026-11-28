"""Score fusion, exact-match boost, and per-document diversity reranker."""

from __future__ import annotations

from dataclasses import replace

from core.text_utils import normalize_text
from qa.retrieval.base import RetrievedChunk


def rerank_chunks(
    candidates: list[RetrievedChunk],
    *,
    query: str,
    top_k: int,
    diversity_penalty: float = 0.15,
    exact_match_boost: float = 0.20,
    min_score_threshold: float = 0.05,
) -> list[RetrievedChunk]:
    """Boost exact normalized matches, filter low scores, and diversify across documents."""
    if not candidates or top_k <= 0:
        return []

    normalized_query = normalize_text(query, preserve_zwnj=False).lower()
    boosted: list[RetrievedChunk] = []

    for item in candidates:
        score = float(item.score)
        if score <= 0.0:
            continue

        boost = 0.0
        if normalized_query and exact_match_boost > 0.0:
            normalized_content = normalize_text(item.content, preserve_zwnj=False).lower()
            if normalized_query in normalized_content:
                boost = exact_match_boost

        final_score = score + boost
        if final_score < min_score_threshold:
            continue

        breakdown = dict(item.score_breakdown)
        if boost > 0.0:
            breakdown["exact_match_boost"] = round(boost, 4)

        boosted.append(
            replace(
                item,
                score=round(final_score, 4),
                score_breakdown=breakdown,
            )
        )

    if not boosted:
        return []

    selected: list[RetrievedChunk] = []
    remaining = list(boosted)
    doc_counts: dict[str, int] = {}

    while remaining and len(selected) < top_k:
        best_idx = 0
        best_effective = float("-inf")
        for idx, cand in enumerate(remaining):
            penalty = doc_counts.get(cand.document_id, 0) * diversity_penalty
            effective = cand.score - penalty
            if effective > best_effective:
                best_effective = effective
                best_idx = idx

        chosen = remaining.pop(best_idx)
        doc_counts[chosen.document_id] = doc_counts.get(chosen.document_id, 0) + 1
        selected.append(replace(chosen, score=round(max(0.0, best_effective), 4)))

    return selected
