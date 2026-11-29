"""Session and cookie language activation middleware driven by config/languages.json."""

from __future__ import annotations

from collections.abc import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.utils import translation

from core.config_loader import load_languages_config

LANGUAGE_SESSION_KEY = "gozare_language"
LANGUAGE_COOKIE_KEY = "gozare_language"


def get_supported_language_codes() -> set[str]:
    """Return valid language codes from config/languages.json."""
    cfg = load_languages_config()
    return {str(item["code"]) for item in cfg.get("languages", [])}


class GozareLanguageMiddleware:
    """Activate persisted Persian/English preference after Django LocaleMiddleware."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        valid_codes = get_supported_language_codes()
        query_lang = str(request.GET.get("lang", "")).strip()
        if query_lang in valid_codes:
            translation.activate(query_lang)
            request.LANGUAGE_CODE = query_lang
        else:
            # API requests with explicit Accept-Language header keep header precedence
            has_accept_lang = bool(request.META.get("HTTP_ACCEPT_LANGUAGE"))
            if not (request.path.startswith("/api/") and has_accept_lang):
                preferred = ""
                if hasattr(request, "session"):
                    preferred = str(request.session.get(LANGUAGE_SESSION_KEY, "")).strip()
                if not preferred:
                    preferred = str(request.COOKIES.get(LANGUAGE_COOKIE_KEY, "")).strip()
                if preferred in valid_codes:
                    translation.activate(preferred)
                    request.LANGUAGE_CODE = preferred
                elif request.path.startswith("/admin/"):
                    default_lang = str(getattr(settings, "LANGUAGE_CODE", "fa"))
                    if default_lang in valid_codes and not preferred:
                        translation.activate(default_lang)
                        request.LANGUAGE_CODE = default_lang

        response = self.get_response(request)
        if not response.has_header("Content-Language"):
            response["Content-Language"] = translation.get_language()
        return response
