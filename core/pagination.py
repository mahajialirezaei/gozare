"""Pagination classes driven by externalized config/rag.json settings."""

from __future__ import annotations

from django.conf import settings
from rest_framework.pagination import PageNumberPagination


class GozarePageNumberPagination(PageNumberPagination):
    """Standard page-number pagination bounded by config/rag.json api.max_page_size."""

    page_size_query_param = "page_size"
    max_page_size = int(settings.GOZARE_RAG_CONFIG["api"]["max_page_size"])
