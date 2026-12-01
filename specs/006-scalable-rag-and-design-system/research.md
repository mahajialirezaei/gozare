# Phase 0 Research & Architectural Decisions

## 1. pgvector Index Choice: HNSW vs. IVFFlat at 1M Documents (5M–10M Chunks)
- **Decision**: Use `pgvector` `HnswIndex` (`vector_cosine_ops`, `m=16`, `ef_construction=128`, `hnsw.ef_search=64`) with 384-dim `float32` vectors (configurable via `config/rag.json`).
- **Rationale**: HNSW provides consistent sub-50ms p95 ANN search at 95%+ recall without requiring a separate k-means training phase or full index rebuilds as documents are incrementally ingested.
- **Alternatives Considered**: `IVFFlat` (requires periodic `REINDEX` as data distribution shifts and has lower recall under selective metadata filters).
- **PostgreSQL Tuning**: `shared_buffers = 4GB`, `effective_cache_size = 12GB`, `maintenance_work_mem = 2GB`, `max_parallel_maintenance_workers = 4` for fast HNSW graph construction (~8.3 GB index footprint for 5M × 384d vectors).

## 2. Hybrid Fusion: Reciprocal Rank Fusion (RRF) vs. Linear Score Blending
- **Decision**: Use Reciprocal Rank Fusion ($\text{RRF}(d) = \sum_i \frac{w_i}{k + r_i(d)}$, $k=60$) to combine sparse (`tsvector` / BM25) and dense (`pgvector` cosine) candidate lists.
- **Rationale**: `ts_rank_cd` and cosine similarity have incompatible score distributions; linear min-max normalization is sensitive to single outliers. RRF is rank-based, scale-invariant, and requires minimal tuning.
- **Alternatives Considered**: Weighted linear sum (current implementation; brittle across corpora).

## 3. Second-Stage Cross-Encoder Reranker & Fallback
- **Decision**: Introduce `BaseReranker` in `qa/retrieval/base.py` registered in `GOZARE_SERVICES["rerankers"]`, with `HeuristicReranker` (zero-dependency fallback) and `CrossEncoderReranker` (scores top-N RRF candidates in batches with `rerank_timeout_ms = 250` budget).
- **Rationale**: Preserves `ServiceRegistry` extensibility and offline CI execution while enabling production cross-encoder rescoring with guaranteed latency bounds.

## 4. SQLite Local Fallback Compatibility
- **Decision**: Keep `HybridRetriever` backend-aware (`connection.vendor == "postgresql"` + pgvector availability vs. SQLite in-process fallback), using the same `BaseReranker` and `stage_timings` contract.
- **Rationale**: Constitution Principle V mandates zero-setup SQLite fallback for local development and fast unit tests.

## 5. Three-Tier Design Tokens & WCAG AA Contrast Fix
- **Decision**: Author `tokens/design-tokens.json` with `primitive`, `semantic`, and `component` tiers, synced with `themes/day.json` and `themes/night.json`. Darken Day-mode `accent` text token to `#007A6E` (5.18:1 on `#FFFFFF`) and pair Day-mode `highlight` badges with `#1E1E2F` text on `#FEF3C7` (12.8:1).
- **Rationale**: Fixes the audited Day-mode WCAG AA contrast failure (3.03:1) while preserving the Morning Archive aesthetic.

## 6. SVG Governance & Banner Redesign
- **Decision**: Redesign `assets/banner-gozare.svg` using the `alex-banner-generation` split-hero + bento architecture model, strictly using tokens from `tokens/design-tokens.json`, and enforce all rules via `scripts/lint_svgs.py` in CI.
- **Rationale**: Replaces decorative AI-slop with an architecture-communicating hero and prevents off-token hexes, mixed strokes, or broken external URLs.
