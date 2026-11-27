"""Localized uniform DRF exception handling."""

from __future__ import annotations

from typing import Any

from django.utils.translation import gettext as _
from rest_framework import exceptions as drf_exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler

_STATUS_MESSAGES = {
    400: lambda: _("Validation failed. Please check the submitted fields."),
    401: lambda: _("Authentication credentials were missing or invalid."),
    403: lambda: _("You do not have permission to perform this action."),
    404: lambda: _("The requested resource was not found."),
    405: lambda: _("This HTTP method is not allowed for this endpoint."),
    429: lambda: _("Too many requests. Please try again shortly."),
    503: lambda: _("Upstream language model service is temporarily unavailable."),
}


def _resolve_error_code(exc: Exception, status_code: int) -> str:
    if isinstance(exc, drf_exceptions.APIException):
        default_code = getattr(exc, "default_code", None)
        if isinstance(default_code, str) and default_code:
            if default_code == "invalid":
                return "validation_error"
            return default_code
    if status_code == 400:
        return "validation_error"
    if status_code == 404:
        return "not_found"
    return "api_error"


def gozare_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Wrap DRF errors in a consistent localized {error: {code, message, details}} envelope."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    status_code = response.status_code
    code = _resolve_error_code(exc, status_code)
    message_factory = _STATUS_MESSAGES.get(status_code)
    if message_factory is not None:
        message = str(message_factory())
    elif isinstance(exc, drf_exceptions.APIException):
        message = str(exc.detail)
    else:
        message = str(_("An error occurred while processing the request."))

    details: dict[str, Any]
    if isinstance(response.data, dict):
        details = response.data
    elif isinstance(response.data, list):
        details = {"non_field_errors": response.data}
    else:
        details = {"detail": str(response.data)}

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }
    return response
