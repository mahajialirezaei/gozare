"""AppConfig for Gozare qa app."""

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class QaConfig(AppConfig):
    """Configuration for grounded RAG Q&A and history tracking."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "qa"
    verbose_name = _("Question Answering")
