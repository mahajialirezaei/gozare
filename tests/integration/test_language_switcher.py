"""TDD integration tests for Admin language switcher, RTL/LTR attributes, and /api/languages/."""

from __future__ import annotations

from typing import Any

import pytest
from django.urls import reverse
from rest_framework.test import APIClient


@pytest.mark.integration
@pytest.mark.django_db
def test_languages_api_and_localized_error_envelope(api_client: APIClient) -> None:
    resp = api_client.get("/api/languages/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["default"] == "fa"
    codes = {item["code"]: item for item in body["languages"]}
    assert codes["fa"]["direction"] == "rtl"
    assert codes["en"]["direction"] == "ltr"

    # Localized DRF validation error with Accept-Language: fa
    fa_err = api_client.post(
        "/api/ask/",
        data={"question": "   "},
        format="json",
        HTTP_ACCEPT_LANGUAGE="fa",
    )
    assert fa_err.status_code == 400
    assert fa_err.json()["error"]["code"] == "validation_error"
    assert (
        fa_err.json()["error"]["message"] != "Validation failed. Please check the submitted fields."
    )


@pytest.mark.integration
@pytest.mark.django_db
def test_admin_language_switcher_persists_session_and_toggles_rtl_ltr(
    admin_client: Any,
) -> None:
    switch_url = reverse("admin-set-language")
    admin_index = reverse("admin:index")

    # Switch to Persian (RTL)
    resp_fa = admin_client.post(
        switch_url,
        data={"language": "fa", "next": admin_index},
        follow=True,
    )
    assert resp_fa.status_code == 200
    html_fa = resp_fa.content.decode("utf-8")
    assert 'lang="fa"' in html_fa
    assert 'dir="rtl"' in html_fa

    # Persists on subsequent GET
    index_fa = admin_client.get(admin_index)
    assert 'lang="fa"' in index_fa.content.decode("utf-8")
    assert 'dir="rtl"' in index_fa.content.decode("utf-8")

    # Switch to English (LTR)
    resp_en = admin_client.post(
        switch_url,
        data={"language": "en", "next": admin_index},
        follow=True,
    )
    assert resp_en.status_code == 200
    html_en = resp_en.content.decode("utf-8")
    assert 'lang="en"' in html_en
    assert 'dir="ltr"' in html_en


@pytest.mark.django_db
def test_api_lang_query_param_switches_content_language(client) -> None:
    resp_en = client.get("/api/health/?lang=en")
    assert resp_en.status_code == 200
    assert resp_en.headers.get("Content-Language") == "en"

    resp_fa = client.get("/api/health/?lang=fa")
    assert resp_fa.status_code == 200
    assert resp_fa.headers.get("Content-Language") == "fa"

    # Invalid lang falls back gracefully without error
    resp_invalid = client.get("/api/health/?lang=xx")
    assert resp_invalid.status_code == 200
    assert resp_invalid.headers.get("Content-Language") in {"fa", "en"}
