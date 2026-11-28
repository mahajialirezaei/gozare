"""Base contracts for pluggable retrievers and embedding providers."""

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


class BaseEmbeddingProvider(ABC):
    """Abstract dense-embedding provider registered via ServiceRegistry."""

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Compute embedding vectors for a batch of document passages."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Compute an embedding vector for a single search query."""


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
