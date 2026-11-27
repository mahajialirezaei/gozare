# Quickstart Validation Guide: Gozare (گزاره)

**Feature**: `001-gozare-doc-qa` | **Date**: 2026-11-27

This guide defines end-to-end validation scenarios used to verify the implemented system.

## 1. Prerequisites

- Docker Engine & Docker Compose (`docker compose version`)
- Python 3.12+ (for local TDD runs)
- OpenRouter API key (`OPENROUTER_API_KEY`, free tier from `https://openrouter.ai/collections/free-models`)

## 2. One-Command Container Startup (PostgreSQL + Django)

```bash
cp .env.example .env
# Set OPENROUTER_API_KEY in .env
docker compose up --build -d
```

Expected verification checks:
1. PostgreSQL service reaches `healthy` (`pg_isready`).
2. Web entrypoint executes `compilemessages`, `migrate`, `collectstatic`, and boots gunicorn/Django on port `8000`.
3. `GET http://localhost:8000/api/health/` returns HTTP `200` with `"status": "ok"` and `"database": "ok"`.

## 3. Sample Data Seeding & Document Ingestion

```bash
docker compose exec web python manage.py seed_sample_data
```

Expected outcome:
- Sample Persian and English `.docx` fixtures from `sample_data/` are parsed, full text is stored, `ingestion_status` transitions to `ready`, and ordered `DocumentChunk` records are viewable inline inside Django Admin (`/admin/documents/document/`).

## 4. Grounded Q&A & Citation Verification

1. Submit an answerable question via `POST /api/ask/` (or Admin Q&A console).
   - Expected: HTTP `201`, `found_in_documents: true`, non-empty `citations` linking back to exact `document_id` and `chunk_index`, and persisted `Question`, `Answer`, and `QueryLog` rows.
2. Submit an unanswerable question via `POST /api/ask/`.
   - Expected: HTTP `201`, `found_in_documents: false`, localized not-found response, `QueryLog.status == "not_found"`.
3. Query `GET /api/history/` and `GET /api/questions/`.
   - Expected: Paginated history matching Admin read-only history views.

## 5. Bilingual i18n & Day/Night Theme Verification

1. Open Django Admin at `http://localhost:8000/admin/`.
2. Toggle the header **Language Switcher** (`fa` ↔ `en`).
   - Expected: Page layout flips between RTL (`dir="rtl"`) and LTR (`dir="ltr"`), and all labels/statuses render from `locale/` catalogs.
3. Toggle the header **Theme Switcher** (`night` ↔ `day`).
   - Expected: CSS custom properties update dynamically from `themes/night.json` ("Arcane Archive") and `themes/day.json` ("Morning Archive") and persist across navigation.

## 6. Local TDD & CI Parity Verification

```bash
ruff check .
ruff format --check .
python manage.py check
python manage.py makemigrations --check --dry-run
pytest --cov=. --cov-report=term-missing
```

Expected outcome:
- Zero lint/formatting issues, zero pending migrations, and all unit, contract, and integration tests pass.
