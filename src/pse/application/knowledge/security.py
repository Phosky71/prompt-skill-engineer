"""Secret detection and redaction for project knowledge.

Knowledge is stored as user data. SQLite only stores redacted metadata and
search text; the original UTF-8 document lives in the ArtifactStore and is
never executed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from pse.domain.redaction import MASK, redact_text

_SECRET_PATTERNS = (
    re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
        re.DOTALL,
    ),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"(?i)\b(?:api[_-]?key|secret|token|password|passwd)\s*[:=]\s*\S{4,}"),
)


def contains_secret(value: str) -> bool:
    """Return True when the text looks like it contains a credential."""
    return any(pattern.search(value) for pattern in _SECRET_PATTERNS)


def redact_knowledge(value: str) -> str:
    """Mask known credential patterns without changing ordinary prose."""
    redacted = redact_text(value)
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(MASK, redacted)
    return redacted


def redact_many(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(redact_knowledge(value) for value in values)


__all__ = ["MASK", "contains_secret", "redact_knowledge", "redact_many"]
