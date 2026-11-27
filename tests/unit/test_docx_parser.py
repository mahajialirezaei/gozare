"""TDD unit tests for pluggable document parsers (DOCX and plain text)."""

from __future__ import annotations

from collections.abc import Callable
from io import BytesIO

import pytest

from documents.parsers.base import BaseDocumentParser, DocumentParsingError, ParsedDocument
from documents.parsers.docx_parser import DocxDocumentParser
from documents.parsers.text_parser import PlainTextDocumentParser


@pytest.mark.unit
def test_docx_parser_extracts_paragraphs_tables_bilingual_text_and_metadata(
    make_docx_bytes: Callable[..., bytes],
) -> None:
    payload = make_docx_bytes(
        paragraphs=[
            "گزاره یک سامانه پرسش و پاسخ مستند است.",
            "Gozare preserves paragraphs and tables verbatim.",
        ],
        tables=[
            [
                ["Section", "Status"],
                ["معماری", "Ready"],
            ]
        ],
        title="Bilingual Spec",
    )
    parser = DocxDocumentParser()
    assert isinstance(parser, BaseDocumentParser)
    assert ".docx" in parser.supported_extensions

    parsed = parser.parse(BytesIO(payload), filename="spec.docx")
    assert isinstance(parsed, ParsedDocument)
    assert "گزاره یک سامانه پرسش و پاسخ مستند است." in parsed.full_text
    assert "Gozare preserves paragraphs and tables verbatim." in parsed.full_text
    assert "Section | Status" in parsed.full_text
    assert "معماری | Ready" in parsed.full_text
    assert parsed.metadata["source_filename"] == "spec.docx"
    assert parsed.metadata["docx_title"] == "Bilingual Spec"
    assert parsed.metadata["paragraph_count"] == 2
    assert parsed.metadata["table_count"] == 1


@pytest.mark.unit
def test_docx_parser_rejects_corrupt_or_empty_docx(
    make_docx_bytes: Callable[..., bytes],
) -> None:
    parser = DocxDocumentParser()

    with pytest.raises(DocumentParsingError):
        parser.parse(BytesIO(b"not-a-valid-zip-docx"), filename="broken.docx")

    empty_docx = make_docx_bytes(paragraphs=["   ", ""])
    with pytest.raises(DocumentParsingError):
        parser.parse(BytesIO(empty_docx), filename="empty.docx")


@pytest.mark.unit
def test_plain_text_parser_decodes_utf8_and_rejects_empty_or_binary() -> None:
    parser = PlainTextDocumentParser()
    assert isinstance(parser, BaseDocumentParser)
    assert ".txt" in parser.supported_extensions

    parsed = parser.parse(BytesIO("متن نمونه فارسی\nEnglish line".encode()), filename="note.txt")
    assert parsed.full_text == "متن نمونه فارسی\nEnglish line"
    assert parsed.metadata["source_filename"] == "note.txt"

    with pytest.raises(DocumentParsingError):
        parser.parse(BytesIO(b"   \n  "), filename="blank.txt")

    with pytest.raises(DocumentParsingError):
        parser.parse(BytesIO(b"\xff\xfe\x00\x80invalid"), filename="binary.txt")
