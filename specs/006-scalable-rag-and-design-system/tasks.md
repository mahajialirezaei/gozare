# Tasks: Scalable 1M-Document RAG & Enforceable Design System v2

**Input**: Design documents from `/specs/006-scalable-rag-and-design-system/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/service-and-token-contracts.md`

---

## Phase 1: Setup (Shared Infrastructure)

- [ ] T001 Add `pgvector>=0.3.6` to `requirements.txt` and update `docker-compose.yml` to `pgvector/pgvector:pg16` with Postgres memory tuning
- [ ] T002 Update `config/rag.json` with HNSW (`m`, `ef_construction`, `ef_search`, `embedding_dimensions`), RRF (`rrf_k`, `sparse_top_k`, `dense_top_k`), reranker (`reranker`, `rerank_top_n`, `rerank_batch_size`, `rerank_timeout_ms`), and `embedding_version` settings
- [ ] T003 [P] Update `gozare/settings.py` and `core/config_loader.py` to expose `GOZARE_ACTIVE_RERANKER` and `GOZARE_SERVICES["rerankers"]`

---

## Phase 2: Foundational (Schema & Migrations)

- [ ] T004 Extend `DocumentChunk` in `documents/models.py` with `content_hash`, `language`, `ingestion_status`, `embedding_version`, `embedding_vector`, `search_vector`, and composite/GIN/HNSW indexes (with SQLite-safe fallback)
- [ ] T005 [P] Extend `QueryLog` in `qa/models.py` with `stage_timings` `JSONField(default=dict, blank=True)`
- [ ] T006 Generate and verify Django migrations in `documents/migrations/` and `qa/migrations/`

---

## Phase 3: User Story 1 — Production Hybrid Retrieval & Cross-Encoder Reranking (Priority: P1) 🎯 MVP

**Goal**: Sub-second hybrid retrieval via `pgvector` HNSW + PostgreSQL `tsvector` GIN + RRF fusion + `BaseReranker` cross-encoder with latency budget and fallback, while keeping SQLite fallback functional.  
**Independent Test**: `pytest tests/unit/test_hybrid_retriever.py tests/unit/test_reranker.py`

- [ ] T007 [P] [US1] Write unit tests for `BaseReranker`, `HeuristicReranker`, `CrossEncoderReranker` (timeout/fallback), and RRF fusion in `tests/unit/test_reranker.py`
- [ ] T008 [US1] Define `BaseReranker` and `RetrievalTelemetry` in `qa/retrieval/base.py`
- [ ] T009 [US1] Implement `HeuristicReranker` and `CrossEncoderReranker` (batching, `rerank_timeout_ms` budget, automatic fallback) in `qa/retrieval/reranker.py`
- [ ] T010 [US1] Upgrade `HybridRetriever` in `qa/retrieval/hybrid.py` with SQL-pushed filtering, PostgreSQL `tsvector` + `pgvector` HNSW + RRF fusion, SQLite fallback, `BaseReranker` resolution via `ServiceRegistry`, and `last_telemetry` tracking

---

## Phase 4: User Story 2 — Batch Ingestion, Checkpointed Backfills & Synthetic 1M Benchmark (Priority: P1)

**Goal**: Idempotent ingestion upserts, checkpointed batch embedding backfills, zero-downtime `embedding_version` support, and a synthetic 1M-chunk benchmark command.  
**Independent Test**: `pytest tests/unit/test_backfill_and_benchmark.py`

- [ ] T011 [P] [US2] Write unit tests for idempotent ingestion, checkpointed backfill resume, and synthetic benchmark in `tests/unit/test_backfill_and_benchmark.py`
- [ ] T012 [US2] Update `documents/services/ingestion.py` to populate `content_hash`, `language`, `ingestion_status`, `embedding_version`, skip unchanged checksums unless forced, and compute batch embeddings when an embedding provider is active
- [ ] T013 [US2] Implement checkpointed `EmbeddingBackfillService` in `documents/services/backfill.py`
- [ ] T014 [P] [US2] Create `core/management/commands/backfill_embeddings.py` CLI command
- [ ] T015 [P] [US2] Create `core/management/commands/benchmark_retrieval.py` synthetic chunk generator & p50/p95 latency benchmark CLI

---

## Phase 5: User Story 3 — Retrieval Evaluation Harness & Per-Stage Observability (Priority: P2)

**Goal**: Measurable retrieval quality (`Recall@k`, `MRR`, `nDCG@k`) via CI-runnable CLI and non-leaking per-stage telemetry in `QueryLog.stage_timings`.  
**Independent Test**: `python manage.py eval_retrieval --dataset tests/fixtures/golden_queries.json`

- [ ] T016 [P] [US3] Create bilingual golden query fixture in `tests/fixtures/golden_queries.json`
- [ ] T017 [US3] Implement `core/management/commands/eval_retrieval.py` computing `Recall@5`, `Recall@10`, `MRR@10`, `nDCG@10`, and p50/p95 latency
- [ ] T018 [US3] Update `qa/services/rag.py` and `qa/views.py` (`/api/health/`) to persist `QueryLog.stage_timings`, emit non-leaking structured JSON stage logs, and report active reranker in health response
- [ ] T019 [P] [US3] Add tests for `eval_retrieval` and `QueryLog.stage_timings` in `tests/unit/test_eval_and_observability.py`

---

## Phase 6: User Story 4 — Three-Tier Design System, Component Contracts & Accessibility/RTL Governance (Priority: P1)

**Goal**: Enforceable 3-tier token JSON, WCAG AA Day-mode contrast compliance, 6 documented CSS component contracts with logical properties, and static inspectable design-system documentation.  
**Independent Test**: `python scripts/lint_tokens.py`

- [ ] T020 [US4] Create `tokens/design-tokens.json` with Primitive, Semantic, and Component tiers and update `themes/day.json` and `themes/night.json` (fixing Day-mode accent/highlight WCAG AA contrast)
- [ ] T021 [US4] Refactor `static/admin/css/gozare_theme.css` and `templates/admin/base_site.html` + `templates/admin/qa/console.html` to consume 3-tier tokens, logical CSS properties, ARIA live regions, and all 6 component classes (`.gz-btn`, `.gz-badge`, `.gz-citation`, `.gz-chunk-card`, `.gz-empty-state`, `.gz-loading-state`)
- [ ] T022 [P] [US4] Create `scripts/build_design_system.py` to generate `docs/design-system/index.html` from `tokens/design-tokens.json` and update `DESIGN.md`
- [ ] T023 [P] [US4] Create `scripts/lint_tokens.py` enforcing token schema, WCAG AA contrast (≥ 4.5:1), zero hardcoded hexes in CSS/templates, and zero physical directional CSS properties

---

## Phase 7: User Story 5 — SVG Asset Overhaul & CI Governance (Priority: P2)

**Goal**: Replace AI-slop banner with a token-driven architectural hero, align all architecture SVGs to the token contract, and enforce `svg-lint` + `token-lint` in CI.  
**Independent Test**: `python scripts/lint_svgs.py`

- [ ] T024 [US5] Redesign `assets/banner-gozare.svg` using `alex-banner-generation` structural model and `tokens/design-tokens.json` palette/typography
- [ ] T025 [P] [US5] Update `assets/rag-pipeline.svg`, `assets/system-architecture.svg`, `assets/service-extensibility.svg`, and `assets/user-journey.svg` to remove off-token hexes, inconsistent fonts, and mixed strokes, and reflect v2 HNSW+RRF+Reranker architecture
- [ ] T026 [P] [US5] Create `scripts/lint_svgs.py` validating token-only colors, approved stroke widths, zero external URLs, and required accessibility metadata
- [ ] T027 [US5] Wire `lint_tokens.py`, `lint_svgs.py`, `eval_retrieval`, and `pgvector/pgvector:pg16` into `.github/workflows/ci.yml`

---

## Phase 8: Polish & Cross-Cutting Verification

- [ ] T028 Run `ruff check .`, `ruff format --check .`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py spectacular --validate`, `pytest --cov`, `python scripts/lint_tokens.py`, `python scripts/lint_svgs.py`, and `python manage.py eval_retrieval`
- [ ] T029 Update `README.md` with v2 architecture, evaluation CLI, and design-system documentation links
