"""Pluggable lazy service registry for parsers, retrievers, embeddings, and LLMs."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from django.conf import settings
from django.utils.module_loading import import_string
from django.utils.translation import gettext as _


class ServiceNotFoundError(KeyError):
    """Raised when a requested service key is not registered."""


class ServiceRegistry[T]:
    """Registry supporting lazy dotted-path resolution and direct class registration."""

    def __init__(
        self,
        category: str,
        initial: Mapping[str, str | type[T]] | None = None,
    ) -> None:
        self.category = category
        self._entries: dict[str, str | type[T]] = dict(initial or {})

    def register(self, key: str, target: str | type[T]) -> None:
        """Register a class or dotted import path under a logical key."""
        normalized_key = key.strip()
        if not normalized_key:
            raise ValueError(_("Service registry key cannot be empty."))
        self._entries[normalized_key] = target

    def resolve_class(self, key: str) -> type[T]:
        """Resolve and return the service class registered under key."""
        if key not in self._entries:
            raise ServiceNotFoundError(
                _("Unknown %(category)s service '%(key)s'.")
                % {"category": self.category, "key": key}
            )
        target = self._entries[key]
        if isinstance(target, str):
            resolved: type[T] = import_string(target)
            self._entries[key] = resolved
            return resolved
        return target

    def get(self, key: str, **init_kwargs: Any) -> T:
        """Instantiate and return the registered service."""
        cls = self.resolve_class(key)
        return cls(**init_kwargs)

    def list_keys(self) -> list[str]:
        """Return sorted registered service keys."""
        return sorted(self._entries.keys())


def build_registry_from_settings(category: str) -> ServiceRegistry[Any]:
    """Create a ServiceRegistry populated from settings.GOZARE_SERVICES[category]."""
    services_map = getattr(settings, "GOZARE_SERVICES", {})
    initial = services_map.get(category, {})
    return ServiceRegistry(category=category, initial=initial)
