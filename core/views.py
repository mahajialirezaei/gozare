"""Core views for Admin language preference switching."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from core.config_loader import load_themes
from core.context_processors import THEME_COOKIE_KEY, THEME_SESSION_KEY
from core.middleware import LANGUAGE_COOKIE_KEY, LANGUAGE_SESSION_KEY, get_supported_language_codes


def _safe_next_url(request: HttpRequest) -> str:
    next_url = str(request.POST.get("next") or request.META.get("HTTP_REFERER") or "/admin/")
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return "/admin/"
    return next_url


class SetLanguagePreferenceView(View):
    """Persist selected language in session + cookie and redirect safely."""

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        lang = str(request.POST.get("language", "")).strip()
        valid_codes = get_supported_language_codes()
        response = HttpResponseRedirect(_safe_next_url(request))
        if lang in valid_codes:
            if hasattr(request, "session"):
                request.session[LANGUAGE_SESSION_KEY] = lang
            translation.activate(lang)
            response.set_cookie(LANGUAGE_COOKIE_KEY, lang, samesite="Lax")
            response.set_cookie(settings.LANGUAGE_COOKIE_NAME, lang, samesite="Lax")
        return response


class SetThemePreferenceView(View):
    """Persist selected Day/Night theme in session + cookie with fallback to default."""

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        requested = str(request.POST.get("theme", "")).strip()
        themes = load_themes()
        default_id = str(getattr(settings, "GOZARE_DEFAULT_THEME", "night"))
        theme_id = requested if requested in themes else default_id

        response = HttpResponseRedirect(_safe_next_url(request))
        if hasattr(request, "session"):
            request.session[THEME_SESSION_KEY] = theme_id
        response.set_cookie(THEME_COOKIE_KEY, theme_id, samesite="Lax")
        return response
