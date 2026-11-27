# Service Registry & Pluggable Interface Contracts

**Feature**: `001-gozare-doc-qa` | **Date**: 2026-11-27

All extensible runtime services register with a centralized `ServiceRegistry` (`core/registry.py`) populated from Django settings / `config/rag.json` without hardcoding concrete classes in views or orchestration services.

## 1. `core.registry.ServiceRegistry`

```python
class ServiceRegistry(Generic[T]):
    def register(self, key: str, dotted_path_or_cls: str | type[T]) -> None: ...
    def get(self, key: str, **init_kwargs) -> T: ...
    def list_keys(self) -> list[str]: ...
```

- Supports lazy dotted-path import (`import_string`) so unused providers never fail startup if optional extras are absent.
- Raises a localized configuration error if an unknown key is requested.

## 2. Document Parser Contract (`documents.parsers.base.BaseDocumentParser`)

```python
@dataclass(frozen=True)
class ParsedDocument:
    full_text: str
    metadata: dict[str, Any]

class BaseDocumentParser(ABC):
    supported_extensions: tuple[str, ...]

    @abstractmethod
    def parse(self, file_obj: BinaryIO, filename: str = "") -> ParsedDocument:
        """Extract complete plain text and structured metadata from an uploaded file."""
```

- Built-in implementations:
  - `docx`: `DocxDocumentParser` (paragraphs + tables via `python-docx`).
  - `txt`: `PlainTextDocumentParser` (UTF-8 plain text fallback).

## 3. Retriever & Embedding Contracts (`qa.retrieval.base`)

```python
@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str
    chunk_index: int
    content: str
    score: float
    score_breakdown: dict[str, float]

class BaseEmbeddingProvider(ABC):
    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]: ...

class BaseRetriever(ABC):
    @abstractmethod
    def retrieve(
        self,
        query: str,
        *,
        top_k: int,
        filters: dict[str, Any] | None = None,
        language: str | None = None,
    ) -> list[RetrievedChunk]:
        """Filter, score, and rerank relevant chunks for the query."""
```

- Built-in implementation:
  - `hybrid`: `HybridRetriever` (BM25 + TF-IDF cosine + optional `BaseEmbeddingProvider` similarity + metadata filter + reranker).

## 4. LLM Provider Contract (`qa.llm.base.BaseLLMProvider`)

```python
class BaseLLMProvider(ABC):
    provider_name: str

    @abstractmethod
    def get_chat_model(self, **overrides: Any) -> BaseChatModel:
        """Return a configured LangChain BaseChatModel instance."""

    @abstractmethod
    def get_model_name(self) -> str:
        """Return the active model identifier for logging and citations."""
```

- Built-in implementation:
  - `openrouter`: `OpenRouterLLMProvider` returning `langchain_openai.ChatOpenAI` configured from `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`, and `config/rag.json`.
