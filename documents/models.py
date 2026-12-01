"""ORM models for Document and DocumentChunk."""

from __future__ import annotations

import uuid

from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.utils.translation import gettext_lazy as _
from pgvector.django import VectorField


class Document(models.Model):
    """Source document uploaded via .docx or authored as plain text."""

    class SourceType(models.TextChoices):
        DOCX = "docx", _("DOCX File")
        TEXT = "text", _("Plain Text")

    class Language(models.TextChoices):
        PERSIAN = "fa", _("Persian")
        ENGLISH = "en", _("English")
        AUTO = "auto", _("Auto-detect")

    class IngestionStatus(models.TextChoices):
        PENDING = "pending", _("Pending")
        PROCESSING = "processing", _("Processing")
        READY = "ready", _("Ready")
        FAILED = "failed", _("Failed")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name=_("ID"),
    )
    title = models.CharField(
        max_length=255,
        db_index=True,
        verbose_name=_("Title"),
        help_text=_("Human-readable title identifying this document."),
    )
    source_type = models.CharField(
        max_length=16,
        choices=SourceType.choices,
        default=SourceType.TEXT,
        verbose_name=_("Source type"),
        help_text=_("Origin format of the document (DOCX file or plain text)."),
    )
    source_file = models.FileField(
        upload_to="documents/%Y/%m/",
        blank=True,
        null=True,
        verbose_name=_("Source file"),
        help_text=_("Optional uploaded .docx or .txt file."),
    )
    full_text = models.TextField(
        blank=True,
        verbose_name=_("Full text"),
        help_text=_("Complete extracted or authored document text preserved verbatim."),
    )
    language = models.CharField(
        max_length=8,
        choices=Language.choices,
        default=Language.AUTO,
        db_index=True,
        verbose_name=_("Language"),
        help_text=_("Primary language of the document (fa, en, or auto-detected)."),
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_("Metadata"),
        help_text=_("Structured JSON tags such as category, department, or author."),
    )
    ingestion_status = models.CharField(
        max_length=16,
        choices=IngestionStatus.choices,
        default=IngestionStatus.PENDING,
        db_index=True,
        verbose_name=_("Ingestion status"),
        help_text=_("Current parsing and chunking status."),
    )
    ingestion_error = models.TextField(
        blank=True,
        verbose_name=_("Ingestion error"),
        help_text=_("Diagnostic error message recorded if ingestion failed."),
    )
    chunk_count = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Chunk count"),
        help_text=_("Total number of indexed passages derived from this document."),
    )
    checksum = models.CharField(
        max_length=64,
        blank=True,
        db_index=True,
        verbose_name=_("Checksum"),
        help_text=_("SHA-256 hash of full_text used to track content revisions."),
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name=_("Created at"),
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_("Updated at"),
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["ingestion_status", "language"], name="idx_doc_status_lang"),
        ]
        verbose_name = _("Document")
        verbose_name_plural = _("Documents")

    def __str__(self) -> str:
        return self.title


class DocumentChunk(models.Model):
    """Ordered, searchable text passage sliced from a Document."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name=_("ID"),
    )
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="chunks",
        verbose_name=_("Document"),
    )
    chunk_index = models.PositiveIntegerField(
        verbose_name=_("Chunk index"),
        help_text=_("Zero-based sequential position within the document."),
    )
    content = models.TextField(
        verbose_name=_("Content"),
        help_text=_("Verbatim chunk passage displayed in citations."),
    )
    normalized_content = models.TextField(
        verbose_name=_("Normalized content"),
        help_text=_("Persian/English normalized text used by retrieval scorers."),
    )
    char_start = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Character start"),
        help_text=_("Starting character offset in the parent document full_text."),
    )
    char_end = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Character end"),
        help_text=_("Ending character offset in the parent document full_text."),
    )
    token_estimate = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Token estimate"),
        help_text=_("Approximate bilingual word/token count for this chunk."),
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_("Metadata"),
        help_text=_("Chunk-level metadata inherited from the parent document."),
    )
    embedding = models.JSONField(
        null=True,
        blank=True,
        verbose_name=_("Embedding"),
        help_text=_("Optional cached dense embedding vector (JSON fallback)."),
    )
    embedding_vector = VectorField(
        dimensions=384,
        null=True,
        blank=True,
        verbose_name=_("Embedding vector"),
        help_text=_("Dense pgvector embedding for HNSW approximate nearest-neighbor search."),
    )
    embedding_version = models.CharField(
        max_length=32,
        default="",
        blank=True,
        db_index=True,
        verbose_name=_("Embedding version"),
        help_text=_("Active embedding model version tag for zero-downtime re-embedding."),
    )
    content_hash = models.CharField(
        max_length=64,
        default="",
        blank=True,
        db_index=True,
        verbose_name=_("Content hash"),
        help_text=_("SHA-256 hash of chunk content for idempotent upserts."),
    )
    language = models.CharField(
        max_length=8,
        default="en",
        db_index=True,
        verbose_name=_("Language"),
        help_text=_("Denormalized parent document language for single-table SQL filtering."),
    )
    ingestion_status = models.CharField(
        max_length=16,
        default="ready",
        db_index=True,
        verbose_name=_("Ingestion status"),
        help_text=_("Denormalized parent document ingestion status."),
    )
    search_vector = SearchVectorField(
        null=True,
        blank=True,
        verbose_name=_("Search vector"),
        help_text=_("PostgreSQL tsvector for GIN-indexed sparse full-text retrieval."),
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_("Created at"),
    )

    class Meta:
        ordering = ["document", "chunk_index"]
        indexes = [
            models.Index(fields=["ingestion_status", "language"], name="idx_chunk_status_lang"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "chunk_index"],
                name="uniq_document_chunk_index",
            ),
        ]
        verbose_name = _("Document Chunk")
        verbose_name_plural = _("Document Chunks")

    def __str__(self) -> str:
        return f"{self.document.title} [#{self.chunk_index}]"
