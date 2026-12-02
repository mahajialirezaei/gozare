<div align="center">
  <img src="assets/banner-gozare.svg" alt="Gozare (گزاره) — Bilingual Grounded Document Q&A" width="100%" />
</div>

<p align="center">
  <img src="assets/logo-gozare.svg" alt="Gozare — گزاره" height="56" />
</p>

<p align="center">
  <strong>Grounded bilingual (Persian / English) document Q&A system built with Django 5, Django REST Framework, LangChain, PostgreSQL 16, and OpenRouter.</strong>
</p>

---

## Overview

**Gozare** (Persian: **گزاره**, *proposition / grounded statement*) ingests `.docx` and plain-text documents, preserves their full text verbatim, splits them into ordered chunks inside atomic database transactions, and answers questions strictly from retrieved document passages with explicit source citations. When no supporting evidence exists in the corpus, the system short-circuits with a localized not-found response instead of hallucinating.

Key capabilities:

- **Document Management & Atomic `.docx` Ingestion**: Upload `.docx` files or submit raw text via Django Admin or REST API. `DocxDocumentParser` extracts paragraphs, table rows, and core document properties via `python-docx`, computes a SHA-256 checksum, stores `full_text`, and writes ordered `DocumentChunk` records via LangChain `RecursiveCharacterTextSplitter` inside `transaction.atomic()`.
- **Hybrid Retrieval & Reranking**: `HybridRetriever` normalizes Persian/Arabic characters (`ي→ی`, `ك→ک`, ZWNJ, diacritic stripping), pre-filters chunks by `document_ids`, `language`, or `metadata`, scores with BM25 (`rank-bm25`), TF-IDF (`scikit-learn`), and optional `BaseEmbeddingProvider` vectors, then reranks with exact-match boosting and per-document diversity.
- **Grounded LangChain Q&A & Audit Trail**: `QuestionAnsweringService` formats numbered context blocks (`[C1]..[Cn]`) using externalized prompt templates (`config/prompts.json`), calls `OpenRouterLLMProvider` (or any registered `BaseLLMProvider`), extracts `[Cn]` citations, and persists `Question`, `Answer`, and `QueryLog` (latency, retrieved chunk IDs, scores, status).
- **First-Class Bilingual i18n (`fa` RTL / `en` LTR)**: Full `.po`/`.mo` translation coverage in `locale/fa/` and `locale/en/`, header language switcher (`POST /admin-preferences/language/`), and localized DRF error envelopes (`{error: {code, message, details}}`) honoring `Accept-Language`.
- **Dynamic Day/Night JSON Theming**: Night (*Arcane Archive*, `themes/night.json`) and Day (*Morning Archive*, `themes/day.json`) palettes with self-hosted `Pelak`, `JetBrains Mono`, and `Material Symbols Outlined` fonts (`assets/fonts/`). See [`DESIGN.md`](DESIGN.md) and [`docs/BRANDING.md`](docs/BRANDING.md).
- **Pluggable `ServiceRegistry`**: Swap or add parsers, retrievers, embedding providers, and LLM backends via dotted-path configuration in `GOZARE_SERVICES` without modifying core views or services.

---

## Architecture & Workflows

### System Architecture

<div align="center">
  <img src="assets/system-architecture.svg" alt="Gozare System Architecture" width="100%" />
</div>

### User Journey (Ingestion & Grounded Q&A)

<div align="center">
  <img src="assets/user-journey.svg" alt="Gozare User Journey" width="100%" />
</div>

### Hybrid RAG Pipeline

<div align="center">
  <img src="assets/rag-pipeline.svg" alt="Gozare Hybrid RAG Pipeline" width="100%" />
</div>

---

## Quickstart

### Option 1: Docker Compose (PostgreSQL 16 + Django, Recommended)

1. **Create `.env` from the template** and set your OpenRouter API key (`https://openrouter.ai/collections/free-models`):

   ```bash
   cp .env.example .env
   # Edit .env and set OPENROUTER_API_KEY=sk-or-...
   ```

2. **Build and start the stack**:

   ```bash
   docker compose up --build -d
   ```

   The container entrypoint waits for PostgreSQL (`pg_isready`), runs `compilemessages`, `migrate`, and `collectstatic`, and starts Gunicorn on port `8000`.

3. **Seed reproducible Persian & English sample `.docx` documents**:

   ```bash
   docker compose exec web python manage.py seed_sample_data
   ```

4. **Create an Admin superuser** (if needed):

   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

5. **Verify the deployment**:
   - Health check: `GET http://localhost:8000/api/health/` -> HTTP `200` (`{"status": "ok", "database": "ok", ...}`)
   - Swagger UI: `http://localhost:8000/api/docs/`
   - ReDoc: `http://localhost:8000/api/redoc/`
   - Django Admin & Q&A Console: `http://localhost:8000/admin/` and `http://localhost:8000/admin/qa/console/`

### Option 2: Local Development (Python 3.12+ & SQLite/PostgreSQL)

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
# Leaving DATABASE_URL empty falls back to local SQLite (db.sqlite3)

python manage.py compilemessages
python manage.py migrate
python manage.py seed_sample_data
python manage.py createsuperuser
python manage.py runserver
```

---

## API Overview

Interactive OpenAPI 3 documentation is served at `/api/docs/` (Swagger UI), `/api/redoc/` (ReDoc), and `/api/schema/` (raw YAML/JSON).

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health/` | Database connectivity check and active `ServiceRegistry` keys |
| `GET` | `/api/schema/` | OpenAPI 3 schema |
| `GET` | `/api/docs/` | Swagger UI |
| `GET` | `/api/redoc/` | ReDoc UI |
| `GET` / `POST` | `/api/documents/` | List/filter documents or create a text/JSON document |
| `GET` / `PUT` / `PATCH` / `DELETE` | `/api/documents/{id}/` | Retrieve, update (triggers re-chunking), or delete a document |
| `POST` | `/api/documents/{id}/upload/` | Upload a `.docx` file (multipart/form-data) to an existing document |
| `POST` | `/api/ask/` | Submit a grounded question (`text`, `language`, `top_k`, `filters`) |
| `GET` | `/api/questions/` | Paginated list of submitted questions |
| `GET` | `/api/history/` | Paginated Q&A history with answers, citations, and `QueryLog` status |
| `GET` | `/api/languages/` | Supported language catalog (`fa`, `en`) from `config/languages.json` |
| `GET` | `/api/themes/` | Available UI themes (`night`, `day`) from `themes/*.json` |

All API errors return a uniform localized envelope:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Localized error summary",
    "details": {}
  }
}
```

---

## Sample Test Workflow

Reproducible bilingual fixtures live in [`sample_data/`](sample_data/README.md) (`sample_fa.docx` and `sample_en.docx`).

1. **Seed sample documents** (idempotent):

   ```bash
   python manage.py seed_sample_data
   ```

2. **Ask an answerable question**:

   ```bash
   curl -X POST http://localhost:8000/api/ask/ \
     -H "Content-Type: application/json" \
     -d '{"text": "How does HybridRetriever rank document chunks?", "language": "en", "top_k": 3}'
   ```

   Expected: HTTP `201`, `found_in_documents: true`, non-empty `citations` referencing exact `document_id` and `chunk_index`, and persisted `Question`, `Answer`, and `QueryLog` records.

3. **Ask an unanswerable question**:

   ```bash
   curl -X POST http://localhost:8000/api/ask/ \
     -H "Content-Type: application/json" \
     -d '{"text": "What is the price of coffee on Mars?", "language": "en"}'
   ```

   Expected: HTTP `201`, `found_in_documents: false`, localized not-found message from `config/prompts.json`, and `QueryLog.status == "not_found"`.

4. **Run the full test & CI parity suite**:

   ```bash
   ruff check .
   ruff format --check .
   python manage.py check
   python manage.py makemigrations --check --dry-run
   python manage.py spectacular --validate --file /tmp/openapi.yaml
   python scripts/build_design_system.py --check
   python scripts/lint_tokens.py
   python scripts/lint_svgs.py
   pytest --cov
   python manage.py eval_retrieval --dataset tests/fixtures/golden_queries.json --seed-if-empty --fail-under-recall 0.80
   ```

---

## How to Add a New Service (`ServiceRegistry`)

<div align="center">
  <img src="assets/service-extensibility.svg" alt="Gozare Pluggable Service Extensibility" width="100%" />
</div>

Gozare resolves parsers, retrievers, embedding providers, and LLMs lazily via [`ServiceRegistry`](core/registry.py) and `settings.GOZARE_SERVICES` in [`gozare/settings.py`](gozare/settings.py).

### 1. Adding a Custom Document Parser

Implement [`BaseDocumentParser`](documents/parsers/base.py):

```python
from pathlib import Path
from typing import BinaryIO
from documents.parsers.base import BaseDocumentParser, ParsedDocument


class MarkdownDocumentParser(BaseDocumentParser):
    def parse_bytes(self, content: bytes, filename: str = "") -> ParsedDocument:
        text = content.decode("utf-8")
        return ParsedDocument(text=text, metadata={"filename": filename, "format": "markdown"})

    def parse_file(self, file_obj: BinaryIO | Path, filename: str = "") -> ParsedDocument:
        raw = Path(file_obj).read_bytes() if isinstance(file_obj, Path) else file_obj.read()
        return self.parse_bytes(raw, filename=filename)
```

Register it in `GOZARE_SERVICES["parsers"]`:

```python
GOZARE_SERVICES["parsers"]["md"] = "myapp.parsers.MarkdownDocumentParser"
```

### 2. Adding a Custom LLM Provider

Implement [`BaseLLMProvider`](qa/llm/base.py) returning a LangChain `BaseChatModel`:

```python
from langchain_core.language_models.chat_models import BaseChatModel
from qa.llm.base import BaseLLMProvider


class LocalOllamaLLMProvider(BaseLLMProvider):
    provider_name = "ollama"

    def get_chat_model(self) -> BaseChatModel: ...
```

Register it in `GOZARE_SERVICES["llms"]` (or pass `llm_key="ollama"` to `QuestionAnsweringService`):

```python
GOZARE_SERVICES["llms"]["ollama"] = "myapp.llm.LocalOllamaLLMProvider"
```

### 3. Adding a Custom Retriever or Embedding Provider

- **Retriever**: Subclass [`BaseRetriever`](qa/retrieval/base.py), implement `retrieve(query, top_k=5, filters=None) -> list[RetrievedChunk]`, and register under `GOZARE_SERVICES["retrievers"]`.
- **Embedding Provider**: Subclass [`BaseEmbeddingProvider`](qa/retrieval/base.py), implement `embed_texts(texts: list[str]) -> list[list[float]]`, and register under `GOZARE_SERVICES["embeddings"]`. `HybridRetriever` automatically blends embedding cosine similarity when an embedding provider is active and configured in `config/rag.json`.

---

## Django Admin Screenshots

Verified across `1280px` desktop and `375px` mobile viewports in both **Night (*Arcane Archive*, Persian RTL)** and **Day (*Morning Archive*, English LTR)** modes.

| View | Preview |
|------|---------|
| **Admin Dashboard — Persian (RTL) · Night** (`1280px`) | ![Admin Dashboard FA Night](assets/screenshots/01-admin-dashboard-fa-night.png) |
| **Documents List — Persian (RTL) · Night** (`1280px`) | ![Documents List FA Night](assets/screenshots/02-documents-list-fa-night.png) |
| **Document Inline Chunks — Persian (RTL) · Night** (`1280px`) | ![Document Chunks Inline FA Night](assets/screenshots/03-document-chunks-inline-fa-night.png) |
| **Interactive Q&A Console — Persian (RTL) · Night** (`1280px`) | ![QA Console FA Night](assets/screenshots/04-qa-console-fa-night.png) |
| **Admin Dashboard — English (LTR) · Day** (`1280px`) | ![Admin Dashboard EN Day](assets/screenshots/05-admin-dashboard-en-day.png) |
| **Documents List — English (LTR) · Day** (`1280px`) | ![Documents List EN Day](assets/screenshots/06-documents-list-en-day.png) |
| **Read-Only Q&A Answer & Citations — English (LTR) · Day** (`1280px`) | ![Answers History EN Day](assets/screenshots/07-answers-history-en-day.png) |
| **OpenAPI Swagger UI (`/api/docs/`)** | ![Swagger UI](assets/screenshots/08-api-docs-swagger.png) |
| **Mobile Admin Dashboard (`375px` RTL)** | ![Mobile Admin Dashboard 375px](assets/screenshots/09-admin-dashboard-fa-night-375.png) |

---

## Configuration Reference

All behavioral tuning and visual tokens are externalized outside Python code:

| File | Purpose |
|------|---------|
| [`config/rag.json`](config/rag.json) | Chunk size/overlap, BM25/TF-IDF/embedding weights, `top_k` bounds, upload limits, OpenRouter base URL/timeout |
| [`config/prompts.json`](config/prompts.json) | Grounded system/human prompt templates, `[Cn]` block template, localized `fa`/`en` not-found messages |
| [`config/languages.json`](config/languages.json) | Supported languages (`fa` RTL, `en` LTR) and default language |
| [`themes/night.json`](themes/night.json) | Night (*Arcane Archive*) color palette, typography, spacing, and radius tokens |
| [`themes/day.json`](themes/day.json) | Day (*Morning Archive*) color palette, typography, spacing, and radius tokens |

---

## Technical Decision Log & Limitations

1. **Hybrid BM25 + TF-IDF default with optional embeddings**: `HybridRetriever` runs entirely in-process with zero external vector-DB dependency by default, while supporting pluggable `BaseEmbeddingProvider` blending when `embedding_weight > 0` and an embedding provider is registered. *Limitation*: For very large corpora (>50k chunks), an external vector index (`pgvector` or Qdrant) should be wired as a custom `BaseRetriever`.
2. **Externalized JSON configuration over database settings**: Chunking, prompts, languages, and themes live in versioned JSON files (`config/`, `themes/`) validated at load time by [`core/config_loader.py`](core/config_loader.py). This keeps deployments reproducible and testable without extra admin tables.
3. **Self-hosted typography & icons**: `Pelak`, `JetBrains Mono`, and `Material Symbols Outlined` are bundled in `assets/fonts/` so Docker and offline environments render Persian/Latin typography and icons identically without CDN requests.
4. **Synchronous ingestion & Q&A**: Document chunking and LLM calls execute synchronously in-request inside `transaction.atomic()`. For multi-megabyte `.docx` batches under high concurrency, ingestion can be offloaded to a background worker without changing `DocumentIngestionService`.
5. **OpenRouter API key requirement**: Live LLM answers require a valid `OPENROUTER_API_KEY` in `.env`. Automated tests use deterministic `FakeListChatModel` mocks so CI runs offline with zero external API calls.

---

## Documentation Index

- [`DESIGN.md`](DESIGN.md) — Visual design tokens, spacing/radius scale, typography, and viewport rules
- [`tokens/design-tokens.json`](tokens/design-tokens.json) — Three-tier (Primitive → Semantic → Component) design token source of truth
- [`docs/design-system/index.html`](docs/design-system/index.html) — Inspectable component & token reference page
- [`docs/BRANDING.md`](docs/BRANDING.md) — Product positioning, logo/diagram usage, and copy standards
- [`docs/audits/006-scalable-rag-and-design-system-audit.md`](docs/audits/006-scalable-rag-and-design-system-audit.md) — Forensic audit report
- [`sample_data/README.md`](sample_data/README.md) — Sample `.docx` fixtures and test queries
- [`specs/006-scalable-rag-and-design-system/`](specs/006-scalable-rag-and-design-system/) — v2 RFC spec, architecture plan, data model, contracts, and task breakdown
