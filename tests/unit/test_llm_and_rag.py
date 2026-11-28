"""TDD unit tests for OpenRouterLLMProvider, externalized prompts, and QuestionAnsweringService."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from core.config_loader import load_prompts_config
from documents.models import Document
from documents.services.ingestion import DocumentIngestionService
from qa.llm.base import BaseLLMProvider, LLMUnavailableError
from qa.llm.openrouter import OpenRouterLLMProvider
from qa.models import Answer, QueryLog, Question
from qa.services.prompts import PromptService
from qa.services.rag import QuestionAnsweringService


class FailingLLMProvider(BaseLLMProvider):
    """Test LLM provider simulating an upstream timeout or provider failure."""

    provider_name = "failing"

    def get_chat_model(self, **overrides: Any) -> Any:
        raise LLMUnavailableError("Upstream LLM timeout")

    def get_model_name(self) -> str:
        return "failing-model"


@pytest.mark.unit
def test_prompt_service_builds_numbered_context_and_localized_not_found() -> None:
    prompts_cfg = load_prompts_config()
    service = PromptService()

    messages = service.format_messages(
        question="What framework does Gozare use?",
        chunks=[],
        target_language="en",
    )
    assert len(messages) == 2
    assert "English" in messages[0].content
    assert prompts_cfg["not_found_messages"]["en"] in messages[0].content
    assert service.get_not_found_message("fa") == prompts_cfg["not_found_messages"]["fa"]


@pytest.mark.unit
def test_openrouter_provider_requires_api_key_and_reads_settings(settings: Any) -> None:
    settings.OPENROUTER_API_KEY = ""
    provider = OpenRouterLLMProvider()
    assert isinstance(provider, BaseLLMProvider)
    assert provider.get_model_name() == settings.OPENROUTER_MODEL

    with pytest.raises(LLMUnavailableError):
        provider.get_chat_model()

    settings.OPENROUTER_API_KEY = "test-openrouter-key-123"
    chat_model = provider.get_chat_model()
    assert chat_model.model_name == settings.OPENROUTER_MODEL


@pytest.mark.unit
@pytest.mark.django_db
def test_rag_service_grounded_answer_citations_and_not_found_short_circuit(
    fake_llm_factory: Callable[..., Any],
) -> None:
    doc = Document.objects.create(
        title="Gozare Spec",
        source_type=Document.SourceType.TEXT,
        full_text="Gozare stores full document text verbatim and uses Django Admin as its UI.",
        language="en",
    )
    DocumentIngestionService().ingest(doc)

    rag = QuestionAnsweringService(
        llm_provider=fake_llm_factory(responses=["Gozare uses Django Admin as its UI [C1]."]),
    )
    result = rag.ask(question_text="What UI does Gozare use?", language="en", top_k=3)

    assert result.answer.found_in_documents is True
    assert "[C1]" in result.answer.text
    assert len(result.answer.citations) == 1
    assert result.answer.citations[0]["document_id"] == str(doc.id)
    assert result.answer.citations[0]["document_title"] == "Gozare Spec"
    assert result.answer.citations[0]["chunk_index"] == 0
    assert QueryLog.objects.get(question=result.question).status == QueryLog.Status.SUCCESS

    # Empty retrieval short-circuits LLM and records not_found
    empty_rag = QuestionAnsweringService(llm_provider=FailingLLMProvider())
    miss = empty_rag.ask(
        question_text="Unrelated astrophysics query?",
        language="fa",
        filters={"document_ids": ["00000000-0000-0000-0000-000000000000"]},
    )
    assert miss.answer.found_in_documents is False
    assert miss.answer.citations == []
    assert miss.answer.text == load_prompts_config()["not_found_messages"]["fa"]
    assert QueryLog.objects.get(question=miss.question).status == QueryLog.Status.NOT_FOUND


@pytest.mark.unit
@pytest.mark.django_db
def test_rag_service_records_error_querylog_when_llm_fails() -> None:
    doc = Document.objects.create(
        title="Sample Doc",
        source_type=Document.SourceType.TEXT,
        full_text="PostgreSQL 16 runs inside Docker Compose.",
        language="en",
    )
    DocumentIngestionService().ingest(doc)

    rag = QuestionAnsweringService(llm_provider=FailingLLMProvider())
    with pytest.raises(LLMUnavailableError):
        rag.ask(question_text="What database runs in Docker Compose?", language="en")

    q = Question.objects.get(text="What database runs in Docker Compose?")
    assert not Answer.objects.filter(question=q).exists()
    log = QueryLog.objects.get(question=q)
    assert log.status == QueryLog.Status.ERROR
    assert "Upstream LLM timeout" in log.error_message
