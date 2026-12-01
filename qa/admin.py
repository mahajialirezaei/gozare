"""Django Admin registrations for Question, Answer, QueryLog, and interactive Q&A console."""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import path
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _

from qa.llm.base import LLMUnavailableError
from qa.models import Answer, QueryLog, Question
from qa.services.rag import QuestionAnsweringService


class AnswerInline(admin.StackedInline):
    model = Answer
    extra = 0
    readonly_fields = [
        "id",
        "text",
        "found_in_documents",
        "citations",
        "llm_provider",
        "model_name",
        "retriever_name",
        "created_at",
    ]
    can_delete = False
    show_change_link = False


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ["short_text", "language", "top_k", "created_at"]
    list_filter = ["language", "created_at"]
    search_fields = ["text"]
    readonly_fields = ["id", "created_at"]
    ordering = ["-created_at"]
    inlines = [AnswerInline]

    def short_text(self, obj: Question) -> str:
        return obj.text[:80]

    short_text.short_description = _("Question")  # type: ignore[attr-defined]


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ["short_text", "found_in_documents", "llm_provider", "model_name", "created_at"]
    list_filter = ["found_in_documents", "llm_provider", "created_at"]
    search_fields = ["text", "question__text"]
    readonly_fields = [
        "id",
        "question",
        "text",
        "found_in_documents",
        "citations_formatted",
        "llm_provider",
        "model_name",
        "retriever_name",
        "created_at",
    ]
    ordering = ["-created_at"]

    def short_text(self, obj: Answer) -> str:
        return obj.text[:80]

    short_text.short_description = _("Answer")  # type: ignore[attr-defined]

    def citations_formatted(self, obj: Answer) -> str:
        if not obj.citations:
            return "—"
        rows = format_html_join(
            "",
            "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>",
            (
                (
                    c.get("document_title", ""),
                    c.get("chunk_index", ""),
                    round(c.get("score", 0), 4),
                    c.get("excerpt", "")[:120],
                )
                for c in obj.citations
            ),
        )
        return format_html(
            "<table><thead><tr><th>{}</th><th>{}</th>"
            "<th>{}</th><th>{}</th></tr></thead>"
            "<tbody>{}</tbody></table>",
            _("Document"),
            _("Chunk"),
            _("Score"),
            _("Excerpt"),
            rows,
        )

    citations_formatted.short_description = _("Citations")  # type: ignore[attr-defined]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(QueryLog)
class QueryLogAdmin(admin.ModelAdmin):
    list_display = [
        "id_short",
        "status",
        "retriever_name",
        "llm_provider",
        "latency_ms",
        "created_at",
    ]
    list_filter = ["status", "retriever_name", "llm_provider", "created_at"]
    search_fields = ["question__text", "error_message"]
    readonly_fields = [
        "id",
        "question",
        "answer",
        "status",
        "retriever_name",
        "llm_provider",
        "retrieved_chunk_ids",
        "retrieval_scores",
        "latency_ms",
        "error_message",
        "created_at",
    ]
    ordering = ["-created_at"]

    def id_short(self, obj: QueryLog) -> str:
        return str(obj.id)[:8]

    id_short.short_description = _("ID")  # type: ignore[attr-defined]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


# Patch Django Admin site to include QA console
_original_get_urls = admin.AdminSite.get_urls


def _patched_get_urls(self: admin.AdminSite) -> list:
    custom_urls = [
        path(
            "qa/console/",
            self.admin_view(_qa_console_view),
            name="qa_console",
        ),
    ]
    return custom_urls + _original_get_urls(self)


def _qa_console_view(request: HttpRequest) -> HttpResponse:
    context = {
        **admin.site.each_context(request),
        "title": _("Q&A Console"),
        "form_question": "",
        "form_language": "auto",
        "form_top_k": 5,
        "answer_result": None,
        "console_error": None,
    }
    if request.method == "POST":
        question_text = request.POST.get("question", "").strip()
        language = request.POST.get("language", "auto")
        try:
            top_k = int(request.POST.get("top_k", "5"))
        except (ValueError, TypeError):
            top_k = 5

        context["form_question"] = question_text
        context["form_language"] = language
        context["form_top_k"] = top_k

        if question_text:
            try:
                service = QuestionAnsweringService()
                result = service.ask(
                    question_text=question_text,
                    language=language,
                    top_k=top_k,
                    submitted_by=request.user,
                )
                context["answer_result"] = result
            except LLMUnavailableError as exc:
                context["console_error"] = str(exc)
            except Exception as exc:
                context["console_error"] = str(exc)

    return render(request, "admin/qa/console.html", context)


admin.AdminSite.get_urls = _patched_get_urls  # type: ignore[method-assign]
