"""TDD integration tests for idempotent seed_sample_data management command."""

from __future__ import annotations

import pytest
from django.core.management import call_command

from documents.models import Document, DocumentChunk


@pytest.mark.integration
@pytest.mark.django_db
def test_seed_sample_data_is_idempotent_and_ingests_bilingual_docx() -> None:
    call_command("seed_sample_data")

    assert Document.objects.count() >= 2
    assert Document.objects.filter(
        language="fa", ingestion_status=Document.IngestionStatus.READY
    ).exists()
    assert Document.objects.filter(
        language="en", ingestion_status=Document.IngestionStatus.READY
    ).exists()
    assert DocumentChunk.objects.count() >= 2

    first_count = Document.objects.count()
    first_chunk_count = DocumentChunk.objects.count()

    # Running twice must not duplicate sample documents
    call_command("seed_sample_data")
    assert Document.objects.count() == first_count
    assert DocumentChunk.objects.count() == first_chunk_count
