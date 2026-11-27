"""Externalized JSON configuration and theme loaders with schema validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.utils.translation import gettext as _

REQUIRED_RAG_SECTIONS = {"chunking", "retrieval", "upload", "question", "llm", "api"}
REQUIRED_PROMPT_KEYS = {
    "system_prompt",
    "human_prompt",
    "context_block_template",
    "not_found_messages",
    "language_names",
}
REQUIRED_LANGUAGE_KEYS = {"default", "languages"}
REQUIRED_THEME_KEYS = {"id", "name", "mode", "colors", "fonts"}
REQUIRED_THEME_COLORS = {"base", "surface", "primary", "accent", "highlight", "text", "danger"}


class ConfigValidationError(ValueError):
    """Raised when an external JSON config or theme file is missing or malformed."""


def _load_json_dict(path: Path, required_keys: set[str]) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigValidationError(_("Configuration file not found: %(path)s") % {"path": path})

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigValidationError(
            _("Invalid JSON in configuration file %(path)s: %(error)s")
            % {"path": path, "error": exc}
        ) from exc

    if not isinstance(data, dict):
        raise ConfigValidationError(
            _("Configuration root must be a JSON object: %(path)s") % {"path": path}
        )

    missing = required_keys - set(data.keys())
    if missing:
        raise ConfigValidationError(
            _("Configuration %(path)s is missing required keys: %(keys)s")
            % {"path": path, "keys": ", ".join(sorted(missing))}
        )

    return data


def _config_dir() -> Path:
    return Path(getattr(settings, "GOZARE_CONFIG_DIR", Path(settings.BASE_DIR) / "config"))


def _themes_dir() -> Path:
    return Path(getattr(settings, "GOZARE_THEMES_DIR", Path(settings.BASE_DIR) / "themes"))


def load_rag_config(path: Path | None = None) -> dict[str, Any]:
    """Load and validate RAG pipeline configuration from config/rag.json."""
    target = path or (_config_dir() / "rag.json")
    data = _load_json_dict(target, REQUIRED_RAG_SECTIONS)

    chunking = data["chunking"]
    chunk_size = chunking.get("chunk_size", 0)
    chunk_overlap = chunking.get("chunk_overlap", -1)
    if chunk_size <= 0 or chunk_overlap < 0 or chunk_size <= chunk_overlap:
        raise ConfigValidationError(
            _("chunk_size must be positive and greater than non-negative chunk_overlap.")
        )

    retrieval = data["retrieval"]
    if not (1 <= retrieval.get("default_top_k", 0) <= retrieval.get("max_top_k", 0)):
        raise ConfigValidationError(_("default_top_k must be between 1 and max_top_k."))

    return data


def load_prompts_config(path: Path | None = None) -> dict[str, Any]:
    """Load and validate externalized grounded prompt templates from config/prompts.json."""
    target = path or Path(getattr(settings, "GOZARE_PROMPTS_PATH", _config_dir() / "prompts.json"))
    data = _load_json_dict(target, REQUIRED_PROMPT_KEYS)

    if not isinstance(data["not_found_messages"], dict) or not data["not_found_messages"]:
        raise ConfigValidationError(_("not_found_messages must be a non-empty mapping."))

    return data


def load_languages_config(path: Path | None = None) -> dict[str, Any]:
    """Load and validate supported bilingual language metadata from config/languages.json."""
    target = path or (_config_dir() / "languages.json")
    data = _load_json_dict(target, REQUIRED_LANGUAGE_KEYS)

    languages = data["languages"]
    if not isinstance(languages, list) or not languages:
        raise ConfigValidationError(_("languages must be a non-empty list."))

    codes: set[str] = set()
    for item in languages:
        if not isinstance(item, dict) or not {"code", "name", "direction"} <= set(item.keys()):
            raise ConfigValidationError(_("Each language entry must define code, name, direction."))
        if item["direction"] not in {"rtl", "ltr"}:
            raise ConfigValidationError(
                _("Invalid language direction for %(code)s.") % {"code": item["code"]}
            )
        codes.add(item["code"])

    if data["default"] not in codes:
        raise ConfigValidationError(_("Default language code must exist in languages list."))

    return data


def load_themes(themes_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    """Load and validate all JSON theme definitions from themes/*.json."""
    directory = themes_dir or _themes_dir()
    if not directory.is_dir():
        return {}

    themes: dict[str, dict[str, Any]] = {}
    for theme_file in sorted(directory.glob("*.json")):
        theme = _load_json_dict(theme_file, REQUIRED_THEME_KEYS)
        colors = theme.get("colors")
        if not isinstance(colors, dict) or not (REQUIRED_THEME_COLORS <= set(colors.keys())):
            raise ConfigValidationError(
                _("Theme %(path)s is missing required color tokens.") % {"path": theme_file}
            )
        if not isinstance(theme.get("fonts"), dict):
            raise ConfigValidationError(
                _("Theme %(path)s fonts must be a JSON object.") % {"path": theme_file}
            )
        themes[str(theme["id"])] = theme

    return themes
