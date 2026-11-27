# Data Model: Gozare (گزاره)

**Feature**: `001-gozare-doc-qa` | **Date**: 2026-11-27

All models inherit clean timestamps and use Django `gettext_lazy` for every `verbose_name` and `help_text`. In PostgreSQL 16, `JSONField` columns map natively to `JSONB`; in SQLite fallback mode, Django maps them transparently to JSON text.

## Entity Relationship Diagram

```mermaid
erDiagram
    Document ||--o{ DocumentChunk : "splits into (CASCADE)"
    Question ||--o| Answer : "produces (CASCADE)"
    Question ||--o{ QueryLog : "audits (CASCADE)"
    Answer ||--o{ QueryLog : "referenced by (SET_NULL)"
```

## 1. `documents.Document`

Represents a source document uploaded via `.docx` or authored directly as text.

| Field | Type & Constraints | Notes / Validation |
|-------|-------------------|--------------------|
| `id` | `UUIDField(primary_key=True, default=uuid4, editable=False)` | Stable API & citation identifier |
| `title` | `CharField(max_length=255, db_index=True)` | Required, non-blank after strip |
| `source_type` | `CharField(max_length=16, choices=['docx', 'text'], default='text')` | Derived automatically on file upload |
| `source_file` | `FileField(upload_to='documents/%Y/%m/', blank=True, null=True)` | Validated `.docx` extension + max size limit from config |
| `full_text` | `TextField(blank=True)` | Complete extracted/authored text preserved verbatim |
| `language` | `CharField(max_length=8, choices=['fa', 'en', 'auto'], default='auto', db_index=True)` | Auto-detected or explicitly assigned |
| `metadata` | `JSONField(default=dict, blank=True)` | Arbitrary key-value tags (`category`, `author`, `department`) for retrieval filtering |
| `ingestion_status` | `CharField(max_length=16, choices=['pending', 'processing', 'ready', 'failed'], default='pending', db_index=True)` | State transitions guarded by ingestion service |
| `ingestion_error` | `TextField(blank=True)` | Translatable diagnostic message when `failed` |
| `chunk_count` | `PositiveIntegerField(default=0)` | Denormalized count kept synced on ingestion |
| `checksum` | `CharField(max_length=64, blank=True, db_index=True)` | SHA-256 of `full_text` to detect edits/re-indexing needs |
| `created_at` | `DateTimeField(auto_now_add=True, db_index=True)` | UTC timestamp |
| `updated_at` | `DateTimeField(auto_now=True)` | UTC timestamp |

**Indexes**:
- Composite `(ingestion_status, language)` for fast filtered retrieval pre-queries.
- Composite `(-created_at,)` ordering in Admin & API pagination.

**State Transitions**:
- `pending` → `processing` → `ready` (on successful parse + chunk creation)
- `pending` / `processing` → `failed` (on corrupt `.docx`, empty text, or parser failure; clears stale chunks atomically)
- `ready` / `failed` → `processing` (on re-upload, full-text edit, or Admin "Re-index" action)

---

## 2. `documents.DocumentChunk`

Represents an ordered, searchable passage sliced from a `Document`.

| Field | Type & Constraints | Notes / Validation |
|-------|-------------------|--------------------|
| `id` | `UUIDField(primary_key=True, default=uuid4, editable=False)` | Stable chunk citation ID |
| `document` | `ForeignKey(Document, on_delete=CASCADE, related_name='chunks')` | Owning document |
| `chunk_index` | `PositiveIntegerField()` | Zero-based sequence within document |
| `content` | `TextField()` | Raw readable chunk text shown in citations |
| `normalized_content` | `TextField()` | Persian/English normalized text used by BM25/TF-IDF retriever |
| `char_start` | `PositiveIntegerField(default=0)` | Start offset in `Document.full_text` |
| `char_end` | `PositiveIntegerField(default=0)` | End offset in `Document.full_text` (`>= char_start`) |
| `token_estimate` | `PositiveIntegerField(default=0)` | Lightweight token/word count estimate |
| `metadata` | `JSONField(default=dict, blank=True)` | Inherits/extends document metadata (`section`, `source_title`, `language`) |
| `embedding` | `JSONField(null=True, blank=True)` | Optional cached dense embedding vector when an embedding provider is active |
| `created_at` | `DateTimeField(auto_now_add=True)` | UTC timestamp |

**Constraints & Indexes**:
- `UniqueConstraint(fields=['document', 'chunk_index'], name='uniq_document_chunk_index')`
- Ordering: `['document', 'chunk_index']`

---

## 3. `qa.Question`

Represents a user or administrator query submitted to the Q&A system.

| Field | Type & Constraints | Notes / Validation |
|-------|-------------------|--------------------|
| `id` | `UUIDField(primary_key=True, default=uuid4, editable=False)` | Unique question ID |
| `text` | `TextField()` | Required, non-blank, max length validated from `config/rag.json` |
| `language` | `CharField(max_length=8, default='auto', db_index=True)` | Requested or detected language (`fa` / `en` / `auto`) |
| `filters` | `JSONField(default=dict, blank=True)` | Optional retrieval filters (`document_ids`, `language`, `metadata`) |
| `top_k` | `PositiveSmallIntegerField(default=5)` | Requested candidate passage limit (`1 <= top_k <= max_top_k`) |
| `submitted_by` | `ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=SET_NULL)` | Nullable for anonymous API asks; populated for Admin/authenticated asks |
| `created_at` | `DateTimeField(auto_now_add=True, db_index=True)` | UTC timestamp |

---

## 4. `qa.Answer`

Represents the generated response for a `Question`.

| Field | Type & Constraints | Notes / Validation |
|-------|-------------------|--------------------|
| `id` | `UUIDField(primary_key=True, default=uuid4, editable=False)` | Unique answer ID |
| `question` | `OneToOneField(Question, on_delete=CASCADE, related_name='answer')` | Single canonical answer per question |
| `text` | `TextField()` | Grounded response or localized "not found" statement |
| `found_in_documents` | `BooleanField(default=True, db_index=True)` | `False` when context lacked the answer |
| `citations` | `JSONField(default=list, blank=True)` | List of `{document_id, document_title, chunk_id, chunk_index, excerpt, score}` |
| `llm_provider` | `CharField(max_length=64, blank=True)` | Registry key used (e.g., `openrouter`) |
| `model_name` | `CharField(max_length=128, blank=True)` | Model identifier used (from env/config) |
| `retriever_name` | `CharField(max_length=64, blank=True)` | Retriever registry key used (e.g., `hybrid`) |
| `created_at` | `DateTimeField(auto_now_add=True, db_index=True)` | UTC timestamp |

---

## 5. `qa.QueryLog`

Audit trail and operational diagnostics for every Q&A attempt (including retrieval-only misses or upstream LLM errors).

| Field | Type & Constraints | Notes / Validation |
|-------|-------------------|--------------------|
| `id` | `UUIDField(primary_key=True, default=uuid4, editable=False)` | Unique log ID |
| `question` | `ForeignKey(Question, on_delete=CASCADE, related_name='logs')` | Linked question |
| `answer` | `ForeignKey(Answer, null=True, blank=True, on_delete=SET_NULL, related_name='logs')` | Linked answer when generation succeeded |
| `status` | `CharField(max_length=16, choices=['success', 'not_found', 'error'], db_index=True)` | Execution outcome |
| `retriever_name` | `CharField(max_length=64)` | Retriever used |
| `llm_provider` | `CharField(max_length=64, blank=True)` | LLM provider used |
| `retrieved_chunk_ids` | `JSONField(default=list, blank=True)` | Ordered list of retrieved chunk UUID strings |
| `retrieval_scores` | `JSONField(default=list, blank=True)` | List of `{chunk_id, bm25, tfidf, embedding, rerank_score}` |
| `latency_ms` | `PositiveIntegerField(default=0)` | End-to-end execution duration in milliseconds |
| `error_message` | `TextField(blank=True)` | Sanitized diagnostic detail on error (never exposes secrets) |
| `created_at` | `DateTimeField(auto_now_add=True, db_index=True)` | UTC timestamp |
