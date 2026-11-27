"""DRF serializers for Document CRUD, chunk inspection, and DOCX upload validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from core.config_loader import load_rag_config
from documents.models import Document, DocumentChunk


def validate_uploaded_document_file(uploaded_file: Any) -> Any:
    """Validate uploaded document extension and file size against config/rag.json."""
    upload_cfg = load_rag_config()["upload"]
    allowed_extensions = {ext.lower() for ext in upload_cfg["allowed_extensions"]}
    max_size_mb = int(upload_cfg["max_file_size_mb"])
    max_bytes = max_size_mb * 1024 * 1024

    filename = getattr(uploaded_file, "name", "") or ""
    suffix = Path(filename).suffix.lower()
    if suffix not in allowed_extensions:
        raise serializers.ValidationError(
            _("Unsupported file extension '%(ext)s'. Allowed: %(allowed)s.")
            % {"ext": suffix or "none", "allowed": ", ".join(sorted(allowed_extensions))}
        )

    size = getattr(uploaded_file, "size", 0) or 0
    if size <= 0:
        raise serializers.ValidationError(_("Uploaded file is empty."))
    if size > max_bytes:
        raise serializers.ValidationError(
            _("File exceeds maximum allowed size of %(max_mb)s MB.") % {"max_mb": max_size_mb}
        )

    return uploaded_file


class DocumentChunkSerializer(serializers.ModelSerializer):
    """Read-only serializer for ordered document chunks."""

    class Meta:
        model = DocumentChunk
        fields = [
            "id",
            "chunk_index",
            "content",
            "char_start",
            "char_end",
            "token_estimate",
            "metadata",
        ]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    """Summary serializer for document list endpoints."""

    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "source_type",
            "language",
            "metadata",
            "ingestion_status",
            "ingestion_error",
            "chunk_count",
            "checksum",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "source_type",
            "ingestion_status",
            "ingestion_error",
            "chunk_count",
            "checksum",
            "created_at",
            "updated_at",
        ]


class DocumentDetailSerializer(DocumentSerializer):
    """Detailed document serializer including verbatim full_text and chunks."""

    chunks = DocumentChunkSerializer(many=True, read_only=True)

    class Meta(DocumentSerializer.Meta):
        fields = [*DocumentSerializer.Meta.fields, "full_text", "chunks"]


class DocumentWriteSerializer(serializers.ModelSerializer):
    """Serializer validating document creation and updates (JSON or multipart)."""

    source_file = serializers.FileField(required=False, allow_null=True)
    full_text = serializers.CharField(required=False, allow_blank=True)
    metadata = serializers.JSONField(required=False, default=dict)

    class Meta:
        model = Document
        fields = ["title", "source_file", "full_text", "language", "metadata"]

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError(_("Title cannot be blank."))
        return cleaned

    def validate_source_file(self, value: Any) -> Any:
        if value is None:
            return None
        return validate_uploaded_document_file(value)

    def validate_metadata(self, value: Any) -> dict[str, Any]:
        if value in (None, ""):
            return {}
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError as exc:
                raise serializers.ValidationError(_("Metadata must be valid JSON.")) from exc
        if not isinstance(value, dict):
            raise serializers.ValidationError(_("Metadata must be a JSON object."))
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        source_file = attrs.get("source_file")
        full_text = attrs.get("full_text")

        if self.instance is None:
            if not source_file and not (full_text and full_text.strip()):
                raise serializers.ValidationError(
                    _("Provide either non-empty full_text or a valid source_file.")
                )
        elif not self.partial:
            has_existing_file = bool(self.instance.source_file)
            if not source_file and not (full_text and full_text.strip()) and not has_existing_file:
                raise serializers.ValidationError(
                    _("Provide either non-empty full_text or a valid source_file.")
                )
        elif "full_text" in attrs and not (full_text and full_text.strip()) and not source_file:
            raise serializers.ValidationError(_("full_text cannot be blank."))

        if source_file is not None:
            suffix = Path(source_file.name).suffix.lower()
            attrs["source_type"] = (
                Document.SourceType.DOCX if suffix == ".docx" else Document.SourceType.TEXT
            )
        elif "full_text" in attrs and self.instance is None:
            attrs["source_type"] = Document.SourceType.TEXT

        return attrs


class DocumentUploadSerializer(serializers.Serializer):
    """Multipart file upload serializer for POST /api/documents/{id}/upload/."""

    file = serializers.FileField(required=True)

    def validate_file(self, value: Any) -> Any:
        return validate_uploaded_document_file(value)
