"""TDD contract tests for /api/documents/ and /api/documents/{id}/upload/ endpoints."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from documents.models import Document, DocumentChunk


@pytest.mark.contract
@pytest.mark.django_db
def test_documents_crud_json_lifecycle_and_pagination(api_client: APIClient) -> None:
    # Create via JSON
    create_resp = api_client.post(
        "/api/documents/",
        data={
            "title": "Architecture Overview",
            "full_text": "Gozare uses Django, DRF, and LangChain for grounded Q&A.",
            "language": "en",
            "metadata": {"category": "architecture"},
        },
        format="json",
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    doc_id = created["id"]
    assert created["title"] == "Architecture Overview"
    assert created["ingestion_status"] == "ready"
    assert created["chunk_count"] >= 1
    assert created["checksum"]
    assert created["metadata"] == {"category": "architecture"}

    # List with pagination and filtering
    list_resp = api_client.get(
        "/api/documents/?ingestion_status=ready&language=en&search=LangChain"
    )
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert set(["count", "next", "previous", "results"]) <= set(list_body.keys())
    assert list_body["count"] == 1
    assert list_body["results"][0]["id"] == doc_id

    # Retrieve detail includes full_text and chunk summaries
    detail_resp = api_client.get(f"/api/documents/{doc_id}/")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["full_text"] == "Gozare uses Django, DRF, and LangChain for grounded Q&A."
    assert len(detail["chunks"]) == detail["chunk_count"]
    assert detail["chunks"][0]["chunk_index"] == 0

    # PATCH updates full_text and re-indexes atomically
    patch_resp = api_client.patch(
        f"/api/documents/{doc_id}/",
        data={"full_text": "Updated architecture note referencing PostgreSQL 16."},
        format="json",
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["checksum"] != created["checksum"]
    assert DocumentChunk.objects.get(document_id=doc_id).content.startswith("Updated architecture")

    # PATCH updating title/metadata refreshes chunk metadata atomically
    meta_patch_resp = api_client.patch(
        f"/api/documents/{doc_id}/",
        data={"title": "Renamed Architecture", "metadata": {"category": "infra"}},
        format="json",
    )
    assert meta_patch_resp.status_code == 200
    chunk_meta = DocumentChunk.objects.get(document_id=doc_id).metadata
    assert chunk_meta["source_title"] == "Renamed Architecture"
    assert chunk_meta["category"] == "infra"

    # PATCH with blank full_text is rejected cleanly
    blank_patch_resp = api_client.patch(
        f"/api/documents/{doc_id}/",
        data={"full_text": "   "},
        format="json",
    )
    assert blank_patch_resp.status_code == 400
    assert blank_patch_resp.json()["error"]["code"] == "validation_error"

    # ?page_size=1 pagination works via GozarePageNumberPagination
    paged_resp = api_client.get("/api/documents/?page_size=1")
    assert paged_resp.status_code == 200
    assert len(paged_resp.json()["results"]) == 1

    # PUT replaces document cleanly
    put_resp = api_client.put(
        f"/api/documents/{doc_id}/",
        data={
            "title": "Replaced Title",
            "full_text": "Replaced body text.",
            "language": "en",
            "metadata": {"version": 2},
        },
        format="json",
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["title"] == "Replaced Title"
    assert put_resp.json()["metadata"] == {"version": 2}

    # DELETE cascades to chunks
    del_resp = api_client.delete(f"/api/documents/{doc_id}/")
    assert del_resp.status_code == 204
    assert not Document.objects.filter(id=doc_id).exists()
    assert not DocumentChunk.objects.filter(document_id=doc_id).exists()


@pytest.mark.contract
@pytest.mark.django_db
def test_documents_multipart_docx_create_and_upload_endpoint(
    api_client: APIClient,
    make_docx_bytes: Callable[..., bytes],
) -> None:
    docx_bytes = make_docx_bytes(
        paragraphs=["این سند آزمایشی فارسی در فرمت DOCX است."],
        tables=[[["کلید", "مقدار"], ["وضعیت", "آماده"]]],
    )
    upload_file = SimpleUploadedFile(
        "persian_sample.docx",
        docx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

    resp = api_client.post(
        "/api/documents/",
        data={
            "title": "سند فارسی",
            "source_file": upload_file,
            "language": "fa",
            "metadata": json.dumps({"team": "nlp"}),
        },
        format="multipart",
    )
    assert resp.status_code == 201
    body = resp.json()
    doc_id = body["id"]
    assert body["source_type"] == "docx"
    assert body["ingestion_status"] == "ready"
    assert "این سند آزمایشی فارسی در فرمت DOCX است." in body["full_text"]
    assert "وضعیت | آماده" in body["full_text"]
    assert body["metadata"]["team"] == "nlp"
    assert body["metadata"]["table_count"] == 1

    # Replace via POST /api/documents/{id}/upload/
    new_docx = make_docx_bytes(paragraphs=["Replaced DOCX content via upload action."])
    replacement = SimpleUploadedFile(
        "updated.docx",
        new_docx,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    upload_resp = api_client.post(
        f"/api/documents/{doc_id}/upload/",
        data={"file": replacement},
        format="multipart",
    )
    assert upload_resp.status_code == 200
    assert upload_resp.json()["ingestion_status"] == "ready"
    assert "Replaced DOCX content via upload action." in upload_resp.json()["full_text"]


@pytest.mark.contract
@pytest.mark.django_db
def test_documents_api_validation_errors_return_localized_envelope(
    api_client: APIClient,
) -> None:
    # Missing full_text and source_file
    empty_resp = api_client.post(
        "/api/documents/",
        data={"title": "Empty Doc"},
        format="json",
        HTTP_ACCEPT_LANGUAGE="en",
    )
    assert empty_resp.status_code == 400
    err = empty_resp.json()
    assert err["error"]["code"] == "validation_error"
    assert err["error"]["message"]
    assert err["error"]["details"]

    # Malformed multipart metadata JSON
    txt_file = SimpleUploadedFile("ok.txt", b"Valid text", content_type="text/plain")
    bad_meta_resp = api_client.post(
        "/api/documents/",
        data={"title": "Bad Meta", "source_file": txt_file, "metadata": "{not-json"},
        format="multipart",
    )
    assert bad_meta_resp.status_code == 400
    assert bad_meta_resp.json()["error"]["code"] == "validation_error"

    # Unsupported extension
    bad_ext = SimpleUploadedFile("notes.pdf", b"%PDF-1.4", content_type="application/pdf")
    ext_resp = api_client.post(
        "/api/documents/",
        data={"title": "Bad Ext", "source_file": bad_ext},
        format="multipart",
    )
    assert ext_resp.status_code == 400
    assert ext_resp.json()["error"]["code"] == "validation_error"

    # Corrupt .docx uploaded to /upload/
    doc_resp = api_client.post(
        "/api/documents/",
        data={"title": "Valid First", "full_text": "Initial valid text"},
        format="json",
    )
    doc_id = doc_resp.json()["id"]
    corrupt = SimpleUploadedFile(
        "bad.docx",
        b"not-a-docx",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    bad_upload = api_client.post(
        f"/api/documents/{doc_id}/upload/",
        data={"file": corrupt},
        format="multipart",
    )
    assert bad_upload.status_code == 400
    assert bad_upload.json()["error"]["code"] == "validation_error"
