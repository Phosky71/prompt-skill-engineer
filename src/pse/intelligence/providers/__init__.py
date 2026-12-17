"""Provider implementations and the default registry."""

from pse.intelligence.providers.base import AIProvider, ProviderConfig
from pse.intelligence.providers.fake import FakeProvider, create_fake_provider
from pse.intelligence.providers.openai_compatible import (
    OpenAICompatibleProvider,
    create_openai_compatible_provider,
)
from pse.intelligence.providers.reflection import (
    ReflectionProvider,
    create_reflection_provider,
)
from pse.intelligence.providers.registry import ProviderRegistry

__all__ = [
    "AIProvider",
    "FakeProvider",
    "OpenAICompatibleProvider",
    "ProviderConfig",
    "ProviderRegistry",
    "ReflectionProvider",
    "create_fake_provider",
    "create_openai_compatible_provider",
    "create_reflection_provider",
    "default_registry",
]


def default_registry() -> ProviderRegistry:
    """Return a registry containing the built-in providers."""
    registry = ProviderRegistry()
    registry.register("fake", create_fake_provider)
    registry.register("openai_compatible", create_openai_compatible_provider)
    registry.register("reflection", create_reflection_provider)
    return registry
