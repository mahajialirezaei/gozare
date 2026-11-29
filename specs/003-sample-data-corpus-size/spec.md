# Feature Specification: Expand Sample Data Corpus for Meaningful Retrieval Quality

**Feature Branch**: `003-sample-data-corpus-size`

**Created**: 2026-11-29

**Status**: Draft

**Input**: Audit finding — Both seeded sample DOCX files (`sample_fa.docx`, `sample_en.docx`) are
too short (<450 chars each) to produce more than 1 chunk apiece (chunk_size=800). With only 1 chunk
per document, BM25 IDF scores are always 0.0, off-topic queries score equal to or higher than
on-topic queries, and retrieval cannot demonstrate meaningful relevance ranking.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - On-Topic Queries Score Higher Than Off-Topic Queries (Priority: P1)

A developer or evaluator runs the Q&A system against the seeded sample documents and expects
that a question directly about the document content returns a higher retrieval score than an
unrelated query (e.g., "What is the weather in Tokyo?").

Currently, with single-chunk documents, BM25 IDF is 0.0 for all terms, so all queries score
identically — the system cannot demonstrate retrieval quality.

**Why this priority**: Retrieval quality is the core differentiator of a RAG system. If sample data
cannot distinguish relevant from irrelevant queries, demo/evaluation scenarios are misleading.
Constitution Principle II requires the hybrid pipeline to demonstrate meaningful BM25 + TF-IDF scoring.

**Independent Test**: Seed expanded sample documents, then verify via API or test script that the
retrieval score for an on-topic question (about the document content) is strictly greater than the
retrieval score for a clearly off-topic question (about an unrelated topic).

**Acceptance Scenarios**:

1. **Given** expanded sample documents with ≥3 chunks each, **When** `HybridRetriever.retrieve()`
   is called with an on-topic query, **Then** the returned chunks have `bm25_score > 0.0` for
   at least one chunk.
2. **Given** expanded sample documents, **When** an off-topic query ("What is the weather in Tokyo?")
   is run, **Then** the top result score is strictly lower than the top result score for
   an on-topic query about the same document.
3. **Given** an Arabic/off-topic Persian query unrelated to document content, **When** retrieval runs,
   **Then** the returned score is below the `score_threshold` defined in `config/rag.json`.

---

### User Story 2 - Multi-Chunk Documents Enable BM25 Corpus Diversity (Priority: P2)

A developer extending the system verifies that the BM25 component contributes non-zero weights
to retrieval fusion. With the current 1-chunk corpus, BM25 is functionally disabled.

**Why this priority**: BM25 is explicitly listed in Constitution Principle II as a required component
of the hybrid pipeline. If the default sample data renders BM25 inoperative, the pipeline cannot be
validated end-to-end without custom uploads.

**Independent Test**: After seeding, run a retrieval test that asserts `bm25_score > 0.0` for
at least one on-topic query. Test is independent of the full LLM pipeline.

**Acceptance Scenarios**:

1. **Given** both sample documents produce ≥3 chunks each, **When** `HybridRetriever.retrieve()`
   runs for an on-topic English query, **Then** at least one result has `bm25_score > 0.0`.
2. **Given** both sample documents produce ≥3 chunks each, **When** `HybridRetriever.retrieve()`
   runs for an on-topic Persian query, **Then** at least one result has `bm25_score > 0.0`.

---

### User Story 3 - Sample Document README Reflects Updated Query Examples (Priority: P3)

The `sample_data/README.md` documents sample queries appropriate for the expanded content.
Currently the README lists queries referencing "Gozare Architecture Guide" but query results
are ambiguous due to the retrieval quality problem.

**Why this priority**: Documentation accuracy is secondary to the retrieval fix but ensures
evaluators know which queries to run to demonstrate the system's capabilities.

**Independent Test**: Read `sample_data/README.md` and confirm the listed queries match the
actual content of the expanded sample DOCX files.

**Acceptance Scenarios**:

1. **Given** expanded sample documents, **When** a developer reads `sample_data/README.md`,
   **Then** the README lists at least 3 sample queries per language that are on-topic to the actual content.
2. **Given** a sample query from the README, **When** run against the seeded data via POST `/api/ask/`,
   **Then** the top retrieved chunk is from the correct document.

---

### Edge Cases

- What if chunk_size is changed in `config/rag.json`? The sample documents should remain large enough
  to produce ≥3 chunks under any `chunk_size` between 400 and 1000.
- What if the seed command (`seed_sample_data`) is run on an already-populated database?
  The command is idempotent — it must skip re-seeding documents that already exist (by filename/checksum).
- What if the expanded DOCX files exceed file upload limits? The upload limit is defined in settings;
  sample files should stay well under 5MB.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Each sample DOCX file (`sample_fa.docx`, `sample_en.docx`) MUST produce
  at least 3 chunks when ingested with `chunk_size=800` and `chunk_overlap=120`.
  Minimum raw text length: ≥2500 characters per document.
- **FR-002**: The expanded sample DOCX content MUST be topically coherent and relevant to the
  Gozare project (e.g., extended architecture guide, feature descriptions, or technical documentation).
- **FR-003**: After seeding, `HybridRetriever.retrieve(query, top_k=5)` for an on-topic query MUST
  return at least one chunk with `bm25_score > 0.0`.
- **FR-004**: The `seed_sample_data` management command MUST remain idempotent — running it twice
  MUST NOT create duplicate documents or chunks.
- **FR-005**: `sample_data/README.md` MUST list at least 3 sample queries per language (`fa`, `en`)
  that are demonstrably on-topic for the expanded content.
- **FR-006**: An automated test MUST assert that after seeding, each document has ≥3 chunks
  in the database with `ingestion_status=ready`.
- **FR-007**: An automated retrieval test MUST assert that on-topic query score > off-topic query
  score when both are run against the seeded corpus.

### Key Entities

- **`sample_data/sample_fa.docx`**: Persian sample document; must be expanded to ≥2500 chars raw text.
- **`sample_data/sample_en.docx`**: English sample document; must be expanded to ≥2500 chars raw text.
- **`core/management/commands/seed_sample_data.py`**: Idempotent seeder; must work with expanded docs.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `python manage.py seed_sample_data` → each document has ≥3 chunks with
  `ingestion_status=ready` confirmed via `DocumentChunk.objects.filter(document__title__contains='sample').count() >= 6`.
- **SC-002**: `HybridRetriever.retrieve("How does HybridRetriever rank chunks?")` returns
  at least one chunk with `bm25_score > 0.0`.
- **SC-003**: Top retrieval score for an on-topic query is strictly greater than top retrieval
  score for "What is the weather in Tokyo tomorrow?" — measurable via unit test assertion.
- **SC-004**: `pytest` suite passes 100% with new multi-chunk corpus and retrieval quality tests.

## Assumptions

- The expanded sample documents will be written in natural, meaningful prose (not lorem ipsum)
  to ensure BM25 term frequency distributions are realistic.
- Content will be in the same domain as the original samples: technical documentation about
  Gozare's architecture, components, and usage.
- The `chunk_size=800` and `chunk_overlap=120` values in `config/rag.json` will not be changed
  as part of this feature — the sample documents must be sized appropriately for the existing config.
- Embedding-based retrieval is not required to show non-zero scores (embedding model may be absent
  in default dev setup); only BM25 and TF-IDF scores must be meaningful.
