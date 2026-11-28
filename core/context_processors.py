"""Template context processor injecting active Day/Night JSON theme and i18n metadata."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.utils import translation

from core.config_loader import load_languages_config, load_themes

THEME_SESSION_KEY = "gozare_theme"
THEME_COOKIE_KEY = "gozare_theme"


def resolve_active_theme(request: HttpRequest) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return (active_theme_dict, all_themes_list) with fallback to GOZARE_DEFAULT_THEME."""
    themes = load_themes()
    default_id = str(getattr(settings, "GOZARE_DEFAULT_THEME", "night"))
    if default_id not in themes and themes:
        default_id = next(iter(themes))

    requested = ""
    if hasattr(request, "session"):
        requested = str(request.session.get(THEME_SESSION_KEY, "")).strip()
    if not requested:
        requested = str(request.COOKIES.get(THEME_COOKIE_KEY, "")).strip()

    active_id = requested if requested in themes else default_id
    active_theme = themes.get(active_id, {})
    return active_theme, list(themes.values())


def gozare_theme_and_i18n(request: HttpRequest) -> dict[str, Any]:
    """Inject active theme tokens, theme choices, language choices, and RTL state."""
    active_theme, theme_choices = resolve_active_theme(request)
    lang_cfg = load_languages_config()
    current_lang = translation.get_language() or str(getattr(settings, "LANGUAGE_CODE", "fa"))
    lang_map = {item["code"]: item for item in lang_cfg.get("languages", [])}
    current_dir = lang_map.get(current_lang, {}).get(
        "direction", "rtl" if current_lang.startswith("fa") else "ltr"
    )
    return {
        "gozare_theme": active_theme,
        "gozare_theme_id": active_theme.get("id", "night"),
        "gozare_themes": theme_choices,
        "gozare_languages": lang_cfg.get("languages", []),
        "gozare_current_language": current_lang,
        "gozare_direction": current_dir,
    }
