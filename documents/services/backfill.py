"""Checkpointed batch embedding and search_vector backfill service."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from django.db import connection, transaction

from documents.models import Document, DocumentChunk
from qa.retrieval.base import BaseEmbeddingProvider


@dataclass(frozen=True)
class BackfillReport:
    """Summary of a checkpointed embedding backfill run."""

    processed: int
    batches: int
    embedding_version: str
    last_chunk_id: str


class EmbeddingBackfillService:
    """Idempotent, checkpointed batch backfill for DocumentChunk embeddings & tsvector."""

    def __init__(
        self,
        embedding_provider: BaseEmbeddingProvider,
        *,
        batch_size: int = 128,
        embedding_version: str = "v1",
    ) -> None:
        self.embedding_provider = embedding_provider
        self.batch_size = max(1, batch_size)
        self.embedding_version = embedding_version

    def _load_checkpoint(self, checkpoint_path: Path | None) -> str:
        if checkpoint_path and checkpoint_path.is_file():
            try:
                data = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                return str(data.get("last_chunk_id", ""))
            except (json.JSONDecodeError, OSError):
                return ""
        return ""

    def _save_checkpoint(self, checkpoint_path: Path | None, last_chunk_id: str) -> None:
        if checkpoint_path is None:
            return
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        checkpoint_path.write_text(
            json.dumps({"last_chunk_id": last_chunk_id, "version": self.embedding_version}),
            encoding="utf-8",
        )

    def run(
        self,
        *,
        checkpoint_path: Path | None = None,
        max_batches: int | None = None,
    ) -> BackfillReport:
        """Backfill chunks missing the target embedding_version in deterministic ID order."""
        last_id = self._load_checkpoint(checkpoint_path)
        processed = 0
        batches = 0

        while True:
            if max_batches is not None and batches >= max_batches:
                break

            qs = (
                DocumentChunk.objects.filter(
                    document__ingestion_status=Document.IngestionStatus.READY
                )
                .exclude(embedding_version=self.embedding_version)
                .order_by("id")
            )
            if last_id:
                qs = qs.filter(id__gt=last_id)

            batch = list(qs[: self.batch_size])
            if not batch:
                break

            vectors = self.embedding_provider.embed_documents([c.content for c in batch])
            vector_dim = DocumentChunk._meta.get_field("embedding_vector").dimensions
            write_pg_vector = connection.vendor == "postgresql" and all(
                len(vec) == vector_dim for vec in vectors
            )
            with transaction.atomic():
                for chunk, vec in zip(batch, vectors, strict=True):
                    chunk.embedding = vec
                    chunk.embedding_version = self.embedding_version
                    if write_pg_vector:
                        chunk.embedding_vector = vec
                update_fields = ["embedding", "embedding_version"]
                if write_pg_vector:
                    update_fields.append("embedding_vector")
                DocumentChunk.objects.bulk_update(batch, update_fields)

                if connection.vendor == "postgresql":
                    from django.contrib.postgres.search import SearchVector

                    DocumentChunk.objects.filter(id__in=[c.id for c in batch]).update(
                        search_vector=SearchVector("normalized_content", config="simple")
                    )

            processed += len(batch)
            batches += 1
            last_id = str(batch[-1].id)
            self._save_checkpoint(checkpoint_path, last_id)

        return BackfillReport(
            processed=processed,
            batches=batches,
            embedding_version=self.embedding_version,
            last_chunk_id=last_id,
        )
