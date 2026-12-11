"""Provider registry selected by configuration."""

from __future__ import annotations

from collections.abc import Callable

from pse.domain.errors import ProviderConfigurationError
from pse.intelligence.providers.base import AIProvider, ProviderConfig

ProviderFactory = Callable[[ProviderConfig], AIProvider]


class ProviderRegistry:
    """A small registry so new providers can be added without touching the app."""

    def __init__(self) -> None:
        self._factories: dict[str, ProviderFactory] = {}

    def register(self, name: str, factory: ProviderFactory) -> None:
        normalised = name.strip().lower()
        if not normalised:
            raise ValueError("provider name must not be empty")
        if normalised in self._factories:
            raise ValueError(f"provider already registered: {normalised}")
        self._factories[normalised] = factory

    def available(self) -> tuple[str, ...]:
        return tuple(sorted(self._factories))

    def create(self, config: ProviderConfig) -> AIProvider:
        name = config.name.strip().lower()
        factory = self._factories.get(name)
        if factory is None:
            available = ", ".join(self.available()) or "(none)"
            raise ProviderConfigurationError(
                f"Unknown AI provider '{name}'. Available providers: {available}",
                provider=name,
            )
        return factory(config)
