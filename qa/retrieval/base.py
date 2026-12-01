"""Base contracts for pluggable retrievers, embedding providers, and rerankers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RetrievedChunk:
    """Scored and ranked passage returned by a retriever."""

    chunk_id: str
    document_id: str
    document_title: str
    chunk_index: int
    content: str
    score: float
    score_breakdown: dict[str, float]


@dataclass(frozen=True)
class RetrievalTelemetry:
    """Non-sensitive per-stage latency and index telemetry for a retrieval call."""

    filter_ms: float = 0.0
    sparse_ms: float = 0.0
    dense_ms: float = 0.0
    fusion_ms: float = 0.0
    rerank_ms: float = 0.0
    candidate_count: int = 0
    index_hit: str = "sqlite_hybrid"
    rerank_fallback: bool = False
    reranker_name: str = "heuristic"

    def to_dict(self) -> dict[str, Any]:
        return {
            "filter_ms": round(self.filter_ms, 2),
            "sparse_ms": round(self.sparse_ms, 2),
            "dense_ms": round(self.dense_ms, 2),
            "fusion_ms": round(self.fusion_ms, 2),
            "rerank_ms": round(self.rerank_ms, 2),
            "candidate_count": self.candidate_count,
            "index_hit": self.index_hit,
            "rerank_fallback": self.rerank_fallback,
            "reranker_name": self.reranker_name,
        }


class BaseEmbeddingProvider(ABC):
    """Abstract dense-embedding provider registered via ServiceRegistry."""

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Compute embedding vectors for a batch of document passages."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Compute an embedding vector for a single search query."""


class BaseReranker(ABC):
    """Abstract second-stage reranker registered via ServiceRegistry."""

    reranker_name: str = "base"
    last_fallback: bool = False

    @abstractmethod
    def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunk],
        *,
        top_k: int,
    ) -> list[RetrievedChunk]:
        """Rescore and diversify candidate chunks within the configured latency budget."""


class BaseRetriever(ABC):
    """Abstract passage retriever registered via ServiceRegistry."""

    retriever_name: str = "base"

    @abstractmethod
    def retrieve(
        self,
        query: str,
        *,
        top_k: int,
        filters: dict[str, Any] | None = None,
        language: str | None = None,
    ) -> list[RetrievedChunk]:
        """Filter, score, and rerank relevant chunks for the query."""
