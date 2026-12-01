"""Second-stage rerankers: heuristic fallback and cross-encoder reranking."""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from dataclasses import replace

from core.config_loader import load_rag_config
from core.text_utils import normalize_text
from qa.retrieval.base import BaseReranker, RetrievedChunk

logger = logging.getLogger(__name__)


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-min(x, 60.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -60.0))
    return z / (1.0 + z)


def _apply_diversity(
    boosted: list[RetrievedChunk],
    *,
    top_k: int,
    diversity_penalty: float,
) -> list[RetrievedChunk]:
    if not boosted or top_k <= 0:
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

    return _apply_diversity(boosted, top_k=top_k, diversity_penalty=diversity_penalty)


class HeuristicReranker(BaseReranker):
    """Zero-dependency bilingual exact-match boost + per-document diversity reranker."""

    reranker_name = "heuristic"

    def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunk],
        *,
        top_k: int,
    ) -> list[RetrievedChunk]:
        self.last_fallback = False
        cfg = load_rag_config()["retrieval"]
        return rerank_chunks(
            candidates,
            query=query,
            top_k=top_k,
            diversity_penalty=float(cfg.get("diversity_penalty", 0.15)),
            exact_match_boost=float(cfg.get("exact_match_boost", 0.20)),
            min_score_threshold=float(cfg.get("min_score_threshold", 0.05)),
        )


class CrossEncoderReranker(BaseReranker):
    """Second-stage cross-encoder reranker with batching, latency budget, and fallback."""

    reranker_name = "cross_encoder"

    def __init__(
        self,
        scorer: Callable[[list[tuple[str, str]]], list[float]] | None = None,
        *,
        model_name: str | None = None,
        batch_size: int | None = None,
        timeout_ms: int | None = None,
    ) -> None:
        self._scorer = scorer
        self._model_name = model_name
        self._batch_size = batch_size
        self._timeout_ms = timeout_ms
        self._fallback = HeuristicReranker()
        self._loaded_model: object | None = None

    def _resolve_scorer(self) -> Callable[[list[tuple[str, str]]], list[float]] | None:
        if self._scorer is not None:
            return self._scorer
        if self._loaded_model is not None:
            return getattr(self._loaded_model, "predict", None)
        try:
            from sentence_transformers import CrossEncoder  # type: ignore[import-not-found]

            model_id = self._model_name or "BAAI/bge-reranker-v2-m3"
            self._loaded_model = CrossEncoder(model_id)
            return self._loaded_model.predict
        except Exception:
            return None

    def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunk],
        *,
        top_k: int,
    ) -> list[RetrievedChunk]:
        self.last_fallback = False
        if not candidates or top_k <= 0:
            return []

        cfg = load_rag_config()["retrieval"]
        rerank_top_n = int(cfg.get("rerank_top_n", 30))
        batch_size = self._batch_size or int(cfg.get("rerank_batch_size", 16))
        timeout_ms = self._timeout_ms or int(cfg.get("rerank_timeout_ms", 250))
        diversity_penalty = float(cfg.get("diversity_penalty", 0.15))

        scorer = self._resolve_scorer()
        if scorer is None:
            self.last_fallback = True
            return self._fallback.rerank(query, candidates, top_k=top_k)

        pool = list(candidates[:rerank_top_n])
        pairs = [(query, cand.content) for cand in pool]
        raw_scores: list[float] = []
        start_ns = time.perf_counter_ns()

        try:
            for offset in range(0, len(pairs), max(1, batch_size)):
                elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
                if elapsed_ms > timeout_ms:
                    raise TimeoutError(
                        f"CrossEncoderReranker exceeded budget "
                        f"({elapsed_ms:.1f}ms > {timeout_ms}ms)"
                    )
                batch = pairs[offset : offset + max(1, batch_size)]
                batch_scores = scorer(batch)
                raw_scores.extend(float(s) for s in batch_scores)

            elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
            if elapsed_ms > timeout_ms or len(raw_scores) != len(pool):
                raise TimeoutError(
                    f"CrossEncoderReranker exceeded budget ({elapsed_ms:.1f}ms > {timeout_ms}ms)"
                )
        except Exception as exc:
            logger.warning("CrossEncoderReranker falling back to heuristic: %s", exc)
            self.last_fallback = True
            return self._fallback.rerank(query, candidates, top_k=top_k)

        rescored: list[RetrievedChunk] = []
        for cand, raw in zip(pool, raw_scores, strict=True):
            ce_prob = _sigmoid(raw)
            breakdown = dict(cand.score_breakdown)
            breakdown["cross_encoder"] = round(ce_prob, 4)
            rescored.append(
                replace(
                    cand,
                    score=round(ce_prob, 4),
                    score_breakdown=breakdown,
                )
            )

        rescored.sort(key=lambda item: item.score, reverse=True)
        return _apply_diversity(rescored, top_k=top_k, diversity_penalty=diversity_penalty)
