"""Pure helpers for masking credentials in logs and error messages."""

from __future__ import annotations

import re
from collections.abc import Iterable

from pse.domain.i18n import t

MASK = "***"

_BEARER_PATTERN = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{4,}")
_API_KEY_PATTERN = re.compile(r"(?i)((?:api[_-]?key|token|secret)[\"'\s:=]+)[A-Za-z0-9._~+/=-]{4,}")
_SK_PATTERN = re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b")


def mask_secret(value: str | None) -> str:
    """Return a fixed mask for a configured secret, or a clear empty marker."""
    if value is None or not value.strip():
        return t("extra4.domain.redaction.mask_secret.001")
    return MASK


def redact_text(text: str, secrets: Iterable[str] = ()) -> str:
    """Mask known secret values and common credential patterns in *text*.

    Known values are replaced first, including values shorter than the generic
    patterns. Empty values are ignored so that ordinary text is not destroyed.
    """
    redacted = text
    for secret in secrets:
        if secret:
            redacted = redacted.replace(secret, MASK)
    redacted = _BEARER_PATTERN.sub(rf"\1{MASK}", redacted)
    redacted = _API_KEY_PATTERN.sub(rf"\1{MASK}", redacted)
    redacted = _SK_PATTERN.sub(MASK, redacted)
    return redacted
