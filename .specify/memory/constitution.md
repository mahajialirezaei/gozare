<!--
Sync Impact Report
- Version change: unratified template -> 1.0.0 (initial ratification)
- Modified principles (populated from template):
  - PRINCIPLE_1_NAME -> I. Django & LangChain Core Architecture (NON-NEGOTIABLE)
  - PRINCIPLE_2_NAME -> II. Grounded RAG & Pluggable Service Extensibility
  - PRINCIPLE_3_NAME -> III. Zero Hardcoding & Externalized Configuration (NON-NEGOTIABLE)
  - PRINCIPLE_4_NAME -> IV. Bilingual Internationalization (i18n) & Accessible Themed Admin
  - PRINCIPLE_5_NAME -> V. Simplicity, Containerized Reproducibility & Test Discipline
- Added sections (populated from template):
  - Technical Stack & Deliverables Constraints (from SECTION_2_NAME)
  - Development Workflow & Quality Gates (from SECTION_3_NAME)
- Removed sections: None
- Template alignment check:
  - .specify/templates/spec-template.md: reviewed (generic Spec Kit scaffold; compatible)
  - .specify/templates/plan-template.md: reviewed (Constitution Check gate aligns with v1.0.0)
  - .specify/templates/tasks-template.md: reviewed (supports phased TDD/verification flow)
- Follow-up TODOs: None
-->

# Gozare (گزاره) Constitution

## Core Principles

### I. Django & LangChain Core Architecture (NON-NEGOTIABLE)

Django MUST serve as the core backend framework, Django REST Framework MUST expose a complete and
usable API, and Django Admin MUST serve as the sole user interface without introducing a separate
SPA or standalone frontend. LangChain MUST orchestrate document text splitting, retrieval flows,
prompt assembly, and LLM communication.

Rationale: Preserves strict alignment with the project specification (`پروژه LLM.pdf`), eliminates
unnecessary frontend build complexity, and keeps the architecture straightforward to demo and extend.

### II. Grounded RAG & Pluggable Service Extensibility

All Q&A generation MUST retrieve relevant document chunks, ground answers strictly in the
retrieved context, explicitly state when an answer is not found in the stored documents, and return
citations referencing source documents and chunks. Default retrieval MUST use a lightweight hybrid
pipeline (Persian/English-aware normalization, BM25 + TF-IDF scoring, metadata filtering, and
reranking) backed by a pluggable registry/factory interface for LLM providers, document parsers
(beginning with `.docx` and storing full document text), and retrievers/embeddings. LLM inference
MUST default to OpenRouter free-tier models via an OpenAI-compatible LangChain wrapper.

Rationale: Prevents hallucinated answers, guarantees reproducible local/container execution without
heavy GPU or local embedding downloads by default, and enables adding new providers or strategies
with minimal, isolated code changes.

### III. Zero Hardcoding & Externalized Configuration (NON-NEGOTIABLE)

Secrets (`OPENROUTER_API_KEY`, Django `SECRET_KEY`, database credentials) and operational settings
(API endpoints, model identifiers, chunk size and overlap, retrieval top-k limits, default active
language and theme) MUST NOT be hardcoded in Python code or templates; they MUST be injected via
environment variables, Django settings, or external JSON configuration files. Visual theme tokens
(Night "Arcane Archive" and Day "Morning Archive" palettes plus `Vazirmatn`, `Inter`, and
`JetBrains Mono` typography settings) MUST live in standalone JSON files under `themes/` and load
dynamically at runtime.

Rationale: Protects credentials, eliminates magic constants, and allows configuration and visual
theme adjustments or additions without modifying application source code.

### IV. Bilingual Internationalization (i18n) & Accessible Themed Admin

All user-facing text—including Django Admin labels, model field verbose names, help texts, flash
messages, templates, and API error responses—MUST support Persian (`fa`, RTL) and English (`en`,
LTR) through Django's `gettext`/`gettext_lazy` framework and translation catalogs under
`locale/fa/LC_MESSAGES/` and `locale/en/LC_MESSAGES/`, with zero hardcoded display strings. Django
Admin MUST provide header switchers for both language (`fa`/`en`) and theme (Day light / Night
dark), persisting active preference per user or session while maintaining crisp contrast and
restraint.

Rationale: Delivers first-class bilingual usability in Persian and English and enforces clean
separation between UI copy, theme tokens, and application logic.

### V. Simplicity, Containerized Reproducibility & Test Discipline

Small, readable, single-purpose modules MUST take priority over premature or clever abstractions.
The full system MUST run reproducibly via `Dockerfile` and `docker-compose` using a single startup
command, defaulting to PostgreSQL inside Docker Compose while supporting SQLite locally via
environment-driven database configuration. Automated tests MUST cover document ingestion (`.docx`
parsing and full-text storage), hybrid retrieval, grounded Q&A execution, Q&A history persistence,
i18n/theme switching, and API endpoint contracts before work is considered complete.

Rationale: Satisfies evaluation criteria centered on maintainability, one-command Docker execution,
and full engineering ownership during the live project walkthrough.

## Technical Stack & Deliverables Constraints

- **Core Stack**: Python 3.12+, Django, Django REST Framework, LangChain (`langchain`,
  `langchain-openai`, `langchain-text-splitters`), `python-docx`, OpenAPI schema documentation
  (`drf-spectacular` or equivalent), and OpenRouter free models.
- **Database Strategy**: Environment-configured database settings supporting PostgreSQL as the
  default service in `docker-compose` and SQLite as the zero-setup fallback for local development.
- **Domain Models**: `Document` (including full extracted text and ingestion status),
  `DocumentChunk`, `Question`, `Answer` (with citations/references), and `QueryLog`.
- **Minimum API Surface**: `POST/GET/PUT/DELETE /api/documents/`, `POST /api/documents/{id}/upload/`
  (or multipart create), `POST /api/ask/`, `GET /api/questions/`, `GET /api/history/`,
  `GET /api/health/`, plus optional `GET /api/languages/` and `GET /api/themes/`, all using
  consistent pagination and translatable error messages.
- **Required Deliverables (`پروژه LLM.pdf`)**: Source code, `Dockerfile` and `docker-compose`,
  `.env.example`, `README` (setup instructions plus "How to add a new service"), API documentation,
  sample `.docx` test fixtures, and Django Admin screenshots demonstrating bilingual and themed UI.

## Development Workflow & Quality Gates

- **Spec-Driven Lifecycle**: Features progress sequentially through specification
  (`/speckit-specify`), architectural planning (`/speckit-plan`), dependency-ordered task breakdown
  (`/speckit-tasks`), and verified implementation (`/speckit-implement`).
- **Pre-Merge & Delivery Gates**: Zero committed secrets, zero hardcoded UI strings or magic config
  constants, passing test suite for ingestion/retrieval/API/history/i18n/theming, verified Docker
  Compose startup, and explicit self-review mapping implemented features and technical tradeoffs
  against `پروژه LLM.pdf`.

## Governance

This constitution supersedes all ad-hoc implementation conventions within the Gozare (گزاره)
repository. Any feature specification, plan, or code change MUST verify compliance with Core
Principles I–V and document explicit justification if any operational constraint requires deviation.

Amendments to this constitution MUST be recorded by updating `.specify/memory/constitution.md`,
incrementing the semantic version (`MAJOR` for incompatible principle removals or redefinitions,
`MINOR` for new principles or material expansions, `PATCH` for clarifications and wording fixes),
updating `Last Amended` to the ISO date (`YYYY-MM-DD`) of change, and prepending a Sync Impact
Report describing all deltas.

**Version**: 1.0.0 | **Ratified**: 2026-11-27 | **Last Amended**: 2026-11-27
