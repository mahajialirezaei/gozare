# Implementation Plan: Gozare (گزاره) — Bilingual Document Q&A System

**Branch**: `001-gozare-doc-qa` | **Date**: 2026-11-27 | **Spec**: [spec.md](file:///c:/Users/Mohammad/.antigravity-profiles/trinity/home/Desktop/gozare/specs/001-gozare-doc-qa/spec.md)

**Input**: Feature specification from `/specs/001-gozare-doc-qa/spec.md`

## Summary

Build **Gozare (گزاره)**, a containerized Django + Django REST Framework + LangChain document Q&A system where Django Admin is the sole UI. Administrators upload `.docx` or plain-text documents, persist complete document texts and LangChain-split chunks, and run grounded Q&A backed by a bilingual (`fa`/`en`) hybrid retriever (Persian-normalized BM25 + TF-IDF cosine + optional pluggable embeddings + metadata filtering + reranking) and OpenRouter free-tier LLMs. Every user-facing string loads from Django `.po`/`.mo` catalogs, Day ("Morning Archive") and Night ("Arcane Archive") themes load dynamically from `themes/*.json`, all operational settings load from `.env` and `config/*.json`, PostgreSQL 16 serves as the primary container/CI database (with SQLite local fallback), and a pluggable `ServiceRegistry` decouples parsers, retrievers, embeddings, and LLMs under strict TDD and GitHub Actions CI/CD.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: Django 5.1+, Django REST Framework, `drf-spectacular`, `langchain`, `langchain-openai`, `langchain-text-splitters`, `python-docx`, `rank-bm25`, `scikit-learn`, `psycopg[binary]`, `dj-database-url`, `gunicorn`, `whitenoise`

**Storage**: PostgreSQL 16 (`postgres:16-alpine` via `DATABASE_URL` in Docker Compose and GitHub Actions CI, utilizing `JSONB`, persistent connections, and B-tree/composite indexes) with zero-setup SQLite fallback for local development; uploaded `.docx` files on configurable `MEDIA_ROOT` volume

**Testing**: Strict Red-Green-Refactor TDD via `pytest`, `pytest-django`, `pytest-cov`, `ruff`, and deterministic mock `BaseChatModel` (`FakeListChatModel`) for offline/CI LLM tests

**Target Platform**: Docker (`linux/amd64` / `linux/arm64` Python 3.12-slim with `gettext`) orchestrated via `docker-compose.yml`; GitHub Actions Ubuntu CI runners

**Project Type**: Containerized Django web application + REST API + Django Admin UI (no separate SPA frontend)

**Performance Goals**: Sub-500ms local hybrid retrieval over typical corpus sizes (hundreds of chunks); bounded `top_k` and chunk limits from `config/rag.json`; non-blocking HTTP timeouts for upstream OpenRouter calls

**Constraints**: Zero hardcoded secrets, endpoints, magic constants, colors, or UI strings; mandatory Django + LangChain + Docker + Django Admin UI (`پروژه LLM.pdf`); `fa` (RTL) + `en` (LTR) full i18n; JSON-driven Day/Night themes

**Scale/Scope**: Single-tenant or small-team document repository (up to thousands of chunks per corpus) designed for clarity, extensibility, and live demonstration

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Pre-Research Gate | Post-Design Verification |
|-----------|-------------------|--------------------------|
| **I. Django & LangChain Core Architecture** | Django + DRF + Django Admin only (no SPA); LangChain splitters, prompts, chat models | Verified across `gozare/`, `documents/`, `qa/`, and `templates/admin/` |
| **II. Grounded RAG & Pluggable Service Extensibility** | Grounded context prompt + not-found reply + citations; `ServiceRegistry` for LLM/Parser/Retriever/Embedding; OpenRouter free-tier default | Verified in `contracts/service-interfaces.md`, `qa/retrieval/hybrid.py`, `qa/llm/openrouter.py`, `documents/parsers/` |
| **III. Zero Hardcoding & Externalized Configuration** | All secrets/URLs/models/chunking/top-k/themes in `.env`, `config/*.json`, `themes/*.json` | Verified in `core/config_loader.py`, `config/rag.json`, `config/prompts.json`, `config/languages.json`, `themes/*.json` |
| **IV. Bilingual i18n & Accessible Themed Admin** | `gettext`/`gettext_lazy` across models/admin/views/errors; `fa`/`en` catalogs; Admin header language + Day/Night switchers | Verified in `core/middleware.py`, `core/context_processors.py`, `core/views.py`, `core/exceptions.py`, `templates/admin/base_site.html` |
| **V. Simplicity, Containerized Reproducibility & Test Discipline** | Clean single-purpose modules, one-command `docker compose up --build`, PostgreSQL in Docker + SQLite local fallback, automated TDD tests + CI/CD | Verified in `Dockerfile`, `docker-compose.yml`, `pyproject.toml`, `.github/workflows/ci.yml`, `tests/` |

*Result*: **PASS** (zero constitution violations).

## Project Structure

### Documentation (this feature)

```text
specs/001-gozare-doc-qa/
├── plan.md                        # This implementation plan (/speckit-plan)
├── research.md                    # Phase 0 architectural & database research
├── data-model.md                  # Phase 1 ORM models, constraints, indexes, ERD
├── quickstart.md                  # Phase 1 end-to-end validation scenarios
├── checklists/
│   └── requirements.md            # Spec validation checklist
├── contracts/
│   ├── api-openapi.yaml           # OpenAPI 3.0.3 API specification
│   └── service-interfaces.md      # Pluggable ServiceRegistry & base contracts
└── tasks.md                       # Phase 2 TDD & CI/CD task breakdown (/speckit-tasks)
```

### Source Code (repository root)

```text
gozare/                            # Repository root
├── .github/
│   └── workflows/
│       └── ci.yml                 # GitHub Actions CI/CD (ruff, i18n, migrations, pytest+Postgres, schema, Docker smoke)
├── assets/
│   ├── banner-gozare.svg          # 1200x300 project banner (alex-banner-generation spec)
│   ├── logo-gozare.svg            # Horizontal SVG brand lockup (Gozare · گزاره)
│   ├── logo-mark.svg              # Standalone SVG icon mark & favicon
│   ├── system-architecture.svg    # 01 / System architecture diagram for README
│   ├── user-journey.svg           # 02 / Document-to-answer journey diagram for README
│   ├── rag-pipeline.svg           # 03 / Hybrid RAG pipeline diagram for README
│   ├── service-extensibility.svg  # 04 / Pluggable registry, theming & CI/CD diagram for README
│   ├── fonts/                     # Self-hosted Pelak (300-900), JetBrains Mono, Material Symbols Outlined
│   └── screenshots/               # Admin UI screenshots (fa/en, day/night)
├── docs/
│   └── BRANDING.md                # PM brand positioning, logo usage, color & typography guidelines
├── config/
│   ├── rag.json                   # Externalized chunking, retrieval weights, top-k, OpenRouter defaults
│   ├── prompts.json               # Externalized grounded RAG prompts & localized fallback templates
│   └── languages.json             # Externalized language metadata (fa RTL, en LTR)
├── themes/
│   ├── night.json                 # "Arcane Archive" dark palette & fonts
│   └── day.json                   # "Morning Archive" light palette & fonts
├── locale/
│   ├── fa/LC_MESSAGES/django.po   # Persian translation catalog
│   └── en/LC_MESSAGES/django.po   # English translation catalog
├── sample_data/
│   ├── sample_fa.docx             # Persian sample DOCX document
│   ├── sample_en.docx             # English sample DOCX document
│   └── README.md                  # Sample questions & expected grounded citations
├── gozare/                        # Django project configuration
│   ├── __init__.py
│   ├── settings.py                # Env + JSON-driven settings (Postgres/SQLite, i18n, DRF, Spectacular, Registries)
│   ├── urls.py                    # Root URLs (Admin, switchers, /api/, /api/schema/, /api/docs/)
│   ├── wsgi.py
│   └── asgi.py
├── core/                          # Cross-cutting infrastructure & registries
│   ├── __init__.py
│   ├── config_loader.py           # JSON schema-checked loaders for config/*.json & themes/*.json
│   ├── context_processors.py      # Injects active theme tokens, theme list, language list, RTL flag
│   ├── exceptions.py              # Localized uniform DRF error envelope
│   ├── middleware.py              # Session/user language & theme activation middleware
│   ├── registry.py                # Generic lazy ServiceRegistry factory
│   ├── text_utils.py              # Persian/English normalization & tokenization
│   ├── views.py                   # Admin header switcher views (language & theme)
│   └── management/
│       └── commands/
│           └── seed_sample_data.py
├── documents/                     # Document CRUD, DOCX parsing, LangChain chunking
│   ├── __init__.py
│   ├── admin.py                   # DocumentAdmin + DocumentChunkInline + re-index action
│   ├── apps.py
│   ├── models.py                  # Document, DocumentChunk
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── base.py                # BaseDocumentParser & ParsedDocument
│   │   ├── docx_parser.py         # python-docx parser (paragraphs + tables)
│   │   └── text_parser.py         # UTF-8 plain-text parser
│   ├── services/
│   │   ├── __init__.py
│   │   ├── chunking.py            # LangChain RecursiveCharacterTextSplitter wrapper
│   │   └── ingestion.py           # Atomic parse -> full_text -> split -> DocumentChunk pipeline
│   ├── serializers.py
│   └── views.py                   # DocumentViewSet + POST /api/documents/{id}/upload/
├── qa/                            # Retrieval, LangChain LLM orchestration, Q&A history
│   ├── __init__.py
│   ├── admin.py                   # QuestionAdmin, AnswerAdmin (read-only + citations), QueryLogAdmin, Admin Q&A Console
│   ├── apps.py
│   ├── models.py                  # Question, Answer, QueryLog
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── base.py                # BaseLLMProvider contract
│   │   └── openrouter.py          # OpenRouter ChatOpenAI provider
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── base.py                # BaseRetriever, BaseEmbeddingProvider, RetrievedChunk
│   │   ├── hybrid.py              # BM25 + TF-IDF + optional embeddings + metadata filter + rerank
│   │   └── reranker.py            # Score fusion & per-document diversity reranker
│   ├── services/
│   │   ├── __init__.py
│   │   ├── prompts.py             # Externalized LangChain ChatPromptTemplate loader
│   │   └── rag.py                 # QuestionAnsweringService (retrieve -> prompt -> LLM -> cite -> QueryLog)
│   ├── serializers.py
│   └── views.py                   # AskAPIView, QuestionListView, HistoryListView, HealthAPIView, Languages/Themes views
├── templates/
│   └── admin/
│       ├── base_site.html         # Dynamic JSON theme CSS variables + header fa/en & Day/Night switchers
│       └── qa_console.html        # In-Admin interactive question testing view with citations
├── static/
│   └── admin/
│       └── css/
│           └── gozare_theme.css   # Self-hosted Pelak/JetBrains Mono/Material Symbols + 4/8px spacing + RTL/LTR + 375px/1280px responsive rules
├── tests/
│   ├── conftest.py
│   ├── unit/
│   ├── contract/
│   └── integration/
├── .gitignore
├── .env.example
├── DESIGN.md                      # UI design contract (palette, type scale, 4/8px spacing, radius, motion, 375px/1280px gate, visual intent)
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
├── manage.py
├── pyproject.toml
├── requirements.txt
└── README.md
```

**Structure Decision**: A clean 3-app Django layout (`core`, `documents`, `qa`) inside the repository root maximizes readability and modularity without microservice overhead, cleanly isolating cross-cutting config/i18n/theming/registry (`core`), document lifecycle & parsers (`documents`), and retrieval/LangChain/LLM/history (`qa`), while mapping directly to unit/contract/integration TDD test suites and GitHub Actions CI/CD.

## Complexity Tracking

No Constitution Check violations require justification.
