"""Base contracts for pluggable document parsers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, BinaryIO


class DocumentParsingError(ValueError):
    """Raised when an uploaded document cannot be parsed or produces empty text."""


@dataclass(frozen=True)
class ParsedDocument:
    """Extracted document content and structured metadata."""

    full_text: str
    metadata: dict[str, Any]


class BaseDocumentParser(ABC):
    """Abstract contract for document parsers registered in ServiceRegistry."""

    supported_extensions: tuple[str, ...] = ()

    @abstractmethod
    def parse(self, file_obj: BinaryIO, filename: str = "") -> ParsedDocument:
        """Extract complete plain text and structured metadata from a binary stream."""
