"""Grounded RAG orchestration: Question -> Retrieve -> Prompt -> LLM -> Citations -> QueryLog."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Any

from django.conf import settings

from core.config_loader import load_rag_config
from core.registry import build_registry_from_settings
from core.text_utils import detect_language
from qa.llm.base import BaseLLMProvider, LLMUnavailableError
from qa.models import Answer, QueryLog, Question
from qa.retrieval.base import BaseRetriever, RetrievedChunk
from qa.services.prompts import PromptService

logger = logging.getLogger(__name__)

_CITATION_TAG_RE = re.compile(r"\[C(\d+)\]")


@dataclass(frozen=True)
class AskResult:
    """Persisted entities and telemetry returned by QuestionAnsweringService."""

    question: Question
    answer: Answer
    query_log: QueryLog
    latency_ms: int


def _make_excerpt(text: str, max_chars: int) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return cleaned
    return f"{cleaned[: max(0, max_chars - 3)].rstrip()}..."


def _sanitize_error(exc: Exception) -> str:
    raw = str(exc) or exc.__class__.__name__
    api_key = str(getattr(settings, "OPENROUTER_API_KEY", "")).strip()
    if api_key and api_key in raw:
        raw = raw.replace(api_key, "***")
    return raw[:1000]


def _extract_response_text(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, list):
        parts = [part.get("text", "") if isinstance(part, dict) else str(part) for part in content]
        return "".join(parts).strip()
    return str(content).strip()


_FOREIGN_SCRIPT_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\u0400-\u04ff]+"
)


def _translate_to_persian(token: str) -> str:
    """Translate a stray foreign-script token to Persian via Google Translate."""
    import json as _json
    import urllib.parse
    import urllib.request

    try:
        url = (
            "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=fa&dt=t&q="
            + urllib.parse.quote(token)
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = _json.loads(resp.read().decode("utf-8"))
        translated = "".join(seg[0] for seg in data[0] if seg and seg[0]).strip()
        return translated or token
    except Exception:
        return token


def _sanitize_persian_foreign_scripts(text: str) -> str:
    """Replace any stray non-Persian/non-Latin script tokens (e.g. CJK) in a Persian answer."""
    tokens = set(_FOREIGN_SCRIPT_RE.findall(text))
    if not tokens:
        return text
    replacements = {tok: _translate_to_persian(tok) for tok in tokens}
    return _FOREIGN_SCRIPT_RE.sub(lambda m: replacements.get(m.group(0), m.group(0)), text)


class QuestionAnsweringService:
    """Coordinate hybrid retrieval, grounded LangChain generation, citations, and QueryLog."""

    def __init__(
        self,
        retriever: BaseRetriever | None = None,
        llm_provider: BaseLLMProvider | None = None,
        prompt_service: PromptService | None = None,
    ) -> None:
        self._retriever = retriever
        self._llm_provider = llm_provider
        self._prompt_service = prompt_service or PromptService()

    def _resolve_retriever(self) -> tuple[str, BaseRetriever]:
        if self._retriever is not None:
            return getattr(self._retriever, "retriever_name", "custom"), self._retriever
        key = str(getattr(settings, "GOZARE_ACTIVE_RETRIEVER", "hybrid"))
        registry = build_registry_from_settings("retrievers")
        return key, registry.get(key)

    def _resolve_llm_provider(self) -> tuple[str, BaseLLMProvider]:
        if self._llm_provider is not None:
            return getattr(self._llm_provider, "provider_name", "custom"), self._llm_provider
        key = str(getattr(settings, "GOZARE_ACTIVE_LLM_PROVIDER", "openrouter"))
        registry = build_registry_from_settings("llms")
        return key, registry.get(key)

    def _build_citations(
        self,
        answer_text: str,
        chunks: list[RetrievedChunk],
        excerpt_max_chars: int,
    ) -> list[dict[str, Any]]:
        cited_indices: list[int] = []
        seen: set[int] = set()
        for match in _CITATION_TAG_RE.findall(answer_text):
            idx = int(match)
            if 1 <= idx <= len(chunks) and idx not in seen:
                seen.add(idx)
                cited_indices.append(idx)

        selected_chunks = (
            [chunks[idx - 1] for idx in cited_indices] if cited_indices else list(chunks)
        )
        return [
            {
                "document_id": chunk.document_id,
                "document_title": chunk.document_title,
                "chunk_id": chunk.chunk_id,
                "chunk_index": chunk.chunk_index,
                "excerpt": _make_excerpt(chunk.content, excerpt_max_chars),
                "score": round(float(chunk.score), 4),
            }
            for chunk in selected_chunks
        ]

    def ask(
        self,
        *,
        question_text: str,
        language: str = "auto",
        filters: dict[str, Any] | None = None,
        top_k: int | None = None,
        submitted_by: Any = None,
    ) -> AskResult:
        """Register question, retrieve passages, run grounded LLM, and persist Answer/QueryLog."""
        start_ns = time.perf_counter_ns()
        rag_cfg = load_rag_config()["retrieval"]
        effective_top_k = top_k if top_k is not None else int(rag_cfg["default_top_k"])
        excerpt_max_chars = int(rag_cfg.get("excerpt_max_chars", 280))
        target_language = detect_language(question_text) if language == "auto" else language
        clean_filters = dict(filters or {})

        question = Question.objects.create(
            text=question_text.strip(),
            language=target_language,
            filters=clean_filters,
            top_k=effective_top_k,
            submitted_by=submitted_by,
        )

        retriever_key, retriever = self._resolve_retriever()
        llm_key, llm_provider = self._resolve_llm_provider()
        model_name = llm_provider.get_model_name()

        chunks = retriever.retrieve(
            question.text,
            top_k=effective_top_k,
            filters=clean_filters,
            language=target_language,
        )
        telemetry = getattr(retriever, "last_telemetry", None)
        stage_timings: dict[str, Any] = telemetry.to_dict() if hasattr(telemetry, "to_dict") else {}
        chunk_ids = [chunk.chunk_id for chunk in chunks]
        retrieval_scores = [
            {
                "chunk_id": chunk.chunk_id,
                "bm25": chunk.score_breakdown.get("bm25", 0.0),
                "tfidf": chunk.score_breakdown.get("tfidf", 0.0),
                "embedding": chunk.score_breakdown.get("embedding", 0.0),
                "rerank_score": chunk.score,
            }
            for chunk in chunks
        ]

        not_found_message = self._prompt_service.get_not_found_message(target_language)

        # Short-circuit without LLM call when retrieval yields zero supporting passages
        if not chunks:
            latency_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
            stage_timings["llm_ms"] = 0.0
            answer = Answer.objects.create(
                question=question,
                text=not_found_message,
                found_in_documents=False,
                citations=[],
                llm_provider=llm_key,
                model_name=model_name,
                retriever_name=retriever_key,
            )
            query_log = QueryLog.objects.create(
                question=question,
                answer=answer,
                status=QueryLog.Status.NOT_FOUND,
                retriever_name=retriever_key,
                llm_provider=llm_key,
                retrieved_chunk_ids=[],
                retrieval_scores=[],
                latency_ms=latency_ms,
                stage_timings=stage_timings,
            )
            logger.info(
                "qa_telemetry question_id=%s status=%s retriever=%s timings=%s",
                question.id,
                QueryLog.Status.NOT_FOUND,
                retriever_key,
                stage_timings,
            )
            return AskResult(
                question=question,
                answer=answer,
                query_log=query_log,
                latency_ms=latency_ms,
            )

        messages = self._prompt_service.format_messages(
            question=question.text,
            chunks=chunks,
            target_language=target_language,
        )

        llm_start_ns = time.perf_counter_ns()
        try:
            chat_model = llm_provider.get_chat_model()
            raw_response = chat_model.invoke(messages)
            answer_text = _extract_response_text(raw_response)
            if target_language == "fa" and answer_text:
                answer_text = _sanitize_persian_foreign_scripts(answer_text)
        except LLMUnavailableError as exc:
            stage_timings["llm_ms"] = round((time.perf_counter_ns() - llm_start_ns) / 1_000_000, 2)
            latency_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
            sanitized = _sanitize_error(exc)
            QueryLog.objects.create(
                question=question,
                answer=None,
                status=QueryLog.Status.ERROR,
                retriever_name=retriever_key,
                llm_provider=llm_key,
                retrieved_chunk_ids=chunk_ids,
                retrieval_scores=retrieval_scores,
                latency_ms=latency_ms,
                stage_timings=stage_timings,
                error_message=sanitized,
            )
            raise
        except Exception as exc:
            stage_timings["llm_ms"] = round((time.perf_counter_ns() - llm_start_ns) / 1_000_000, 2)
            latency_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
            sanitized = _sanitize_error(exc)
            logger.exception("Upstream LLM invocation failed for question %s", question.id)
            QueryLog.objects.create(
                question=question,
                answer=None,
                status=QueryLog.Status.ERROR,
                retriever_name=retriever_key,
                llm_provider=llm_key,
                retrieved_chunk_ids=chunk_ids,
                retrieval_scores=retrieval_scores,
                latency_ms=latency_ms,
                stage_timings=stage_timings,
                error_message=sanitized,
            )
            raise LLMUnavailableError(sanitized) from exc

        stage_timings["llm_ms"] = round((time.perf_counter_ns() - llm_start_ns) / 1_000_000, 2)
        latency_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
        is_not_found = not answer_text or answer_text.strip() == not_found_message.strip()

        if is_not_found:
            final_text = not_found_message
            found = False
            citations: list[dict[str, Any]] = []
            log_status = QueryLog.Status.NOT_FOUND
        else:
            final_text = answer_text
            found = True
            citations = self._build_citations(final_text, chunks, excerpt_max_chars)
            log_status = QueryLog.Status.SUCCESS

        answer = Answer.objects.create(
            question=question,
            text=final_text,
            found_in_documents=found,
            citations=citations,
            llm_provider=llm_key,
            model_name=model_name,
            retriever_name=retriever_key,
        )
        query_log = QueryLog.objects.create(
            question=question,
            answer=answer,
            status=log_status,
            retriever_name=retriever_key,
            llm_provider=llm_key,
            retrieved_chunk_ids=chunk_ids,
            retrieval_scores=retrieval_scores,
            latency_ms=latency_ms,
            stage_timings=stage_timings,
        )
        logger.info(
            "qa_telemetry question_id=%s status=%s retriever=%s timings=%s",
            question.id,
            log_status,
            retriever_key,
            stage_timings,
        )
        return AskResult(
            question=question,
            answer=answer,
            query_log=query_log,
            latency_ms=latency_ms,
        )
