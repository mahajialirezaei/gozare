"""Atomic document ingestion pipeline: parse -> preserve full_text -> chunk -> index."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from django.db import transaction
from django.utils.translation import gettext as _

from core.registry import ServiceNotFoundError, build_registry_from_settings
from core.text_utils import detect_language
from documents.models import Document, DocumentChunk
from documents.parsers.base import DocumentParsingError
from documents.services.chunking import ChunkingService

logger = logging.getLogger(__name__)


def compute_checksum(text: str) -> str:
    """Return SHA-256 hex digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class DocumentIngestionService:
    """Coordinate document parsing, full-text preservation, and atomic chunk indexing."""

    def __init__(self, chunking_service: ChunkingService | None = None) -> None:
        self.chunking_service = chunking_service or ChunkingService()

    def _resolve_parser_key(self, document: Document) -> str:
        if document.source_file and document.source_file.name:
            suffix = Path(document.source_file.name).suffix.lower().lstrip(".")
            if suffix:
                return suffix
        if document.source_type == Document.SourceType.DOCX:
            return "docx"
        return "txt"

    def _should_parse_file(self, document: Document, parse_file: bool | None) -> bool:
        if parse_file is not None:
            return parse_file and bool(document.source_file)
        if not document.source_file:
            return False
        if not document.full_text.strip():
            return True
        if document.source_type == Document.SourceType.DOCX:
            return compute_checksum(document.full_text) == document.checksum
        return False

    def ingest(self, document: Document, *, parse_file: bool | None = None) -> Document:
        """Parse (when applicable), split, and atomically store DocumentChunk rows."""
        document.ingestion_status = Document.IngestionStatus.PROCESSING
        document.ingestion_error = ""
        document.save(update_fields=["ingestion_status", "ingestion_error", "updated_at"])

        try:
            if self._should_parse_file(document, parse_file):
                parser_key = self._resolve_parser_key(document)
                parser_registry = build_registry_from_settings("parsers")
                parser = parser_registry.get(parser_key)
                with document.source_file.open("rb") as fh:
                    parsed = parser.parse(
                        fh,
                        filename=Path(document.source_file.name).name,
                    )
                document.full_text = parsed.full_text
                existing_meta = dict(document.metadata or {})
                document.metadata = {**parsed.metadata, **existing_meta}

            if not document.full_text or not document.full_text.strip():
                raise DocumentParsingError(_("Document has no text content to index."))

            if document.language == Document.Language.AUTO:
                document.language = detect_language(document.full_text)

            checksum = compute_checksum(document.full_text)
            text_chunks = self.chunking_service.split_text(document.full_text)
            if not text_chunks:
                raise DocumentParsingError(_("Document text produced zero indexable chunks."))

            base_chunk_meta = dict(document.metadata or {})
            base_chunk_meta.update(
                {
                    "source_title": document.title,
                    "language": document.language,
                }
            )

            with transaction.atomic():
                document.chunks.all().delete()
                chunk_objects = [
                    DocumentChunk(
                        document=document,
                        chunk_index=item.chunk_index,
                        content=item.content,
                        normalized_content=item.normalized_content,
                        char_start=item.char_start,
                        char_end=item.char_end,
                        token_estimate=item.token_estimate,
                        metadata=dict(base_chunk_meta),
                    )
                    for item in text_chunks
                ]
                DocumentChunk.objects.bulk_create(chunk_objects)

                document.checksum = checksum
                document.chunk_count = len(chunk_objects)
                document.ingestion_status = Document.IngestionStatus.READY
                document.ingestion_error = ""
                document.save(
                    update_fields=[
                        "full_text",
                        "language",
                        "metadata",
                        "checksum",
                        "chunk_count",
                        "ingestion_status",
                        "ingestion_error",
                        "updated_at",
                    ]
                )

        except (DocumentParsingError, ServiceNotFoundError, OSError) as exc:
            logger.warning("Document ingestion failed for %s: %s", document.id, exc)
            with transaction.atomic():
                document.chunks.all().delete()
                document.chunk_count = 0
                document.ingestion_status = Document.IngestionStatus.FAILED
                document.ingestion_error = str(exc)
                document.save(
                    update_fields=[
                        "chunk_count",
                        "ingestion_status",
                        "ingestion_error",
                        "updated_at",
                    ]
                )

        return document
