"""Hybrid Persian/English retriever: BM25, TF-IDF cosine, optional embeddings, reranking."""

from __future__ import annotations

import uuid
from typing import Any

import numpy as np
from django.conf import settings
from django.db.models import QuerySet
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from core.config_loader import load_rag_config
from core.registry import build_registry_from_settings
from core.text_utils import normalize_text, tokenize
from documents.models import Document, DocumentChunk
from qa.retrieval.base import BaseEmbeddingProvider, BaseRetriever, RetrievedChunk
from qa.retrieval.reranker import rerank_chunks


def _cosine_vectors(query_vec: list[float], doc_vecs: list[list[float]]) -> list[float]:
    if not query_vec or not doc_vecs:
        return [0.0] * len(doc_vecs)
    q = np.asarray(query_vec, dtype=float)
    q_norm = np.linalg.norm(q)
    if q_norm == 0.0:
        return [0.0] * len(doc_vecs)

    sims: list[float] = []
    for vec in doc_vecs:
        d = np.asarray(vec, dtype=float)
        d_norm = np.linalg.norm(d)
        if d_norm == 0.0:
            sims.append(0.0)
        else:
            sims.append(max(0.0, float(np.dot(q, d) / (q_norm * d_norm))))
    return sims


class HybridRetriever(BaseRetriever):
    """Lightweight bilingual hybrid retriever with metadata filtering and reranking."""

    retriever_name = "hybrid"

    def __init__(self, embedding_provider: BaseEmbeddingProvider | None = None) -> None:
        self._embedding_provider = embedding_provider

    def _get_embedding_provider(self) -> BaseEmbeddingProvider | None:
        if self._embedding_provider is not None:
            return self._embedding_provider
        provider_key = getattr(settings, "GOZARE_ACTIVE_EMBEDDING_PROVIDER", "").strip()
        if not provider_key:
            return None
        registry = build_registry_from_settings("embeddings")
        if provider_key not in registry.list_keys():
            return None
        return registry.get(provider_key)

    def _filter_chunks(
        self,
        filters: dict[str, Any] | None,
    ) -> list[DocumentChunk]:
        qs: QuerySet[DocumentChunk] = DocumentChunk.objects.select_related("document").filter(
            document__ingestion_status=Document.IngestionStatus.READY
        )
        filters = filters or {}

        doc_ids = filters.get("document_ids")
        if doc_ids:
            valid_uuids: list[uuid.UUID] = []
            for raw_id in doc_ids:
                try:
                    valid_uuids.append(uuid.UUID(str(raw_id)))
                except (ValueError, TypeError):
                    continue
            if not valid_uuids:
                return []
            qs = qs.filter(document_id__in=valid_uuids)

        filter_lang = filters.get("language")
        if filter_lang in {"fa", "en"}:
            qs = qs.filter(document__language=filter_lang)

        chunks = list(qs.order_by("document_id", "chunk_index"))
        meta_filter = filters.get("metadata")
        if isinstance(meta_filter, dict) and meta_filter:
            chunks = [
                chunk
                for chunk in chunks
                if all(
                    (chunk.metadata or {}).get(k) == v
                    or (chunk.document.metadata or {}).get(k) == v
                    for k, v in meta_filter.items()
                )
            ]
        return chunks

    def retrieve(
        self,
        query: str,
        *,
        top_k: int,
        filters: dict[str, Any] | None = None,
        language: str | None = None,
    ) -> list[RetrievedChunk]:
        """Score, fuse, and rerank ready DocumentChunk rows for the query."""
        del language
        if not query or not query.strip() or top_k <= 0:
            return []

        cfg = load_rag_config()["retrieval"]
        chunks = self._filter_chunks(filters)
        if not chunks:
            return []

        query_tokens = tokenize(query)
        normalized_query = normalize_text(query, preserve_zwnj=False).lower()
        if not query_tokens and not normalized_query:
            return []

        corpus_tokens = [tokenize(c.normalized_content or c.content) for c in chunks]
        corpus_texts = [
            normalize_text(c.normalized_content or c.content, preserve_zwnj=False).lower()
            for c in chunks
        ]

        # 1. BM25 lexical scoring
        bm25_raw = [0.0] * len(chunks)
        if query_tokens and any(corpus_tokens):
            bm25 = BM25Okapi(corpus_tokens)
            bm25_raw = [max(0.0, float(s)) for s in bm25.get_scores(query_tokens)]
        max_bm25 = max(bm25_raw) if bm25_raw else 0.0
        bm25_scores = [s / max_bm25 if max_bm25 > 0.0 else 0.0 for s in bm25_raw]

        # 2. TF-IDF cosine similarity (word/ngram via bilingual tokenizer)
        tfidf_scores = [0.0] * len(chunks)
        ngram_range = tuple(cfg.get("ngram_range", [1, 2]))
        try:
            vectorizer = TfidfVectorizer(
                tokenizer=tokenize,
                lowercase=False,
                token_pattern=None,
                ngram_range=ngram_range,
            )
            doc_matrix = vectorizer.fit_transform(corpus_texts)
            query_vec = vectorizer.transform([normalized_query])
            cos_vals = cosine_similarity(query_vec, doc_matrix)[0]
            tfidf_scores = [max(0.0, float(v)) for v in cos_vals]
        except ValueError:
            tfidf_scores = [0.0] * len(chunks)

        # 3. Optional dense embedding similarity
        embedding_provider = self._get_embedding_provider()
        embedding_scores = [0.0] * len(chunks)
        if embedding_provider is not None:
            q_emb = embedding_provider.embed_query(query)
            doc_embs = embedding_provider.embed_documents([c.content for c in chunks])
            embedding_scores = _cosine_vectors(q_emb, doc_embs)

        # 4. Weighted score fusion (re-normalize active stages to [0, 1])
        w_bm25 = float(cfg["bm25_weight"]) if max_bm25 > 0.0 else 0.0
        w_tfidf = float(cfg["tfidf_weight"])
        w_emb = float(cfg["embedding_weight"]) if embedding_provider is not None else 0.0
        total_weight = w_bm25 + w_tfidf + w_emb
        if total_weight <= 0.0:
            return []

        candidates: list[RetrievedChunk] = []
        for idx, chunk in enumerate(chunks):
            fused = (
                w_bm25 * bm25_scores[idx]
                + w_tfidf * tfidf_scores[idx]
                + w_emb * embedding_scores[idx]
            ) / total_weight

            candidates.append(
                RetrievedChunk(
                    chunk_id=str(chunk.id),
                    document_id=str(chunk.document_id),
                    document_title=chunk.document.title,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    score=round(fused, 4),
                    score_breakdown={
                        "bm25": round(bm25_scores[idx], 4),
                        "tfidf": round(tfidf_scores[idx], 4),
                        "embedding": round(embedding_scores[idx], 4),
                    },
                )
            )

        multiplier = int(cfg.get("candidate_multiplier", 3))
        candidates.sort(key=lambda item: item.score, reverse=True)
        shortlisted = candidates[: max(top_k, top_k * multiplier)]

        return rerank_chunks(
            shortlisted,
            query=query,
            top_k=top_k,
            diversity_penalty=float(cfg["diversity_penalty"]),
            exact_match_boost=float(cfg["exact_match_boost"]),
            min_score_threshold=float(cfg["min_score_threshold"]),
        )
