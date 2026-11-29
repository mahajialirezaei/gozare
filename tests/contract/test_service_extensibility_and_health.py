"""TDD contract tests for /api/health/, /api/schema/, /api/docs/, and registry extensibility."""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.test import APIClient

from core.registry import ServiceRegistry
from documents.parsers.base import BaseDocumentParser, ParsedDocument
from qa.llm.base import BaseLLMProvider
from qa.retrieval.base import BaseRetriever, RetrievedChunk


class CustomParser(BaseDocumentParser):
    def parse(self, file_obj: Any, *, filename: str = "") -> ParsedDocument:
        return ParsedDocument(full_text=f"parsed:{filename}", metadata={"custom": True})


class CustomRetriever(BaseRetriever):
    retriever_name = "custom-test"

    def retrieve(
        self,
        query: str,
        *,
        top_k: int,
        filters: dict[str, Any] | None = None,
        language: str | None = None,
    ) -> list[RetrievedChunk]:
        return []


class CustomLLM(BaseLLMProvider):
    provider_name = "custom-llm"

    def get_chat_model(self, **overrides: Any) -> Any:
        return object()

    def get_model_name(self) -> str:
        return "custom/test-model"


@pytest.mark.contract
@pytest.mark.django_db
def test_health_endpoint_healthy_and_degraded_and_openapi_docs(
    api_client: APIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resp = api_client.get("/api/health/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert "active_services" in body
    assert body["active_services"]["retriever"] == "hybrid"
    assert body["active_services"]["llm_provider"] == "openrouter"

    # Simulate DB outage -> 503 degraded
    from django.db import connection

    def _boom() -> None:
        raise RuntimeError("DB down")

    monkeypatch.setattr(connection, "ensure_connection", _boom)
    degraded = api_client.get("/api/health/")
    assert degraded.status_code == 503
    assert degraded.json()["status"] == "degraded"
    assert degraded.json()["database"] == "error"

    # OpenAPI schema & Swagger UI
    schema_resp = api_client.get("/api/schema/")
    assert schema_resp.status_code == 200
    schema_text = schema_resp.content.decode("utf-8")
    assert "/api/ask/" in schema_text
    assert "/api/documents/" in schema_text

    docs_resp = api_client.get("/api/docs/")
    assert docs_resp.status_code == 200


@pytest.mark.contract
def test_custom_service_registry_extensibility() -> None:
    parser_reg: ServiceRegistry[BaseDocumentParser] = ServiceRegistry("parsers")
    parser_reg.register("md", CustomParser)
    assert parser_reg.get("md").parse(b"", filename="notes.md").full_text == "parsed:notes.md"

    ret_reg: ServiceRegistry[BaseRetriever] = ServiceRegistry("retrievers")
    ret_reg.register("custom", CustomRetriever)
    assert ret_reg.get("custom").retriever_name == "custom-test"

    llm_reg: ServiceRegistry[BaseLLMProvider] = ServiceRegistry("llms")
    llm_reg.register("custom", CustomLLM)
    assert llm_reg.get("custom").get_model_name() == "custom/test-model"
