"""Root URL configuration for Gozare."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from core.views import SetLanguagePreferenceView, SetThemePreferenceView
from documents.views import DocumentViewSet


def _health_view(request):  # type: ignore[no-untyped-def]
    """Lightweight database connectivity health check."""
    from django.db import connection

    try:
        connection.ensure_connection()
        db_ok = True
    except Exception:
        db_ok = False

    payload = {
        "status": "ok" if db_ok else "degraded",
        "version": "1.0.0",
        "db": "ok" if db_ok else "error",
    }
    status_code = 200 if db_ok else 503
    return JsonResponse(payload, status=status_code)


router = DefaultRouter()
router.register(r"documents", DocumentViewSet, basename="document")

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "admin-preferences/language/",
        SetLanguagePreferenceView.as_view(),
        name="admin-set-language",
    ),
    path(
        "admin-preferences/theme/",
        SetThemePreferenceView.as_view(),
        name="admin-set-theme",
    ),
    path("api/", include(router.urls)),
    path("api/", include("qa.urls")),
    path("api/health/", _health_view, name="api-health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
