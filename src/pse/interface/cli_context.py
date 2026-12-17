"""Command-line execution for ``pse context``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pse.application.context import (
    ContextOptions,
    build_project_context,
    render_context,
    validate_output_target,
    write_context_output,
)
from pse.application.skill_optimizer.importer import ImportLimits
from pse.domain.errors import (
    ContextError,
    ContextNotDirectoryError,
    ContextOutputExistsError,
    ContextPathNotFoundError,
    ContextPermissionError,
)
from pse.domain.i18n import t

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_PATH_NOT_FOUND = 3
EXIT_NOT_DIRECTORY = 4
EXIT_PERMISSION = 5
EXIT_OUTPUT_EXISTS = 6
EXIT_IO_ERROR = 7


def positive_int(value: str) -> int:
    """Argparse type for limits that must be positive integers."""
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(t("extra.interface.cli_context.positive_int.001")) from exc
    if number < 1:
        raise argparse.ArgumentTypeError(t("extra.interface.cli_context.positive_int.002"))
    return number


def non_empty_pattern(value: str) -> str:
    """Argparse type for include/exclude patterns."""
    if not value.strip():
        raise argparse.ArgumentTypeError(t("interface.cli_context.non_empty_pattern.001"))
    return value


def _exit_code_for(error: ContextError) -> int:
    if isinstance(error, ContextPathNotFoundError):
        return EXIT_PATH_NOT_FOUND
    if isinstance(error, ContextNotDirectoryError):
        return EXIT_NOT_DIRECTORY
    if isinstance(error, ContextPermissionError):
        return EXIT_PERMISSION
    if isinstance(error, ContextOutputExistsError):
        return EXIT_OUTPUT_EXISTS
    return EXIT_IO_ERROR


def write_stdout_utf8(text: str) -> None:
    """Write Markdown to stdout as UTF-8, reconfiguring Windows consoles."""
    stream = sys.stdout
    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            reconfigure = None
    try:
        stream.write(text)
        stream.flush()
    except UnicodeEncodeError:
        buffer = getattr(stream, "buffer", None)
        if buffer is not None:
            buffer.write(text.encode("utf-8"))
            buffer.flush()
            return
        stream.write(text.encode("ascii", errors="backslashreplace").decode("ascii"))
        stream.flush()


def run_context_command(arguments: argparse.Namespace) -> int:
    """Execute ``pse context`` without loading settings or providers."""
    output: Path | None = arguments.output
    try:
        options = ContextOptions(
            limits=ImportLimits(
                max_files=arguments.max_files,
                max_file_bytes=arguments.max_file_bytes,
                max_total_bytes=arguments.max_bytes,
                max_depth=arguments.max_depth,
            ),
            include=tuple(arguments.include or ()),
            exclude=tuple(arguments.exclude or ()),
            tree_only=bool(arguments.tree_only),
            no_tree=bool(arguments.no_tree),
            include_date=not bool(arguments.no_date),
        )
        if output is not None:
            validate_output_target(output, force=bool(arguments.force))
        result = build_project_context(arguments.path, options=options)
        markdown = render_context(result)
        if output is not None:
            write_context_output(output, markdown, force=bool(arguments.force))
        else:
            write_stdout_utf8(markdown)
        return EXIT_OK
    except ContextError as error:
        print(f"Error: {error.user_message}", file=sys.stderr)
        return _exit_code_for(error)
    except ValueError as error:
        print(t("interface.cli_context.run_context_command.001", p1=error), file=sys.stderr)
        return EXIT_USAGE
    except OSError as error:
        print(t("extra3.interface.cli_context.run_context_command.001", p1=error), file=sys.stderr)
        return EXIT_IO_ERROR


__all__ = [
    "EXIT_IO_ERROR",
    "EXIT_NOT_DIRECTORY",
    "EXIT_OK",
    "EXIT_OUTPUT_EXISTS",
    "EXIT_PATH_NOT_FOUND",
    "EXIT_PERMISSION",
    "EXIT_USAGE",
    "non_empty_pattern",
    "positive_int",
    "run_context_command",
    "write_stdout_utf8",
]
