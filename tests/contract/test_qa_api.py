"""TDD contract tests for /api/ask/, /api/questions/, and /api/history/ endpoints."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from rest_framework.test import APIClient

from core.registry import ServiceRegistry
from documents.models import Document
from documents.services.ingestion import DocumentIngestionService
from qa.llm.base import BaseLLMProvider, LLMUnavailableError
from qa.models import QueryLog


class UnavailableTestLLM(BaseLLMProvider):
    """Stub LLM raising unavailable error to test 503 API handling."""

    provider_name = "unavailable"

    def get_chat_model(self, **overrides: Any) -> Any:
        raise LLMUnavailableError("OpenRouter unreachable")

    def get_model_name(self) -> str:
        return "unavailable-model"


@pytest.mark.contract
@pytest.mark.django_db
def test_ask_questions_and_history_api_contract(
    api_client: APIClient,
    fake_llm_factory: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doc = Document.objects.create(
        title="سند آزمایشی گزاره",
        source_type=Document.SourceType.TEXT,
        full_text="سامانه گزاره پاسخ‌های خود را با ارجاع دقیق به اسناد تولید می‌کند.",
        language="fa",
        metadata={"topic": "rag"},
    )
    DocumentIngestionService().ingest(doc)

    fake_provider = fake_llm_factory(
        responses=["سامانه گزاره پاسخ‌ها را با ارجاع به اسناد تولید می‌کند [C1]."]
    )
    monkeypatch.setattr(
        "qa.services.rag.build_registry_from_settings",
        lambda category: (
            ServiceRegistry("llms", initial={"openrouter": lambda: fake_provider})
            if category == "llms"
            else __import__(
                "core.registry", fromlist=["build_registry_from_settings"]
            ).build_registry_from_settings(category)
        ),
    )

    ask_resp = api_client.post(
        "/api/ask/",
        data={
            "question": "سامانه گزاره چگونه پاسخ تولید می‌کند؟",
            "language": "fa",
            "top_k": 3,
        },
        format="json",
    )
    assert ask_resp.status_code == 201
    ask_body = ask_resp.json()
    assert set(
        [
            "question_id",
            "answer_id",
            "question",
            "answer",
            "found_in_documents",
            "citations",
            "model_name",
            "retriever_name",
            "latency_ms",
        ]
    ) <= set(ask_body.keys())
    assert ask_body["found_in_documents"] is True
    assert len(ask_body["citations"]) == 1
    assert ask_body["citations"][0]["document_id"] == str(doc.id)
    assert ask_body["citations"][0]["chunk_index"] == 0

    questions_resp = api_client.get("/api/questions/")
    assert questions_resp.status_code == 200
    assert questions_resp.json()["count"] == 1

    history_resp = api_client.get("/api/history/?status=success&found_in_documents=true")
    assert history_resp.status_code == 200
    history_body = history_resp.json()
    assert history_body["count"] == 1
    item = history_body["results"][0]
    assert item["answer"]["found_in_documents"] is True
    assert item["logs"][0]["status"] == "success"


@pytest.mark.contract
@pytest.mark.django_db
def test_ask_api_validation_errors_and_503_handling(
    api_client: APIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Blank question -> 400 localized envelope
    bad_blank = api_client.post(
        "/api/ask/",
        data={"question": "   "},
        format="json",
        HTTP_ACCEPT_LANGUAGE="en",
    )
    assert bad_blank.status_code == 400
    assert bad_blank.json()["error"]["code"] == "validation_error"

    # Out of bounds top_k & bad filter UUID -> 400
    bad_bounds = api_client.post(
        "/api/ask/",
        data={
            "question": "Valid question?",
            "top_k": 999,
            "filters": {"document_ids": ["not-a-uuid"]},
        },
        format="json",
    )
    assert bad_bounds.status_code == 400
    assert bad_bounds.json()["error"]["code"] == "validation_error"

    # 503 when upstream LLM fails
    doc = Document.objects.create(
        title="Health Test Doc",
        source_type=Document.SourceType.TEXT,
        full_text="Upstream outage test content.",
        language="en",
    )
    DocumentIngestionService().ingest(doc)

    monkeypatch.setattr(
        "qa.services.rag.build_registry_from_settings",
        lambda category: (
            ServiceRegistry("llms", initial={"openrouter": UnavailableTestLLM})
            if category == "llms"
            else __import__(
                "core.registry", fromlist=["build_registry_from_settings"]
            ).build_registry_from_settings(category)
        ),
    )

    unavailable_resp = api_client.post(
        "/api/ask/",
        data={"question": "Outage test content?", "language": "en"},
        format="json",
    )
    assert unavailable_resp.status_code == 503
    assert unavailable_resp.json()["error"]["code"] == "llm_unavailable"
    assert QueryLog.objects.filter(status=QueryLog.Status.ERROR).exists()
