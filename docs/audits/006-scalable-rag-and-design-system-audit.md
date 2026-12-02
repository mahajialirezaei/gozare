# Forensic Engineering Audit: Scalability, Retrieval Quality & Design System

**Date**: 2026-12-01  
**Branch**: `feat/scalable-rag-and-design-system-v2`  
**Scope**: Full repository audit (`core/`, `documents/`, `qa/`, `assets/`, `themes/`, `static/`, `templates/`, `config/`, `docker-compose.yml`, `.github/workflows/ci.yml`)  
**Target Scale**: 1,000,000 documents (~5,000,000–10,000,000 chunks) with sub-second p95 retrieval latency and enforceable design-system governance.

---

## Executive Summary

Gozare (گزاره) has a clean, well-tested Django 5 + DRF + LangChain foundation with a working `ServiceRegistry` (`core/registry.py`) and bilingual `fa`/`en` support. However, the current implementation is a **prototype-scale** system in both retrieval architecture and UI engineering:

1. **Retrieval collapses at >50k chunks**: `HybridRetriever.retrieve()` (`qa/retrieval/hybrid.py`) loads all `DocumentChunk` rows into Python memory on every query, fits `BM25Okapi` and `TfidfVectorizer` from scratch per request, and computes embeddings at query time.
2. **No production reranker or evaluation harness**: `qa/retrieval/reranker.py` only performs a substring exact-match boost and greedy document-diversity penalty; there is no cross-encoder reranker contract, no latency budget, and no Recall@k / MRR / nDCG evaluation suite.
3. **Design system is a flat token contract, not an enforceable practice**: `themes/*.json` has only 10 flat color keys; `gozare_theme.css` and `base_site.html` hardcode typography sizes, borders, and transitions; `documents/admin.py` references `.gz-badge` classes that do not exist in CSS; Day-mode `--gz-accent` (`#00A896` on `#FFFFFF`) fails WCAG AA contrast (3.03:1 < 4.5:1).
4. **SVG assets exhibit AI-slop and governance gaps**: `assets/banner-gozare.svg` is a decorative gradient card with fragile relative `@font-face` URLs; `assets/system-architecture.svg` drops `'Pelak'`/`'JetBrains Mono'` in Layers 3–4; all diagrams use off-token hexes (`#64748B`, `#CBD5E1`) and inconsistent stroke widths; CI only checks XML parseability (`ET.parse`).

---

## 1. AI-Slop & Visual Asset Audit (`assets/*.svg`)

| Asset | Dimensions | Findings | Severity |
| :--- | :--- | :--- | :--- |
| `assets/banner-gozare.svg` | `1200×300` | Decorative linear-gradient card + generic 40px square grid + 4px bar + watermark; does not communicate architecture or capabilities; `@font-face` uses relative `fonts/*.woff2` which fail under GitHub `camo` proxy; mixes `.ttf` and `.woff2`. | **High** |
| `assets/system-architecture.svg` | `1200×660` | **Font inconsistency**: Layers A/B use `'Pelak'`/`'JetBrains Mono'`, whereas Layer 3, Layer 4, and footer hardcode `system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif`. Uses off-token `#64748B` and `#CBD5E1`. Mixed stroke widths (`1.5`, `1.6`, `1.8`). | **High** |
| `assets/rag-pipeline.svg` | `1200×630` | Outdated pipeline: shows `PostgreSQL JSONB / SQLite` as chunk store, no `pgvector` HNSW, no RRF fusion, no cross-encoder reranker. Uses off-token `#64748B`, `#CBD5E1` and mixed stroke widths (`1.5`, `1.6`, `2`). | **Medium** |
| `assets/user-journey.svg` | `1200×500` | Uses off-token `#64748B`, `#CBD5E1`; mixed stroke widths (`1.5`, `1.6`, `2`). | **Low** |
| `assets/service-extensibility.svg` | `1200×490` | Mixed stroke widths (`1.2`, `1.5`, `1.6`); omits `BaseReranker` and `VectorStore` contracts. | **Medium** |
| `assets/logo-mark.svg` & `assets/logo-gozare.svg` | `64×64`, `360×80` | Clean geometric citation-bracket mark, but duplicates raw SVG paths and hardcodes Night-mode hexes (`#0B1026`, `#151A35`, `#6C5CE7`, `#00D9C0`, `#F4B942`) with no token-generation link or Day variant. | **Low** |

**CI Gap (`.github/workflows/ci.yml`)**:
- Lines 58–59 only execute `ET.parse(svg_file)`. There is no check for off-token hex colors, external CDN URLs, missing accessibility attributes (`role="img"`, `aria-label`, `<title>`, `<desc>`), banned `<image>`/raster embeds, or unapproved stroke widths.

---

## 2. Design-System Gaps (`DESIGN.md`, `themes/*.json`, CSS, Templates)

1. **Missing 3-Tier Token Hierarchy**:
   - `themes/night.json` and `themes/day.json` define only a flat `colors` object (`base`, `surface`, `surface_alt`, `border`, `primary`, `accent`, `highlight`, `text`, `text_muted`, `danger`) plus `fonts`, `spacing`, `radius`.
   - No **Primitive** layer (raw color scales, numeric spacing/radius/type/motion/border-width scales).
   - No **Semantic** layer (`surface.canvas`, `surface.elevated`, `text.primary`, `text.muted`, `border.hairline`, `status.ready.fg/bg`).
   - No **Component** layer (`button.primary.bg`, `badge.ready.bg`, `citation.border`, `chunk_card.bg`).
2. **Hardcoded Values Bypassing Tokens**:
   - `static/admin/css/gozare_theme.css`: Hardcodes `font-size: 18px` (`.material-symbols-outlined`), `28px` (`.gz-brand-mark`), `0.9375rem`, `1.125rem`, `0.8125rem`, `line-height: 1.65 / 1.5 / 1.55`, `border-inline-start: 3px solid`, `150ms ease`, and `@media (max-width: 640px)`.
   - `templates/admin/base_site.html`: Manually duplicates 22 `--gz-*` custom properties in an inline `<style>` block instead of reading a generated token contract.
3. **Broken / Undocumented Component API**:
   - `documents/admin.py:89` renders `<span class="gz-badge gz-badge--{}">` (`ready`, `processing`, `pending`, `failed`), **none of which are styled in `gozare_theme.css`**.
   - `templates/admin/base_site.html:56,67` uses `.visually-hidden` and `.gz-console-nav-link`, neither of which is defined in `gozare_theme.css`.
   - No component API specification or state matrix (`default`, `hover`, `focus-visible`, `disabled`, `loading`, `empty`, `error`) exists for buttons, badges, citation blocks, chunk cards, empty states, or loading states.
4. **Accessibility & RTL/LTR Governance**:
   - **WCAG AA Contrast Failure**: In `themes/day.json`, `accent` (`#00A896`) on `surface` (`#FFFFFF`) has a contrast ratio of **3.03:1**, failing WCAG AA (4.5:1) when used as `--header-link-color` and `--link-hover-color` in `gozare_theme.css:99,105`. Similarly, `highlight` (`#E6A817`) on `#FFFFFF` is **2.07:1**.
   - `templates/admin/qa/console.html` lacks `aria-live="polite"` on the answer/error output region and does not bind `dir` dynamically on the question `<textarea>` when the user selects `fa` vs `en`.
   - No automated token-lint, contrast-lint, or RTL/LTR CSS logical-property check in CI.

---

## 3. Scalability Bottlenecks at 1,000,000 Documents

Assuming 1,000,000 documents × 5–10 chunks/doc = **5,000,000–10,000,000 `DocumentChunk` rows**:

| Component | Current Implementation | Bottleneck at 1M Docs |
| :--- | :--- | :--- |
| **Chunk Loading** (`qa/retrieval/hybrid.py:86`) | `list(qs.order_by("document_id", "chunk_index"))` | Fetches all 5M–10M rows into Python RAM on **every** query (>25 GB RAM, immediate OOM). |
| **BM25 & TF-IDF** (`qa/retrieval/hybrid.py:132-149`) | `BM25Okapi(corpus_tokens)` + `TfidfVectorizer().fit_transform(corpus_texts)` per request | $O(N)$ index rebuild on every query; >60s latency at 1M docs. |
| **Dense Embeddings** (`qa/retrieval/hybrid.py:158-159`) | `embed_documents([c.content for c in chunks])` at query time; stored as `JSONField` | Re-embeds entire corpus per query; `JSONField` cannot be indexed with `pgvector` HNSW/IVFFlat. |
| **Metadata Filtering** (`qa/retrieval/hybrid.py:88-97`) | Python list comprehension over all loaded chunks | Full-table scan + Python loop instead of PostgreSQL JSONB GIN index (`@>`). |
| **Database Schema** (`documents/models.py`) | No `VectorField`, no `SearchVectorField` (`tsvector`) + GIN, no GIN on `metadata` | Sequential scans on `DocumentChunk` (millions of rows). |
| **Ingestion** (`documents/services/ingestion.py:91-106`) | Synchronous `delete()` + `bulk_create()`, no batch embedding, no checkpointed backfill | Blocks HTTP workers on large files; no idempotent chunk upsert or zero-downtime re-embedding. |
| **Infrastructure** (`docker-compose.yml`) | `postgres:16-alpine` without `pgvector` and without memory/index tuning | No native ANN vector search; default `shared_buffers` (128MB) & `maintenance_work_mem` (64MB) unsuitable for 1M+ HNSW builds. |

---

## 4. Retrieval & Reranking Weaknesses

1. **Score Fusion Fragility**: `HybridRetriever` uses linear min-max normalization (`w_bm25 * bm25 + w_tfidf * tfidf + w_emb * emb`). Min-max normalization distorts score distributions when one stage returns a flat tail or single outlier; Reciprocal Rank Fusion (RRF) is rank-based and robust across heterogeneous scorers.
2. **No Second-Stage Cross-Encoder Reranker**: `qa/retrieval/reranker.py` only applies `exact_match_boost` (+0.20) and `diversity_penalty` (-0.15). There is no `BaseReranker` interface in `ServiceRegistry`, no cross-encoder scoring `(query, passage)` pairs, no batching/latency budget, and no fallback when reranking times out.
3. **No Evaluation Harness**: Zero offline retrieval metrics (`Recall@k`, `MRR`, `nDCG@k`), no golden bilingual query set, and no CI gate to measure retrieval quality regressions.
4. **Insufficient Observability**: `QueryLog` only stores total `latency_ms`. No per-stage timing (`retrieval_ms`, `rerank_ms`, `llm_ms`), no `candidate_count`, and no `index_hit` telemetry.
