"""CLI helpers for showing and persisting the active language."""

from __future__ import annotations

import argparse
import sys

from pse.domain.errors import ConfigurationError
from pse.domain.i18n import get_language, normalize_language, t
from pse.infrastructure.provider_profile import (
    load_provider_profile,
    save_provider_profile,
)
from pse.infrastructure.settings import Settings


def parse_language_argument(value: str) -> str:
    """Validate a language code for argparse and return its normalized form."""
    try:
        return normalize_language(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(t("cli.language.invalid", p1=value)) from exc


def run_language_command(settings: Settings, arguments: argparse.Namespace) -> int:
    """Execute ``pse language show|set``."""
    command = getattr(arguments, "language_command", None)
    if command == "show":
        print(t("cli.language.show", p1=get_language()))
        return 0
    if command == "set":
        raw = str(getattr(arguments, "language_code", ""))
        try:
            code = normalize_language(raw)
        except ValueError:
            print(t("cli.language.invalid", p1=raw), file=sys.stderr)
            return 2
        try:
            profile = load_provider_profile(settings.data_dir)
            updated = profile.model_copy(update={"language": code})
            save_provider_profile(settings.data_dir, updated)
        except ConfigurationError as exc:
            print(t("cli.language.save_error", p1=exc.user_message), file=sys.stderr)
            return 1
        print(t("cli.language.set", p1=code))
        return 0
    print(t("cli.language.unknown_command"), file=sys.stderr)
    return 2


__all__ = ["parse_language_argument", "run_language_command"]
