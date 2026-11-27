# Feature Specification: Gozare (گزاره) — Bilingual Document Q&A System

**Feature Branch**: `001-gozare-doc-qa`

**Created**: 2026-11-27

**Status**: Draft

**Input**: Project specification `پروژه LLM.pdf`, user architectural constraints (i18n, Day/Night JSON themes, zero hardcoding, pluggable services, PostgreSQL database, TDD + GitHub CI/CD), and ratified constitution v1.0.0.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Document Management & DOCX Ingestion (Priority: P1)

An administrator creates, edits, views, and deletes text documents—either by entering text directly or uploading a `.docx` file—so that the full document text is stored cleanly and indexed into searchable chunks for question answering.

**Why this priority**: Without reliable document storage, `.docx` parsing, full-text retention, and chunking, no downstream search or question answering is possible.

**Independent Test**: Upload a sample `.docx` document and create a plain-text document via both the Admin interface and the API, verify full text and chunk records are persisted, edit/re-index a document, and delete a document along with its derived chunks.

**Acceptance Scenarios**:

1. **Given** an authenticated administrator or API client, **When** a valid `.docx` file is uploaded for a new or existing document, **Then** the system extracts and stores the complete document text, splits it into ordered chunks with position metadata, and marks ingestion status as completed.
2. **Given** an existing document in the catalog, **When** an administrator updates its title, metadata, or full text, **Then** the stored full text is updated and its indexed chunks are refreshed atomically.
3. **Given** an uploaded file that is not a readable `.docx` document or is empty, **When** ingestion runs, **Then** the document records a failed ingestion state with a clear translatable error message and leaves no corrupt partial chunks.
4. **Given** an existing document with indexed chunks, **When** the document is deleted, **Then** the document and all associated chunks are removed cleanly.

---

### User Story 2 - Grounded Question Answering with Citations & History (Priority: P1)

A user or administrator submits a natural-language question in Persian or English, and the system retrieves the most relevant document passages, generates a grounded answer strictly from those passages, attaches verifiable citations, and records the full interaction history.

**Why this priority**: Grounded Q&A with advanced retrieval, source citations, and history persistence is the core product value of the Document Q&A system.

**Independent Test**: Index sample Persian and English documents, submit questions whose answers exist in the documents as well as an out-of-scope question, and verify retrieved chunks, grounded answer text, citations, "not found" behavior, and persisted Q&A history and query logs.

**Acceptance Scenarios**:

1. **Given** indexed documents containing relevant facts, **When** a user submits a question via `POST /api/ask/` (or Admin test action), **Then** the system registers the question, runs hybrid retrieval with metadata filtering and reranking, invokes the configured LLM with a grounding prompt, persists the answer with source document/chunk citations and query telemetry, and returns the structured answer.
2. **Given** indexed documents that do not contain information answering the question, **When** a user submits an unanswerable question, **Then** the system states clearly (in the requested/active language) that the answer was not found in the available documents without fabricating facts.
3. **Given** previously asked questions and generated answers, **When** a user or admin queries `/api/questions/`, `/api/history/`, or opens the Admin Q&A history views, **Then** paginated questions, read-only answers, citations, latency/status logs, and timestamps are displayed accurately.

---

### User Story 3 - Bilingual Persian/English Internationalization (Priority: P2)

An administrator or API consumer operates the entire system seamlessly in either Persian (`fa`, RTL) or English (`en`, LTR), switching languages from the Django Admin header and receiving localized UI labels, help texts, flash notices, and API error messages without any hardcoded strings.

**Why this priority**: Full `fa`/`en` bilingual support with zero hardcoded copy is a core constitutional mandate and essential for native Persian and English demos.

**Independent Test**: Switch between `fa` and `en` via the Admin header switcher and via `Accept-Language` / `?lang=` in API requests, verifying RTL/LTR layout direction, translated Admin headings/model labels/actions, and localized API validation errors.

**Acceptance Scenarios**:

1. **Given** an active Django Admin session, **When** the user toggles the header language switcher between Persian (`fa`) and English (`en`), **Then** the active language persists across requests, text direction switches cleanly between RTL (`fa`) and LTR (`en`), and all visible labels, buttons, statuses, and help texts render from translation catalogs.
2. **Given** an API request with `Accept-Language: fa` or `en` and an invalid payload, **When** validation fails, **Then** the consistent JSON error envelope returns localized error messages matching the requested language.

---

### User Story 4 - Dynamic Day/Night JSON Theming in Django Admin (Priority: P2)

An administrator switches between the dark "Arcane Archive" Night theme and the light "Morning Archive" Day theme directly from the Django Admin header, with all colors and typography (`Vazirmatn`, `Inter`, `JetBrains Mono`) loaded dynamically from external JSON theme definitions.

**Why this priority**: Themed Django Admin is the sole UI deliverable and requires clean visual polish and zero hardcoded styling tokens.

**Independent Test**: Inspect `GET /api/themes/`, toggle between Night (`night`) and Day (`day`) in the Admin header, verify CSS custom properties match `themes/night.json` and `themes/day.json`, and confirm preference persistence across page reloads.

**Acceptance Scenarios**:

1. **Given** `themes/night.json` and `themes/day.json` configuration files, **When** Django Admin renders a page, **Then** the active theme's palette and typography tokens are injected dynamically into CSS variables without hardcoded color values in templates or Python views.
2. **Given** a user clicks the theme switcher in the Admin header, **When** the preference updates, **Then** the active theme switches immediately between Night ("Arcane Archive") and Day ("Morning Archive") and persists in the user's session/profile.

---

### User Story 5 - Pluggable Service Extensibility, API Docs & One-Command Deployment (Priority: P3)

A developer inspects the API documentation, verifies service health, swaps or registers a new LLM provider, document parser, or retriever with minimal isolated code, and boots the full database-backed system with a single container command.

**Why this priority**: The specification emphasizes extensibility, readability, API documentation, sample data, and reproducible Docker delivery for evaluation and live walkthrough.

**Independent Test**: Start the stack with Docker Compose, load sample data, open interactive OpenAPI documentation, hit `GET /api/health/`, and verify via automated tests that registering a custom mock parser, retriever, or LLM provider works through the registry without changing core pipeline orchestration.

**Acceptance Scenarios**:

1. **Given** the service registry interfaces for LLM providers, document parsers, and retrievers, **When** a developer registers a new implementation via configuration or registry entry, **Then** the ingestion or Q&A pipeline resolves and executes the new implementation without modifying core views or orchestration logic.
2. **Given** a fresh clone with `.env` configured from `.env.example`, **When** a developer runs one `docker compose up --build` command, **Then** PostgreSQL starts healthy, migrations and translation compilation run automatically, and Django serves Admin, REST endpoints, and OpenAPI docs.

---

### Edge Cases

- What happens when `OPENROUTER_API_KEY` is missing or an upstream OpenRouter free model times out or rate-limits? The system MUST return a structured, translatable service-unavailable error (and log the failure in `QueryLog`) rather than crashing with an unhandled exception, while remaining cleanly mockable in tests.
- What happens when a `.docx` file contains tables, headers, or Persian/mixed RTL-LTR paragraphs? The parser extracts both paragraph and table text in reading order and preserves Unicode/Persian characters cleanly (applying Persian character normalization for search while preserving original full text for display).
- What happens when a question is asked before any documents are indexed or when metadata filters match zero documents? Retrieval returns an empty candidate list and the Q&A service returns a deterministic grounded "not found in documents" response without calling the LLM unnecessarily (or clearly recording zero citations).
- What happens when an unknown theme ID or unsupported language code is submitted to the switchers? The system safely falls back to the configured default from settings/JSON and avoids injecting invalid values.
- What happens when a document is very large or has duplicate whitespace? Text splitters respect externally configured `chunk_size` and `chunk_overlap` settings and normalize blank lines deterministically.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide full Create, Read, Update, and Delete operations for documents via both Django Admin and REST API (`/api/documents/`).
- **FR-002**: System MUST support uploading and parsing `.docx` files via multipart document creation or `POST /api/documents/{id}/upload/`, extracting and storing the complete document text.
- **FR-003**: System MUST split stored document text into ordered `DocumentChunk` records using externally configured chunk size and overlap parameters, tracking ingestion status (`pending`, `processing`, `ready`, `failed`) and inline chunk inspection in Django Admin.
- **FR-004**: System MUST allow registering questions and submitting Q&A requests (`POST /api/ask/`), persisting `Question`, `Answer`, source citations, and `QueryLog` execution records.
- **FR-005**: System MUST execute advanced hybrid retrieval combining Persian/English-aware lexical scoring (BM25 + TF-IDF cosine), optional metadata filtering (e.g., document IDs, language, tags), an optional pluggable embedding similarity stage, and lightweight reranking to select the top-k passages.
- **FR-006**: System MUST generate answers grounded strictly in retrieved document chunks via a configured LLM provider (defaulting to OpenRouter free models via environment variables), instruct the model to report when an answer is unavailable in the context, and attach source document and chunk citations.
- **FR-007**: System MUST expose paginated history and status endpoints (`GET /api/questions/`, `GET /api/history/`, `GET /api/health/`), plus read-only Admin detail views for Q&A history, citations, and query logs.
- **FR-008**: System MUST provide full `fa` (RTL) and `en` (LTR) internationalization across all templates, Admin labels, model field verbose names, help texts, and API error messages using translation catalogs (`locale/fa/LC_MESSAGES/`, `locale/en/LC_MESSAGES/`), with an Admin header language switcher and optional `GET /api/languages/`.
- **FR-009**: System MUST support JSON-defined themes (`themes/night.json` for "Arcane Archive" and `themes/day.json` for "Morning Archive") with `Vazirmatn`, `Inter`, and `JetBrains Mono` fonts, an Admin header theme switcher persisted per session/user, and optional `GET /api/themes/`.
- **FR-010**: System MUST externalize all configuration values (secrets, endpoints, model names, chunking parameters, retrieval weights/top-k, default language/theme) to environment variables, Django settings, or JSON files with zero hardcoded magic values or literal UI copy.
- **FR-011**: System MUST implement a clean registry/factory pattern with explicit base contracts for LLM providers, document parsers, and retrievers/embeddings, documented with step-by-step extension instructions.
- **FR-012**: System MUST expose interactive machine-readable API documentation (OpenAPI schema, Swagger UI, ReDoc) and ship reproducible sample `.docx` fixtures and seed commands.
- **FR-013**: System MUST run against PostgreSQL in containerized deployments while supporting SQLite for zero-config local runs via environment-configured database settings, and enforce Test-Driven Development validated by GitHub Actions CI/CD.

### Key Entities

- **Document**: Represents an uploaded or authored source document; tracks title, source type, optional uploaded file, stored full text, language, metadata tags, ingestion status, error detail, and timestamps.
- **DocumentChunk**: Represents an indexed passage derived from a `Document`; tracks chunk sequence index, character offsets/section metadata, normalized search text, raw chunk content, and token/character count.
- **Question**: Represents a user or admin query; tracks question text, detected/requested language, optional metadata filters, and creation timestamp.
- **Answer**: Represents a generated response linked to a `Question`; tracks answer text, grounded/not-found flag, structured citations list (document ID/title, chunk ID/index, excerpt, relevance score), LLM provider/model used, and timestamp.
- **QueryLog**: Represents an operational audit trace for each Q&A execution; tracks question/answer reference, retriever backend, retrieved chunk count, latency (ms), outcome status, and error message if failed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A developer can launch the entire database-backed application with one container command (`docker compose up --build`), reach `GET /api/health/` returning HTTP 200 within 60 seconds, and load sample `.docx` documents via a single management command.
- **SC-002**: 100% of user-facing strings in Django Admin, templates, models, and API error payloads load from `fa` and `en` translation catalogs and render properly in both RTL (`fa`) and LTR (`en`) layouts.
- **SC-003**: Switching between Night ("Arcane Archive") and Day ("Morning Archive") updates all theme colors and typography dynamically from `themes/*.json` without code changes and persists across page reloads.
- **SC-004**: Grounded Q&A requests over indexed sample `.docx` documents return relevant citations referencing exact stored chunks, and out-of-scope questions reliably report that no answer was found in the documents.
- **SC-005**: The automated TDD test suite (unit, contract, and integration tests covering ingestion, retrieval, grounded Q&A, history, i18n, theming, service extensibility, and PostgreSQL compatibility) passes cleanly in GitHub Actions CI on every push and pull request.
- **SC-006**: All required evaluation deliverables from `پروژه LLM.pdf` (source code, Docker/Compose files, `README` with setup and extensibility guide, API docs, Admin screenshots, and sample `.docx` test data) are complete and verifiable.

## Assumptions

- Local developer machines without Docker can run unit/API tests cleanly using SQLite, while Docker Compose and GitHub Actions CI validate against PostgreSQL 16.
- Because `پروژه LLM.pdf` mentions OpenRouter free models (`https://openrouter.ai/collections/free-models`) whose specific model IDs change periodically, the active OpenRouter model ID is configurable via `OPENROUTER_MODEL` in `.env` with a documented free default.
- Because external OpenRouter API calls cannot be guaranteed inside isolated CI environments without secrets, LLM integration tests run against deterministic mock/fake LangChain chat models via the LLM provider registry while preserving live OpenRouter compatibility when `OPENROUTER_API_KEY` is provided.
- No separate SPA frontend is created; Django Admin (enhanced with clean templates, CSS custom properties, and header switchers) plus DRF browsable/OpenAPI interfaces constitute the entire UI.
