"""DOCX parser extracting paragraphs, tables in reading order, and core properties."""

from __future__ import annotations

from typing import Any, BinaryIO

from django.utils.translation import gettext as _
from docx import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from documents.parsers.base import BaseDocumentParser, DocumentParsingError, ParsedDocument


class DocxDocumentParser(BaseDocumentParser):
    """Parse Microsoft Word .docx files via python-docx."""

    supported_extensions = (".docx",)

    def parse(self, file_obj: BinaryIO, filename: str = "") -> ParsedDocument:
        """Extract paragraphs, tables, and core properties from a .docx stream."""
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)

        try:
            docx_obj = DocxDocument(file_obj)
        except Exception as exc:
            raise DocumentParsingError(
                _("Failed to read DOCX file '%(filename)s': %(error)s")
                % {"filename": filename or "upload.docx", "error": exc}
            ) from exc

        blocks: list[str] = []
        paragraph_count = 0
        table_count = 0

        for child in docx_obj.element.body.iterchildren():
            if isinstance(child, CT_P):
                text = Paragraph(child, docx_obj).text.strip()
                if text:
                    blocks.append(text)
                    paragraph_count += 1
            elif isinstance(child, CT_Tbl):
                table = Table(child, docx_obj)
                row_lines: list[str] = []
                for row in table.rows:
                    cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                    if any(cells):
                        row_lines.append(" | ".join(cells))
                if row_lines:
                    blocks.append("\n".join(row_lines))
                    table_count += 1

        full_text = "\n\n".join(blocks).strip()
        if not full_text:
            raise DocumentParsingError(
                _("The uploaded DOCX file '%(filename)s' contains no readable text.")
                % {"filename": filename or "upload.docx"}
            )

        metadata: dict[str, Any] = {
            "source_filename": filename,
            "paragraph_count": paragraph_count,
            "table_count": table_count,
        }
        core_props = docx_obj.core_properties
        if core_props.title:
            metadata["docx_title"] = core_props.title.strip()
        if core_props.author:
            metadata["docx_author"] = core_props.author.strip()
        if core_props.subject:
            metadata["docx_subject"] = core_props.subject.strip()

        return ParsedDocument(full_text=full_text, metadata=metadata)
