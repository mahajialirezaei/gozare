# Implementation Plan: Scalable 1M-Document RAG & Enforceable Design System v2

**Branch**: `feat/scalable-rag-and-design-system-v2` | **Date**: 2026-12-01 | **Spec**: [spec.md](./spec.md)

## Summary

Upgrade Gozare (گزاره) from a prototype-scale in-memory retriever and flat 10-color theme contract to a production-grade 1,000,000-document RAG system (`pgvector` HNSW + PostgreSQL `tsvector` GIN + RRF fusion + `BaseReranker` cross-encoder with latency budget and fallback, checkpointed backfills, `eval_retrieval` harness, and `QueryLog.stage_timings`) paired with an enforceable three-tier design system (`tokens/design-tokens.json`, 6 documented CSS component contracts, WCAG AA contrast compliance, RTL/LTR logical CSS, static component docs, `lint_tokens.py`, `lint_svgs.py`, and redesigned token-driven SVGs).

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: Django 5.2, Django REST Framework 3.15+, `drf-spectacular`, LangChain (`langchain`, `langchain-openai`, `langchain-text-splitters`), `pgvector` (`pgvector>=0.3.6`), `rank-bm25`, `scikit-learn`, `numpy`, `python-docx`  
**Justified New Dependencies**:
- `pgvector>=0.3.6`: Official Django ORM `VectorField`, `HnswIndex`, and `CosineDistance` integration for PostgreSQL 16 ANN search at 1M+ scale (zero C-extension build in Python; pure-Python package talking to `pgvector/pgvector:pg16`).
- Optional runtime cross-encoder (`sentence-transformers` or HTTP reranker API): NOT added as a mandatory heavy dependency in `requirements.txt` so Docker image stays lean; `CrossEncoderReranker` dynamically uses a configured HTTP reranker endpoint, injected scorer callable, or optional `sentence-transformers` if installed, falling back cleanly to `HeuristicReranker`.

**Storage**: PostgreSQL 16 with `pgvector` extension (`pgvector/pgvector:pg16` in `docker-compose.yml` & CI) + SQLite fallback for local dev/unit tests.  
**Testing**: `pytest`, `pytest-django`, `pytest-cov` (`fail_under = 85`), `ruff check`, `ruff format --check`, `manage.py check`, `makemigrations --check`, `spectacular --validate`, `scripts/lint_tokens.py`, `scripts/lint_svgs.py`.  
**Target Platform**: Linux Docker container (`python:3.12-slim` + `pgvector/pgvector:pg16`) and Windows/macOS local dev.  
**Project Type**: Django + DRF web service with Django Admin sole UI.  
**Performance Goals**: Retrieval + rerank p95 ≤ 300 ms on 1M-document corpus (excluding LLM generation); `eval_retrieval` Recall@10 ≥ 0.85, MRR@10 ≥ 0.70.  
**Constraints**: Preserve `ServiceRegistry` contract, bilingual `fa` (RTL) / `en` (LTR) parity, grounded citations + not-found short-circuit, and zero SPA/frontend framework.  
**Scale/Scope**: 1,000,000 documents (~5M–10M chunks), 3-tier design tokens, 6 UI components, 7 SVG assets.

## Constitution Check

| Principle | Compliance | Notes |
| :--- | :--- | :--- |
| **I. Django & LangChain Core** | PASS | Django + DRF + Django Admin sole UI preserved; static design-system docs are a pure static HTML reference artifact (`docs/design-system/index.html`), not an SPA. |
| **II. Grounded RAG & Pluggable Registry** | PASS | `ServiceRegistry` extended with `"rerankers"` category; `BaseRetriever` and `BaseEmbeddingProvider` contracts unchanged; grounded `[Cn]` citations & not-found short-circuit preserved. |
| **III. Zero Hardcoding & Externalized Config** | PASS | All retrieval/HNSW/RRF/reranker parameters live in `config/rag.json`; all visual tokens live in `tokens/design-tokens.json` & `themes/*.json`. |
| **IV. Bilingual i18n & Accessible Admin** | PASS | All new Admin/CLI/error strings wrapped in `gettext`/`gettext_lazy`; Day-mode contrast fixed to ≥ 4.5:1; logical CSS properties enforced. |
| **V. Simplicity, Docker & Test Discipline** | PASS | `docker-compose.yml` updated to `pgvector/pgvector:pg16` with tuned Postgres flags; SQLite fallback preserved; full TDD + CI gates enforced. |

## Execution Sequence

1. **Phase 0 — Audit & Spec Finalisation** *(Completed)*: Forensic audit in `docs/audits/006-scalable-rag-and-design-system-audit.md` and RFC in `specs/006-scalable-rag-and-design-system/spec.md`.
2. **Phase 1 — RAG Foundation**:
   - Schema & migrations (`DocumentChunk`: `content_hash`, `embedding_version`, `language`, `ingestion_status`, `search_vector`, `embedding` / `VectorField` when pgvector active + GIN/HNSW indexes; `QueryLog`: `stage_timings`).
   - `BaseReranker`, `HeuristicReranker`, `CrossEncoderReranker` + `ServiceRegistry("rerankers")`.
   - `HybridRetriever` v2: SQL-pushed filters, PostgreSQL `tsvector` + `pgvector` HNSW + RRF fusion + `BaseReranker` + SQLite fallback + per-stage telemetry.
   - `DocumentIngestionService` idempotent upserts + `EmbeddingBackfillService` + `backfill_embeddings` & `benchmark_retrieval` commands.
3. **Phase 2 — Evaluation Harness & Observability**:
   - Golden bilingual query fixture (`tests/fixtures/golden_queries.json`).
   - `eval_retrieval` management command (`Recall@k`, `MRR`, `nDCG`, p50/p95).
   - Structured JSON stage-timing logs without raw content leakage.
4. **Phase 3 — Design-System Token Refactor**:
   - `tokens/design-tokens.json` (Primitive → Semantic → Component) + updated `themes/day.json` & `themes/night.json` (with WCAG AA Day-mode contrast fix).
   - `static/admin/css/gozare_theme.css` & `templates/admin/` refactored to consume tokens, logical CSS properties, and 6 formal component contracts (`.gz-btn`, `.gz-badge`, `.gz-citation`, `.gz-chunk-card`, `.gz-empty-state`, `.gz-loading-state`).
   - Static component documentation generator & page (`docs/design-system/index.html`).
5. **Phase 4 — SVG Audit & Replacement**:
   - Redesign `assets/banner-gozare.svg` using `alex-banner-generation` structural model (`tmp1.svg`/`banner-gozare.svg` craft, token-driven).
   - Update `assets/rag-pipeline.svg`, `assets/system-architecture.svg`, `assets/service-extensibility.svg`, `assets/user-journey.svg` to eliminate off-token hexes, inconsistent fonts, and mixed strokes.
6. **Phase 5 — CI Enforcement & Verification**:
   - `scripts/lint_tokens.py` & `scripts/lint_svgs.py` wired into `.github/workflows/ci.yml` + `pgvector/pgvector:pg16` in CI and `docker-compose.yml`.
   - Full `pytest --cov`, `ruff`, `spectacular --validate`, `eval_retrieval`, `lint_tokens.py`, `lint_svgs.py`.

## Project Structure

### Documentation (this feature)

```text
specs/006-scalable-rag-and-design-system/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── service-and-token-contracts.md
└── tasks.md
```

### Source Code Additions & Modifications

```text
config/rag.json                          # HNSW, RRF, reranker, backfill, and latency budget config
core/registry.py                         # Add "rerankers" support in settings & health
documents/models.py                      # content_hash, embedding_version, search_vector, VectorField, indexes
documents/services/ingestion.py          # Idempotent upsert + batch embedding hook
documents/services/backfill.py           # Checkpointed EmbeddingBackfillService
core/management/commands/
├── backfill_embeddings.py               # Checkpointed batch embedding backfill CLI
├── benchmark_retrieval.py               # Synthetic 1M-chunk load/latency benchmark CLI
└── eval_retrieval.py                    # Golden-set Recall@k, MRR, nDCG CLI
qa/retrieval/
├── base.py                              # BaseReranker + RetrievalResult/timings
├── hybrid.py                            # SQL-pushed filter, pgvector HNSW + tsvector GIN + RRF + SQLite fallback
└── reranker.py                          # HeuristicReranker & CrossEncoderReranker with timeout fallback
qa/models.py                             # QueryLog.stage_timings JSONField
tokens/design-tokens.json                # 3-tier Primitive -> Semantic -> Component token source of truth
themes/{day,night}.json                  # Updated with semantic/component mappings & WCAG AA fixes
static/admin/css/gozare_theme.css        # Tokenized CSS, logical properties, 6 component contracts
templates/admin/                         # base_site.html & qa/console.html using component classes & ARIA
docs/design-system/index.html            # Generated inspectable design-system & component docs
scripts/
├── build_design_system.py               # Generates CSS/docs from tokens/design-tokens.json
├── lint_tokens.py                       # Validates 3-tier tokens, WCAG AA contrast, zero raw hexes, logical CSS
└── lint_svgs.py                         # Validates SVG token colors, strokes, fonts, a11y, no external URLs
assets/*.svg                             # Redesigned banner-gozare.svg + token-compliant architecture SVGs
```
