"""DRF ViewSet for document CRUD and multipart .docx upload/re-indexing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.db.models import Q, QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from documents.models import Document
from documents.serializers import (
    DocumentDetailSerializer,
    DocumentSerializer,
    DocumentUploadSerializer,
    DocumentWriteSerializer,
)
from documents.services.ingestion import DocumentIngestionService


@extend_schema_view(
    list=extend_schema(
        summary="List documents",
        parameters=[
            OpenApiParameter(name="ingestion_status", type=str, required=False),
            OpenApiParameter(name="language", type=str, required=False),
            OpenApiParameter(name="search", type=str, required=False),
        ],
        responses={200: DocumentSerializer(many=True)},
    ),
    retrieve=extend_schema(
        summary="Retrieve document details and indexed chunks",
        responses={200: DocumentDetailSerializer},
    ),
    create=extend_schema(
        summary="Create document from text or multipart .docx upload",
        request=DocumentWriteSerializer,
        responses={201: DocumentDetailSerializer},
    ),
    update=extend_schema(
        summary="Replace document and re-index chunks",
        request=DocumentWriteSerializer,
        responses={200: DocumentDetailSerializer},
    ),
    partial_update=extend_schema(
        summary="Partially update document and re-index when content changes",
        request=DocumentWriteSerializer,
        responses={200: DocumentDetailSerializer},
    ),
    destroy=extend_schema(
        summary="Delete document and cascade-delete chunks",
        responses={204: None},
    ),
)
class DocumentViewSet(viewsets.ModelViewSet):
    """REST API endpoints for managing and indexing documents."""

    queryset = Document.objects.prefetch_related("chunks").all()
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_serializer_class(self) -> type[serializers.BaseSerializer[Any]]:
        if self.action == "list":
            return DocumentSerializer
        if self.action in {"create", "update", "partial_update"}:
            return DocumentWriteSerializer
        if self.action == "upload":
            return DocumentUploadSerializer
        return DocumentDetailSerializer

    def get_queryset(self) -> QuerySet[Document]:
        qs = super().get_queryset()
        status_filter = self.request.query_params.get("ingestion_status")
        if status_filter:
            qs = qs.filter(ingestion_status=status_filter)

        lang_filter = self.request.query_params.get("language")
        if lang_filter:
            qs = qs.filter(language=lang_filter)

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(full_text__icontains=search))
        return qs

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = serializer.save()

        parse_file = bool(serializer.validated_data.get("source_file"))
        ingested = DocumentIngestionService().ingest(document, parse_file=parse_file)
        if ingested.ingestion_status == Document.IngestionStatus.FAILED:
            error_msg = ingested.ingestion_error
            ingested.delete()
            raise serializers.ValidationError({"source_file": [error_msg]})

        detail = DocumentDetailSerializer(ingested, context=self.get_serializer_context())
        return Response(detail.data, status=status.HTTP_201_CREATED)

    def update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        old_state = (
            instance.title,
            instance.full_text,
            instance.language,
            dict(instance.metadata or {}),
        )
        has_new_file = "source_file" in serializer.validated_data and bool(
            serializer.validated_data.get("source_file")
        )
        document = serializer.save()
        new_state = (
            document.title,
            document.full_text,
            document.language,
            dict(document.metadata or {}),
        )

        if has_new_file:
            DocumentIngestionService().ingest(document, parse_file=True)
        elif new_state != old_state:
            DocumentIngestionService().ingest(document, parse_file=False)

        if document.ingestion_status == Document.IngestionStatus.FAILED:
            raise serializers.ValidationError({"source_file": [document.ingestion_error]})

        detail = DocumentDetailSerializer(document, context=self.get_serializer_context())
        return Response(detail.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Upload or replace the .docx/.txt file for an existing document",
        request=DocumentUploadSerializer,
        responses={200: DocumentDetailSerializer},
    )
    @action(
        detail=True,
        methods=["post"],
        url_path="upload",
        parser_classes=[MultiPartParser, FormParser],
    )
    def upload(self, request: Request, pk: str | None = None) -> Response:
        """Upload a file for an existing document and atomically rebuild its chunks."""
        document = self.get_object()
        serializer = DocumentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["file"]
        suffix = Path(uploaded_file.name).suffix.lower()
        document.source_file = uploaded_file
        document.source_type = (
            Document.SourceType.DOCX if suffix == ".docx" else Document.SourceType.TEXT
        )
        document.save(update_fields=["source_file", "source_type", "updated_at"])

        ingested = DocumentIngestionService().ingest(document, parse_file=True)
        if ingested.ingestion_status == Document.IngestionStatus.FAILED:
            raise serializers.ValidationError({"file": [ingested.ingestion_error]})

        detail = DocumentDetailSerializer(ingested, context=self.get_serializer_context())
        return Response(detail.data, status=status.HTTP_200_OK)
