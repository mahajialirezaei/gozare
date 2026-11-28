"""Base contract for pluggable LangChain LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel


class LLMUnavailableError(RuntimeError):
    """Raised when the configured LLM provider is missing credentials or fails upstream."""


class BaseLLMProvider(ABC):
    """Abstract LLM provider registered in ServiceRegistry."""

    provider_name: str = "base"

    @abstractmethod
    def get_chat_model(self, **overrides: Any) -> BaseChatModel:
        """Return a configured LangChain BaseChatModel instance."""

    @abstractmethod
    def get_model_name(self) -> str:
        """Return the active model identifier for citations and query logs."""
