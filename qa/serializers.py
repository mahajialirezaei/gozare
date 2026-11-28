"""DRF serializers for QA endpoints: AskRequest, AskResponse, Question, Answer, QueryLog."""

from __future__ import annotations

import uuid
from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from qa.models import Answer, QueryLog, Question


class AskRequestSerializer(serializers.Serializer):
    """Validate a POST /api/ask/ submission."""

    question = serializers.CharField(
        max_length=2000,
        trim_whitespace=True,
        help_text="Natural-language question (Persian or English, max 2 000 characters).",
    )
    language = serializers.ChoiceField(
        choices=["fa", "en", "auto"],
        default="auto",
        help_text="Requested response language (fa, en, auto).",
    )
    top_k = serializers.IntegerField(
        default=5,
        min_value=1,
        max_value=20,
        help_text="Number of retrieved passages (1–20).",
    )
    filters = serializers.DictField(
        required=False,
        default=dict,
        allow_empty=True,
        help_text="Optional retrieval filters (document_ids, language, metadata).",
    )

    def validate_question(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError(_("Question must not be blank."))
        return value

    def validate_filters(self, value: dict[str, Any]) -> dict[str, Any]:
        doc_ids = value.get("document_ids")
        if doc_ids is not None:
            if not isinstance(doc_ids, list):
                raise serializers.ValidationError(
                    {"document_ids": _("Must be a list of UUID strings.")}
                )
            for raw in doc_ids:
                try:
                    uuid.UUID(str(raw))
                except (ValueError, AttributeError) as exc:
                    raise serializers.ValidationError(
                        {"document_ids": _("Invalid UUID: %(value)s") % {"value": raw}}
                    ) from exc
        return value


class CitationSerializer(serializers.Serializer):
    """Single document/chunk citation within an answer."""

    document_id = serializers.CharField()
    document_title = serializers.CharField()
    chunk_id = serializers.CharField()
    chunk_index = serializers.IntegerField()
    excerpt = serializers.CharField()
    score = serializers.FloatField()


class AskResponseSerializer(serializers.Serializer):
    """Shape of a successful POST /api/ask/ 201 response."""

    question_id = serializers.UUIDField()
    answer_id = serializers.UUIDField()
    question = serializers.CharField()
    answer = serializers.CharField()
    found_in_documents = serializers.BooleanField()
    citations = CitationSerializer(many=True)
    model_name = serializers.CharField()
    retriever_name = serializers.CharField()
    latency_ms = serializers.IntegerField()


class AnswerSerializer(serializers.ModelSerializer):
    """Full Answer serializer used in Question history listings."""

    class Meta:
        model = Answer
        fields = [
            "id",
            "text",
            "found_in_documents",
            "citations",
            "llm_provider",
            "model_name",
            "retriever_name",
            "created_at",
        ]
        read_only_fields = fields


class QueryLogSerializer(serializers.ModelSerializer):
    """QueryLog telemetry serializer for history listings."""

    class Meta:
        model = QueryLog
        fields = [
            "id",
            "status",
            "retriever_name",
            "llm_provider",
            "retrieved_chunk_ids",
            "retrieval_scores",
            "latency_ms",
            "error_message",
            "created_at",
        ]
        read_only_fields = fields


class QuestionSerializer(serializers.ModelSerializer):
    """Read-only Question serializer (used by GET /api/questions/)."""

    class Meta:
        model = Question
        fields = [
            "id",
            "text",
            "language",
            "filters",
            "top_k",
            "created_at",
        ]
        read_only_fields = fields


class HistoryItemSerializer(serializers.ModelSerializer):
    """Combined Question + Answer + QueryLog history serializer."""

    answer = AnswerSerializer(read_only=True)
    logs = QueryLogSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = [
            "id",
            "text",
            "language",
            "filters",
            "top_k",
            "created_at",
            "answer",
            "logs",
        ]
        read_only_fields = fields
