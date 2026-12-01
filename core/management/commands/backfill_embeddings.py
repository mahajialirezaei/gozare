"""Checkpointed CLI command to backfill DocumentChunk embeddings and search_vector."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.config_loader import load_rag_config
from core.registry import build_registry_from_settings
from documents.services.backfill import EmbeddingBackfillService


class Command(BaseCommand):
    """Run checkpointed batch embedding backfill for zero-downtime re-indexing."""

    help = "Backfill DocumentChunk embeddings and search vectors in checkpointed batches."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--provider", type=str, default="", help="Embedding provider key.")
        parser.add_argument("--batch-size", type=int, default=0, help="Batch size per transaction.")
        parser.add_argument("--version", type=str, default="", help="Target embedding version tag.")
        parser.add_argument(
            "--checkpoint-file",
            type=str,
            default="",
            help="Path to JSON checkpoint file for resuming interrupted backfills.",
        )
        parser.add_argument(
            "--max-batches",
            type=int,
            default=0,
            help="Optional cap on number of batches to process in one invocation.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        cfg = load_rag_config()["retrieval"]
        provider_key = (
            options["provider"].strip()
            or str(getattr(settings, "GOZARE_ACTIVE_EMBEDDING_PROVIDER", "")).strip()
        )
        if not provider_key:
            raise CommandError(
                "No embedding provider configured (--provider or GOZARE_EMBEDDING_PROVIDER)."
            )

        registry = build_registry_from_settings("embeddings")
        if provider_key not in registry.list_keys():
            raise CommandError(f"Unknown embedding provider '{provider_key}'.")

        provider = registry.get(provider_key)
        batch_size = options["batch_size"] or int(cfg.get("backfill_batch_size", 128))
        version = options["version"].strip() or str(cfg.get("embedding_version", "v1"))
        checkpoint_path = Path(options["checkpoint_file"]) if options["checkpoint_file"] else None
        max_batches = options["max_batches"] or None

        service = EmbeddingBackfillService(
            provider,
            batch_size=batch_size,
            embedding_version=version,
        )
        report = service.run(checkpoint_path=checkpoint_path, max_batches=max_batches)
        self.stdout.write(
            f"Backfill complete: processed={report.processed}, batches={report.batches}, "
            f"version={report.embedding_version}"
        )
