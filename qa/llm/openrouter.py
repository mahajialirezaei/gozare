"""OpenRouter LLM provider using LangChain ChatOpenAI."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.utils.translation import gettext as _
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from core.config_loader import load_rag_config
from qa.llm.base import BaseLLMProvider, LLMUnavailableError


class OpenRouterLLMProvider(BaseLLMProvider):
    """LangChain ChatOpenAI provider targeting OpenRouter free-tier or configured models."""

    provider_name = "openrouter"

    def get_model_name(self) -> str:
        return str(settings.OPENROUTER_MODEL)

    def get_chat_model(self, **overrides: Any) -> BaseChatModel:
        api_key = str(getattr(settings, "OPENROUTER_API_KEY", "")).strip()
        if not api_key:
            raise LLMUnavailableError(
                _("OPENROUTER_API_KEY is not configured. Set it in .env to run LLM inference.")
            )

        llm_cfg = load_rag_config()["llm"]
        headers = {
            "HTTP-Referer": str(getattr(settings, "OPENROUTER_SITE_URL", "http://localhost:8000")),
            "X-Title": str(getattr(settings, "OPENROUTER_APP_NAME", "Gozare")),
        }

        return ChatOpenAI(
            model=overrides.get("model", self.get_model_name()),
            api_key=SecretStr(api_key),
            base_url=overrides.get("base_url", str(settings.OPENROUTER_BASE_URL)),
            temperature=overrides.get("temperature", float(llm_cfg["temperature"])),
            max_tokens=overrides.get("max_tokens", int(llm_cfg["max_tokens"])),
            timeout=overrides.get("timeout", int(llm_cfg["timeout_seconds"])),
            max_retries=overrides.get("max_retries", int(llm_cfg["max_retries"])),
            default_headers=headers,
        )
