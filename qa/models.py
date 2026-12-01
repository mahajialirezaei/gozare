"""ORM models for Question, Answer, and QueryLog."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Question(models.Model):
    """Natural-language question submitted via REST API or Django Admin."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name=_("ID"),
    )
    text = models.TextField(
        verbose_name=_("Question text"),
        help_text=_("User or administrator question in Persian or English."),
    )
    language = models.CharField(
        max_length=8,
        default="auto",
        db_index=True,
        verbose_name=_("Language"),
        help_text=_("Requested or auto-detected response language (fa, en, auto)."),
    )
    filters = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_("Retrieval filters"),
        help_text=_("Optional filters limiting candidate documents or metadata."),
    )
    top_k = models.PositiveSmallIntegerField(
        default=5,
        verbose_name=_("Top-K"),
        help_text=_("Maximum number of retrieved passages passed to the LLM."),
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submitted_questions",
        verbose_name=_("Submitted by"),
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name=_("Created at"),
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Question")
        verbose_name_plural = _("Questions")

    def __str__(self) -> str:
        return self.text[:80]


class Answer(models.Model):
    """Grounded answer and source citations produced for a Question."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name=_("ID"),
    )
    question = models.OneToOneField(
        Question,
        on_delete=models.CASCADE,
        related_name="answer",
        verbose_name=_("Question"),
    )
    text = models.TextField(
        verbose_name=_("Answer text"),
        help_text=_("Grounded answer or localized not-found response."),
    )
    found_in_documents = models.BooleanField(
        default=True,
        db_index=True,
        verbose_name=_("Found in documents"),
        help_text=_("Indicates whether retrieved passages contained enough evidence."),
    )
    citations = models.JSONField(
        default=list,
        blank=True,
        verbose_name=_("Citations"),
        help_text=_("Ordered list of supporting document/chunk references."),
    )
    llm_provider = models.CharField(
        max_length=64,
        blank=True,
        verbose_name=_("LLM provider"),
    )
    model_name = models.CharField(
        max_length=128,
        blank=True,
        verbose_name=_("Model name"),
    )
    retriever_name = models.CharField(
        max_length=64,
        blank=True,
        verbose_name=_("Retriever name"),
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name=_("Created at"),
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Answer")
        verbose_name_plural = _("Answers")

    def __str__(self) -> str:
        return self.text[:80]


class QueryLog(models.Model):
    """Operational telemetry and audit log for each Q&A execution."""

    class Status(models.TextChoices):
        SUCCESS = "success", _("Success")
        NOT_FOUND = "not_found", _("Not Found")
        ERROR = "error", _("Error")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name=_("ID"),
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="logs",
        verbose_name=_("Question"),
    )
    answer = models.ForeignKey(
        Answer,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="logs",
        verbose_name=_("Answer"),
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        db_index=True,
        verbose_name=_("Status"),
    )
    retriever_name = models.CharField(
        max_length=64,
        verbose_name=_("Retriever name"),
    )
    llm_provider = models.CharField(
        max_length=64,
        blank=True,
        verbose_name=_("LLM provider"),
    )
    retrieved_chunk_ids = models.JSONField(
        default=list,
        blank=True,
        verbose_name=_("Retrieved chunk IDs"),
    )
    retrieval_scores = models.JSONField(
        default=list,
        blank=True,
        verbose_name=_("Retrieval scores"),
    )
    latency_ms = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Latency (ms)"),
    )
    stage_timings = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_("Stage timings"),
    )
    error_message = models.TextField(
        blank=True,
        verbose_name=_("Error message"),
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name=_("Created at"),
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Query Log")
        verbose_name_plural = _("Query Logs")

    def __str__(self) -> str:
        return f"{self.status} ({self.latency_ms}ms)"
