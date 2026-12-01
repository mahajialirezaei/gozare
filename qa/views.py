"""QA API views: AskAPIView, QuestionListView, HistoryListView."""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from qa.models import Question
from qa.serializers import (
    AskRequestSerializer,
    AskResponseSerializer,
    HistoryItemSerializer,
    QuestionSerializer,
)
from qa.services.rag import QuestionAnsweringService


@extend_schema(tags=["qa"])
class AskAPIView(APIView):
    """Submit a natural-language question and receive a grounded answer with citations."""

    @extend_schema(
        request=AskRequestSerializer,
        responses={201: AskResponseSerializer, 400: None, 503: None},
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = AskRequestSerializer(data=request.data)
        if not serializer.is_valid():
            from rest_framework.exceptions import ValidationError

            raise ValidationError(serializer.errors)

        validated = serializer.validated_data
        service = QuestionAnsweringService()

        result = service.ask(
            question_text=validated["question"],
            language=validated.get("language", "auto"),
            filters=validated.get("filters") or {},
            top_k=validated.get("top_k"),
            submitted_by=request.user if request.user.is_authenticated else None,
        )

        payload = {
            "question_id": result.question.id,
            "answer_id": result.answer.id,
            "question": result.question.text,
            "answer": result.answer.text,
            "found_in_documents": result.answer.found_in_documents,
            "citations": result.answer.citations,
            "model_name": result.answer.model_name,
            "retriever_name": result.answer.retriever_name,
            "latency_ms": result.latency_ms,
        }
        return Response(payload, status=status.HTTP_201_CREATED)


@extend_schema(tags=["qa"])
@extend_schema_view(
    get=extend_schema(
        summary="List submitted questions",
        parameters=[
            OpenApiParameter("language", str, description="Filter by language (fa, en, auto)"),
        ],
    )
)
class QuestionListView(generics.ListAPIView):
    """Read-only paginated list of submitted questions."""

    serializer_class = QuestionSerializer

    def get_queryset(self):  # type: ignore[override]
        qs = Question.objects.all()
        lang = self.request.query_params.get("language")
        if lang:
            qs = qs.filter(language=lang)
        return qs


@extend_schema(tags=["qa"])
@extend_schema_view(
    get=extend_schema(
        summary="Q&A history with answers and query logs",
        parameters=[
            OpenApiParameter(
                "status", str, description="Filter by QueryLog status (success, not_found, error)"
            ),
            OpenApiParameter(
                "found_in_documents", str, description="Filter by found_in_documents (true/false)"
            ),
            OpenApiParameter("language", str, description="Filter by question language"),
        ],
    )
)
class HistoryListView(generics.ListAPIView):
    """Paginated Q&A history: Question + Answer + QueryLog for each entry."""

    serializer_class = HistoryItemSerializer

    def get_queryset(self):  # type: ignore[override]
        qs = Question.objects.select_related("answer").prefetch_related("logs").all()
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(logs__status=status_filter).distinct()

        found_filter = self.request.query_params.get("found_in_documents")
        if found_filter is not None:
            found_bool = found_filter.lower() in {"true", "1", "yes"}
            qs = qs.filter(answer__found_in_documents=found_bool)

        lang = self.request.query_params.get("language")
        if lang:
            qs = qs.filter(language=lang)

        return qs


@extend_schema(tags=["i18n"])
class LanguagesAPIView(APIView):
    """Return supported bilingual languages and RTL/LTR direction metadata."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        from core.config_loader import load_languages_config

        return Response(load_languages_config(), status=status.HTTP_200_OK)


@extend_schema(tags=["themes"])
class ThemesAPIView(APIView):
    """Return available Day/Night theme definitions loaded from themes/*.json."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        from django.conf import settings as dj_settings

        from core.config_loader import load_themes

        themes = load_themes()
        return Response(
            {
                "default": str(getattr(dj_settings, "GOZARE_DEFAULT_THEME", "night")),
                "themes": list(themes.values()),
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(tags=["health"])
class HealthAPIView(APIView):
    """Verify database connectivity and report active ServiceRegistry keys."""

    @extend_schema(responses={200: dict, 503: dict})
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        from django.conf import settings as dj_settings
        from django.db import connection

        from core.registry import build_registry_from_settings

        try:
            connection.ensure_connection()
            db_ok = True
        except Exception:
            db_ok = False

        payload = {
            "status": "ok" if db_ok else "degraded",
            "version": "1.0.0",
            "database": "ok" if db_ok else "error",
            "active_services": {
                "llm_provider": str(getattr(dj_settings, "GOZARE_ACTIVE_LLM_PROVIDER", "")),
                "retriever": str(getattr(dj_settings, "GOZARE_ACTIVE_RETRIEVER", "")),
                "reranker": str(getattr(dj_settings, "GOZARE_ACTIVE_RERANKER", "")),
                "parsers": build_registry_from_settings("parsers").list_keys(),
            },
        }
        code = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(payload, status=code)
