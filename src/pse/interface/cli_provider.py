"""CLI commands for provider configuration, credential status and cleanup."""

from __future__ import annotations

import argparse
import getpass
import logging
import sys

from pse.domain.errors import ConfigurationError, CredentialStoreError
from pse.domain.i18n import t
from pse.domain.provider_url import (
    DEFAULT_REFLECTION_BASE_URL,
    DEFAULT_REFLECTION_MODEL,
    REFLECTION_HOST,
    ValidatedBaseUrl,
    validate_base_url,
)
from pse.infrastructure import credentials
from pse.infrastructure.provider_profile import (
    ProviderProfile,
    load_provider_profile,
    save_provider_profile,
)
from pse.infrastructure.settings import Settings
from pse.intelligence.providers import default_registry

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2

logger = logging.getLogger(__name__)


class _InputCancelled(Exception):
    pass


def _ask(label: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    try:
        answer = input(f"{label}{suffix}: ")
    except (EOFError, KeyboardInterrupt) as exc:
        raise _InputCancelled from exc
    stripped = answer.strip()
    if stripped:
        return stripped
    return default.strip() if default else ""


def _confirm_host_if_needed(profile: ProviderProfile, host: str) -> bool:
    if host.casefold() == REFLECTION_HOST.casefold():
        return True
    if profile.is_host_approved(host):
        return True
    print(t("extra3.interface.cli_provider._confirm_host_if_needed.001", p1=host))
    print(t("interface.cli_provider._confirm_host_if_needed.001"))
    try:
        answer = input(t("interface.cli_provider._confirm_host_if_needed.002", p1=host))
    except (EOFError, KeyboardInterrupt):
        return False
    return answer.strip().casefold() == t("cli.provider.token.confirm_host")


def _prompt_provider(settings: Settings, requested: str | None) -> str:
    provider = requested.strip().lower() if requested is not None else None
    if provider is None:
        provider = _ask(t("cli.provider.prompt.provider"), settings.ai_provider).strip().lower()
    if provider not in default_registry().available():
        available = ", ".join(default_registry().available())
        raise ValueError(
            t("extra5.interface.cli_provider._prompt_provider.001", p1=provider, p2=available)
        )
    return provider


def _prompt_base_url(settings: Settings, provider: str, requested: str | None) -> ValidatedBaseUrl:
    if requested is not None:
        raw = requested.strip()
    else:
        default = None
        if provider == "reflection":
            default = DEFAULT_REFLECTION_BASE_URL
        elif settings.ai_provider == provider:
            default = str(settings.ai_base_url)
        raw = _ask(t("extra3.interface.cli_provider._prompt_base_url.001"), default).strip()
    if not raw:
        raise ValueError(t("extra3.interface.cli_provider._prompt_base_url.002"))
    return validate_base_url(raw)


def _prompt_model(settings: Settings, provider: str, requested: str | None) -> str:
    if requested is not None:
        model = requested.strip()
    else:
        default = None
        if provider == "reflection":
            default = DEFAULT_REFLECTION_MODEL
        elif settings.ai_provider == provider:
            default = settings.ai_model
        model = _ask(t("cli.provider.prompt.model"), default).strip()
    if not model:
        raise ValueError(t("extra3.interface.cli_provider._prompt_model.001"))
    if len(model) > 200:
        raise ValueError(t("interface.cli_provider._prompt_model.001"))
    return model


def _read_secret(key_stdin: bool) -> str:
    if key_stdin:
        try:
            raw = sys.stdin.readline()
        except (OSError, ValueError):
            raw = ""
        secret = raw.rstrip("\r\n")
    else:
        try:
            secret = getpass.getpass(t("extra3.interface.cli_provider._read_secret.001"))
        except (EOFError, KeyboardInterrupt) as exc:
            raise _InputCancelled from exc
    return secret.strip()


def _provider_set(settings: Settings, arguments: argparse.Namespace) -> int:
    try:
        provider = _prompt_provider(settings, arguments.provider_name)
        if provider == "fake":
            profile = load_provider_profile(settings.data_dir)
            updated = profile.model_copy(
                update={"provider": "fake", "base_url": None, "model": None}
            )
            save_provider_profile(settings.data_dir, updated)
            print(t("extra3.interface.cli_provider._provider_set.001"))
            return EXIT_OK

        validated = _prompt_base_url(settings, provider, arguments.base_url)
        model = _prompt_model(settings, provider, arguments.model)
        profile = load_provider_profile(settings.data_dir)
        needs_confirmation = (
            validated.host.casefold() != REFLECTION_HOST.casefold()
            and not profile.is_host_approved(validated.host)
        )
        if not _confirm_host_if_needed(profile, validated.host):
            print(t("interface.cli_provider._provider_set.001"), file=sys.stderr)
            return EXIT_USAGE

        secret = _read_secret(bool(arguments.key_stdin))
        if not secret:
            print(t("interface.cli_provider._provider_set.002"), file=sys.stderr)
            return EXIT_USAGE

        try:
            store = credentials.open_credential_store()
        except CredentialStoreError as exc:
            print(f"Error: {exc.user_message}", file=sys.stderr)
            print(
                t("interface.cli_provider._provider_set.003"),
                file=sys.stderr,
            )
            return EXIT_FAILURE
        try:
            store.set_password(provider, validated.url, secret)
        except (CredentialStoreError, ValueError) as exc:
            message = exc.user_message if isinstance(exc, CredentialStoreError) else str(exc)
            print(f"Error: {message}", file=sys.stderr)
            return EXIT_FAILURE

        updated = profile.model_copy(
            update={
                "provider": provider,
                "base_url": validated.url,
                "model": model,
            }
        )
        if needs_confirmation:
            updated = updated.with_approved_host(validated.host)
        try:
            save_provider_profile(settings.data_dir, updated)
        except ConfigurationError as exc:
            try:
                store.delete_password(provider, validated.url)
            except Exception as rollback_error:
                logger.warning(
                    "Could not roll back stored credential after profile save failure: %s",
                    type(rollback_error).__name__,
                )
            print(f"Error: {exc.user_message}", file=sys.stderr)
            return EXIT_FAILURE
    except _InputCancelled:
        print(t("interface.cli_provider._provider_set.004"), file=sys.stderr)
        return EXIT_USAGE
    except (ValueError, ConfigurationError) as exc:
        message = exc.user_message if isinstance(exc, ConfigurationError) else str(exc)
        print(f"Error: {message}", file=sys.stderr)
        return EXIT_USAGE

    print(t("extra5.interface.cli_provider._provider_set.001", p1=provider))
    print(t("cli.provider.output.base_url", p1=validated.url))
    print(t("extra3.interface.cli_provider._provider_set.002", p1=validated.host))
    print(t("cli.provider.output.model", p1=model))
    print(t("interface.cli_provider._provider_set.005"))
    print(t("extra3.interface.cli_provider._provider_set.003", p1=store.status.describe()))
    if validated.warning is not None:
        print(t("cli.warning.prefix", p1=validated.warning), file=sys.stderr)
    return EXIT_OK


def _provider_show(settings: Settings) -> int:
    provider = settings.ai_provider
    model = settings.ai_model
    base_url = str(settings.ai_base_url)
    if provider == "fake":
        host = t("extra4.interface.cli_provider._provider_show.001")
        origin_label = t("extra4.interface.cli_provider._provider_show.002")
        backend_detail = t("extra4.interface.cli_provider._provider_show.003")
        profile_detail = t("extra4.interface.cli_provider._provider_show.004")
        warning = None
    else:
        host = settings.ai_base_url_host
        warning = settings.ai_base_url_warning
        credential = credentials.resolve_provider_credential(
            provider, base_url, settings.ai_api_key_value
        )
        origin_label = credential.origin_label
        if credential.backend is not None:
            backend_detail = credential.backend.describe()
        else:
            backend_detail = credentials.system_backend_status().describe()
        try:
            username = credentials.SystemCredentialStore.username(provider, base_url)
            profile_detail = t(
                "extra5.interface.cli_provider._provider_show.001",
                p1=credentials.SERVICE_NAME,
                p2=username,
            )
        except ValueError:
            profile_detail = t(
                "extra5.interface.cli_provider._provider_show.002", p1=credentials.SERVICE_NAME
            )
    print(t("extra5.interface.cli_provider._provider_show.003", p1=provider))
    print(t("cli.provider.output.base_url", p1=base_url))
    print(t("extra3.interface.cli_provider._provider_show.001", p1=host))
    print(t("cli.provider.output.model", p1=model))
    print(t("interface.cli_provider._provider_show.001", p1=origin_label))
    print(t("extra3.interface.cli_provider._provider_show.002", p1=backend_detail))
    print(t("interface.cli_provider._provider_show.002", p1=profile_detail))
    if warning is not None:
        print(t("cli.warning.prefix", p1=warning), file=sys.stderr)
    return EXIT_OK


def _provider_clear(settings: Settings, *, assume_yes: bool) -> int:
    provider = settings.ai_provider
    if provider == "fake":
        print(t("extra.interface.cli_provider._provider_clear.001"))
        return EXIT_OK
    base_url = str(settings.ai_base_url)
    host = settings.ai_base_url_host
    if not assume_yes:
        try:
            answer = input(t("interface.cli_provider._provider_clear.001", p1=provider, p2=host))
        except (EOFError, KeyboardInterrupt):
            print(t("extra4.interface.cli_provider._provider_clear.001"), file=sys.stderr)
            return EXIT_USAGE
        if answer.strip().casefold() != t("cli.provider.token.clear"):
            print(t("extra4.interface.cli_provider._provider_clear.002"), file=sys.stderr)
            return EXIT_USAGE
    try:
        store = credentials.open_credential_store()
        deleted = store.delete_password(provider, base_url)
    except (CredentialStoreError, ValueError) as exc:
        message = exc.user_message if isinstance(exc, CredentialStoreError) else str(exc)
        print(f"Error: {message}", file=sys.stderr)
        return EXIT_FAILURE
    if deleted:
        print(t("interface.cli_provider._provider_clear.002", p1=provider, p2=host))
    else:
        print(t("interface.cli_provider._provider_clear.003", p1=provider, p2=host))
    return EXIT_OK


def _provider_clear_command(settings: Settings, arguments: argparse.Namespace) -> int:
    return _provider_clear(settings, assume_yes=bool(arguments.yes))


def run_provider_command(settings: Settings, arguments: argparse.Namespace) -> int:
    """Execute ``pse provider set|show|clear``."""
    command = getattr(arguments, "provider_command", None)
    if command == "set":
        return _provider_set(settings, arguments)
    if command == "show":
        return _provider_show(settings)
    if command == "clear":
        return _provider_clear_command(settings, arguments)
    print(t("extra.interface.cli_provider.run_provider_command.001"), file=sys.stderr)
    return EXIT_USAGE


__all__ = [
    "EXIT_FAILURE",
    "EXIT_OK",
    "EXIT_USAGE",
    "run_provider_command",
]
