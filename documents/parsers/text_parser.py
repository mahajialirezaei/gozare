"""UTF-8 plain text document parser."""

from __future__ import annotations

from typing import BinaryIO

from django.utils.translation import gettext as _

from documents.parsers.base import BaseDocumentParser, DocumentParsingError, ParsedDocument


class PlainTextDocumentParser(BaseDocumentParser):
    """Parse UTF-8 plain-text files."""

    supported_extensions = (".txt",)

    def parse(self, file_obj: BinaryIO, filename: str = "") -> ParsedDocument:
        """Decode UTF-8 bytes and validate non-empty text content."""
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)

        raw_bytes = file_obj.read()
        try:
            text = raw_bytes.decode("utf-8-sig").strip()
        except UnicodeDecodeError as exc:
            raise DocumentParsingError(
                _("Text file '%(filename)s' is not valid UTF-8.")
                % {"filename": filename or "upload.txt"}
            ) from exc

        if not text:
            raise DocumentParsingError(
                _("The uploaded text file '%(filename)s' is empty.")
                % {"filename": filename or "upload.txt"}
            )

        return ParsedDocument(
            full_text=text,
            metadata={"source_filename": filename},
        )
