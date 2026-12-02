"""Unit tests for idempotent ingestion, checkpointed backfill, and benchmark CLI."""

from __future__ import annotations

import json
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from documents.models import Document, DocumentChunk
from documents.services.backfill import EmbeddingBackfillService
from documents.services.ingestion import DocumentIngestionService
from qa.retrieval.base import BaseEmbeddingProvider


class _DummyEmbeddingProvider(BaseEmbeddingProvider):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(t) % 10), 1.0, 0.5] for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text) % 10), 1.0, 0.5]


@pytest.mark.django_db
@pytest.mark.unit
def test_idempotent_ingestion_skips_unchanged_document() -> None:
    doc = Document.objects.create(
        title="Idempotent Doc",
        source_type=Document.SourceType.TEXT,
        full_text="Gozare uses pgvector HNSW and Reciprocal Rank Fusion.",
        language="en",
    )
    service = DocumentIngestionService()
    first = service.ingest(doc)
    first_chunk_ids = list(first.chunks.values_list("id", flat=True))
    assert len(first_chunk_ids) == 1
    assert first.chunks.first().content_hash

    second = service.ingest(first)
    second_chunk_ids = list(second.chunks.values_list("id", flat=True))
    assert second_chunk_ids == first_chunk_ids


@pytest.mark.django_db
@pytest.mark.unit
def test_checkpointed_backfill_resumes_cleanly(tmp_path: Path) -> None:
    doc = Document.objects.create(
        title="Backfill Doc",
        source_type=Document.SourceType.TEXT,
        full_text="Paragraph one.\n\nParagraph two.\n\nParagraph three.",
        language="en",
    )
    DocumentIngestionService().ingest(doc)
    # Create 3 distinct chunks manually if splitter merged them
    if doc.chunks.count() < 2:
        DocumentChunk.objects.create(
            document=doc,
            chunk_index=1,
            content="Second chunk for backfill.",
            normalized_content="second chunk for backfill",
            language="en",
            ingestion_status=Document.IngestionStatus.READY,
        )

    ckpt = tmp_path / "ckpt.json"
    svc = EmbeddingBackfillService(_DummyEmbeddingProvider(), batch_size=1, embedding_version="v2")
    part1 = svc.run(checkpoint_path=ckpt, max_batches=1)
    assert part1.processed == 1
    assert ckpt.is_file()

    part2 = svc.run(checkpoint_path=ckpt)
    assert part2.processed >= 1
    assert (
        DocumentChunk.objects.filter(document=doc, embedding_version="v2").count()
        == doc.chunks.count()
    )


@pytest.mark.django_db
@pytest.mark.unit
def test_benchmark_retrieval_command_outputs_latency_json() -> None:
    out = StringIO()
    call_command(
        "benchmark_retrieval",
        "--num-chunks",
        "25",
        "--queries",
        "5",
        "--synthetic",
        stdout=out,
    )
    payload = json.loads(out.getvalue().strip())
    assert payload["chunks_targeted"] == 25
    assert payload["queries"] == 5
    assert "p50_ms" in payload and "p95_ms" in payload
    assert Document.objects.filter(title="__synthetic_benchmark_corpus__").count() == 0
