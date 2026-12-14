"""Logging setup with rotation and credential redaction."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from pse.domain.redaction import redact_text
from pse.infrastructure.permissions import restrict_directory, restrict_file
from pse.infrastructure.settings import Settings

LOG_FILE_NAME = "pse.log"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 5


class RedactingFormatter(logging.Formatter):
    """Format records and remove known or recognisable credentials afterwards.

    Formatting and redacting in that order also covers exception tracebacks,
    which are rendered by the formatter and may embed values from locals.
    """

    def __init__(self, fmt: str, secrets: tuple[str, ...] = ()) -> None:
        super().__init__(fmt)
        self._secrets = tuple(secret for secret in secrets if secret)

    def format(self, record: logging.LogRecord) -> str:
        rendered = super().format(record)
        return redact_text(rendered, self._secrets)


def configure_logging(settings: Settings) -> Path:
    """Configure the ``pse`` logger exactly once per call.

    Returns the log file path. Console output is opt-in and goes to stderr so
    it can never corrupt the Textual terminal display by default.
    """
    assert settings.logs_dir is not None
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    restrict_directory(settings.logs_dir)
    log_path = settings.logs_dir / LOG_FILE_NAME

    logger = logging.getLogger("pse")
    logger.setLevel(settings.log_level_name)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    secrets = tuple(secret for secret in (settings.ai_api_key_value,) if secret is not None)
    formatter = RedactingFormatter("%(asctime)s %(levelname)s %(name)s %(message)s", secrets)

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    restrict_file(log_path)

    if settings.log_console:
        console_handler = logging.StreamHandler(stream=sys.stderr)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    logger.debug("Logging configured at level %s", settings.log_level_name)
    return log_path


def reset_logging() -> None:
    """Close and remove handlers owned by PSE (used by tests and shutdown)."""
    logger = logging.getLogger("pse")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
