# Phase 1 Data Model Extensions

## `documents.DocumentChunk`

Existing fields preserved (`id`, `document`, `chunk_index`, `content`, `normalized_content`, `char_start`, `char_end`, `token_estimate`, `metadata`, `embedding`, `created_at`).

### Added Fields
- `content_hash`: `CharField(max_length=64, blank=True, db_index=True)` — SHA-256 of `content` for idempotent upserts and skip-unchanged backfills.
- `language`: `CharField(max_length=8, default="en", db_index=True)` — denormalized from `Document.language` to avoid `JOIN` during 1M-row vector/FTS filtering.
- `ingestion_status`: `CharField(max_length=16, default="ready", db_index=True)` — denormalized from `Document.ingestion_status` for single-table SQL filtering.
- `embedding_version`: `CharField(max_length=32, default="", blank=True, db_index=True)` — tracks active embedding model/version for zero-downtime re-embedding.
- `embedding_vector`: `pgvector.django.VectorField(dimensions=384, null=True, blank=True)` (on PostgreSQL; JSON/Text fallback on SQLite so migrations and unit tests run everywhere).
- `search_vector`: `django.contrib.postgres.search.SearchVectorField(null=True, blank=True)` (PostgreSQL `tsvector`; ignored on SQLite).

### Added Indexes
- `idx_chunk_status_lang`: B-tree on `(ingestion_status, language)`
- `idx_chunk_meta_gin`: PostgreSQL `GinIndex` on `metadata`
- `idx_chunk_search_gin`: PostgreSQL `GinIndex` on `search_vector`
- `idx_chunk_emb_hnsw`: PostgreSQL `HnswIndex` on `embedding_vector` (`opclasses=["vector_cosine_ops"]`, `m=16`, `ef_construction=128`)

## `qa.QueryLog`

### Added Fields
- `stage_timings`: `JSONField(default=dict, blank=True)` — stores non-sensitive per-stage telemetry:
  - `filter_ms`: float
  - `sparse_ms`: float
  - `dense_ms`: float
  - `fusion_ms`: float
  - `rerank_ms`: float
  - `llm_ms`: float
  - `candidate_count`: int
  - `index_hit`: str (`"pgvector_hnsw+tsvector"` | `"sqlite_hybrid"`)
  - `rerank_fallback`: bool
