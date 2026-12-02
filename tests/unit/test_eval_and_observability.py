"""Unit tests for eval_retrieval CLI and QueryLog.stage_timings observability."""

from __future__ import annotations

import json
import logging
from io import StringIO

import pytest
from django.core.management import call_command
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from documents.models import Document
from documents.services.ingestion import DocumentIngestionService
from qa.llm.base import BaseLLMProvider
from qa.services.rag import QuestionAnsweringService


class _FakeLLMProvider(BaseLLMProvider):
    provider_name = "fake"

    def get_model_name(self) -> str:
        return "fake-model"

    def get_chat_model(self, **kwargs):
        return FakeListChatModel(responses=["Grounded answer [C1]."])


@pytest.mark.django_db
@pytest.mark.unit
def test_eval_retrieval_command_scores_golden_queries() -> None:
    out = StringIO()
    call_command(
        "eval_retrieval",
        "--dataset",
        "tests/fixtures/golden_queries.json",
        "--seed-if-empty",
        "--fail-under-recall",
        "0.80",
        "--fail-under-mrr",
        "0.60",
        stdout=out,
    )
    metrics = json.loads(out.getvalue().strip())
    assert metrics["queries"] == 5
    assert metrics["recall_at_10"] >= 0.80
    assert metrics["mrr_at_10"] >= 0.60
    assert "p95_ms" in metrics


@pytest.mark.django_db
@pytest.mark.unit
def test_query_log_records_stage_timings_without_leaking_content(caplog) -> None:
    secret_phrase = "CONFIDENTIAL_CORPUS_TOKEN_XYZ"
    doc = Document.objects.create(
        title="Telemetry Doc",
        source_type=Document.SourceType.TEXT,
        full_text=f"Gozare observability records {secret_phrase} safely.",
        language="en",
    )
    DocumentIngestionService().ingest(doc)

    with caplog.at_level(logging.INFO, logger="qa.services.rag"):
        result = QuestionAnsweringService(llm_provider=_FakeLLMProvider()).ask(
            question_text="What does Gozare observability record?",
            language="en",
        )

    timings = result.query_log.stage_timings
    assert "sparse_ms" in timings
    assert "rerank_ms" in timings
    assert "llm_ms" in timings
    assert "candidate_count" in timings
    assert timings["index_hit"] in {"sqlite_hybrid", "pgvector_hnsw+tsvector", "pg_tsvector_gin"}
    assert secret_phrase not in caplog.text
