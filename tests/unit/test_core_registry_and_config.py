"""TDD unit tests for externalized JSON config loaders, ServiceRegistry, and exception handler."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from django.urls import reverse
from django.utils import translation
from rest_framework import exceptions as drf_exceptions
from rest_framework.test import APIRequestFactory

from core.config_loader import (
    ConfigValidationError,
    load_languages_config,
    load_prompts_config,
    load_rag_config,
    load_themes,
)
from core.exceptions import gozare_exception_handler
from core.registry import ServiceNotFoundError, ServiceRegistry, build_registry_from_settings


class DummyService:
    """Sample service for testing registry resolution."""

    def __init__(self, label: str = "default") -> None:
        self.label = label


@pytest.mark.unit
def test_load_rag_config_returns_valid_sections() -> None:
    cfg = load_rag_config()
    assert cfg["chunking"]["chunk_size"] > cfg["chunking"]["chunk_overlap"]
    assert 1 <= cfg["retrieval"]["default_top_k"] <= cfg["retrieval"]["max_top_k"]
    assert cfg["llm"]["base_url"].startswith("https://")


@pytest.mark.unit
def test_load_prompts_config_returns_required_templates(tmp_path: Path) -> None:
    prompts = load_prompts_config()
    assert "{target_language_name}" in prompts["system_prompt"]
    assert "{context}" in prompts["human_prompt"]
    assert "fa" in prompts["not_found_messages"]
    assert "en" in prompts["not_found_messages"]

    bad_prompts = tmp_path / "prompts.json"
    bad_prompts.write_text(
        json.dumps(
            {
                "system_prompt": "x",
                "human_prompt": "y",
                "context_block_template": "z",
                "not_found_messages": {},
                "language_names": {"en": "English"},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigValidationError):
        load_prompts_config(bad_prompts)


@pytest.mark.unit
def test_load_languages_config_returns_fa_and_en_and_validates(tmp_path: Path) -> None:
    langs = load_languages_config()
    codes = {item["code"]: item["direction"] for item in langs["languages"]}
    assert codes == {"fa": "rtl", "en": "ltr"}
    assert langs["default"] in codes

    bad_dir = tmp_path / "langs_bad_dir.json"
    bad_dir.write_text(
        json.dumps(
            {
                "default": "en",
                "languages": [{"code": "en", "name": "English", "direction": "ttb"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigValidationError):
        load_languages_config(bad_dir)

    bad_default = tmp_path / "langs_bad_default.json"
    bad_default.write_text(
        json.dumps(
            {
                "default": "fr",
                "languages": [{"code": "en", "name": "English", "direction": "ltr"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigValidationError):
        load_languages_config(bad_default)


@pytest.mark.unit
def test_load_rag_config_raises_on_missing_invalid_or_bad_bounds(tmp_path: Path) -> None:
    with pytest.raises(ConfigValidationError):
        load_rag_config(tmp_path / "missing.json")

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ConfigValidationError):
        load_rag_config(bad_json)

    list_root = tmp_path / "list.json"
    list_root.write_text("[]", encoding="utf-8")
    with pytest.raises(ConfigValidationError):
        load_rag_config(list_root)

    incomplete = tmp_path / "incomplete.json"
    incomplete.write_text(json.dumps({"chunking": {}}), encoding="utf-8")
    with pytest.raises(ConfigValidationError):
        load_rag_config(incomplete)

    bad_chunk = tmp_path / "bad_chunk.json"
    bad_chunk.write_text(
        json.dumps(
            {
                "chunking": {"chunk_size": 100, "chunk_overlap": 200},
                "retrieval": {"default_top_k": 5, "max_top_k": 20},
                "upload": {},
                "question": {},
                "llm": {},
                "api": {},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigValidationError):
        load_rag_config(bad_chunk)

    neg_overlap = tmp_path / "neg_overlap.json"
    neg_overlap.write_text(
        json.dumps(
            {
                "chunking": {"chunk_size": 100, "chunk_overlap": -1},
                "retrieval": {"default_top_k": 5, "max_top_k": 20},
                "upload": {},
                "question": {},
                "llm": {},
                "api": {},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigValidationError):
        load_rag_config(neg_overlap)

    bad_topk = tmp_path / "bad_topk.json"
    bad_topk.write_text(
        json.dumps(
            {
                "chunking": {"chunk_size": 800, "chunk_overlap": 100},
                "retrieval": {"default_top_k": 30, "max_top_k": 20},
                "upload": {},
                "question": {},
                "llm": {},
                "api": {},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigValidationError):
        load_rag_config(bad_topk)


@pytest.mark.unit
def test_load_themes_validates_schema_and_handles_missing_dir(tmp_path: Path) -> None:
    assert load_themes(tmp_path / "absent") == {}

    valid_theme = {
        "id": "night",
        "name": "Arcane Archive",
        "mode": "dark",
        "colors": {
            "base": "#0B1026",
            "surface": "#151A35",
            "primary": "#6C5CE7",
            "accent": "#00D9C0",
            "highlight": "#F4B942",
            "text": "#F5F3FF",
            "danger": "#FF6B6B",
        },
        "fonts": {"persian": "Pelak", "english": "Pelak", "mono": "JetBrains Mono"},
    }
    (tmp_path / "night.json").write_text(json.dumps(valid_theme), encoding="utf-8")
    themes = load_themes(tmp_path)
    assert "night" in themes
    assert themes["night"]["colors"]["primary"] == "#6C5CE7"

    bad_colors = dict(valid_theme)
    bad_colors["colors"] = {"base": "#000000"}
    (tmp_path / "night.json").write_text(json.dumps(bad_colors), encoding="utf-8")
    with pytest.raises(ConfigValidationError):
        load_themes(tmp_path)

    bad_fonts = dict(valid_theme)
    bad_fonts["fonts"] = ["not-a-dict"]
    (tmp_path / "night.json").write_text(json.dumps(bad_fonts), encoding="utf-8")
    with pytest.raises(ConfigValidationError):
        load_themes(tmp_path)


@pytest.mark.unit
def test_service_registry_direct_dotted_settings_and_errors() -> None:
    registry: ServiceRegistry[DummyService] = ServiceRegistry(
        "dummy",
        initial={
            "dotted": "tests.unit.test_core_registry_and_config.DummyService",
        },
    )
    registry.register("direct", DummyService)

    assert sorted(registry.list_keys()) == ["direct", "dotted"]
    assert registry.get("direct", label="alpha").label == "alpha"
    assert registry.get("dotted", label="beta").label == "beta"

    with pytest.raises(ValueError):
        registry.register("   ", DummyService)

    with pytest.raises(ServiceNotFoundError):
        registry.get("nonexistent")

    parser_registry = build_registry_from_settings("parsers")
    assert "docx" in parser_registry.list_keys()


@pytest.mark.unit
def test_gozare_exception_handler_returns_uniform_localized_envelope() -> None:
    from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
    from django.http import Http404

    factory = APIRequestFactory()
    request = factory.get("/api/documents/")

    with translation.override("en"):
        resp_val = gozare_exception_handler(
            drf_exceptions.ValidationError({"title": ["This field is required."]}),
            {"request": request},
        )
        resp_list = gozare_exception_handler(
            drf_exceptions.ValidationError(["Invalid payload."]),
            {"request": request},
        )
        resp_not_found = gozare_exception_handler(
            drf_exceptions.NotFound(),
            {"request": request},
        )
        resp_http404 = gozare_exception_handler(Http404(), {"request": request})
        resp_perm = gozare_exception_handler(DjangoPermissionDenied(), {"request": request})
        resp_custom = gozare_exception_handler(
            drf_exceptions.APIException("Custom server error"),
            {"request": request},
        )

    assert resp_val is not None and resp_val.status_code == 400
    assert resp_val.data["error"]["code"] == "validation_error"
    assert "title" in resp_val.data["error"]["details"]

    assert resp_list is not None
    assert "non_field_errors" in resp_list.data["error"]["details"]

    assert resp_not_found is not None and resp_not_found.status_code == 404
    assert resp_not_found.data["error"]["code"] == "not_found"

    assert resp_http404 is not None and resp_http404.status_code == 404
    assert resp_http404.data["error"]["code"] == "not_found"

    assert resp_perm is not None and resp_perm.status_code == 403
    assert resp_perm.data["error"]["code"] == "api_error"

    assert resp_custom is not None and resp_custom.status_code == 500
    assert resp_custom.data["error"]["message"] == "Custom server error"

    assert gozare_exception_handler(RuntimeError("boom"), {"request": request}) is None


@pytest.mark.unit
def test_root_urlconf_mounts_admin() -> None:
    assert reverse("admin:index") == "/admin/"
