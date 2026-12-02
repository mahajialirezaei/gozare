"""Template context processor injecting 3-tier Day/Night JSON theme tokens and i18n metadata."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.utils import translation

from core.config_loader import load_languages_config, load_themes

THEME_SESSION_KEY = "gozare_theme"
THEME_COOKIE_KEY = "gozare_theme"


@lru_cache(maxsize=4)
def _load_design_tokens(tokens_path_str: str) -> dict[str, Any]:
    path = Path(tokens_path_str)
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_ref(value: Any, root: dict[str, Any]) -> Any:
    if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
        parts = value[1:-1].split(".")
        cur: Any = root
        for idx, part in enumerate(parts):
            if isinstance(cur, dict):
                remainder = ".".join(parts[idx:])
                if remainder in cur:
                    return _resolve_ref(cur[remainder], root)
                if part in cur:
                    cur = cur[part]
                    continue
            return value
        return _resolve_ref(cur, root)
    return value


def build_css_vars_for_theme(theme_id: str) -> dict[str, str]:
    """Resolve primitive, semantic, and component tokens into CSS custom properties."""
    tokens_path = Path(settings.BASE_DIR) / "tokens" / "design-tokens.json"
    root = _load_design_tokens(str(tokens_path))
    if not root:
        return {}

    mode = theme_id if theme_id in root.get("semantic", {}) else "night"
    vars_map: dict[str, str] = {}

    prim = root.get("primitive", {})
    for k, v in prim.get("space", {}).items():
        vars_map[f"--gz-space-{k}"] = str(v)
    for k, v in prim.get("radius", {}).items():
        vars_map[f"--gz-radius-{k}"] = str(v)
    for k, v in prim.get("border_width", {}).items():
        vars_map[f"--gz-border-{k}"] = str(v)
    for k, v in prim.get("motion", {}).items():
        vars_map[f"--gz-motion-{k.replace('_', '-')}"] = str(v)

    font = prim.get("font", {})
    vars_map["--gz-font-sans"] = str(font.get("sans", "sans-serif"))
    vars_map["--gz-font-mono"] = str(font.get("mono", "monospace"))
    vars_map["--gz-font-icon"] = str(font.get("icon", "'Material Symbols Outlined'"))
    for k, v in font.get("size", {}).items():
        vars_map[f"--gz-font-size-{k}"] = str(v)
    for k, v in font.get("line_height", {}).items():
        vars_map[f"--gz-line-height-{k}"] = str(v)

    for key, raw_val in root.get("semantic", {}).get(mode, {}).items():
        css_name = f"--gz-sem-{key.replace('.', '-').replace('_', '-')}"
        vars_map[css_name] = str(_resolve_ref(raw_val, root))

    for key, raw_val in root.get("component", {}).get(mode, {}).items():
        css_name = f"--gz-comp-{key.replace('.', '-').replace('_', '-')}"
        vars_map[css_name] = str(_resolve_ref(raw_val, root))

    return vars_map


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
    """Inject active theme tokens, 3-tier CSS vars, language choices, and RTL state."""
    active_theme, theme_choices = resolve_active_theme(request)
    theme_id = str(active_theme.get("id", "night"))
    lang_cfg = load_languages_config()
    current_lang = translation.get_language() or str(getattr(settings, "LANGUAGE_CODE", "fa"))
    lang_map = {item["code"]: item for item in lang_cfg.get("languages", [])}
    current_dir = lang_map.get(current_lang, {}).get(
        "direction", "rtl" if current_lang.startswith("fa") else "ltr"
    )
    return {
        "gozare_theme": active_theme,
        "gozare_theme_id": theme_id,
        "gozare_themes": theme_choices,
        "gozare_css_vars": build_css_vars_for_theme(theme_id),
        "gozare_languages": lang_cfg.get("languages", []),
        "gozare_current_language": current_lang,
        "gozare_direction": current_dir,
    }
