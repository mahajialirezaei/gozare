"""TDD integration tests for end-to-end DOCX -> Q&A -> Admin history & console."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from core.registry import ServiceRegistry
from qa.models import Answer, QueryLog, Question


@pytest.mark.integration
@pytest.mark.django_db
def test_end_to_end_docx_upload_ask_and_admin_history_console(
    api_client: APIClient,
    admin_client: Any,
    make_docx_bytes: Callable[..., bytes],
    fake_llm_factory: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    docx_bytes = make_docx_bytes(
        paragraphs=[
            "Gozare stores full DOCX text verbatim and indexes chunks for grounded retrieval.",
        ],
        tables=[[["Feature", "Database"], ["Persistence", "PostgreSQL 16"]]],
    )
    upload = SimpleUploadedFile(
        "architecture.docx",
        docx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

    doc_resp = api_client.post(
        "/api/documents/",
        data={"title": "Architecture DOCX", "source_file": upload, "language": "en"},
        format="multipart",
    )
    assert doc_resp.status_code == 201

    fake_provider = fake_llm_factory(responses=["Persistence uses PostgreSQL 16 [C1]."])

    def _patched_registry(category: str) -> Any:
        if category == "llms":
            return ServiceRegistry("llms", initial={"openrouter": lambda: fake_provider})
        from core.registry import build_registry_from_settings

        return build_registry_from_settings(category)

    monkeypatch.setattr("qa.services.rag.build_registry_from_settings", _patched_registry)

    ask_resp = api_client.post(
        "/api/ask/",
        data={"question": "Which database is used for Persistence?", "language": "en"},
        format="json",
    )
    assert ask_resp.status_code == 201
    assert Question.objects.count() == 1
    assert Answer.objects.count() == 1
    assert QueryLog.objects.count() == 1

    answer = Answer.objects.get()
    q_list = admin_client.get(reverse("admin:qa_question_changelist"))
    a_list = admin_client.get(reverse("admin:qa_answer_changelist"))
    a_detail = admin_client.get(reverse("admin:qa_answer_change", args=[answer.id]))
    log_list = admin_client.get(reverse("admin:qa_querylog_changelist"))

    assert q_list.status_code == 200
    assert a_list.status_code == 200
    assert a_detail.status_code == 200
    assert "Architecture DOCX" in a_detail.content.decode("utf-8")
    assert log_list.status_code == 200

    # Admin interactive Q&A Console
    console_url = reverse("admin:qa_console")
    console_get = admin_client.get(console_url)
    assert console_get.status_code == 200

    console_post = admin_client.post(
        console_url,
        data={"question": "What does Gozare store verbatim?", "language": "en", "top_k": "3"},
    )
    assert console_post.status_code == 200
    assert "Persistence uses PostgreSQL 16" in console_post.content.decode("utf-8")
    assert Question.objects.count() == 2
