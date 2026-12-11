from __future__ import annotations

import logging
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from pydantic import SecretStr

from pse.infrastructure.logging import configure_logging, reset_logging
from pse.infrastructure.settings import Settings

SettingsFactory = Callable[..., Settings]


def _read_log(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_secrets_are_redacted_in_file_logs(settings_factory: SettingsFactory) -> None:
    secret = "sk-very-secret-value-123456"
    settings = settings_factory(ai_api_key=SecretStr(secret))
    log_path = configure_logging(settings)
    logging.getLogger("pse.test").info("token=%s", secret)
    logging.getLogger("pse.test").error("plain technical detail")
    reset_logging()

    content = _read_log(log_path)
    assert secret not in content
    assert "***" in content
    assert "plain technical detail" in content


def test_tracebacks_are_redacted(settings_factory: SettingsFactory) -> None:
    secret = "abc-secret-xyz"
    settings = settings_factory(ai_api_key=SecretStr(secret))
    log_path = configure_logging(settings)
    try:
        raise RuntimeError(f"failed with {secret}")
    except RuntimeError:
        logging.getLogger("pse.test").exception("unexpected failure")
    reset_logging()

    content = _read_log(log_path)
    assert secret not in content
    assert "RuntimeError" in content


def test_file_handler_uses_rotation(settings_factory: SettingsFactory) -> None:
    settings = settings_factory()
    configure_logging(settings)
    handlers = logging.getLogger("pse").handlers
    assert any(
        isinstance(handler, RotatingFileHandler) and handler.maxBytes > 0 for handler in handlers
    )


def test_configuration_is_idempotent(settings_factory: SettingsFactory) -> None:
    settings = settings_factory()
    configure_logging(settings)
    configure_logging(settings)
    handlers = logging.getLogger("pse").handlers
    assert len(handlers) == 1


def test_console_handler_is_opt_in(settings_factory: SettingsFactory) -> None:
    settings = settings_factory(log_console=False)
    configure_logging(settings)
    assert len(logging.getLogger("pse").handlers) == 1

    console_settings = settings_factory(log_console=True)
    configure_logging(console_settings)
    assert len(logging.getLogger("pse").handlers) == 2
    assert any(
        isinstance(handler, logging.StreamHandler) and not isinstance(handler, RotatingFileHandler)
        for handler in logging.getLogger("pse").handlers
    )


def test_log_level_is_applied(settings_factory: SettingsFactory) -> None:
    settings = settings_factory(log_level="DEBUG")
    configure_logging(settings)
    assert logging.getLogger("pse").level == logging.DEBUG
