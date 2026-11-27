"""Django Admin configuration for Document and inline DocumentChunk management."""

from __future__ import annotations

from typing import Any

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from documents.models import Document, DocumentChunk
from documents.services.ingestion import DocumentIngestionService


class DocumentChunkInline(admin.TabularInline):
    """Read-only inline display of indexed chunks inside DocumentAdmin."""

    model = DocumentChunk
    extra = 0
    can_delete = False
    fields = ("chunk_index", "char_start", "char_end", "token_estimate", "content")
    readonly_fields = fields
    ordering = ("chunk_index",)

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    """Admin interface for creating, uploading, inspecting, and re-indexing documents."""

    list_display = (
        "title",
        "source_type",
        "language",
        "status_badge",
        "chunk_count",
        "updated_at",
    )
    list_filter = ("ingestion_status", "language", "source_type")
    search_fields = ("title", "full_text", "checksum")
    readonly_fields = (
        "id",
        "ingestion_status",
        "ingestion_error",
        "chunk_count",
        "checksum",
        "full_text_preview",
        "created_at",
        "updated_at",
    )
    fieldsets = (
        (
            _("Document Source"),
            {
                "fields": ("id", "title", "source_type", "source_file", "language", "metadata"),
            },
        ),
        (
            _("Content & Preview"),
            {
                "fields": ("full_text", "full_text_preview"),
            },
        ),
        (
            _("Ingestion Telemetry"),
            {
                "fields": (
                    "ingestion_status",
                    "ingestion_error",
                    "chunk_count",
                    "checksum",
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )
    inlines = [DocumentChunkInline]
    actions = ["reindex_selected_documents"]

    @admin.display(description=_("Status"), ordering="ingestion_status")
    def status_badge(self, obj: Document) -> str:
        return format_html(
            '<span class="gz-badge gz-badge--{}">{}</span>',
            obj.ingestion_status,
            obj.get_ingestion_status_display(),
        )

    @admin.display(description=_("Full text preview"))
    def full_text_preview(self, obj: Document) -> str:
        if not obj.full_text:
            return "-"
        preview = obj.full_text[:500]
        if len(obj.full_text) > 500:
            preview = f"{preview}..."
        return preview

    def save_model(
        self,
        request: HttpRequest,
        obj: Document,
        form: Any,
        change: bool,
    ) -> None:
        if obj.source_file and obj.source_file.name:
            lower_name = obj.source_file.name.lower()
            if lower_name.endswith(".docx"):
                obj.source_type = Document.SourceType.DOCX
            elif lower_name.endswith(".txt"):
                obj.source_type = Document.SourceType.TEXT
        super().save_model(request, obj, form, change)

        parse_file: bool | None = None
        changed_fields = set(getattr(form, "changed_data", []))
        if "source_file" in changed_fields and obj.source_file:
            parse_file = True
        elif change and obj.full_text.strip():
            parse_file = False

        ingested = DocumentIngestionService().ingest(obj, parse_file=parse_file)
        if ingested.ingestion_status == Document.IngestionStatus.READY:
            messages.success(
                request,
                _("Document '%(title)s' indexed cleanly (%(count)s chunks).")
                % {"title": ingested.title, "count": ingested.chunk_count},
            )
        else:
            messages.error(
                request,
                _("Document '%(title)s' failed ingestion: %(error)s")
                % {"title": ingested.title, "error": ingested.ingestion_error},
            )

    @admin.action(description=_("Re-index selected documents"))
    def reindex_selected_documents(
        self,
        request: HttpRequest,
        queryset: QuerySet[Document],
    ) -> None:
        service = DocumentIngestionService()
        success_count = 0
        failed_count = 0
        for doc in queryset:
            parse_file = bool(doc.source_file) and not doc.full_text.strip()
            result = service.ingest(doc, parse_file=parse_file)
            if result.ingestion_status == Document.IngestionStatus.READY:
                success_count += 1
            else:
                failed_count += 1

        if success_count:
            messages.success(
                request,
                ngettext(
                    "Re-indexed %(count)d document.",
                    "Re-indexed %(count)d documents.",
                    success_count,
                )
                % {"count": success_count},
            )
        if failed_count:
            messages.warning(
                request,
                ngettext(
                    "%(count)d document failed re-indexing.",
                    "%(count)d documents failed re-indexing.",
                    failed_count,
                )
                % {"count": failed_count},
            )
