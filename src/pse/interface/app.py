"""Textual application shell and executable entry point."""

from __future__ import annotations

import argparse
import asyncio
import logging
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
from pse.infrastructure.backups import create_backup_async, restore_backup_async
from pse.infrastructure.database.migrations import LATEST_SCHEMA_VERSION
from pse.infrastructure.doctor import (
    collect_report,
    format_report,
    repair_artifacts,
    verify_provider,
)
from pse.infrastructure.settings import Settings, load_settings
from pse.interface.cli_context import (
    non_empty_pattern,
    positive_int,
    run_context_command,
)
from pse.interface.cli_provider import run_provider_command
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.textual_compat import TextualErrorBoundary

logger = logging.getLogger(__name__)


class PSEApp(App[None]):
    """Local-first terminal application."""

    TITLE = "Prompt & Skill Engineer"
    SUB_TITLE = "Fase 8 · conocimiento persistente por proyecto"
    CSS_PATH = "app.tcss"
    BINDINGS = [
        Binding("q", "quit", "Salir"),
        Binding("escape", "go_back", "Volver"),
    ]

    def __init__(self, settings: Settings) -> None:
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
                "Iniciando configuración, logging y base de datos…",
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
            else "Ha ocurrido un error inesperado. Revisa el registro de PSE."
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
            message = (
                "unrecognized arguments (argumentos no reconocidos; la clave de API no se "
                "acepta como argumento, usa la entrada oculta o --key-stdin)"
            )
        super().error(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = _PSEArgumentParser(
        prog="pse",
        description="Prompt & Skill Engineer, local terminal application.",
    )
    parser.add_argument("--version", action="version", version=f"pse {__version__}")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Directorio de datos alternativo para este proceso.",
    )
    commands = parser.add_subparsers(dest="command")
    doctor = commands.add_parser(
        "doctor",
        help="Diagnóstico de solo lectura; no modifica datos.",
    )
    doctor.add_argument(
        "--repair",
        action="store_true",
        help="Reconciliar artefactos pendientes (pide confirmación).",
    )
    doctor.add_argument(
        "--verify-provider",
        action="store_true",
        help="Hacer tres peticiones mínimas al proveedor configurado.",
    )
    backup = commands.add_parser("backup", help="Crear una copia de seguridad verificada.")
    backup.add_argument(
        "--db-only",
        action="store_true",
        help="Respaldo parcial: solo la base de datos, sin artefactos.",
    )
    restore = commands.add_parser("restore", help="Restaurar una copia de seguridad.")
    restore.add_argument("backup", type=Path)
    restore.add_argument(
        "--yes",
        action="store_true",
        help="No pedir confirmación interactiva.",
    )
    context = commands.add_parser(
        "context",
        help="Genera contexto Markdown de solo lectura de un proyecto.",
        description=(
            "Lee un proyecto en modo solo lectura y escribe un contexto Markdown en "
            "UTF-8 (árbol, archivos omitidos, secretos enmascarados y contenidos). "
            "No ejecuta código del proyecto, no usa red y no llama a proveedores de IA."
        ),
    )
    context.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=Path("."),
        metavar="RUTA",
        help="Directorio del proyecto (por defecto: directorio actual).",
    )
    context.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        metavar="ARCHIVO",
        help="Escribe la salida en ARCHIVO (UTF-8); por defecto se imprime por stdout.",
    )
    context.add_argument(
        "--force",
        action="store_true",
        help="Sobrescribe ARCHIVO si ya existe.",
    )
    context.add_argument(
        "--max-files",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_files,
        metavar="N",
        help=(f"Máximo de archivos incluidos (por defecto: {DEFAULT_CONTEXT_LIMITS.max_files})."),
    )
    context.add_argument(
        "--max-bytes",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_total_bytes,
        metavar="N",
        help=(
            "Presupuesto total de bytes de contenido "
            f"(por defecto: {DEFAULT_CONTEXT_LIMITS.max_total_bytes})."
        ),
    )
    context.add_argument(
        "--max-file-bytes",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_file_bytes,
        metavar="N",
        help=(f"Tamaño máximo por archivo (por defecto: {DEFAULT_CONTEXT_LIMITS.max_file_bytes})."),
    )
    context.add_argument(
        "--max-depth",
        type=positive_int,
        default=DEFAULT_CONTEXT_LIMITS.max_depth,
        metavar="N",
        help=(
            "Profundidad máxima de directorios explorada "
            f"(por defecto: {DEFAULT_CONTEXT_LIMITS.max_depth})."
        ),
    )
    context.add_argument(
        "--include",
        action="append",
        type=non_empty_pattern,
        default=None,
        metavar="PATRÓN",
        help="Incluye solo archivos que coincidan con PATRÓN (repetible).",
    )
    context.add_argument(
        "--exclude",
        action="append",
        type=non_empty_pattern,
        default=None,
        metavar="PATRÓN",
        help="Excluye archivos o directorios que coincidan con PATRÓN (repetible).",
    )
    mode = context.add_mutually_exclusive_group()
    mode.add_argument(
        "--tree-only",
        action="store_true",
        help="Muestra solo cabecera, árbol y archivos omitidos (sin contenidos).",
    )
    mode.add_argument(
        "--no-tree",
        action="store_true",
        help="Omite la sección del árbol de directorios.",
    )
    context.add_argument(
        "--no-date",
        action="store_true",
        help="Omite la fecha de la cabecera para salida determinista.",
    )
    provider = commands.add_parser(
        "provider",
        help="Configura proveedor, URL base, modelo y clave en el almacén seguro.",
    )
    provider_sub = provider.add_subparsers(dest="provider_command", required=True)
    provider_set = provider_sub.add_parser(
        "set",
        help="Configura proveedor, URL base, modelo y clave (entrada oculta o --key-stdin).",
    )
    provider_set.add_argument(
        "--provider",
        dest="provider_name",
        default=None,
        metavar="NOMBRE",
        help="Proveedor (fake, reflection u openai_compatible); si se omite, se pregunta.",
    )
    provider_set.add_argument(
        "--base-url",
        default=None,
        metavar="URL",
        help="URL base del proveedor; si se omite, se pregunta.",
    )
    provider_set.add_argument(
        "--model",
        default=None,
        metavar="MODELO",
        help="Modelo del proveedor; si se omite, se pregunta.",
    )
    provider_set.add_argument(
        "--key-stdin",
        action="store_true",
        help="Lee la clave de API desde stdin en lugar de entrada oculta.",
    )
    provider_sub.add_parser(
        "show",
        help="Muestra proveedor, host de destino, modelo, origen de la clave y backend.",
    )
    provider_clear = provider_sub.add_parser(
        "clear",
        help="Borra la clave del almacén de credenciales (pide confirmación).",
    )
    provider_clear.add_argument(
        "--yes",
        action="store_true",
        help="No pedir confirmación interactiva.",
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
            "Se reconciliarán artefactos pendientes. Escribe REPARAR para continuar: ",
            "reparar",
        ):
            print("Reparación cancelada.", file=sys.stderr)
            return 2
        try:
            print(await repair_artifacts(settings))
        except PSEError as exc:
            print(f"No se pudo reparar: {exc.user_message}", file=sys.stderr)
            return 1
    report = await collect_report(settings)
    if verify:
        try:
            verification = await verify_provider(settings)
        except PSEError as exc:
            print(f"No se pudo verificar el proveedor: {exc.user_message}", file=sys.stderr)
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
        print(f"No se pudo crear la copia de seguridad: {exc.user_message}", file=sys.stderr)
        return 1
    if db_only:
        print(
            "Copia PARCIAL creada (solo base de datos, sin artefactos). "
            f"Para un respaldo completo no uses --db-only: {path}"
        )
    else:
        print(f"Copia de seguridad completa creada y verificada: {path}")
    return 0


async def _restore(settings: Settings, backup: Path, *, assume_yes: bool) -> int:
    if not assume_yes and not _confirmed(
        f"Se reemplazará {settings.database_path} con {backup}. Escribe RESTAURAR para continuar: ",
        "restaurar",
    ):
        print("Restauración cancelada.", file=sys.stderr)
        return 2
    try:
        result = await restore_backup_async(settings, backup)
    except PersistenceError as exc:
        print(f"No se pudo restaurar: {exc.user_message}", file=sys.stderr)
        return 1
    print(f"Datos restaurados: {result.database}")
    if result.kind == "full":
        print("Respaldo completo: base de datos y artefactos restaurados.")
    elif result.kind == "db-only":
        print("Respaldo parcial (solo base de datos): los artefactos no se han restaurado.")
    else:
        print("Respaldo antiguo solo base de datos: los artefactos no se han restaurado.")
    for warning in result.warnings:
        print(f"AVISO: {warning}", file=sys.stderr)
    if result.migrated_from is not None:
        print(
            f"Esquema migrado desde la versión {result.migrated_from} "
            f"hasta {LATEST_SCHEMA_VERSION}."
        )
    if result.safety_backup is not None:
        print(f"Copia de seguridad previa conservada: {result.safety_backup}")
    return 0


def _reject_key_arguments(raw_arguments: Sequence[str]) -> None:
    forbidden = {"--key", "--api-key", "--apikey", "--token", "--secret", "--password"}
    for token in raw_arguments:
        option = token.split("=", 1)[0].strip().lower()
        if option in forbidden or token.strip().lower().startswith("--key-stdin="):
            print(
                "Error: la clave de API no se acepta como argumento de línea de comandos; "
                "usa la entrada oculta o --key-stdin.",
                file=sys.stderr,
            )
            raise SystemExit(2)


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entry point."""
    raw_arguments = list(sys.argv[1:] if argv is None else argv)
    _reject_key_arguments(raw_arguments)
    arguments = _build_parser().parse_args(raw_arguments)
    if arguments.command == "context":
        raise SystemExit(run_context_command(arguments))
    try:
        settings = (
            load_settings(data_dir=arguments.data_dir)
            if arguments.data_dir is not None
            else load_settings()
        )
    except ConfigurationError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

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
