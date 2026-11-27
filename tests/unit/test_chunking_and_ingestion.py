"""TDD unit tests for LangChain chunking and atomic DocumentIngestionService."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from core.config_loader import load_rag_config
from documents.models import Document, DocumentChunk
from documents.services.chunking import ChunkingService
from documents.services.ingestion import DocumentIngestionService


@pytest.mark.unit
def test_chunking_service_splits_with_config_bounds_and_offsets() -> None:
    rag_cfg = load_rag_config()
    service = ChunkingService()
    assert service.chunk_size == rag_cfg["chunking"]["chunk_size"]
    assert service.chunk_overlap == rag_cfg["chunking"]["chunk_overlap"]

    para_a = "First bilingual paragraph درباره معماری سامانه گزاره. " * 25
    para_b = "Second paragraph covering hybrid BM25 and TF-IDF retrieval. " * 25
    text = f"{para_a}\n\n{para_b}".strip()

    chunks = service.split_text(text)
    assert len(chunks) >= 2
    for idx, chunk in enumerate(chunks):
        assert chunk.chunk_index == idx
        assert len(chunk.content) <= service.chunk_size + 20
        assert chunk.content
        assert chunk.normalized_content
        assert chunk.char_start >= 0
        assert chunk.char_end >= chunk.char_start
        assert text[chunk.char_start : chunk.char_end] == chunk.content
        assert chunk.token_estimate >= 1


@pytest.mark.unit
def test_chunking_service_returns_empty_list_for_blank_text() -> None:
    service = ChunkingService()
    assert service.split_text("   \n\t ") == []


@pytest.mark.unit
@pytest.mark.django_db
def test_ingestion_service_docx_creates_chunks_preserves_full_text_and_reindexes(
    make_docx_bytes: Callable[..., bytes],
) -> None:
    payload = make_docx_bytes(
        paragraphs=[
            "پاراگراف اول: سامانه گزاره اسناد را با دقت ذخیره می‌کند.",
            "Second paragraph: Gozare chunks documents atomically with LangChain.",
        ]
    )
    uploaded = SimpleUploadedFile(
        "guide.docx",
        payload,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    doc = Document.objects.create(
        title="Gozare Guide",
        source_type="docx",
        source_file=uploaded,
        language="auto",
        metadata={"department": "engineering"},
    )

    service = DocumentIngestionService()
    result = service.ingest(doc)

    result.refresh_from_db()
    assert result.ingestion_status == Document.IngestionStatus.READY
    assert result.ingestion_error == ""
    assert "پاراگراف اول: سامانه گزاره اسناد را با دقت ذخیره می‌کند." in result.full_text
    assert "Gozare chunks documents atomically with LangChain." in result.full_text
    assert result.checksum
    assert result.chunk_count == DocumentChunk.objects.filter(document=result).count()
    assert result.chunk_count >= 1
    assert result.language in {"fa", "en"}

    first_chunk = result.chunks.order_by("chunk_index").first()
    assert first_chunk is not None
    assert first_chunk.metadata["department"] == "engineering"
    assert first_chunk.metadata["source_title"] == "Gozare Guide"

    # Editing full_text and re-ingesting refreshes checksum and replaces chunks atomically
    old_checksum = result.checksum
    result.full_text = "Updated concise English text for atomic re-indexing."
    result.source_type = Document.SourceType.TEXT
    result.source_file = None
    result.save()

    reindexed = service.ingest(result)
    reindexed.refresh_from_db()
    assert reindexed.ingestion_status == Document.IngestionStatus.READY
    assert reindexed.checksum != old_checksum
    assert reindexed.chunk_count == 1
    assert reindexed.chunks.get().content == "Updated concise English text for atomic re-indexing."


@pytest.mark.unit
@pytest.mark.django_db
def test_ingestion_service_marks_failed_and_clears_stale_chunks_on_corrupt_file() -> None:
    doc = Document.objects.create(
        title="Initial Valid",
        source_type=Document.SourceType.TEXT,
        full_text="Valid initial text before bad upload.",
        language="en",
    )
    service = DocumentIngestionService()
    service.ingest(doc)
    assert doc.chunks.count() == 1

    bad_file = SimpleUploadedFile(
        "corrupt.docx",
        b"corrupted-docx-bytes",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    doc.source_type = Document.SourceType.DOCX
    doc.source_file = bad_file
    doc.save()

    failed_doc = service.ingest(doc)
    failed_doc.refresh_from_db()
    assert failed_doc.ingestion_status == Document.IngestionStatus.FAILED
    assert failed_doc.ingestion_error
    assert failed_doc.chunk_count == 0
    assert failed_doc.chunks.count() == 0
