"""Shared pytest fixtures for Gozare TDD test suites."""

from __future__ import annotations

from collections.abc import Callable
from io import BytesIO
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from docx import Document as DocxDocument
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from rest_framework.test import APIClient


@pytest.fixture(scope="session", autouse=True)
def ensure_compiled_locales() -> None:
    """Compile .po -> .mo catalogs if missing so i18n tests pass in any execution order."""
    from pathlib import Path

    from django.conf import settings as dj_settings

    from tests.unit.test_i18n_catalogs import _compile_po_to_mo_python

    base_dir = Path(dj_settings.BASE_DIR)
    for lang in ("fa", "en"):
        po_path = base_dir / "locale" / lang / "LC_MESSAGES" / "django.po"
        mo_path = po_path.with_suffix(".mo")
        if po_path.is_file() and (
            not mo_path.is_file() or po_path.stat().st_mtime > mo_path.stat().st_mtime
        ):
            _compile_po_to_mo_python(po_path, mo_path)


@pytest.fixture(autouse=True)
def isolated_media_root(settings: Any, tmp_path_factory: pytest.TempPathFactory) -> Any:
    """Redirect MEDIA_ROOT to an isolated temporary directory during tests."""
    media_dir = tmp_path_factory.mktemp("media")
    settings.MEDIA_ROOT = media_dir
    return media_dir


@pytest.fixture
def api_client() -> APIClient:
    """Return an unauthenticated DRF APIClient."""
    return APIClient()


@pytest.fixture
def admin_user(db: Any) -> Any:
    """Create and return a Django superuser for Admin tests."""
    user_model = get_user_model()
    return user_model.objects.create_superuser(
        username="admin",
        email="admin@gozare.local",
        password="test-admin-password-123",
    )


@pytest.fixture
def admin_client(client: Any, admin_user: Any) -> Any:
    """Return a Django test client logged in as a superuser."""
    client.force_login(admin_user)
    return client


@pytest.fixture
def make_docx_bytes() -> Callable[..., bytes]:
    """Build valid in-memory .docx bytes from paragraphs and optional table rows."""

    def _builder(
        paragraphs: list[str],
        tables: list[list[list[str]]] | None = None,
        title: str | None = None,
    ) -> bytes:
        doc = DocxDocument()
        if title:
            doc.core_properties.title = title
        for para in paragraphs:
            doc.add_paragraph(para)
        for table_rows in tables or []:
            if not table_rows:
                continue
            table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
            for r_idx, row in enumerate(table_rows):
                for c_idx, cell_text in enumerate(row):
                    table.cell(r_idx, c_idx).text = cell_text
        buf = BytesIO()
        doc.save(buf)
        return buf.getvalue()

    return _builder


class FakeLLMProvider:
    """Deterministic test LLM provider wrapping LangChain FakeListChatModel."""

    provider_name = "fake"

    def __init__(self, responses: list[str] | None = None, model_name: str = "fake-chat") -> None:
        self._responses = responses or ["Mock grounded answer [C1]."]
        self._model_name = model_name

    def get_chat_model(self, **overrides: Any) -> FakeListChatModel:
        responses = overrides.get("responses", self._responses)
        return FakeListChatModel(responses=responses)

    def get_model_name(self) -> str:
        return self._model_name


@pytest.fixture
def fake_llm_factory() -> Callable[..., FakeLLMProvider]:
    """Return a factory creating deterministic FakeLLMProvider instances."""

    def _factory(
        responses: list[str] | None = None,
        model_name: str = "fake-chat",
    ) -> FakeLLMProvider:
        return FakeLLMProvider(responses=responses, model_name=model_name)

    return _factory
