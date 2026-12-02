# Feature Specification: Scalable 1M-Document RAG & Enforceable Design System v2

**Feature Branch**: `feat/scalable-rag-and-design-system-v2`  
**Created**: 2026-12-01  
**Status**: Draft  
**Audit Reference**: [`docs/audits/006-scalable-rag-and-design-system-audit.md`](../../docs/audits/006-scalable-rag-and-design-system-audit.md)

---

## Executive Summary

This RFC defines the v2 architectural upgrade for **Gozare (گزاره)** across two coupled workstreams:

1. **Workstream A — Scalable RAG for 1,000,000 Documents**: Replaces the current in-memory `HybridRetriever` ($O(N)$ per-request table scan) with a two-stage retrieval architecture backed by PostgreSQL `pgvector` (HNSW dense ANN) + PostgreSQL `tsvector` GIN (sparse full-text) + Reciprocal Rank Fusion (RRF) + a pluggable `BaseReranker` cross-encoder stage, supported by batch/checkpointed ingestion, zero-downtime re-embedding, an offline evaluation harness (`Recall@k`, `MRR`, `nDCG@k`), and per-stage observability.
2. **Workstream B — Enforceable Design System & AI-Slop Removal**: Elevates `DESIGN.md` from a flat 10-color token table into a three-tier token architecture (Primitive → Semantic → Component) with a machine-readable JSON source of truth, formal component API contracts, WCAG AA contrast compliance, RTL/LTR logical-CSS governance, an inspectable static component documentation page, CI-enforced `token-lint` and `svg-lint` gates, and redesigned, token-driven SVG assets.

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Production Hybrid Retrieval & Cross-Encoder Reranking (Priority: P1)

As an analyst or API consumer querying a corpus of up to 1,000,000 documents in Persian or English, I want retrieval to combine dense vector search (`pgvector` HNSW) and sparse full-text search (`tsvector` GIN) via Reciprocal Rank Fusion (RRF) and rescore top candidates with a cross-encoder reranker within a strict latency budget, so that answers remain accurate, grounded, and sub-second at p95.

**Why this priority**: Current `HybridRetriever` loads all `DocumentChunk` rows into Python RAM on every request and OOMs before 100k chunks. Fixing retrieval is the core architectural blocker.

**Independent Test**: Run `HybridRetriever.retrieve()` and `POST /api/ask/` against both SQLite (in-process fallback) and PostgreSQL+pgvector backends with metadata/language/document_ids filters, verifying RRF fusion, `BaseReranker` execution, fallback on reranker timeout/error, and preserved `ServiceRegistry` contract.

**Acceptance Scenarios**:
1. **Given** an indexed corpus with `document_ids`, `language`, and `metadata` filters, **When** `HybridRetriever.retrieve()` runs, **Then** filtering executes in SQL/index predicates (never full-table Python scans), candidate generation uses RRF over sparse + dense rankings, and `BaseReranker` rescores the top-N candidates.
2. **Given** the configured cross-encoder reranker exceeds `rerank_timeout_ms` or raises a provider error, **When** `retrieve()` executes, **Then** it gracefully falls back to RRF-fused scores with `rerank_fallback: true` recorded in telemetry without failing the request.
3. **Given** a custom retriever, embedding provider, or reranker registered in `GOZARE_SERVICES`, **When** resolved via `ServiceRegistry`, **Then** existing `BaseRetriever` and `BaseEmbeddingProvider` contracts remain 100% backward-compatible.

---

### User Story 2 - Batch Ingestion, Checkpointed Backfills & Synthetic 1M Benchmark (Priority: P1)

As a platform operator, I want document ingestion to support idempotent chunk upserts, batched embedding writes, checkpointed backfill CLI commands, zero-downtime re-embedding via `embedding_version`, and a synthetic 1M-chunk benchmark generator, so I can scale and re-index without downtime.

**Why this priority**: 1M-document retrieval cannot exist without an ingestion/backfill pipeline capable of populating and migrating embeddings safely.

**Independent Test**: Run `python manage.py backfill_embeddings --batch-size 100 --checkpoint-file ...` and `python manage.py benchmark_retrieval --num-chunks 10000 --synthetic` to verify idempotency, resume-from-checkpoint, and p50/p95 latency measurement.

**Acceptance Scenarios**:
1. **Given** a document re-ingested with identical `full_text` checksum and active `embedding_version`, **When** `DocumentIngestionService.ingest()` runs, **Then** chunks are not unnecessarily deleted and re-embedded unless `force=True` or `embedding_version` changed.
2. **Given** an interrupted embedding backfill across thousands of chunks, **When** `backfill_embeddings` is restarted with the same checkpoint key, **Then** it resumes from the last committed batch without duplicating work.
3. **Given** a target embedding model migration, **When** `embedding_version` is bumped, **Then** old vectors continue serving queries until the staged backfill reaches 100% and the active version flips.

---

### User Story 3 - Retrieval Evaluation Harness & Per-Stage Observability (Priority: P2)

As an ML/RAG engineer, I want a CI-runnable retrieval evaluation command (`Recall@k`, `MRR`, `nDCG@k`) over a bilingual golden query set and per-stage latency/candidate/index-hit telemetry in `QueryLog` and structured logs, so I can measure retrieval quality and latency budgets without leaking document content.

**Why this priority**: Without an evaluation harness and stage-level telemetry, retrieval improvements cannot be objectively verified.

**Independent Test**: Run `python manage.py eval_retrieval --dataset tests/fixtures/golden_queries.json --fail-under-recall 0.70` and inspect `QueryLog.stage_timings` + structured JSON log output (confirming zero raw chunk text in logs).

**Acceptance Scenarios**:
1. **Given** the bilingual golden query fixture, **When** `eval_retrieval` runs in CI, **Then** it outputs `Recall@5`, `Recall@10`, `MRR@10`, `nDCG@10`, and p50/p95 retrieval+rerank latency, exiting non-zero if thresholds are missed.
2. **Given** any `POST /api/ask/` request, **When** `QueryLog` is persisted, **Then** `stage_timings` records `filter_ms`, `sparse_ms`, `dense_ms`, `fusion_ms`, `rerank_ms`, `llm_ms`, `candidate_count`, and `index_hit` without logging chunk `content` or `question.text`.

---

### User Story 4 - Three-Tier Design System, Component Contracts & Accessibility/RTL Governance (Priority: P1)

As a designer or Django Admin developer, I want a three-tier token architecture (Primitive → Semantic → Component) sourced from machine-readable JSON, documented reusable component contracts, WCAG AA contrast compliance in Day and Night modes, RTL/LTR logical CSS properties, and an inspectable component documentation page, so the UI is consistent, accessible, and enforceable.

**Why this priority**: Eliminates hardcoded CSS/template values, fixes broken `.gz-badge` styles and Day-mode contrast failures, and establishes real design-system governance.

**Independent Test**: Run `python scripts/lint_tokens.py` (validating schema, WCAG AA contrast ≥ 4.5:1, zero hardcoded hexes in CSS/templates, logical CSS properties) and open the generated static design-system docs page (`docs/design-system/index.html`).

**Acceptance Scenarios**:
1. **Given** `tokens/design-tokens.json` and `themes/{day,night}.json`, **When** `lint_tokens.py` runs, **Then** all primitive, semantic, and component tokens resolve cleanly, all text/surface pairs meet WCAG AA (≥ 4.5:1 normal, ≥ 3:1 large), and zero raw hex literals appear in `static/` or `templates/`.
2. **Given** the Django Admin UI (`base_site.html`, `qa/console.html`, `documents/admin.py`), **When** rendered in `fa` (RTL) and `en` (LTR) across Day and Night themes, **Then** `.gz-btn`, `.gz-badge`, `.gz-citation`, `.gz-chunk-card`, `.gz-empty-state`, and `.gz-loading-state` use semantic/component tokens and logical properties (`margin-inline`, `padding-inline`, `border-inline-start`).

---

### User Story 5 - SVG Asset Overhaul & CI Governance (Priority: P2)

As a maintainer or evaluator viewing `README.md` and `docs/BRANDING.md`, I want all SVG banners and architecture diagrams to pass strict `svg-lint` rules (token-only colors, consistent stroke scale, no external CDN fonts, valid accessibility metadata) and reflect the v2 1M-scale RAG architecture.

**Why this priority**: Removes AI-slop visuals and prevents future regressions via automated CI checks.

**Independent Test**: Run `python scripts/lint_svgs.py` across `assets/*.svg` and verify zero violations for off-token hexes, unapproved stroke widths, external URLs, or missing `<title>`/`<desc>`/`role="img"`.

**Acceptance Scenarios**:
1. **Given** all files in `assets/*.svg`, **When** `lint_svgs.py` runs, **Then** 100% of SVGs use only approved tokens from `tokens/design-tokens.json`, approved stroke widths (`1`, `1.5`, `2`, `2.5`, `3.2`), zero external `http(s)://` font/image references, and valid `viewBox`/`role`/`aria-label`/`<title>`/`<desc>`.
2. **Given** `assets/banner-gozare.svg` and `assets/rag-pipeline.svg`, **When** inspected visually, **Then** the banner communicates the bilingual 1M-scale grounded RAG architecture using the `alex-banner-generation` structural model, and `rag-pipeline.svg` depicts `pgvector` HNSW + `tsvector` GIN + RRF + Cross-Encoder Reranker + `QueryLog`.

---

### Edge Cases

- What happens when `pgvector` is not installed (e.g., local SQLite development or unit tests)? `HybridRetriever` detects the database backend (`connection.vendor == "postgresql"` + pgvector availability) and seamlessly falls back to in-process sparse/cosine scoring without crashing.
- What happens when `OPENROUTER_API_KEY` or an external reranker API is unavailable? Retrieval + reranking degrades gracefully (cross-encoder falls back to RRF scores); LLM errors still log to `QueryLog` and return localized HTTP 503.
- What happens when a query has `filters.document_ids` with invalid UUIDs or empty results? Short-circuits immediately in O(1) without touching vector or full-text indexes.

---

## Workstream A — Scalable RAG Architecture (1,000,000 Documents)

### A.1 Hybrid Retrieval & Fusion Strategy
- **Sparse Stage (PostgreSQL `tsvector` + GIN)**:
  - Add `search_vector = SearchVectorField(null=True)` on `DocumentChunk`, populated from `normalized_content` (`config="simple"` for bilingual Persian/English token preservation after `normalize_text()`).
  - Index with `GinIndex(fields=["search_vector"], name="idx_chunk_search_gin")`.
  - Query using `SearchQuery` + `ts_rank_cd` (or BM25-style length-normalized rank), fetching top `sparse_top_k` (default `100`) candidates.
- **Dense Stage (`pgvector` HNSW)**:
  - Add `embedding = VectorField(dimensions=384, null=True, blank=True)` (configurable dimensionality via `config/rag.json`, default `384` for `paraphrase-multilingual-MiniLM-L12-v2` / `bge-small` class models or `1536` when configured) and `embedding_version = CharField(max_length=32, default="v1")`.
  - Use `HnswIndex` with `vector_cosine_ops`:
    - `m = 16` (graph degree)
    - `ef_construction = 128` (build-time recall/speed balance)
    - Query-time `SET LOCAL hnsw.ef_search = 64` (tunable in `config/rag.json`).
  - **Why HNSW over IVFFlat**: HNSW delivers superior recall-vs-latency at 1M–10M vectors without requiring a separate k-means training step or periodic `REINDEX` as data grows incrementally.
  - **Memory Footprint Estimate (1M documents × ~5 chunks/doc = 5M chunks @ 384 dims, float32)**:
    - Raw vectors: $5{,}000{,}000 \times 384 \times 4\text{ bytes} \approx 7.68\text{ GB}$.
    - HNSW graph overhead ($m=16$, ~128 bytes/node): $5{,}000{,}000 \times 128\text{ bytes} \approx 0.64\text{ GB}$.
    - Total HNSW index size: **~8.3 GB** (fits comfortably in 16 GB RAM with `shared_buffers = 4GB`, `effective_cache_size = 12GB`, `maintenance_work_mem = 2GB`).
    - At 1M chunks (1 chunk/doc): **~1.66 GB** total.
- **Filtering Strategy**:
  - Denormalize `language` and `ingestion_status` onto `DocumentChunk` (or index `Document(ingestion_status, language)` + `DocumentChunk(document_id, chunk_index)`) and add `GinIndex(fields=["metadata"], name="idx_chunk_meta_gin")`.
  - Push `document_ids`, `language`, and `metadata__contains` filters directly into SQL `WHERE` clauses *before* `LIMIT` (with `hnsw.iterative_scan = relaxed_order` on pgvector ≥ 0.8 when selective filters are active).
- **Fusion Strategy — Reciprocal Rank Fusion (RRF)**:
  - Combine sparse rank $r_s(d)$ and dense rank $r_d(d)$:
    $$\text{RRF}(d) = \frac{w_s}{k_{\text{rrf}} + r_s(d)} + \frac{w_d}{k_{\text{rrf}} + r_d(d)}$$
    with $k_{\text{rrf}} = 60$ (configurable in `config/rag.json`).
  - **Trade-off**: RRF eliminates score-scale mismatch between `ts_rank_cd` and cosine similarity, requires minimal tuning, and is strictly monotonic in rank.

### A.2 Second-Stage Cross-Encoder Reranker
- **Interface**: Define `BaseReranker` in `qa/retrieval/base.py` registered under `GOZARE_SERVICES["rerankers"]`:
  - `rerank(query: str, candidates: list[RetrievedChunk], *, top_k: int) -> list[RetrievedChunk]`
- **Implementations**:
  - `HeuristicReranker` (default zero-dependency fallback): normalized exact-match boost + per-document diversity penalty.
  - `CrossEncoderReranker` (production local/API): scores top-$N$ RRF candidates (default `rerank_top_n = 30`, `batch_size = 16`, `rerank_timeout_ms = 250`). Supports local `sentence-transformers` cross-encoder (e.g. `BAAI/bge-reranker-v2-m3` or `ms-marco-MiniLM-L-6-v2`) or HTTP rerank endpoint, with automatic fallback to `HeuristicReranker` on timeout/missing dependency.
- **Latency Budget (p95 ≤ 300 ms total retrieval)**:
  - SQL filter + Sparse GIN: ≤ 40 ms
  - Dense `pgvector` HNSW: ≤ 50 ms
  - RRF fusion: ≤ 5 ms
  - Cross-encoder rerank (top 30): ≤ 180 ms
  - Diversity + serialization: ≤ 10 ms

### A.3 Ingestion, Backfills & Zero-Downtime Re-Embedding
- **Idempotent Upsert**: Track `Document.checksum` + `DocumentChunk.content_hash` (`SHA-256`). Skip re-chunking/re-embedding if unchanged.
- **Batch Embedding**: `EmbeddingBackfillService` processes chunks in configurable batches (`batch_size = 128`) with `transaction.atomic()` per batch and JSON/DB checkpointing (`--checkpoint-file`).
- **Zero-Downtime Re-Embedding**: `DocumentChunk.embedding_version` allows running a background backfill for `v2` while `v1` continues serving, followed by an atomic config flip in `config/rag.json`.

### A.4 Evaluation Harness & Observability
- **Golden Query Set**: `tests/fixtures/golden_queries.json` (bilingual `fa` + `en` queries with expected `document_title` / `chunk_index` relevance judgments).
- **CLI Command**: `python manage.py eval_retrieval` computing `Recall@5`, `Recall@10`, `MRR@10`, `nDCG@10`, and p50/p95 latencies.
- **Observability**: Extend `QueryLog` with `stage_timings` (`JSONField`: `sparse_ms`, `dense_ms`, `fusion_ms`, `rerank_ms`, `llm_ms`, `candidate_count`, `index_hit`, `rerank_fallback`). Emit structured `logging` JSON events containing only IDs, counts, and timings—never raw query or chunk text.

---

## Workstream B — Design System Overhaul & AI-Slop Removal

### B.1 Three-Tier Token Architecture
- **Source of Truth**: `tokens/design-tokens.json` (machine-readable, versioned `2.0.0`) + theme overrides in `themes/night.json` and `themes/day.json`.
  - **Tier 1 — Primitive Tokens**: Raw palette scales (`indigo.500`, `teal.400`, `amber.400`, `slate.950`, `alabaster.50`), spacing (`space.1`..`space.8`), radii (`radius.sm/md/lg`), typography sizes (`font.size.display/h1/h2/body/small/mono`), line heights, border widths (`border.width.hairline: 1px`, `accent: 3px`), motion (`motion.duration.fast: 150ms`, `easing.standard: cubic-bezier(0.2, 0, 0, 1)`).
  - **Tier 2 — Semantic Tokens**: `surface.canvas`, `surface.default`, `surface.elevated`, `border.hairline`, `text.primary`, `text.muted`, `action.primary`, `status.ready.bg/fg`, `status.processing.bg/fg`, `status.failed.bg/fg`, `status.pending.bg/fg`.
  - **Tier 3 — Component Tokens**: `button.primary.bg/fg/hover_bg`, `badge.radius`, `citation.border_color`, `chunk_card.bg/border`, `empty_state.border`, `loading_state.shimmer`.
- **Contrast Fixes**:
  - Day mode `accent` text/link color darkened to `#007A6E` (contrast **5.18:1** on `#FFFFFF`, passing WCAG AA 4.5:1) while preserving `#00A896` for decorative/large indicators.
  - Day mode `highlight` text/badge foreground paired with dark ink `#1E1E2F` on `#FEF3C7` surface (**12.8:1** contrast).

### B.2 Component API Discipline
Formalize 6 reusable CSS/HTML component contracts in `static/admin/css/gozare_theme.css` and `docs/design-system/index.html`:
1. **Button (`.gz-btn`)**: variants `--primary`, `--secondary`, `--danger`; states `default`, `:hover`, `:focus-visible`, `:disabled`, `[aria-busy="true"]`.
2. **Badge (`.gz-badge`)**: variants `--ready`, `--processing`, `--pending`, `--failed`, `--lang`; semantic `role="status"`.
3. **Citation Block (`.gz-citation`)**: inline-start `3px` accent border, mono `[C1]` tag, document title, chunk index, score pill.
4. **Chunk Card (`.gz-chunk-card`)**: `1px` hairline border, header metadata bar (index, offsets, token estimate), `dir="auto"` content body.
5. **Empty State (`.gz-empty-state`)**: centered hairline container, Material icon (`aria-hidden="true"`), localized title + guidance, optional primary action.
6. **Loading State (`.gz-loading-state`)**: `role="status"`, `aria-live="polite"`, reduced-motion-safe skeleton/pulse.

### B.3 SVG Asset Governance & Redesign
- **Rules**:
  - Only colors defined in `tokens/design-tokens.json` (Night/Day palettes).
  - Approved stroke widths: `1`, `1.5`, `2`, `2.5`, `3.2`.
  - Zero external `http(s)://` URLs (`@import`, `<image>`, font CDNs).
  - Mandatory `viewBox`, `width`, `height`, `role="img"`, `aria-label`, `<title>`, `<desc>`.
  - Consistent font stacks (`'Pelak'`, `'JetBrains Mono'`) across every `<text>` element.
- **Asset Updates**:
  - Redesign `assets/banner-gozare.svg` (`1280×460` or `1200×300` following `alex-banner-generation` structural model) to communicate Gozare's 1M-scale bilingual RAG architecture (HNSW + `tsvector` + RRF + Cross-Encoder + Grounded Citations) with crisp token-driven geometry.
  - Update `assets/rag-pipeline.svg`, `assets/system-architecture.svg`, `assets/service-extensibility.svg`, and `assets/user-journey.svg` to eliminate all off-token hexes, inconsistent fonts, and mixed stroke widths.

### B.4 RTL/LTR, Accessibility & CI Enforcement
- All layout spacing/borders in `gozare_theme.css` MUST use CSS logical properties (`margin-inline`, `padding-inline`, `border-inline-start`, `text-align: start`).
- `scripts/lint_tokens.py`: Validates 3-tier token schema, WCAG AA contrast ratios, zero hardcoded hexes in `static/` and `templates/`, and zero physical directional CSS properties (`margin-left`, `padding-right`, `border-left`, etc.).
- `scripts/lint_svgs.py`: Validates all `assets/*.svg` against the SVG governance rules.
- Both scripts wired into `.github/workflows/ci.yml`.

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001 (Latency)**: Retrieval p95 latency ≤ 300 ms on a synthetic 1M-chunk corpus (or scaled benchmark equivalent) with `pgvector` HNSW + `tsvector` GIN, and Stage-1+2 telemetry recorded in `QueryLog.stage_timings`.
- **SC-002 (Retrieval Quality)**: `eval_retrieval` passes on `tests/fixtures/golden_queries.json` with `Recall@10 >= 0.85` and `MRR@10 >= 0.70`, demonstrating measurable improvement over sparse-only baseline.
- **SC-003 (Token & Contrast Compliance)**: `python scripts/lint_tokens.py` exits `0` with zero hardcoded hexes in templates/CSS and 100% WCAG AA contrast compliance (≥ 4.5:1) for all semantic text/surface pairs.
- **SC-004 (SVG Governance)**: `python scripts/lint_svgs.py` exits `0` across all `assets/*.svg` with zero off-token colors, zero external URLs, and 100% accessibility metadata coverage.
- **SC-005 (Inspectable Design System)**: Static component documentation page (`docs/design-system/index.html`) generated from `tokens/design-tokens.json` renders all 3 token tiers and all 6 component contracts in Day/Night and RTL/LTR.
- **SC-006 (Zero Regression)**: Full `pytest --cov`, `ruff check .`, `ruff format --check .`, `manage.py check`, and `spectacular --validate` pass with ≥ 85% coverage.

---

## Assumptions

- PostgreSQL 16 with `pgvector` (`pgvector/pgvector:pg16` in Docker Compose) is the production/CI database target; SQLite remains supported for zero-setup local development and fast unit tests via backend detection.
- Local cross-encoder models (e.g. `sentence-transformers`) are optional at runtime so the Docker image remains lightweight; `CrossEncoderReranker` supports both optional local models and HTTP/callable scoring with automatic `HeuristicReranker` fallback.
