"""Core views for Admin language preference switching."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from core.middleware import LANGUAGE_COOKIE_KEY, LANGUAGE_SESSION_KEY, get_supported_language_codes


class SetLanguagePreferenceView(View):
    """Persist selected language in session + cookie and redirect safely."""

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        lang = str(request.POST.get("language", "")).strip()
        valid_codes = get_supported_language_codes()
        next_url = str(request.POST.get("next") or request.META.get("HTTP_REFERER") or "/admin/")
        if not url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            next_url = "/admin/"

        response = HttpResponseRedirect(next_url)
        if lang in valid_codes:
            if hasattr(request, "session"):
                request.session[LANGUAGE_SESSION_KEY] = lang
            translation.activate(lang)
            response.set_cookie(LANGUAGE_COOKIE_KEY, lang, samesite="Lax")
            response.set_cookie(settings.LANGUAGE_COOKIE_NAME, lang, samesite="Lax")
        return response
