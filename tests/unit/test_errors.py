from __future__ import annotations

from pse.domain.errors import (
    ConfigurationError,
    DuplicateEntityError,
    MigrationError,
    PersistenceError,
    ProviderAuthenticationError,
    ProviderConfigurationError,
    ProviderError,
    ProviderNetworkError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    PSEError,
)


def test_error_hierarchy() -> None:
    assert issubclass(ConfigurationError, PSEError)
    assert issubclass(PersistenceError, PSEError)
    assert issubclass(MigrationError, PersistenceError)
    assert issubclass(DuplicateEntityError, PersistenceError)
    assert issubclass(ProviderConfigurationError, ProviderError)
    assert issubclass(ProviderConfigurationError, ConfigurationError)
    assert issubclass(ProviderAuthenticationError, ProviderError)
    assert issubclass(ProviderRateLimitError, ProviderError)
    assert issubclass(ProviderRateLimitError, ProviderError)
    assert issubclass(ProviderResponseError, ProviderError)
    assert issubclass(ProviderTimeoutError, ProviderError)
    assert issubclass(ProviderNetworkError, ProviderError)


def test_user_messages_are_separate_from_technical_detail() -> None:
    error = PSEError("technical detail", user_message="mensaje comprensible")
    assert str(error) == "technical detail"
    assert error.user_message == "mensaje comprensible"


def test_defaults_are_available() -> None:
    error = ConfigurationError("bad config")
    assert error.user_message
    assert "bad config" not in error.user_message


def test_provider_error_keeps_safe_metadata() -> None:
    error = ProviderRateLimitError(
        "HTTP 429",
        provider="reflection",
        request_id="req-1",
        status_code=429,
        retry_after_seconds=3.5,
    )
    assert error.provider == "reflection"
    assert error.request_id == "req-1"
    assert error.status_code == 429
    assert error.retry_after_seconds == 3.5
    assert "HTTP 429" not in error.user_message
