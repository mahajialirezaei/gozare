"""Scalable hybrid retriever: pgvector + tsvector + RRF, SQLite fallback, and BaseReranker."""

from __future__ import annotations

import time
import uuid
from typing import Any

import numpy as np
from django.conf import settings
from django.db import connection, transaction
from django.db.models import QuerySet
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from core.config_loader import load_rag_config
from core.registry import build_registry_from_settings
from core.text_utils import normalize_text, tokenize
from documents.models import Document, DocumentChunk
from qa.retrieval.base import (
    BaseEmbeddingProvider,
    BaseReranker,
    BaseRetriever,
    RetrievalTelemetry,
    RetrievedChunk,
)
from qa.retrieval.reranker import HeuristicReranker


def _cosine_vectors(query_vec: list[float], doc_vecs: list[list[float]]) -> list[float]:
    if not query_vec or not doc_vecs:
        return [0.0] * len(doc_vecs)
    q = np.asarray(query_vec, dtype=float)
    q_norm = np.linalg.norm(q)
    if q_norm == 0.0:
        return [0.0] * len(doc_vecs)

    sims: list[float] = []
    for vec in doc_vecs:
        if not vec:
            sims.append(0.0)
            continue
        d = np.asarray(vec, dtype=float)
        d_norm = np.linalg.norm(d)
        if d_norm == 0.0:
            sims.append(0.0)
        else:
            sims.append(max(0.0, float(np.dot(q, d) / (q_norm * d_norm))))
    return sims


def reciprocal_rank_fusion(
    rankings: list[tuple[list[str], float]],
    *,
    rrf_k: int = 60,
) -> dict[str, float]:
    """Compute Reciprocal Rank Fusion scores across multiple ordered chunk_id lists."""
    scores: dict[str, float] = {}
    max_possible = sum(weight / (rrf_k + 1) for ids, weight in rankings if ids and weight > 0.0)
    if max_possible <= 0.0:
        return scores

    for ordered_ids, weight in rankings:
        if not ordered_ids or weight <= 0.0:
            continue
        for rank, chunk_id in enumerate(ordered_ids, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + (weight / (rrf_k + rank))

    return {cid: round(val / max_possible, 6) for cid, val in scores.items()}


class HybridRetriever(BaseRetriever):
    """Bilingual hybrid retriever scaling from SQLite dev to 1M-doc PostgreSQL+pgvector."""

    retriever_name = "hybrid"

    def __init__(
        self,
        embedding_provider: BaseEmbeddingProvider | None = None,
        reranker: BaseReranker | None = None,
    ) -> None:
        self._embedding_provider = embedding_provider
        self._reranker = reranker
        self.last_telemetry: RetrievalTelemetry = RetrievalTelemetry()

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

    def _get_reranker(self) -> BaseReranker:
        if self._reranker is not None:
            return self._reranker
        reranker_key = str(getattr(settings, "GOZARE_ACTIVE_RERANKER", "heuristic")).strip()
        registry = build_registry_from_settings("rerankers")
        if reranker_key and reranker_key in registry.list_keys():
            return registry.get(reranker_key)
        return HeuristicReranker()

    def _base_filtered_queryset(
        self,
        filters: dict[str, Any] | None,
    ) -> tuple[QuerySet[DocumentChunk] | None, dict[str, Any]]:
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
                return None, {}
            qs = qs.filter(document_id__in=valid_uuids)

        filter_lang = filters.get("language")
        if filter_lang in {"fa", "en"}:
            qs = qs.filter(document__language=filter_lang)

        meta_filter = filters.get("metadata")
        clean_meta = meta_filter if isinstance(meta_filter, dict) and meta_filter else {}
        if clean_meta and connection.vendor == "postgresql":
            qs = qs.filter(metadata__contains=clean_meta)

        return qs, clean_meta

    def _retrieve_postgres(
        self,
        qs: QuerySet[DocumentChunk],
        query: str,
        normalized_query: str,
        cfg: dict[str, Any],
        embedding_provider: BaseEmbeddingProvider | None,
    ) -> tuple[list[RetrievedChunk], float, float, float, str] | None:
        from django.contrib.postgres.search import SearchQuery, SearchRank
        from pgvector.django import CosineDistance

        if not qs.filter(search_vector__isnull=False).exists():
            return None

        sparse_top_k = int(cfg.get("sparse_top_k", 100))
        dense_top_k = int(cfg.get("dense_top_k", 100))
        rrf_k = int(cfg.get("rrf_k", 60))
        ef_search = int(cfg.get("vector_index", {}).get("hnsw_ef_search", 64))
        emb_version = str(cfg.get("embedding_version", "v1"))

        sparse_start = time.perf_counter_ns()
        tokens = list(dict.fromkeys(tokenize(query)))
        if tokens:
            search_query = SearchQuery(tokens[0], config="simple", search_type="plain")
            for tok in tokens[1:]:
                search_query = search_query | SearchQuery(tok, config="simple", search_type="plain")
        else:
            search_query = SearchQuery(normalized_query, config="simple", search_type="plain")
        sparse_qs = (
            qs.filter(search_vector=search_query)
            .annotate(rank=SearchRank("search_vector", search_query))
            .order_by("-rank")[:sparse_top_k]
        )
        sparse_rows = list(sparse_qs)
        sparse_ms = (time.perf_counter_ns() - sparse_start) / 1_000_000

        dense_start = time.perf_counter_ns()
        dense_rows: list[DocumentChunk] = []
        fallback_dense_pairs: list[tuple[DocumentChunk, float]] = []
        used_pgvector = False
        if embedding_provider is not None:
            q_emb = embedding_provider.embed_query(query)
            vector_dim = DocumentChunk._meta.get_field("embedding_vector").dimensions
            if q_emb and len(q_emb) == vector_dim:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(f"SET LOCAL hnsw.ef_search = {int(ef_search)};")
                    dense_qs = (
                        qs.filter(embedding_vector__isnull=False, embedding_version=emb_version)
                        .annotate(distance=CosineDistance("embedding_vector", q_emb))
                        .order_by("distance")[:dense_top_k]
                    )
                    dense_rows = list(dense_qs)
                    used_pgvector = bool(dense_rows)
            if not dense_rows:
                fallback_chunks = list(qs.order_by("document_id", "chunk_index")[:dense_top_k])
                if fallback_chunks:
                    doc_embs = embedding_provider.embed_documents(
                        [c.content for c in fallback_chunks]
                    )
                    sims = _cosine_vectors(q_emb, doc_embs)
                    fallback_dense_pairs = sorted(
                        zip(fallback_chunks, sims, strict=True),
                        key=lambda pair: pair[1],
                        reverse=True,
                    )
        dense_ms = (time.perf_counter_ns() - dense_start) / 1_000_000

        fusion_start = time.perf_counter_ns()
        chunk_map: dict[str, DocumentChunk] = {}
        sparse_ids: list[str] = []
        sparse_score_map: dict[str, float] = {}
        for row in sparse_rows:
            cid = str(row.id)
            chunk_map[cid] = row
            sparse_ids.append(cid)
            raw_rank = getattr(row, "rank", None)
            sparse_score_map[cid] = max(0.0, float(raw_rank) if raw_rank is not None else 0.0)

        dense_ids: list[str] = []
        dense_score_map: dict[str, float] = {}
        for row in dense_rows:
            cid = str(row.id)
            chunk_map[cid] = row
            dense_ids.append(cid)
            raw_dist = getattr(row, "distance", None)
            dist = float(raw_dist) if raw_dist is not None else 1.0
            dense_score_map[cid] = max(0.0, 1.0 - dist)
        for row, sim in fallback_dense_pairs:
            cid = str(row.id)
            chunk_map[cid] = row
            dense_ids.append(cid)
            dense_score_map[cid] = max(0.0, float(sim))

        w_sparse = float(cfg.get("bm25_weight", 0.55)) + float(cfg.get("tfidf_weight", 0.35))
        w_dense = float(cfg.get("embedding_weight", 0.10)) if dense_ids else 0.0
        fused_scores = reciprocal_rank_fusion(
            [(sparse_ids, w_sparse), (dense_ids, w_dense)],
            rrf_k=rrf_k,
        )

        candidates = [
            RetrievedChunk(
                chunk_id=cid,
                document_id=str(chunk_map[cid].document_id),
                document_title=chunk_map[cid].document.title,
                chunk_index=chunk_map[cid].chunk_index,
                content=chunk_map[cid].content,
                score=round(fused, 4),
                score_breakdown={
                    "bm25": round(sparse_score_map.get(cid, 0.0), 4),
                    "tfidf": 0.0,
                    "embedding": round(dense_score_map.get(cid, 0.0), 4),
                    "rrf": round(fused, 4),
                },
            )
            for cid, fused in fused_scores.items()
        ]
        candidates.sort(key=lambda item: item.score, reverse=True)
        fusion_ms = (time.perf_counter_ns() - fusion_start) / 1_000_000
        index_hit = "pgvector_hnsw+tsvector" if used_pgvector else "pg_tsvector_gin"
        return candidates, sparse_ms, dense_ms, fusion_ms, index_hit

    def _retrieve_in_process(
        self,
        qs: QuerySet[DocumentChunk],
        clean_meta: dict[str, Any],
        query: str,
        normalized_query: str,
        query_tokens: list[str],
        cfg: dict[str, Any],
        embedding_provider: BaseEmbeddingProvider | None,
    ) -> tuple[list[RetrievedChunk], float, float, float, str]:
        chunks = list(qs.order_by("document_id", "chunk_index"))
        if clean_meta:
            chunks = [
                chunk
                for chunk in chunks
                if all(
                    (chunk.metadata or {}).get(k) == v
                    or (chunk.document.metadata or {}).get(k) == v
                    for k, v in clean_meta.items()
                )
            ]
        if not chunks:
            return [], 0.0, 0.0, 0.0, "sqlite_hybrid"

        sparse_start = time.perf_counter_ns()
        corpus_tokens = [tokenize(c.normalized_content or c.content) for c in chunks]
        corpus_texts = [
            normalize_text(c.normalized_content or c.content, preserve_zwnj=False).lower()
            for c in chunks
        ]

        bm25_raw = [0.0] * len(chunks)
        if query_tokens and any(corpus_tokens):
            bm25 = BM25Okapi(corpus_tokens)
            bm25_raw = [max(0.0, float(s)) for s in bm25.get_scores(query_tokens)]
        max_bm25 = max(bm25_raw) if bm25_raw else 0.0
        bm25_scores = [s / max_bm25 if max_bm25 > 0.0 else 0.0 for s in bm25_raw]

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
        sparse_ms = (time.perf_counter_ns() - sparse_start) / 1_000_000

        dense_start = time.perf_counter_ns()
        embedding_scores = [0.0] * len(chunks)
        if embedding_provider is not None:
            q_emb = embedding_provider.embed_query(query)
            cached = [c.embedding for c in chunks]
            if all(isinstance(v, list) and len(v) > 0 for v in cached):
                doc_embs = [list(v) for v in cached if v is not None]
            else:
                doc_embs = embedding_provider.embed_documents([c.content for c in chunks])
            embedding_scores = _cosine_vectors(q_emb, doc_embs)
        dense_ms = (time.perf_counter_ns() - dense_start) / 1_000_000

        fusion_start = time.perf_counter_ns()
        w_bm25 = float(cfg["bm25_weight"]) if max_bm25 > 0.0 else 0.0
        w_tfidf = float(cfg["tfidf_weight"])
        w_emb = float(cfg["embedding_weight"]) if embedding_provider is not None else 0.0
        total_weight = w_bm25 + w_tfidf + w_emb
        if total_weight <= 0.0:
            return [], sparse_ms, dense_ms, 0.0, "sqlite_hybrid"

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
        candidates.sort(key=lambda item: item.score, reverse=True)
        fusion_ms = (time.perf_counter_ns() - fusion_start) / 1_000_000
        return candidates, sparse_ms, dense_ms, fusion_ms, "sqlite_hybrid"

    def retrieve(
        self,
        query: str,
        *,
        top_k: int,
        filters: dict[str, Any] | None = None,
        language: str | None = None,
    ) -> list[RetrievedChunk]:
        """Filter, score, fuse, and rerank ready DocumentChunk rows for the query."""
        del language
        if not query or not query.strip() or top_k <= 0:
            self.last_telemetry = RetrievalTelemetry()
            return []

        cfg = load_rag_config()["retrieval"]
        filter_start = time.perf_counter_ns()
        qs, clean_meta = self._base_filtered_queryset(filters)
        filter_ms = (time.perf_counter_ns() - filter_start) / 1_000_000
        if qs is None:
            self.last_telemetry = RetrievalTelemetry(filter_ms=filter_ms)
            return []

        query_tokens = tokenize(query)
        normalized_query = normalize_text(query, preserve_zwnj=False).lower()
        if not query_tokens and not normalized_query:
            self.last_telemetry = RetrievalTelemetry(filter_ms=filter_ms)
            return []

        embedding_provider = self._get_embedding_provider()
        pg_result = None
        if connection.vendor == "postgresql" and not clean_meta:
            pg_result = self._retrieve_postgres(
                qs, query, normalized_query, cfg, embedding_provider
            )
        elif connection.vendor == "postgresql" and clean_meta:
            pg_result = self._retrieve_postgres(
                qs, query, normalized_query, cfg, embedding_provider
            )

        if pg_result is not None:
            candidates, sparse_ms, dense_ms, fusion_ms, index_hit = pg_result
        else:
            candidates, sparse_ms, dense_ms, fusion_ms, index_hit = self._retrieve_in_process(
                qs, clean_meta, query, normalized_query, query_tokens, cfg, embedding_provider
            )

        if not candidates:
            self.last_telemetry = RetrievalTelemetry(
                filter_ms=filter_ms,
                sparse_ms=sparse_ms,
                dense_ms=dense_ms,
                fusion_ms=fusion_ms,
                candidate_count=0,
                index_hit=index_hit,
            )
            return []

        multiplier = int(cfg.get("candidate_multiplier", 3))
        rerank_pool_size = max(top_k, int(cfg.get("rerank_top_n", top_k * multiplier)))
        shortlisted = candidates[:rerank_pool_size]

        reranker = self._get_reranker()
        rerank_start = time.perf_counter_ns()
        results = reranker.rerank(query, shortlisted, top_k=top_k)
        rerank_ms = (time.perf_counter_ns() - rerank_start) / 1_000_000

        self.last_telemetry = RetrievalTelemetry(
            filter_ms=filter_ms,
            sparse_ms=sparse_ms,
            dense_ms=dense_ms,
            fusion_ms=fusion_ms,
            rerank_ms=rerank_ms,
            candidate_count=len(shortlisted),
            index_hit=index_hit,
            rerank_fallback=bool(getattr(reranker, "last_fallback", False)),
            reranker_name=getattr(reranker, "reranker_name", "custom"),
        )
        return results
