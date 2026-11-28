"""Idempotent management command to ingest sample Persian and English .docx fixtures."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from documents.models import Document
from documents.services.ingestion import DocumentIngestionService

SAMPLE_SPECS = [
    {
        "filename": "sample_fa.docx",
        "title": "مستند راهنمای سامانه گزاره",
        "language": "fa",
        "metadata": {"source": "seed_sample_data", "topic": "architecture"},
    },
    {
        "filename": "sample_en.docx",
        "title": "Gozare Architecture & Operations Guide",
        "language": "en",
        "metadata": {"source": "seed_sample_data", "topic": "operations"},
    },
]


class Command(BaseCommand):
    """Ingest sample_fa.docx and sample_en.docx idempotently."""

    help = "Seed reproducible Persian and English sample .docx documents."

    def handle(self, *args: Any, **options: Any) -> None:
        sample_dir = Path(settings.BASE_DIR) / "sample_data"
        ingestion = DocumentIngestionService()

        for spec in SAMPLE_SPECS:
            file_path = sample_dir / spec["filename"]
            if not file_path.is_file():
                self.stderr.write(f"Missing sample fixture: {file_path}")
                continue

            if Document.objects.filter(title=spec["title"]).exists():
                self.stdout.write(f"Already seeded: {spec['title']}")
                continue

            doc = Document(
                title=spec["title"],
                source_type=Document.SourceType.DOCX,
                language=spec["language"],
                metadata=spec["metadata"],
            )
            with file_path.open("rb") as fh:
                doc.source_file.save(spec["filename"], File(fh), save=False)
            doc.save()
            ingestion.ingest(doc, parse_file=True)
            self.stdout.write(f"Seeded and ingested: {spec['title']}")
