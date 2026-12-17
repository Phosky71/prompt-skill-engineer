"""Textual application shell and executable entry point."""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import NoReturn

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Footer, Header, Static

from pse import __version__
from pse.application.context import DEFAULT_CONTEXT_LIMITS
from pse.bootstrap import ApplicationContext, startup
from pse.domain.errors import ConfigurationError, PersistenceError, PSEError
from pse.domain.i18n import (
    DEFAULT_LANGUAGE,
    normalize_language,
    set_language,
    t,
)
from pse.infrastructure.backups import create_backup_async, restore_backup_async
from pse.infrastructure.database.migrations import LATEST_SCHEMA_VERSION
from pse.infrastructure.doctor import (
    collect_report,
    format_report,
    repair_artifacts,
    verify_provider,
)
from pse.infrastructure.provider_profile import load_provider_profile
from pse.infrastructure.settings import Settings, default_data_dir, load_settings
from pse.interface.cli_context import (
    non_empty_pattern,
    positive_int,
    run_context_command,
)
from pse.interface.cli_language import (
    parse_language_argument,
    run_language_command,
)
from pse.interface.cli_provider import run_provider_command
from pse.interface.localized import localize_bindings
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.textual_compat import TextualErrorBoundary

logger = logging.getLogger(__name__)


class PSEApp(App[None]):
    """Local-first terminal application."""

    TITLE = "Prompt & Skill Engineer"
    SUB_TITLE: str | None = None
    CSS_PATH = "app.tcss"
    BINDINGS = [
        Binding("q", "quit", "binding.quit"),
        Binding("escape", "go_back", "binding.back"),
    ]

    def __init__(self, settings: Settings) -> None:
        self.SUB_TITLE = t("interface.app.PSEApp.subtitle")
        localized = localize_bindings(self._merged_bindings)
        if localized is not None:
            self._merged_bindings = localized  # type: ignore[misc]
        super().__init__()
        self.settings = settings
        self.context: ApplicationContext | None = None
        self.startup_done = asyncio.Event()
        self.error_boundary = TextualErrorBoundary(self.handle_exception)
        self.error_hook_supported = self.error_boundary.install(self)
        if not self.error_hook_supported:
            logger.error(
                "Textual error hook is unavailable; the app will use Textual's "
                "default shutdown for unhandled handler errors."
            )
        self._had_error = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="startup-panel"):
            yield Static("Prompt & Skill Engineer", id="startup-title", markup=False)
            yield Static(
                t("interface.app.PSEApp.compose.001"),
                id="startup-status",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        try:
            self.context = await startup(self.settings)
            logger.info("Starting main menu")
            self.push_screen(MainMenuScreen(self.context))
        except Exception as error:
            self.handle_exception(error)
        finally:
            self.startup_done.set()

    async def on_unmount(self) -> None:
        if self.context is not None:
            try:
                await self.context.close()
            except Exception:
                logger.exception("Could not close the database connection")
            else:
                logger.info("Database connection closed")

    def action_go_back(self) -> None:
        if isinstance(self.screen, MainMenuScreen):
            return
        if isinstance(self.screen, ErrorScreen) and not self.screen.allow_back:
            return
        if len(self.screen_stack) > 1:
            self.pop_screen()

    def handle_exception(self, error: Exception, *, allow_back: bool = False) -> None:
        """Log an exception and present a readable screen instead of a traceback."""
        self._had_error = True
        if logging.getLogger("pse").handlers:
            logger.error(
                "Unhandled PSE error",
                exc_info=(type(error), error, error.__traceback__),
            )
        user_message = (
            error.user_message
            if isinstance(error, PSEError)
            else t("extra.interface.app.PSEApp.handle_exception.001")
        )
        if self.context is not None:
            log_path = self.context.log_path
        else:
            assert self.settings.logs_dir is not None
            log_path = self.settings.logs_dir / "pse.log"
        screen = ErrorScreen(user_message, log_path, allow_back=allow_back)
        try:
            current_screen = self.screen
        except Exception:
            current_screen = None
        if isinstance(current_screen, ErrorScreen):
            return
        self.push_screen(screen)

    @property
    def had_error(self) -> bool:
        return self._had_error


class _PSEArgumentParser(argparse.ArgumentParser):
    """Argument parser that never echoes unrecognised argument values."""

    def error(self, message: str) -> NoReturn:
        if message.startswith("unrecognized arguments:"):
            message = t("extra.interface.app._PSEArgumentParser.error.001")
        super().error(message)


def _option_value(argv: Sequence[str], option: str) -> str | None:
    value: str | None = None
    index = 0
    while index < len(argv):
        item = argv[index]
        if item == "--":
            break
        if item == option:
            if index + 1 < len(argv):
                value = argv[index + 1]
                index += 2
                continue
            return None
        if item.startswith(option + "="):
            value = item.split("=", 1)[1]
        index += 1
    return value


def _profile_data_dir(data_dir: Path | None) -> Path:
    if data_dir is not None:
        return data_dir.expanduser()
    env_dir = os.environ.get("PSE_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    return default_data_dir()


def _preselect_language(argv: Sequence[str]) -> None:
    selected: str | None = None
    cli_value = _option_value(argv, "--language")
    if cli_value is not None:
        try:
            selected = normalize_language(cli_value)
        except ValueError:
            selected = None
    if selected is None:
        env_value = os.environ.get("PSE_LANGUAGE")
        if env_value is not None and env_value.strip():
            try:
                selected = normalize_language(env_value)
            except ValueError:
                selected = None
    if selected is None:
        data_dir_value = _option_value(argv, "--data-dir")
        data_dir = Path(data_dir_value) if data_dir_value is not None else _profile_data_dir(None)
        try:
            persisted = load_provider_profile(data_dir).language
        except Exception:
            persisted = None
        if persisted is not None:
            try:
                selected = normalize_language(persisted)
            except ValueError:
                logger.warning(
                    "Invalid persisted language; falling back to %s",
                    DEFAULT_LANGUAGE,
                )
                selected = DEFAULT_LANGUAGE
    set_language(selected or DEFAULT_LANGUAGE)


def _context_language(data_dir: Path | None) -> str:
    env_value = os.environ.get("PSE_LANGUAGE")
    if env_value is not None and env_value.strip():
        return normalize_language(env_value)
    profile_dir = _profile_data_dir(data_dir)
    try:
        persisted = load_provider_profile(profile_dir).language
    except Exception:
        persisted = None
    if persisted is not None:
        try:
            return normalize_language(persisted)
        except ValueError:
            logger.warning(
                "Invalid persisted language; falling back to %s",
                DEFAULT_LANGUAGE,
            )
    return DEFAULT_LANGUAGE


def _add_language_option(
    parser: argparse.ArgumentParser, *, suppress_default: bool = False
) -> None:
    parser.add_argument(
        "--language",
        dest="language",
        type=parse_language_argument,
        default=argparse.SUPPRESS if suppress_default else None,
        metavar="{en,es}",
        help=t("cli.language.option_help"),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = _PSEArgumentParser(
        prog="pse",
        description=t("cli.description"),
    )
    parser.add_argument("--version", action="version", version=f"pse {__version__}")
    _add_language_option(parser)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help=t("interface.app._build_parser.001"),
    )
    commands = parser.add_subparsers(dest="command")
    doctor = commands.add_parser(
        "doctor",
        help=t("interface.app._build_parser.002"),
    )
    _add_language_option(doctor, suppress_default=True)
    doctor.add_argument(
        "--repair",
        action="store_true",
        help=t("interface.app._build_parser.003"),
    )
    doctor.add_argument(
        "--verify-provider",
        action="store_true",
        help=t("interface.app._build_parser.004"),
    )
    backup = commands.add_parser("backup", help=t("extra.interface.app._build_parser.001"))
    _add_language_option(backup, suppress_default=True)
    backup.add_argument(
        "--db-only",
        action="store_true",
        help=t("interface.app._build_parser.005"),
    )
    restore = commands.add_parser("restore", help=t("extra.interface.app._build_parser.002"))
    _add_language_option(restore, suppress_default=True)
    restore.add_argument("backup", type=Path)
    restore.add_argument(
        "--yes",
        action="store_true",
        help=t("interface.app._build_parser.006"),
    )
    context = commands.add_parser(
        "context",
        help=t("extra.interface.app._build_parser.003"),
        description=(t("interface.app._build_parser.007")),
    )
    _add_language_option(context, suppress_default=True)
    context.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=Path("."),
        metavar=t("cli.metavar.path"),
        help=t("extra.interface.app._build_parser.004"),
    )
    context.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        metavar=t("cli.metavar.file"),
        help=t("extra.interface.app._build_parser.005"),
    )
    context.add_argument(
        "--force",
        action="store_true",
        help=t("extra3.interface.app._build_parser.001"),
    )
    context.add_argument(
        "--max-files",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_files,
        metavar="N",
        help=(t("interface.app._build_parser.008", p1=DEFAULT_CONTEXT_LIMITS.max_files)),
    )
    context.add_argument(
        "--max-bytes",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_total_bytes,
        metavar="N",
        help=(t("interface.app._build_parser.009", p1=DEFAULT_CONTEXT_LIMITS.max_total_bytes)),
    )
    context.add_argument(
        "--max-file-bytes",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_file_bytes,
        metavar="N",
        help=(t("interface.app._build_parser.010", p1=DEFAULT_CONTEXT_LIMITS.max_file_bytes)),
    )
    context.add_argument(
        "--max-depth",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_depth,
        metavar="N",
        help=(t("interface.app._build_parser.011", p1=DEFAULT_CONTEXT_LIMITS.max_depth)),
    )
    context.add_argument(
        "--include",
        action="append",
        type=non_empty_pattern,
        default=None,
        metavar=t("interface.app._build_parser.012"),
        help=t("interface.app._build_parser.013"),
    )
    context.add_argument(
        "--exclude",
        action="append",
        type=non_empty_pattern,
        default=None,
        metavar=t("interface.app._build_parser.014"),
        help=t("interface.app._build_parser.015"),
    )
    mode = context.add_mutually_exclusive_group()
    mode.add_argument(
        "--tree-only",
        action="store_true",
        help=t("interface.app._build_parser.016"),
    )
    mode.add_argument(
        "--no-tree",
        action="store_true",
        help=t("interface.app._build_parser.017"),
    )
    context.add_argument(
        "--no-date",
        action="store_true",
        help=t("interface.app._build_parser.018"),
    )
    provider = commands.add_parser(
        "provider",
        help=t("interface.app._build_parser.019"),
    )
    provider_sub = provider.add_subparsers(dest="provider_command", required=True)
    provider_set = provider_sub.add_parser(
        "set",
        help=t("cli.provider.set.help"),
    )
    _add_language_option(provider_set, suppress_default=True)
    provider_set.add_argument(
        "--provider",
        dest="provider_name",
        default=None,
        metavar=t("cli.metavar.name"),
        help=t("extra3.interface.app._build_parser.002"),
    )
    provider_set.add_argument(
        "--base-url",
        default=None,
        metavar="URL",
        help=t("extra.interface.app._build_parser.006"),
    )
    provider_set.add_argument(
        "--model",
        default=None,
        metavar=t("cli.metavar.model"),
        help=t("extra.interface.app._build_parser.007"),
    )
    provider_set.add_argument(
        "--key-stdin",
        action="store_true",
        help=t("interface.app._build_parser.020"),
    )
    provider_show = provider_sub.add_parser(
        "show",
        help=t("interface.app._build_parser.021"),
    )
    _add_language_option(provider_show, suppress_default=True)
    provider_clear = provider_sub.add_parser(
        "clear",
        help=t("interface.app._build_parser.022"),
    )
    _add_language_option(provider_clear, suppress_default=True)
    provider_clear.add_argument(
        "--yes",
        action="store_true",
        help=t("interface.app._build_parser.023"),
    )
    language = commands.add_parser(
        "language",
        help=t("cli.language.command_help"),
    )
    language_sub = language.add_subparsers(dest="language_command", required=True)
    language_show = language_sub.add_parser(
        "show",
        help=t("cli.language.show_help"),
    )
    _add_language_option(language_show, suppress_default=True)
    language_set = language_sub.add_parser(
        "set",
        help=t("cli.language.set_help"),
    )
    _add_language_option(language_set, suppress_default=True)
    language_set.add_argument(
        "language_code",
        type=parse_language_argument,
        metavar="{en,es}",
        help=t("cli.language.code_help"),
    )
    return parser


def _confirmed(prompt: str, expected: str) -> bool:
    try:
        answer = input(prompt)
    except EOFError:
        return False
    return answer.strip().casefold() == expected.casefold()


async def _doctor(settings: Settings, *, repair: bool, verify: bool) -> int:
    if repair:
        if not _confirmed(
            t("interface.app._doctor.001"),
            t("cli.confirm.repair_token"),
        ):
            print(t("interface.app._doctor.002"), file=sys.stderr)
            return 2
        try:
            print(await repair_artifacts(settings))
        except PSEError as exc:
            print(t("extra.interface.app._doctor.001", p1=exc.user_message), file=sys.stderr)
            return 1
    report = await collect_report(settings)
    if verify:
        try:
            verification = await verify_provider(settings)
        except PSEError as exc:
            print(t("extra.interface.app._doctor.002", p1=exc.user_message), file=sys.stderr)
            return 1
        report = replace(report, verification=verification)
    print(format_report(report))
    if report.verification is not None and report.verification.status == "error":
        return 1
    return 0 if report.ok else 1


async def _backup(settings: Settings, *, db_only: bool) -> int:
    try:
        path = await create_backup_async(settings, include_artifacts=not db_only)
    except PersistenceError as exc:
        print(t("interface.app._backup.001", p1=exc.user_message), file=sys.stderr)
        return 1
    if db_only:
        print(t("extra.interface.app._backup.001", p1=path))
    else:
        print(t("extra3.interface.app._backup.001", p1=path))
    return 0


async def _restore(settings: Settings, backup: Path, *, assume_yes: bool) -> int:
    if not assume_yes and not _confirmed(
        t("interface.app._restore.001", p1=settings.database_path, p2=backup),
        t("cli.confirm.restore_token"),
    ):
        print(t("interface.app._restore.002"), file=sys.stderr)
        return 2
    try:
        result = await restore_backup_async(settings, backup)
    except PersistenceError as exc:
        print(t("extra.interface.app._restore.001", p1=exc.user_message), file=sys.stderr)
        return 1
    print(t("extra5.interface.app._restore.001", p1=result.database))
    if result.kind == "full":
        print(t("extra3.interface.app._restore.001"))
    elif result.kind == "db-only":
        print(t("extra.interface.app._restore.002"))
    else:
        print(t("extra.interface.app._restore.003"))
    for warning in result.warnings:
        print(t("cli.warning.prefix", p1=warning), file=sys.stderr)
    if result.migrated_from is not None:
        print(t("interface.app._restore.003", p1=result.migrated_from, p2=LATEST_SCHEMA_VERSION))
    if result.safety_backup is not None:
        print(t("extra3.interface.app._restore.002", p1=result.safety_backup))
    return 0


def _reject_key_arguments(raw_arguments: Sequence[str]) -> None:
    forbidden = {"--key", "--api-key", "--apikey", "--token", "--secret", "--password"}
    for token in raw_arguments:
        option = token.split("=", 1)[0].strip().lower()
        if option in forbidden or token.strip().lower().startswith("--key-stdin="):
            print(
                t("interface.app._reject_key_arguments.001"),
                file=sys.stderr,
            )
            raise SystemExit(2)


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entry point."""
    raw_arguments = list(sys.argv[1:] if argv is None else argv)
    _reject_key_arguments(raw_arguments)
    _preselect_language(raw_arguments)
    arguments = _build_parser().parse_args(raw_arguments)
    if arguments.language is not None:
        set_language(arguments.language)
    if arguments.command == "context":
        if arguments.language is None:
            try:
                set_language(_context_language(arguments.data_dir))
            except ValueError as exc:
                print(
                    t("cli.language.invalid", p1=os.environ.get("PSE_LANGUAGE", "")),
                    file=sys.stderr,
                )
                raise SystemExit(2) from exc
        raise SystemExit(run_context_command(arguments))
    try:
        settings = (
            load_settings(data_dir=arguments.data_dir)
            if arguments.data_dir is not None
            else load_settings()
        )
    except ConfigurationError as exc:
        print(t("interface.app.main.001", p1=exc), file=sys.stderr)
        raise SystemExit(2) from exc
    if arguments.language is not None:
        settings = settings.model_copy(update={"language": arguments.language})
    set_language(settings.language)

    if arguments.command == "language":
        raise SystemExit(run_language_command(settings, arguments))
    if arguments.command == "provider":
        raise SystemExit(run_provider_command(settings, arguments))
    if arguments.command == "doctor":
        raise SystemExit(
            asyncio.run(
                _doctor(settings, repair=arguments.repair, verify=arguments.verify_provider)
            )
        )
    if arguments.command == "backup":
        raise SystemExit(asyncio.run(_backup(settings, db_only=arguments.db_only)))
    if arguments.command == "restore":
        raise SystemExit(
            asyncio.run(_restore(settings, arguments.backup, assume_yes=arguments.yes))
        )

    app = PSEApp(settings)
    app.run()


if __name__ == "__main__":
    main()
