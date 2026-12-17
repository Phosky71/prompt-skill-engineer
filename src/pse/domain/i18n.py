"""Lightweight message catalog and language selection for PSE.

English is the primary language. Spanish is selectable; any missing Spanish
translation falls back to English and logs the missing key without user data.
Placeholders use named ``{name}`` fields and catalogs live inside the package.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from importlib import resources
from string import Formatter
from typing import Any

DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "es")
LANGUAGE_NAMES: dict[str, str] = {"en": "English", "es": "Español"}
logger = logging.getLogger(__name__)
_current_language: ContextVar[str] = ContextVar("pse_language", default=DEFAULT_LANGUAGE)
_formatter = Formatter()


def normalize_language(value: object) -> str:
    """Return a supported language code or raise a clear configuration error."""
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in SUPPORTED_LANGUAGES:
            return normalized
    active = _current_language.get()
    message = (
        f"Idioma no admitido: {value!r}. Valores admitidos: {', '.join(SUPPORTED_LANGUAGES)}."
        if active == "es"
        else f"Unsupported language: {value!r}. Supported values: {', '.join(SUPPORTED_LANGUAGES)}."
    )
    raise ValueError(message)


@lru_cache(maxsize=8)
def _load_catalog_unchecked(language: str) -> dict[str, str]:
    try:
        raw = (
            resources.files("pse.locales").joinpath(f"{language}.json").read_text(encoding="utf-8")
        )
        parsed = json.loads(raw)
    except (FileNotFoundError, OSError, ValueError) as exc:
        logger.error("Could not load message catalog for %s: %s", language, type(exc).__name__)
        return {}
    if not isinstance(parsed, dict):
        logger.error("Message catalog for %s is not a JSON object", language)
        return {}
    return {str(key): str(value) for key, value in parsed.items()}


def clear_catalog_cache() -> None:
    """Clear cached catalogs (used by tests that inspect resource loading)."""
    _load_catalog_unchecked.cache_clear()


def load_catalog(language: str) -> dict[str, str]:
    """Return the catalog mapping for a supported language."""
    code = normalize_language(language)
    return dict(_load_catalog_unchecked(code))


def get_language() -> str:
    return _current_language.get()


def set_language(language: str) -> str:
    """Set the active language and return its normalized code."""
    code = normalize_language(language)
    _current_language.set(code)
    return code


@contextmanager
def language_scope(language: str) -> Iterator[str]:
    """Temporarily use *language* within a context."""
    code = normalize_language(language)
    token = _current_language.set(code)
    try:
        yield code
    finally:
        _current_language.reset(token)


class _SafeParams(Mapping[str, Any]):
    def __init__(self, values: Mapping[str, Any]) -> None:
        self._values = values

    def __getitem__(self, key: str) -> Any:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)


def _format(template: str, key: str, params: Mapping[str, Any]) -> str:
    if not params:
        return template.replace("{{", "{").replace("}}", "}")
    try:
        return _formatter.vformat(template, (), _SafeParams(params))
    except (KeyError, IndexError, ValueError, AttributeError):
        logger.warning("Could not format translation key '%s'; returning template", key)
        return template


def t(key: str, **params: Any) -> str:
    """Translate *key* for the active language with English fallback.

    Missing translations and formatting errors never raise; they log the key
    and fall back safely without logging parameter values.
    """
    language = get_language()
    catalog = _load_catalog_unchecked(language)
    template = catalog.get(key)
    if template is None:
        fallback = _load_catalog_unchecked(DEFAULT_LANGUAGE)
        template = fallback.get(key)
        if template is None:
            logger.error("Missing translation key '%s' in all catalogs", key)
            return key
        if language != DEFAULT_LANGUAGE:
            logger.warning(
                "Missing translation key '%s' for language '%s'; using English fallback",
                key,
                language,
            )
    return _format(template, key, params)


__all__ = [
    "DEFAULT_LANGUAGE",
    "LANGUAGE_NAMES",
    "SUPPORTED_LANGUAGES",
    "clear_catalog_cache",
    "get_language",
    "language_scope",
    "load_catalog",
    "normalize_language",
    "set_language",
    "t",
]
