"""Root URL configuration for Gozare."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from core.views import SetLanguagePreferenceView, SetThemePreferenceView
from documents.views import DocumentViewSet
from qa.views import HealthAPIView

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
    path("api/health/", HealthAPIView.as_view(), name="api-health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
