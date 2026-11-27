# Phase 0 Research & Architectural Decisions: Gozare (گزاره)

**Feature**: `001-gozare-doc-qa` | **Date**: 2026-11-27

## 1. Professional Database Strategy (PostgreSQL 16 + SQLite Fallback)

- **Decision**: Use **PostgreSQL 16** (`postgres:16-alpine`) as the primary containerized and CI/CD database, configured via `DATABASE_URL` (`dj-database-url` + `psycopg[binary]`), while retaining **SQLite** as a zero-setup local fallback when `DATABASE_URL` is omitted.
- **Rationale**:
  - PostgreSQL provides true concurrent writes, transactional safety (`transaction.atomic()`), persistent connections (`CONN_MAX_AGE`), native `JSONB` storage for chunk metadata, structured answer citations, and `QueryLog` diagnostics, plus `pg_isready` healthchecks in `docker-compose.yml`.
  - GitHub Actions CI runs a `postgres:16-alpine` service container so migrations, constraints, JSON queries, and retrieval queries are continuously verified against real PostgreSQL rather than SQLite-only behavior.
  - Choosing `postgres:16-alpine` over `pgvector/pgvector:pg16` keeps container pull/startup times fast (~80 MB image) and avoids coupling schema migrations to database extensions when vanilla managed Postgres is used, while still leaving `pgvector` pluggable as an optional retriever service in `qa/retrieval/` later.
- **Alternatives Considered**:
  - *SQLite everywhere*: Rejected for Docker/production readiness due to write locking and missing `JSONB` indexing.
  - *Mandatory `pgvector` extension in base schema*: Deferred to an optional pluggable retriever backend to keep core migrations portable and simple per `پروژه LLM.pdf`.

## 2. Retrieval & Reranking Pipeline (Persian + English Hybrid RAG)

- **Decision**: Implement a pure-Python/lightweight hybrid retriever (`HybridRetriever`) combining:
  1. **Persian & English Text Normalization** (`core/text_utils.py`): Unicode NFC normalization, Arabic-to-Persian character folding (`ي→ی`, `ك→ک`, `ة→ه`), zero-width non-joiner (`\u200c`) normalization, diacritic stripping, and bilingual tokenization.
  2. **Lexical Scoring**: BM25 (`rank-bm25`) + TF-IDF cosine similarity (`scikit-learn` `TfidfVectorizer` with character/word n-grams configurable in `config/rag.json`).
  3. **Optional Dense Embedding Similarity**: Pluggable `BaseEmbeddingProvider` interface; when configured, computes cosine similarity over dense vectors and blends via configurable weights (`bm25_weight`, `tfidf_weight`, `embedding_weight` in `config/rag.json`).
  4. **Metadata Filtering**: Pre-filters `DocumentChunk` queryset by `document_ids`, `language`, or JSON metadata tags (`metadata__contains` / key-value filters).
  5. **Lightweight Reranking**: Score fusion + exact-phrase/query-term coverage boost + per-document diversity penalty so top-k chunks include distinct supporting passages with deterministic `score` values for citations.
- **Rationale**: Delivers genuine advanced retrieval (hybrid lexical + optional semantic + metadata filtering + reranking) with accurate Persian/English handling, sub-second execution, and a slim Docker image without multi-gigabyte PyTorch/CUDA downloads.
- **Alternatives Considered**:
  - *Bundling `sentence-transformers` + `torch` in Docker*: Rejected as default due to 2+ GB image size and slow cold-start model downloads; supported cleanly via the `BaseEmbeddingProvider` plugin contract.

## 3. LangChain & OpenRouter Free LLM Orchestration

- **Decision**: Use `langchain-openai`'s `ChatOpenAI` wrapped inside `OpenRouterLLMProvider(BaseLLMProvider)` pointing to `OPENROUTER_BASE_URL` (default `https://openrouter.ai/api/v1` via env/JSON), using `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` from environment variables.
- **Rationale**: Satisfies the mandatory LangChain requirement in `پروژه LLM.pdf` and Constitution Principle I/II while enabling seamless switching between OpenRouter free models (`https://openrouter.ai/collections/free-models`) and clean mocking (`FakeListChatModel` / custom `BaseChatModel`) during offline TDD and CI runs.
- **Prompting & Grounding**: Prompt templates live in external `config/prompts.json` (not hardcoded in Python) and instruct the LangChain `ChatPromptTemplate` pipeline to:
  - Answer strictly using retrieved numbered context blocks `[C1]`, `[C2]`, ...
  - Respond in the requested/active language (`fa` or `en`).
  - Explicitly return the configured localized "answer not found in documents" message when context is insufficient or empty.
  - Cite chunk identifiers in the answer and attach structured citation objects from retrieved chunks.

## 4. Zero Hardcoding, i18n (`fa`/`en`) & Dynamic JSON Themes

- **Decision**:
  - **Configuration**: Externalize operational defaults into `config/rag.json`, `config/prompts.json`, and `config/languages.json`, overridable via `.env` / environment variables and loaded by `core/config_loader.py` with schema validation.
  - **i18n**: Wrap 100% of model `verbose_name`/`help_text`, Admin labels/actions, template text, and API error messages in Django `gettext_lazy` / `gettext`. Compile `.po` catalogs in `locale/fa/LC_MESSAGES/django.po` and `locale/en/LC_MESSAGES/django.po` via `django-admin compilemessages` during Docker build and CI.
  - **Theming**: Store `themes/night.json` ("Arcane Archive") and `themes/day.json` ("Morning Archive") with palette colors and font families (`Vazirmatn`, `Inter`, `JetBrains Mono`). Inject active theme tokens as CSS custom properties (`--gozare-*`) via `core/context_processors.py` and render inside `templates/admin/base_site.html` + `static/admin/css/gozare_theme.css`.
  - **Admin Switchers**: Provide dedicated header controls in `templates/admin/base_site.html` posting to `/admin-preferences/language/` and `/admin-preferences/theme/` (persisting in Django session and optional user cookie/session state) so admins can toggle `fa`/`en` and `day`/`night` from any Admin screen.

## 5. Test-Driven Development (TDD) & GitHub Actions CI/CD

- **Decision**: Enforce strict Red-Green-Refactor TDD using `pytest`, `pytest-django`, `pytest-cov`, and `ruff`, automated by `.github/workflows/ci.yml`:
  - **Test Layers**:
    - `tests/unit/`: Config loaders, Persian text normalization, DOCX parser, LangChain chunker, BM25/TF-IDF hybrid retriever & reranker, service registry, theme/i18n helpers.
    - `tests/contract/`: REST API schemas, DRF error envelope localization (`fa`/`en`), `drf-spectacular` OpenAPI schema generation & validation, service interface compliance.
    - `tests/integration/`: End-to-end ingestion -> retrieval -> LangChain RAG -> citation & `QueryLog` persistence, Admin views & language/theme switchers, PostgreSQL queries.
  - **CI Pipeline (`.github/workflows/ci.yml`)**:
    1. `lint`: `ruff check .` and `ruff format --check .`
    2. `django-checks`: `compilemessages`, `manage.py check`, `manage.py makemigrations --check --dry-run`, OpenAPI schema check
    3. `test-postgres`: Run `pytest --cov` against `postgres:16-alpine` service container
    4. `docker-smoke`: Build image and validate `docker compose` startup + `/api/health/` HTTP 200
- **Alternatives Considered**:
  - *Django `unittest` runner only*: Rejected in favor of `pytest-django` for cleaner parametrized fixtures, clearer TDD failure output, and coverage reporting.

## 6. Brand Identity, SVG Assets & Self-Hosted Typography

- **Banner & Logos**: Because `.github/muscles/generate-banner.cjs` from `Alex_ACT_Edition` is absent in this repo, `assets/banner-gozare.svg` (`1200×300`) was authored directly as a self-contained GitHub-safe SVG matching the `alex-banner-generation` visual system (`#0f172a` canvas, 4px `#6366f1` accent bar, `56px` `#f1f5f9` title, `18px` `#94a3b8` subtitle, `100px` `EDITION` watermark, zero `<style>` tags, `<title>` + `aria-label`). Unified platform marks `assets/logo-mark.svg` (Admin header icon + `<link rel="icon">`) and `assets/logo-gozare.svg` (horizontal lockup) plus PM brand guidelines (`docs/BRANDING.md`) establish one cohesive visual identity across README, Admin, and docs.
- **Self-Hosted Fonts (`assets/fonts/`)**: Rather than relying on external CDN font requests inside Dockerized or offline environments, Django serves the project's self-hosted `Pelak` geometric Persian/Latin family (`300`–`900` `.woff2`/`.ttf`), `JetBrainsMono-Regular.woff2`, and `material-symbols-outlined.woff2` directly from `assets/fonts/` via `STATICFILES_DIRS` and `@font-face` declarations driven by `themes/*.json` (with `Vazirmatn`/`Inter`/system fallbacks).
