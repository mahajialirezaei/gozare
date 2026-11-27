"""LangChain text-splitting wrapper driven by externalized config/rag.json."""

from __future__ import annotations

from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from core.config_loader import load_rag_config
from core.text_utils import normalize_text, tokenize


@dataclass(frozen=True)
class TextChunk:
    """Normalized text chunk with character offsets and token estimate."""

    chunk_index: int
    content: str
    normalized_content: str
    char_start: int
    char_end: int
    token_estimate: int


class ChunkingService:
    """Split document full_text into ordered chunks using LangChain."""

    def __init__(
        self,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        separators: list[str] | None = None,
    ) -> None:
        cfg = load_rag_config()["chunking"]
        self.chunk_size = chunk_size if chunk_size is not None else int(cfg["chunk_size"])
        self.chunk_overlap = (
            chunk_overlap if chunk_overlap is not None else int(cfg["chunk_overlap"])
        )
        self.separators = list(separators if separators is not None else cfg["separators"])
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=self.separators,
            add_start_index=True,
        )

    def split_text(self, text: str) -> list[TextChunk]:
        """Split raw document text into ordered TextChunk records."""
        if not text or not text.strip():
            return []

        lc_docs = self._splitter.create_documents([text])
        chunks: list[TextChunk] = []
        search_cursor = 0

        for index, lc_doc in enumerate(lc_docs):
            content = lc_doc.page_content
            if not content.strip():
                continue

            start_index = lc_doc.metadata.get("start_index", -1)
            if not isinstance(start_index, int) or start_index < 0:
                found = text.find(content, search_cursor)
                start_index = found if found >= 0 else max(0, search_cursor)

            char_end = start_index + len(content)
            search_cursor = max(search_cursor, start_index + 1)

            chunks.append(
                TextChunk(
                    chunk_index=len(chunks) if len(chunks) != index else index,
                    content=content,
                    normalized_content=normalize_text(content),
                    char_start=start_index,
                    char_end=char_end,
                    token_estimate=max(1, len(tokenize(content))),
                )
            )

        return chunks
