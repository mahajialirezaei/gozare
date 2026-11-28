"""Externalized LangChain ChatPromptTemplate loader reading config/prompts.json."""

from __future__ import annotations

from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate

from core.config_loader import load_prompts_config
from qa.retrieval.base import RetrievedChunk


class PromptService:
    """Assemble grounded RAG prompt messages from config/prompts.json."""

    def __init__(self) -> None:
        self._config = load_prompts_config()

    def get_not_found_message(self, language: str) -> str:
        """Return the localized not-found statement for the target language."""
        messages: dict[str, str] = self._config["not_found_messages"]
        if language in messages:
            return messages[language]
        return messages.get("en", next(iter(messages.values())))

    def get_language_name(self, language: str) -> str:
        """Return display language name injected into the system prompt."""
        names: dict[str, str] = self._config["language_names"]
        return names.get(language, names.get("en", "English"))

    def format_context(self, chunks: list[RetrievedChunk]) -> str:
        """Render numbered context blocks [C1]..[Cn] using context_block_template."""
        template: str = self._config["context_block_template"]
        blocks = [
            template.format(
                index=idx,
                document_title=chunk.document_title,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
            )
            for idx, chunk in enumerate(chunks, start=1)
        ]
        return "\n\n".join(blocks)

    def format_messages(
        self,
        *,
        question: str,
        chunks: list[RetrievedChunk],
        target_language: str,
    ) -> list[BaseMessage]:
        """Build LangChain system + human messages using ChatPromptTemplate."""
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self._config["system_prompt"]),
                ("human", self._config["human_prompt"]),
            ]
        )
        return prompt.format_messages(
            target_language_name=self.get_language_name(target_language),
            not_found_message=self.get_not_found_message(target_language),
            context=self.format_context(chunks),
            question=question,
        )
