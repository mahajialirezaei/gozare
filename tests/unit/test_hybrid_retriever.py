"""TDD unit tests for HybridRetriever, reranker, normalization, and metadata filtering."""

from __future__ import annotations

import pytest

from core.text_utils import normalize_text
from documents.models import Document, DocumentChunk
from documents.services.ingestion import DocumentIngestionService
from qa.retrieval.base import BaseEmbeddingProvider, BaseRetriever, RetrievedChunk
from qa.retrieval.hybrid import HybridRetriever
from qa.retrieval.reranker import rerank_chunks


class StubEmbeddingProvider(BaseEmbeddingProvider):
    """Deterministic toy embedding provider favoring chunks containing 'vector'."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] if "vector" in t.lower() else [0.0, 1.0] for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0] if "vector" in text.lower() else [0.0, 1.0]


@pytest.mark.unit
@pytest.mark.django_db
def test_hybrid_retriever_normalizes_persian_and_ranks_relevant_chunks() -> None:
    ingestion = DocumentIngestionService()

    doc_fa = Document.objects.create(
        title="راهنمای معماری گزاره",
        source_type=Document.SourceType.TEXT,
        full_text=(
            "سامانه گزاره در سال ۱۴۰۵ برای پرسش و پاسخ مستند بر پایه جنگو و لنگ‌چین طراحی شد.\n\n"
            "بازیابی ترکیبی از الگوریتم‌های BM25 و TF-IDF استفاده می‌کند."
        ),
        language="fa",
        metadata={"department": "nlp"},
    )
    ingestion.ingest(doc_fa)

    doc_en = Document.objects.create(
        title="Docker Operations",
        source_type=Document.SourceType.TEXT,
        full_text="Docker Compose boots PostgreSQL 16 and Gunicorn in a single command.",
        language="en",
        metadata={"department": "devops"},
    )
    ingestion.ingest(doc_en)

    # Pending/failed document must never be retrieved
    pending_doc = Document.objects.create(
        title="Draft Pending",
        source_type=Document.SourceType.TEXT,
        full_text="گزاره جنگو ۱۴٠۵ محرمانه",
        language="fa",
        ingestion_status=Document.IngestionStatus.PENDING,
    )
    DocumentChunk.objects.create(
        document=pending_doc,
        chunk_index=0,
        content=pending_doc.full_text,
        normalized_content=normalize_text(pending_doc.full_text),
        char_start=0,
        char_end=len(pending_doc.full_text),
        token_estimate=4,
    )

    retriever = HybridRetriever()
    assert isinstance(retriever, BaseRetriever)

    # Query using Arabic variants (ك, ي) and Arabic-Indic digits (١٤٠٥)
    results = retriever.retrieve("سامانه گزاره سال ١٤٠٥ جنگو", top_k=3)
    assert results
    assert all(isinstance(item, RetrievedChunk) for item in results)
    assert results[0].document_id == str(doc_fa.id)
    assert all(item.document_id != str(pending_doc.id) for item in results)
    assert "bm25" in results[0].score_breakdown
    assert "tfidf" in results[0].score_breakdown

    # Metadata & language filtering
    filtered = retriever.retrieve(
        "Docker PostgreSQL",
        top_k=5,
        filters={"language": "en", "metadata": {"department": "devops"}},
    )
    assert len(filtered) == 1
    assert filtered[0].document_id == str(doc_en.id)

    # Document ID filter matching another language excludes doc_en
    empty_filtered = retriever.retrieve(
        "Docker PostgreSQL",
        top_k=5,
        filters={"document_ids": [str(doc_fa.id)]},
    )
    assert empty_filtered == []


@pytest.mark.unit
@pytest.mark.django_db
def test_hybrid_retriever_supports_optional_embedding_provider() -> None:
    ingestion = DocumentIngestionService()
    doc_a = Document.objects.create(
        title="Vector Doc",
        source_type=Document.SourceType.TEXT,
        full_text="Dense vector embeddings complement lexical search.",
        language="en",
    )
    doc_b = Document.objects.create(
        title="Plain Lexical Doc",
        source_type=Document.SourceType.TEXT,
        full_text="Lexical search uses term frequency statistics.",
        language="en",
    )
    ingestion.ingest(doc_a)
    ingestion.ingest(doc_b)

    retriever = HybridRetriever(embedding_provider=StubEmbeddingProvider())
    results = retriever.retrieve("vector search", top_k=2)
    assert results
    assert results[0].document_id == str(doc_a.id)
    assert results[0].score_breakdown["embedding"] > 0.0


@pytest.mark.unit
def test_reranker_applies_diversity_penalty_and_threshold() -> None:
    candidates = [
        RetrievedChunk(
            chunk_id="c1",
            document_id="doc-1",
            document_title="Doc 1",
            chunk_index=0,
            content="Alpha beta gamma",
            score=0.90,
            score_breakdown={"bm25": 0.9, "tfidf": 0.9, "embedding": 0.0},
        ),
        RetrievedChunk(
            chunk_id="c2",
            document_id="doc-1",
            document_title="Doc 1",
            chunk_index=1,
            content="Alpha delta",
            score=0.85,
            score_breakdown={"bm25": 0.85, "tfidf": 0.8, "embedding": 0.0},
        ),
        RetrievedChunk(
            chunk_id="c3",
            document_id="doc-2",
            document_title="Doc 2",
            chunk_index=0,
            content="Alpha epsilon",
            score=0.80,
            score_breakdown={"bm25": 0.8, "tfidf": 0.8, "embedding": 0.0},
        ),
    ]

    reranked = rerank_chunks(
        candidates,
        query="alpha",
        top_k=3,
        diversity_penalty=0.20,
        exact_match_boost=0.0,
        min_score_threshold=0.05,
    )
    assert [c.chunk_id for c in reranked] == ["c1", "c3", "c2"]
    assert reranked[2].score < reranked[1].score
