# Tasks: Gozare (گزاره) — Bilingual Document Q&A System

**Input**: Design documents from `/specs/001-gozare-doc-qa/`

**Prerequisites**: [plan.md](file:///c:/Users/Mohammad/.antigravity-profiles/trinity/home/Desktop/gozare/specs/001-gozare-doc-qa/plan.md), [spec.md](file:///c:/Users/Mohammad/.antigravity-profiles/trinity/home/Desktop/gozare/specs/001-gozare-doc-qa/spec.md), [research.md](file:///c:/Users/Mohammad/.antigravity-profiles/trinity/home/Desktop/gozare/specs/001-gozare-doc-qa/research.md), [data-model.md](file:///c:/Users/Mohammad/.antigravity-profiles/trinity/home/Desktop/gozare/specs/001-gozare-doc-qa/data-model.md), [contracts/](file:///c:/Users/Mohammad/.antigravity-profiles/trinity/home/Desktop/gozare/specs/001-gozare-doc-qa/contracts/api-openapi.yaml), [quickstart.md](file:///c:/Users/Mohammad/.antigravity-profiles/trinity/home/Desktop/gozare/specs/001-gozare-doc-qa/quickstart.md)

**Tests**: MANDATORY (Red-Green-Refactor Test-Driven Development requested; every feature phase writes failing tests FIRST, verifies failure, then implements).

**Organization**: Tasks are grouped by user story (`US1`–`US5`) to enable independent implementation, TDD verification, and incremental delivery.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`–`[US5]`) used strictly inside user story phases
- Every task includes exact repository-relative file paths

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Initialize project dependencies, externalized JSON configs, environment template, and CI/CD pipeline skeleton.

- [X] T001 Create dependency manifest with Django 5.1+, DRF, drf-spectacular, LangChain (`langchain`, `langchain-openai`, `langchain-text-splitters`), `python-docx`, `rank-bm25`, `scikit-learn`, `psycopg[binary]`, `dj-database-url`, `gunicorn`, `whitenoise`, `pytest-django`, `pytest-cov`, and `ruff` in `requirements.txt`
- [X] T002 [P] Configure `pytest`, `pytest-django`, coverage thresholds, and `ruff` lint/format rules in `pyproject.toml`
- [X] T003 [P] Create environment variable template covering `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DATABASE_URL`, `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`, `GOZARE_DEFAULT_LANGUAGE`, and `GOZARE_DEFAULT_THEME` in `.env.example`
- [X] T004 [P] Externalize chunking (`chunk_size`, `chunk_overlap`), retrieval weights (`bm25_weight`, `tfidf_weight`, `embedding_weight`, `top_k`, `max_top_k`, `max_question_length`), upload limits, and OpenRouter default endpoint/timeout into `config/rag.json`
- [X] T005 [P] Externalize grounded RAG system/user prompt templates and localized `fa`/`en` not-found messages into `config/prompts.json`
- [X] T006 [P] Externalize supported language catalog (`fa` RTL and `en` LTR metadata) into `config/languages.json`
- [X] T007 [P] Create GitHub Actions CI/CD workflow running `ruff check`, `ruff format --check`, `compilemessages`, `makemigrations --check --dry-run`, `pytest --cov` against a `postgres:16-alpine` service container, OpenAPI schema validation, and Docker Compose health smoke check in `.github/workflows/ci.yml`
- [X] T065 [P] Create unified SVG platform logo (`assets/logo-gozare.svg`), icon mark/favicon (`assets/logo-mark.svg`), aligned hero banner (`assets/banner-gozare.svg`), 4 themed README architecture/pipeline diagrams (`assets/system-architecture.svg`, `assets/user-journey.svg`, `assets/rag-pipeline.svg`, `assets/service-extensibility.svg`), and PM brand guidelines (`docs/BRANDING.md`) covering self-hosted `Pelak`, `JetBrains Mono`, and `Material Symbols Outlined` fonts in `assets/fonts/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core Django project, PostgreSQL/SQLite database wiring, JSON config loaders, ServiceRegistry, localized error handling, and pytest harness required before all user stories.

**⚠️ CRITICAL**: No user story implementation begins until these foundational tasks and their TDD smoke tests pass.

- [X] T008 Initialize Django project entrypoints (`manage.py`, `gozare/__init__.py`, `gozare/wsgi.py`, `gozare/asgi.py`) and initial URL routing shell in `gozare/urls.py`
- [X] T009 Implement environment- and JSON-driven settings (PostgreSQL 16 via `DATABASE_URL` with `CONN_MAX_AGE` and SQLite local fallback, `LOCALE_PATHS`, `STATICFILES_DIRS` serving `static/` and `assets/`, DRF, `drf-spectacular`, `GOZARE_SERVICES` registry map) in `gozare/settings.py`
- [X] T010 [P] Write failing TDD unit tests for JSON config validation (`rag.json`, `prompts.json`, `languages.json`, `themes/*.json`) and lazy `ServiceRegistry` resolution/errors in `tests/unit/test_core_registry_and_config.py`
- [X] T011 [P] Write failing TDD unit tests for Persian/Arabic character normalization (`ي→ی`, `ك→ک`, ZWNJ, diacritic stripping) and bilingual tokenization in `tests/unit/test_text_utils.py`
- [X] T012 Implement schema-validated JSON loaders (`load_rag_config`, `load_prompts_config`, `load_languages_config`, `load_themes`) in `core/config_loader.py` (green for T010)
- [X] T013 [P] Implement generic lazy `ServiceRegistry` supporting dotted-path imports and explicit class registration in `core/registry.py` (green for T010)
- [X] T014 [P] Implement Persian/English text normalization and bilingual tokenizer in `core/text_utils.py` (green for T011)
- [X] T015 [P] Implement localized DRF custom exception handler returning the uniform `{error: {code, message, details}}` envelope in `core/exceptions.py`
- [X] T016 [P] Configure shared pytest fixtures (`api_client`, `admin_client`, sample `.docx` byte generator, deterministic `FakeListChatModel` LLM provider) in `tests/conftest.py`

**Checkpoint**: Foundation ready — `pytest tests/unit/test_core_* tests/unit/test_text_utils.py` passes and `python manage.py check` succeeds.

---

## Phase 3: User Story 1 - Document Management & DOCX Ingestion (Priority: P1) 🎯 MVP

**Goal**: Enable administrators and API clients to create, edit, delete, and upload `.docx` documents, store full document text verbatim, and atomically split text into ordered `DocumentChunk` records via LangChain.

**Independent Test**: Run `pytest tests/unit/test_docx_parser.py tests/unit/test_chunking.py tests/contract/test_documents_api.py tests/integration/test_document_ingestion.py` and verify full `.docx` upload, full-text preservation, chunk creation, edit re-indexing, error state on invalid files, and Admin inline chunk display.

### Tests for User Story 1 (TDD — Write FIRST & Verify FAIL) ⚠️

> **NOTE**: Write these tests FIRST and confirm they FAIL before writing models/parsers/services/views.

- [X] T017 [P] [US1] Write failing unit tests for `BaseDocumentParser`, `DocxDocumentParser` (paragraphs, tables, Persian/English text, invalid file error), and `PlainTextDocumentParser` in `tests/unit/test_docx_parser.py`
- [X] T018 [P] [US1] Write failing unit tests for LangChain chunking offsets, `chunk_size`/`chunk_overlap` from `config/rag.json`, and `DocumentIngestionService` atomic transitions (`pending -> processing -> ready | failed`) in `tests/unit/test_chunking_and_ingestion.py`
- [X] T019 [P] [US1] Write failing API contract tests for `POST/GET/PUT/PATCH/DELETE /api/documents/` and `POST /api/documents/{id}/upload/` (JSON, multipart `.docx`, validation errors, pagination) in `tests/contract/test_documents_api.py`
- [X] T020 [P] [US1] Write failing integration tests covering Admin document CRUD, inline chunks, re-index action, and cascading delete in `tests/integration/test_document_admin.py`

### Implementation for User Story 1

- [X] T021 [P] [US1] Create `Document` (`id` UUID PK, `title` CharField max_length=255 db_index=True, `source_type` choices=['docx','text'], `source_file` FileField, `full_text` TextField, `language` choices=['fa','en','auto'] db_index=True, `metadata` JSONField, `ingestion_status` choices=['pending','processing','ready','failed'] db_index=True, `ingestion_error` TextField, `chunk_count` PositiveIntegerField, `checksum` CharField max_length=64 db_index=True, timestamps, `(ingestion_status, language)` index) and `DocumentChunk` (`id` UUID PK, `document` FK CASCADE, `chunk_index` PositiveIntegerField, `content` TextField, `normalized_content` TextField, `char_start`/`char_end`, `token_estimate`, `metadata` JSONField, `embedding` JSONField nullable, `UniqueConstraint(fields=['document', 'chunk_index'], name='uniq_document_chunk_index')`) models in `documents/models.py` and generate initial migrations in `documents/migrations/0001_initial.py`
- [X] T022 [P] [US1] Define `BaseDocumentParser` and `ParsedDocument` contracts in `documents/parsers/base.py`
- [X] T023 [P] [US1] Implement `DocxDocumentParser` extracting paragraphs, table rows, and core properties via `python-docx` in `documents/parsers/docx_parser.py`
- [X] T024 [P] [US1] Implement `PlainTextDocumentParser` in `documents/parsers/text_parser.py`
- [X] T025 [US1] Implement LangChain `RecursiveCharacterTextSplitter` wrapper configured from `config/rag.json` in `documents/services/chunking.py`
- [X] T026 [US1] Implement `DocumentIngestionService` (resolve parser via `ServiceRegistry`, extract and preserve `full_text`, compute SHA-256 `checksum`, create normalized `DocumentChunk` rows inside `transaction.atomic()`, record `ready`/`failed` state) in `documents/services/ingestion.py` (depends on T021–T025)
- [X] T027 [US1] Implement DRF serializers validating `.docx` extension, file size limits, and multipart JSON metadata in `documents/serializers.py`
- [X] T028 [US1] Implement `DocumentViewSet` (CRUD, filtering by `ingestion_status`/`language`, search, and `@action upload`) in `documents/views.py` and wire `/api/documents/` in `gozare/urls.py`
- [X] T029 [US1] Implement `DocumentAdmin` with `DocumentChunkInline`, ingestion status badges, full-text preview, search/filters, and "Re-index selected documents" admin action in `documents/admin.py`

**Checkpoint**: User Story 1 passes all unit, contract, and integration tests independently (MVP document management + DOCX ingestion ready).

---

## Phase 4: User Story 2 - Grounded Question Answering with Citations & History (Priority: P1) 🎯 MVP

**Goal**: Enable users and admins to submit questions, retrieve and rerank relevant passages via hybrid retrieval, generate strictly grounded LangChain answers with citations (or explicit not-found responses) via OpenRouter, and persist `Question`, `Answer`, and `QueryLog` history.

**Independent Test**: Run `pytest tests/unit/test_hybrid_retriever.py tests/unit/test_llm_and_rag.py tests/contract/test_qa_api.py tests/integration/test_rag_e2e.py` using sample Persian/English chunks and mock `BaseChatModel` to verify retrieval, reranking, grounded answers, citations, not-found behavior, and Q&A history.

### Tests for User Story 2 (TDD — Write FIRST & Verify FAIL) ⚠️

> **NOTE**: Write these tests FIRST and confirm they FAIL before writing models/retrievers/LLM/views.

- [X] T030 [P] [US2] Write failing unit tests for `HybridRetriever` (Persian/English normalization, BM25 + TF-IDF scoring, optional `BaseEmbeddingProvider` blending, metadata filtering by `document_ids`/`language`/`metadata`, and reranking diversity) in `tests/unit/test_hybrid_retriever.py`
- [X] T031 [P] [US2] Write failing unit tests for `OpenRouterLLMProvider`, externalized `ChatPromptTemplate` loader, grounded citation extraction, and empty-context "not found" short-circuit in `tests/unit/test_llm_and_rag.py`
- [X] T032 [P] [US2] Write failing API contract tests for `POST /api/ask/`, `GET /api/questions/`, `GET /api/history/` (pagination, status filters, citation schema, localized 400 validation errors, 503 LLM error logging) in `tests/contract/test_qa_api.py`
- [X] T033 [P] [US2] Write failing integration tests covering end-to-end DOCX ingestion -> `POST /api/ask/` -> `Question`/`Answer`/`QueryLog` persistence and read-only Admin history views in `tests/integration/test_rag_e2e.py`

### Implementation for User Story 2

- [X] T034 [P] [US2] Create `Question` (`id` UUID PK, `text` TextField, `language` CharField max_length=8 default='auto' db_index=True, `filters` JSONField, `top_k` PositiveSmallIntegerField default=5, `submitted_by` FK SET_NULL nullable, `created_at` db_index=True), `Answer` (`id` UUID PK, `question` OneToOneField CASCADE, `text` TextField, `found_in_documents` BooleanField default=True db_index=True, `citations` JSONField, `llm_provider` max_length=64, `model_name` max_length=128, `retriever_name` max_length=64, `created_at` db_index=True), and `QueryLog` (`id` UUID PK, `question` FK CASCADE, `answer` FK SET_NULL nullable, `status` choices=['success','not_found','error'] db_index=True, `retriever_name` max_length=64, `llm_provider` max_length=64, `retrieved_chunk_ids` JSONField, `retrieval_scores` JSONField, `latency_ms` PositiveIntegerField, `error_message` TextField, `created_at` db_index=True) models in `qa/models.py` and generate migrations in `qa/migrations/0001_initial.py`
- [X] T035 [P] [US2] Define `BaseRetriever`, `BaseEmbeddingProvider`, and `RetrievedChunk` contracts in `qa/retrieval/base.py`
- [X] T036 [P] [US2] Implement score fusion, exact-match boost, and per-document diversity reranker in `qa/retrieval/reranker.py`
- [X] T037 [US2] Implement `HybridRetriever` (metadata pre-filtering on `DocumentChunk`, BM25 via `rank-bm25`, TF-IDF via `scikit-learn`, optional `BaseEmbeddingProvider` similarity, rerank delegation) in `qa/retrieval/hybrid.py` (depends on T035, T036)
- [X] T038 [P] [US2] Define `BaseLLMProvider` contract in `qa/llm/base.py`
- [X] T039 [P] [US2] Implement `OpenRouterLLMProvider` using `langchain_openai.ChatOpenAI` with `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`, and request timeouts from env/`config/rag.json` in `qa/llm/openrouter.py`
- [X] T040 [P] [US2] Implement externalized `ChatPromptTemplate` loader reading `config/prompts.json` and formatting numbered context blocks `[C1]..[Cn]` in `qa/services/prompts.py`
- [X] T041 [US2] Implement `QuestionAnsweringService` orchestrating question persistence, `ServiceRegistry` retriever & LLM resolution, LangChain execution, citation construction, localized not-found handling, and `QueryLog` timing/error recording in `qa/services/rag.py` (depends on T034–T040)
- [X] T042 [US2] Implement DRF serializers (`AskRequestSerializer`, `CitationSerializer`, `QuestionSerializer`, `AnswerSerializer`, `HistorySerializer`) validating `top_k` bounds and filter UUIDs in `qa/serializers.py`
- [X] T043 [US2] Implement `AskAPIView`, `QuestionListView`, and `HistoryListView` in `qa/views.py` and wire `/api/ask/`, `/api/questions/`, `/api/history/` in `gozare/urls.py`
- [X] T044 [US2] Implement `QuestionAdmin`, read-only `AnswerAdmin` (formatted citations table), `QueryLogAdmin` (read-only telemetry), and an interactive in-Admin Q&A console view (`templates/admin/qa_console.html`) using `DESIGN.md` CSS custom properties, logical RTL/LTR spacing, and zero emojis or hardcoded colors in `qa/admin.py`

**Checkpoint**: User Stories 1 and 2 pass all tests independently — complete end-to-end RAG Q&A system is functional.

---

## Phase 5: User Story 3 - Bilingual Persian/English Internationalization (Priority: P2)

**Goal**: Provide complete `fa` (RTL) and `en` (LTR) translation coverage across Admin, models, templates, and API errors with a header language switcher and zero hardcoded display copy.

**Independent Test**: Run `pytest tests/unit/test_i18n_catalogs.py tests/integration/test_language_switcher.py`, compile `.po` catalogs with zero missing/fuzzy errors, and verify Admin HTML switches `lang="fa" dir="rtl"` ↔ `lang="en" dir="ltr"` plus localized API errors.

### Tests for User Story 3 (TDD — Write FIRST & Verify FAIL) ⚠️

> **NOTE**: Write these tests FIRST and confirm they FAIL before building middleware/catalogs/views.

- [X] T045 [P] [US3] Write failing unit tests checking that `locale/fa/LC_MESSAGES/django.po` and `locale/en/LC_MESSAGES/django.po` compile cleanly and contain translations for all core UI/error strings in `tests/unit/test_i18n_catalogs.py`
- [X] T046 [P] [US3] Write failing integration tests verifying Admin header language switcher (`POST /admin-preferences/language/`), session persistence, RTL/LTR attributes, `GET /api/languages/`, and localized DRF `Accept-Language: fa` error envelopes in `tests/integration/test_language_switcher.py`

### Implementation for User Story 3

- [X] T047 [US3] Implement language activation and session/cookie persistence middleware reading valid codes from `config/languages.json` in `core/middleware.py`
- [X] T048 [P] [US3] Implement `SetLanguagePreferenceView` (`/admin-preferences/language/`) for safe redirects in `core/views.py` and `LanguagesAPIView` (`GET /api/languages/`) in `qa/views.py`
- [X] T049 [US3] Author complete Persian (`locale/fa/LC_MESSAGES/django.po`) and English (`locale/en/LC_MESSAGES/django.po`) translation catalogs covering all `core`, `documents`, `qa`, Admin templates, and validation errors, and audit all `.py`/`.html` files to eliminate any unwrapped user-facing literal strings

**Checkpoint**: Bilingual `fa` (RTL) and `en` (LTR) UI and API errors pass all tests cleanly.

---

## Phase 6: User Story 4 - Dynamic Day/Night JSON Theming in Django Admin (Priority: P2)

**Goal**: Load Night ("Arcane Archive") and Day ("Morning Archive") themes, self-hosted `Pelak`/`JetBrains Mono`/`Material Symbols Outlined` typography (with `Vazirmatn`/`Inter` fallbacks), and `DESIGN.md` spacing/radius/motion tokens from `themes/*.json` with an interactive Admin header theme switcher verified across `375px` mobile and `1280px` desktop viewports.

**Independent Test**: Run `pytest tests/unit/test_theme_loader.py tests/integration/test_theme_switcher.py`, verify `GET /api/themes/`, dynamic CSS custom properties matching `themes/night.json` and `themes/day.json`, header theme switcher persistence, and `375px`/`1280px` layout without overflow or AI-UI tells.

### Tests for User Story 4 (TDD — Write FIRST & Verify FAIL) ⚠️

> **NOTE**: Write these tests FIRST and confirm they FAIL before writing theme JSONs, context processor, and templates.

- [X] T050 [P] [US4] Write failing unit tests validating `themes/night.json` ("Arcane Archive") and `themes/day.json` ("Morning Archive") schemas against `DESIGN.md` (color tokens including `surface_alt`/`border`/`text_muted`, self-hosted font tokens `Pelak`/`JetBrains Mono`/`Material Symbols Outlined`, 4/8px spacing/radius tokens, and fallback on unknown theme IDs) in `tests/unit/test_theme_loader.py`
- [X] T051 [P] [US4] Write failing integration tests verifying Admin rendered CSS variables match active theme JSON, `POST /admin-preferences/theme/` updates session preference, `GET /api/themes/` returns valid metadata, and Admin templates avoid hardcoded hex colors/emoji icons in `tests/integration/test_theme_switcher.py`

### Implementation for User Story 4

- [X] T052 [P] [US4] Define Night "Arcane Archive" palette (`#0B1026`, `#151A35`, `#10293A`, `#2D375E`, `#6C5CE7`, `#00D9C0`, `#F4B942`, `#F5F3FF`, `#94A3B8`, `#FF6B6B`), spacing/radius scale, and self-hosted font tokens (`Pelak` 300–900, `JetBrains Mono`, `Material Symbols Outlined`, `Vazirmatn`/`Inter` fallbacks) per `DESIGN.md` in `themes/night.json`
- [X] T053 [P] [US4] Define Day "Morning Archive" palette (`#FAF9F6`, `#FFFFFF`, `#F3F2EE`, `#E2E0D8`, `#5A4FCF`, `#00A896`, `#E6A817`, `#1E1E2F`, `#5A5A72`, `#E63946`), spacing/radius scale, and self-hosted font tokens (`Pelak` 300–900, `JetBrains Mono`, `Material Symbols Outlined`, `Vazirmatn`/`Inter` fallbacks) per `DESIGN.md` in `themes/day.json`
- [X] T054 [US4] Implement `core/context_processors.py` injecting active theme JSON tokens, theme choices, language choices, and RTL direction, and add `SetThemePreferenceView` (`/admin-preferences/theme/`) in `core/views.py` and `ThemesAPIView` (`GET /api/themes/`) in `qa/views.py`
- [X] T055 [US4] Implement `templates/admin/base_site.html` (embedding `assets/logo-mark.svg` header mark/favicon, injecting CSS custom properties from active theme JSON, plus header `fa`/`en` and Day/Night switchers with `Material Symbols Outlined` icons and zero emojis) and `static/admin/css/gozare_theme.css` (declaring self-hosted `@font-face` rules from `assets/fonts/`, `DESIGN.md` 4/8px spacing/radius/type scale, hairline dividers avoiding card soup, `prefers-reduced-motion` support, RTL/LTR logical properties, and responsive `375px`/`1280px` rules)
- [X] T066 [P] [US4] Verify static serving of `assets/fonts/` (`Pelak-*`, `JetBrainsMono-Regular.woff2`, `material-symbols-outlined.woff2`), `assets/logo-mark.svg`, and `assets/logo-gozare.svg` plus `@font-face` / favicon rendering in `tests/integration/test_theme_switcher.py`

**Checkpoint**: Django Admin dynamically renders and switches Day/Night JSON themes and `fa`/`en` languages cleanly across `375px` mobile and `1280px` desktop viewports.

---

## Phase 7: User Story 5 - Pluggable Service Extensibility, API Docs & Containerized Operations (Priority: P3)

**Goal**: Verify pluggable service extensibility, expose interactive OpenAPI documentation and health checks, provide reproducible sample `.docx` test fixtures, and run the complete PostgreSQL + Django stack via one `docker compose` command.

**Independent Test**: Run `pytest tests/contract/test_service_extensibility_and_health.py` plus `docker compose up --build -d`, seed sample data, and verify `GET /api/health/` (200), `GET /api/schema/` (valid OpenAPI 3), and `GET /api/docs/` (Swagger UI).

### Tests for User Story 5 (TDD — Write FIRST & Verify FAIL) ⚠️

> **NOTE**: Write these tests FIRST and confirm they FAIL before wiring health/schema/seed/Docker artifacts.

- [X] T056 [P] [US5] Write failing contract tests for `GET /api/health/` (200 healthy, 503 degraded DB), `GET /api/schema/` OpenAPI validity, and registering custom mock `BaseLLMProvider`, `BaseDocumentParser`, and `BaseRetriever` implementations via `ServiceRegistry` in `tests/contract/test_service_extensibility_and_health.py`
- [X] T057 [P] [US5] Write failing integration test for `python manage.py seed_sample_data` verifying idempotent ingestion of sample Persian and English `.docx` files in `tests/integration/test_seed_command.py`

### Implementation for User Story 5

- [X] T058 [US5] Implement `HealthAPIView` (`GET /api/health/` verifying DB connectivity and active registry keys) in `qa/views.py` and mount `SpectacularAPIView`, `SpectacularSwaggerView`, and `SpectacularRedocView` (`/api/schema/`, `/api/docs/`, `/api/redoc/`) in `gozare/urls.py`
- [X] T059 [P] [US5] Create reproducible Persian (`sample_data/sample_fa.docx`) and English (`sample_data/sample_en.docx`) `.docx` test documents with sample queries in `sample_data/README.md` and implement `core/management/commands/seed_sample_data.py`
- [X] T060 [P] [US5] Create production-ready `Dockerfile` (Python 3.12-slim, `gettext`, non-root user, `collectstatic` & `compilemessages`), `entrypoint.sh` (wait for Postgres, `migrate`, `compilemessages`, `collectstatic`), and `docker-compose.yml` (`postgres:16-alpine` with `pg_isready` healthcheck + `web` service + persistent volumes)

**Checkpoint**: Full PostgreSQL + Django + LangChain stack builds and runs cleanly via one command with verified OpenAPI docs, health checks, and sample fixtures.

---

## Phase 8: Polish, Deliverables & Pre-Delivery Verification

**Purpose**: Final documentation, Admin screenshots, PDF compliance audit, technical decision log, and full CI/quickstart validation.

- [X] T061 [P] Author comprehensive `README.md` embedding `assets/banner-gozare.svg`, `assets/logo-gozare.svg`, and architectural diagrams (`assets/system-architecture.svg`, `assets/user-journey.svg`, `assets/rag-pipeline.svg`, `assets/service-extensibility.svg`), linking `DESIGN.md` and `docs/BRANDING.md`, quickstart Docker/local setup steps, API overview, sample test workflow, "How to add a new service" registry tutorial (LLM, Parser, Retriever/Embedding), and technical decision log / limitations (zero AI marketing filler)
- [X] T062 Capture Django Admin screenshots verified at `1280px` desktop and `375px` mobile covering Persian RTL + Night ("Arcane Archive"), English LTR + Day ("Morning Archive"), inline document chunks, and read-only Q&A answer/citations views into `assets/screenshots/` and link them in `README.md`
- [X] T063 Run full local TDD & CI parity check (`ruff check .`, `ruff format --check .`, `manage.py check`, `manage.py makemigrations --check --dry-run`, `manage.py spectacular --validate`, `pytest --cov`), plus `docker compose up --build` quickstart validation from `specs/001-gozare-doc-qa/quickstart.md`
  - **Result**: ruff ✅ (74 files, all checks passed) · django check ✅ (0 issues) · makemigrations ✅ (no changes) · spectacular ✅ (0 errors, 0 warnings after adding `ENUM_NAME_OVERRIDES`) · pytest ✅ (43 passed, 93.85% coverage ≥ 85% threshold)
- [X] T064 Self-review all deliverables against `پروژه LLM.pdf` checklist, `.specify/memory/constitution.md` v1.0.0, and `DESIGN.md` / anti-slop verification ledger before zip packaging / presentation
  - **پروژه LLM.pdf checklist**: source code ✅ · Dockerfile ✅ · docker-compose.yml ✅ · .env.example ✅ · README (setup + extensibility guide) ✅ · API docs (Swagger UI + ReDoc) ✅ · screenshots (9 × desktop + mobile) ✅ · sample data (sample_fa.docx + sample_en.docx + seed command) ✅
  - **Constitution v1.0.0**: Principle I (TDD Red-Green-Refactor) ✅ · Principle II (no Django SPA) ✅ · Principle III (ServiceRegistry pluggability) ✅ · Principle IV (zero hardcoded display copy) ✅ · Principle V (DESIGN.md tokens only) ✅
  - **i18n SC-002 audit**: 89 missing Persian strings identified and added to `locale/fa/LC_MESSAGES/django.po`; plural forms correctly mapped via `msgid_plural`; total catalog now covers all model verbose_names, help_texts, choice labels, admin fieldset titles, action strings, validation errors, and config loader errors

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Immediate start; `T002`–`T007` run in parallel after/alongside `T001`.
- **Foundational (Phase 2)**: Depends on Setup (`T001`–`T006`); **BLOCKS** all user stories (`US1`–`US5`).
- **User Story 1 (Phase 3, P1)**: Depends on Phase 2; delivers core `Document`/`DocumentChunk` catalog and `.docx` ingestion.
- **User Story 2 (Phase 4, P1)**: Depends on Phase 2 and `DocumentChunk` model (`T021`) from US1; tests (`T030`–`T033`) can be authored immediately once Phase 2 finishes.
- **User Story 3 (Phase 5, P2)**: Depends on Phase 2; final `.po` audit (`T049`) completes after US1/US2/US4 strings exist.
- **User Story 4 (Phase 6, P2)**: Depends on Phase 2; integrates cleanly with US3 header switcher inside `templates/admin/base_site.html`.
- **User Story 5 (Phase 7, P3)**: Depends on US1 + US2 registries/models; wraps OpenAPI, health checks, seed fixtures, and Docker Compose.
- **Polish (Phase 8)**: Depends on Phases 3–7 completion.

### Within Each User Story (Strict TDD)

1. Write unit/contract/integration tests FIRST → run `pytest` and verify tests **FAIL** (Red).
2. Implement models and migrations → services/registries → serializers/views/admin (Green).
3. Refactor for simplicity, zero hardcoding, and `gettext_lazy` coverage → re-run `pytest` + `ruff` (Refactor).

### Parallel Opportunities

- Phase 1: `T002`, `T003`, `T004`, `T005`, `T006`, `T007` run in parallel.
- Phase 2: `T010`, `T011`, `T015`, `T016` run in parallel; `T012`, `T013`, `T014` run in parallel.
- Within US1: `T017`–`T020` (tests) run in parallel; `T021`–`T024` run in parallel.
- Within US2: `T030`–`T033` (tests) run in parallel; `T034`, `T035`, `T036`, `T038`, `T039`, `T040` run in parallel.
- Within US4: `T050`–`T051` (tests) and `T052`–`T053` (theme JSONs) run in parallel.
- Within US5: `T056`–`T057` (tests) and `T059`–`T060` (fixtures & Docker) run in parallel.

---

## Parallel Example: User Story 1 (TDD Cycle)

```bash
# 1. RED — Author all US1 tests in parallel and confirm pytest fails:
Task: "T017 [P] [US1] Unit tests for DocxDocumentParser in tests/unit/test_docx_parser.py"
Task: "T018 [P] [US1] Unit tests for chunking & ingestion in tests/unit/test_chunking_and_ingestion.py"
Task: "T019 [P] [US1] Contract tests for /api/documents/ in tests/contract/test_documents_api.py"
Task: "T020 [P] [US1] Integration tests for DocumentAdmin in tests/integration/test_document_admin.py"

# 2. GREEN — Implement parallel US1 building blocks:
Task: "T021 [P] [US1] Document & DocumentChunk models in documents/models.py"
Task: "T022 [P] [US1] BaseDocumentParser contract in documents/parsers/base.py"
Task: "T023 [P] [US1] DocxDocumentParser in documents/parsers/docx_parser.py"
Task: "T024 [P] [US1] PlainTextDocumentParser in documents/parsers/text_parser.py"
```

---

## Implementation Strategy

### MVP First (Phase 1 + Phase 2 + US1 + US2)

1. Complete Phase 1 (Setup + `.github/workflows/ci.yml` + JSON configs) and Phase 2 (Foundational core, Postgres/SQLite config, `ServiceRegistry`, text normalization).
2. Complete Phase 3 (US1: Document CRUD + `.docx` ingestion + LangChain chunking).
3. Complete Phase 4 (US2: Hybrid retrieval + reranker + OpenRouter LangChain RAG + citations + Q&A history).
4. **STOP and VALIDATE**: Verify end-to-end TDD suite passes for ingestion, retrieval, grounded answers, and history.

### Full Feature & Deliverable Delivery

1. Add Phase 5 (US3: Full `fa`/`en` i18n catalogs + Admin header language switcher).
2. Add Phase 6 (US4: Day/Night JSON themes + Admin header theme switcher).
3. Add Phase 7 (US5: `/api/health/`, OpenAPI docs, sample `.docx` seed command, Docker Compose + PostgreSQL 16).
4. Complete Phase 8 (README with banner + extensibility guide, Admin screenshots, CI parity check, PDF self-review).
