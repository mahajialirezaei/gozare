# Gozare Sample Data

Reproducible bilingual `.docx` fixtures for testing ingestion and grounded Q&A.

## Files

- `sample_fa.docx` — Persian overview of Gozare architecture, database, and retrieval.
- `sample_en.docx` — English architecture & operations guide.

## Seed Command

```bash
python manage.py seed_sample_data
```

The command is idempotent: running it multiple times skips already-seeded documents.

## Sample Queries

**Persian (`fa`):**
- «سامانه گزاره از چه پایگاه داده‌ای استفاده می‌کند؟»
- «روش بازیابی در سامانه گزاره چیست؟»

**English (`en`):**
- `What database does Gozare use in Docker Compose?`
- `How does HybridRetriever rank document chunks?`
