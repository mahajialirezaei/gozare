"""Unit tests for BaseReranker, CrossEncoderReranker fallback, and RRF fusion."""

from __future__ import annotations

import time

import pytest

from core.registry import build_registry_from_settings
from qa.retrieval.base import BaseReranker, RetrievedChunk
from qa.retrieval.hybrid import reciprocal_rank_fusion
from qa.retrieval.reranker import CrossEncoderReranker, HeuristicReranker


def _chunk(cid: str, doc_id: str, content: str, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        document_id=doc_id,
        document_title=f"Doc {doc_id}",
        chunk_index=0,
        content=content,
        score=score,
        score_breakdown={"bm25": score},
    )


@pytest.mark.unit
def test_reranker_registry_resolves_builtin_rerankers() -> None:
    registry = build_registry_from_settings("rerankers")
    assert "heuristic" in registry.list_keys()
    assert "cross_encoder" in registry.list_keys()
    assert isinstance(registry.get("heuristic"), BaseReranker)
    assert isinstance(registry.get("cross_encoder"), BaseReranker)


@pytest.mark.unit
def test_reciprocal_rank_fusion_combines_sparse_and_dense_ranks() -> None:
    fused = reciprocal_rank_fusion(
        [
            (["c1", "c2", "c3"], 0.6),
            (["c2", "c4", "c1"], 0.4),
        ],
        rrf_k=60,
    )
    assert set(fused.keys()) == {"c1", "c2", "c3", "c4"}
    assert fused["c1"] > fused["c3"]
    assert fused["c2"] > fused["c4"]


@pytest.mark.unit
def test_cross_encoder_reranker_rescores_and_diversifies() -> None:
    candidates = [
        _chunk("c1", "d1", "irrelevant passage", 0.9),
        _chunk("c2", "d2", "exact answer about pgvector hnsw", 0.4),
    ]

    def fake_scorer(pairs: list[tuple[str, str]]) -> list[float]:
        return [0.1 if "irrelevant" in text else 4.0 for _, text in pairs]

    reranker = CrossEncoderReranker(scorer=fake_scorer, batch_size=1, timeout_ms=1000)
    results = reranker.rerank("pgvector hnsw", candidates, top_k=2)

    assert not reranker.last_fallback
    assert results[0].chunk_id == "c2"
    assert "cross_encoder" in results[0].score_breakdown


@pytest.mark.unit
def test_cross_encoder_reranker_falls_back_on_timeout() -> None:
    candidates = [
        _chunk("c1", "d1", "pgvector hnsw index", 0.5),
        _chunk("c2", "d2", "other passage", 0.4),
    ]

    def slow_scorer(pairs: list[tuple[str, str]]) -> list[float]:
        time.sleep(0.05)
        return [1.0] * len(pairs)

    reranker = CrossEncoderReranker(scorer=slow_scorer, batch_size=1, timeout_ms=5)
    results = reranker.rerank("pgvector", candidates, top_k=2)

    assert reranker.last_fallback is True
    assert len(results) == 2
    assert results[0].chunk_id == "c1"


@pytest.mark.unit
def test_heuristic_reranker_preserves_exact_match_boost() -> None:
    candidates = [
        _chunk("c1", "d1", "گزاره سامانه پرسش و پاسخ است", 0.5),
        _chunk("c2", "d2", "متن عمومی دیگر", 0.55),
    ]
    reranker = HeuristicReranker()
    results = reranker.rerank("سامانه پرسش و پاسخ", candidates, top_k=2)
    assert results[0].chunk_id == "c1"
    assert results[0].score_breakdown.get("exact_match_boost", 0.0) > 0.0
