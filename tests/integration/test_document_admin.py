"""TDD integration tests for Django Admin document CRUD, inline chunks, and re-index."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from documents.models import Document, DocumentChunk


@pytest.mark.integration
@pytest.mark.django_db
def test_admin_document_crud_inline_chunks_reindex_and_delete(
    admin_client: Any,
    make_docx_bytes: Callable[..., bytes],
) -> None:
    changelist_url = reverse("admin:documents_document_changelist")
    add_url = reverse("admin:documents_document_add")

    # Changelist renders cleanly
    list_resp = admin_client.get(changelist_url)
    assert list_resp.status_code == 200

    # Upload a .docx through Admin add form with required inline management form data
    docx_bytes = make_docx_bytes(
        paragraphs=[
            "First admin uploaded paragraph.",
            "Second admin uploaded paragraph.",
        ]
    )
    upload = SimpleUploadedFile(
        "admin_doc.docx",
        docx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    add_payload = {
        "title": "Admin DOCX Document",
        "source_type": "docx",
        "source_file": upload,
        "full_text": "",
        "language": "en",
        "metadata": "{}",
        "chunks-TOTAL_FORMS": "0",
        "chunks-INITIAL_FORMS": "0",
        "chunks-MIN_NUM_FORMS": "0",
        "chunks-MAX_NUM_FORMS": "1000",
    }
    create_resp = admin_client.post(add_url, data=add_payload)
    assert create_resp.status_code in {200, 302}
    if create_resp.status_code == 200:
        pytest.fail(
            f"Admin add form returned validation errors: {create_resp.context['adminform'].errors}"
        )

    doc = Document.objects.get(title="Admin DOCX Document")
    assert doc.ingestion_status == Document.IngestionStatus.READY
    assert doc.chunk_count >= 1
    assert "First admin uploaded paragraph." in doc.full_text

    # Change page displays inline DocumentChunk content
    change_url = reverse("admin:documents_document_change", args=[doc.id])
    change_resp = admin_client.get(change_url)
    assert change_resp.status_code == 200
    assert "First admin uploaded paragraph." in change_resp.content.decode("utf-8")

    # Editing full_text in Admin changeform re-indexes chunks cleanly
    old_checksum = doc.checksum
    edit_payload = {
        "title": "Admin DOCX Document",
        "source_type": "docx",
        "full_text": "Edited admin full text replacing DOCX extraction.",
        "language": "en",
        "metadata": "{}",
        "chunks-TOTAL_FORMS": str(doc.chunk_count),
        "chunks-INITIAL_FORMS": str(doc.chunk_count),
        "chunks-MIN_NUM_FORMS": "0",
        "chunks-MAX_NUM_FORMS": "1000",
    }
    for idx, chunk in enumerate(doc.chunks.order_by("chunk_index")):
        edit_payload[f"chunks-{idx}-id"] = str(chunk.id)
        edit_payload[f"chunks-{idx}-document"] = str(doc.id)

    edit_resp = admin_client.post(change_url, data=edit_payload)
    assert edit_resp.status_code == 302
    doc.refresh_from_db()
    assert doc.checksum != old_checksum
    assert doc.chunks.get().content == "Edited admin full text replacing DOCX extraction."

    # Run "Re-index selected documents" admin action
    reindex_resp = admin_client.post(
        changelist_url,
        data={
            "action": "reindex_selected_documents",
            "_selected_action": [str(doc.id)],
        },
        follow=True,
    )
    assert reindex_resp.status_code == 200

    # Delete via Admin cascades cleanly
    delete_url = reverse("admin:documents_document_delete", args=[doc.id])
    del_resp = admin_client.post(delete_url, data={"post": "yes"})
    assert del_resp.status_code == 302
    assert not Document.objects.filter(id=doc.id).exists()
    assert not DocumentChunk.objects.filter(document_id=doc.id).exists()
