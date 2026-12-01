"""Synthetic 1M-chunk generator and p50/p95 retrieval latency benchmark CLI."""

from __future__ import annotations

import hashlib
import json
import math
import time
from typing import Any

from django.core.management.base import BaseCommand

from documents.models import Document, DocumentChunk
from qa.retrieval.hybrid import HybridRetriever

_SYNTHETIC_TOPICS = [
    ("pgvector HNSW indexing", "pgvector uses HNSW graphs for sub-50ms cosine similarity search."),
    ("Reciprocal Rank Fusion", "RRF combines sparse tsvector and dense pgvector rankings cleanly."),
    (
        "Cross-encoder reranker",
        "CrossEncoderReranker rescores top candidates within a 250ms budget.",
    ),
    (
        "بایگانی دوزبانه گزاره",
        "سامانه گزاره از جستجوی ترکیبی و رتبه‌بندی مجدد برای پاسخ‌های مستند استفاده می‌کند.",
    ),
    (
        "پشتیبانی از یک میلیون سند",
        "معماری جدید با شاخص‌های GIN و HNSW مقیاس‌پذیری تا یک میلیون سند را فراهم می‌کند.",
    ),
]


class Command(BaseCommand):
    """Synthesize chunks (up to 1M+) and measure p50/p95/mean retrieval latency."""

    help = "Generate synthetic chunks for load testing and benchmark HybridRetriever latency."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--num-chunks", type=int, default=1000, help="Synthetic chunks to seed."
        )
        parser.add_argument("--queries", type=int, default=20, help="Number of benchmark queries.")
        parser.add_argument("--top-k", type=int, default=5, help="Top-K chunks to retrieve.")
        parser.add_argument("--batch-size", type=int, default=2000, help="Bulk-create batch size.")
        parser.add_argument(
            "--synthetic",
            action="store_true",
            help="Create synthetic benchmark chunks and clean up unless --keep is set.",
        )
        parser.add_argument(
            "--keep",
            action="store_true",
            help="Keep synthetic chunks after benchmark completes.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        num_chunks = max(1, int(options["num_chunks"]))
        num_queries = max(1, int(options["queries"]))
        top_k = max(1, int(options["top_k"]))
        batch_size = max(100, int(options["batch_size"]))

        created_doc: Document | None = None
        if options["synthetic"]:
            created_doc = Document.objects.create(
                title="__synthetic_benchmark_corpus__",
                source_type=Document.SourceType.TEXT,
                full_text="Synthetic benchmark corpus for Gozare retrieval load testing.",
                language="en",
                ingestion_status=Document.IngestionStatus.READY,
                chunk_count=num_chunks,
                checksum=hashlib.sha256(b"synthetic").hexdigest(),
            )
            buffer: list[DocumentChunk] = []
            for idx in range(num_chunks):
                topic_idx = idx % len(_SYNTHETIC_TOPICS)
                title_part, body_part = _SYNTHETIC_TOPICS[topic_idx]
                lang = "fa" if topic_idx >= 3 else "en"
                content = f"[{idx}] {title_part}: {body_part} (shard={idx // 1000})"
                buffer.append(
                    DocumentChunk(
                        document=created_doc,
                        chunk_index=idx,
                        content=content,
                        normalized_content=content.lower(),
                        content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                        language=lang,
                        ingestion_status=Document.IngestionStatus.READY,
                        char_start=0,
                        char_end=len(content),
                        token_estimate=14,
                        metadata={"synthetic": True, "shard": idx // 1000},
                    )
                )
                if len(buffer) >= batch_size:
                    DocumentChunk.objects.bulk_create(buffer)
                    buffer.clear()
            if buffer:
                DocumentChunk.objects.bulk_create(buffer)

        try:
            retriever = HybridRetriever()
            latencies_ms: list[float] = []
            for q_idx in range(num_queries):
                query_text = _SYNTHETIC_TOPICS[q_idx % len(_SYNTHETIC_TOPICS)][0]
                start = time.perf_counter_ns()
                retriever.retrieve(query_text, top_k=top_k)
                elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
                latencies_ms.append(elapsed_ms)

            latencies_ms.sort()
            p50 = latencies_ms[len(latencies_ms) // 2]
            p95_idx = min(len(latencies_ms) - 1, max(0, math.ceil(0.95 * len(latencies_ms)) - 1))
            p95 = latencies_ms[p95_idx]
            mean = sum(latencies_ms) / len(latencies_ms)

            summary = {
                "chunks_targeted": num_chunks,
                "queries": num_queries,
                "p50_ms": round(p50, 2),
                "p95_ms": round(p95, 2),
                "mean_ms": round(mean, 2),
                "index_hit": retriever.last_telemetry.index_hit,
            }
            self.stdout.write(json.dumps(summary))
        finally:
            if created_doc is not None and not options["keep"]:
                created_doc.delete()
