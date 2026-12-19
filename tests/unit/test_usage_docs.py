from __future__ import annotations

import argparse
import re
import shlex
from pathlib import Path

import pytest

from pse.interface import app as app_module

PROJECT_ROOT = Path(__file__).resolve().parents[2]
USAGE_GUIDE = PROJECT_ROOT / "docs" / "USAGE_GUIDE.md"
SPANISH_USAGE_GUIDE = PROJECT_ROOT / "docs" / "es" / "USAGE_GUIDE.md"
USER_GUIDE = PROJECT_ROOT / "docs" / "USER_GUIDE.md"
SPANISH_USER_GUIDE = PROJECT_ROOT / "docs" / "es" / "USER_GUIDE.md"
CLI_DOC = PROJECT_ROOT / "docs" / "CLI.md"
SPANISH_CLI_DOC = PROJECT_ROOT / "docs" / "es" / "CLI.md"
README = PROJECT_ROOT / "README.md"
README_ES = PROJECT_ROOT / "README.es.md"


def _subcommands(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def _options(parser: argparse.ArgumentParser) -> set[str]:
    return {option for action in parser._actions for option in action.option_strings}


def _parser_metadata() -> tuple[
    dict[str, argparse.ArgumentParser],
    dict[tuple[str, ...], set[str]],
]:
    parser = app_module._build_parser()
    commands = _subcommands(parser)
    options: dict[tuple[str, ...], set[str]] = {(): _options(parser)}
    for name, subparser in commands.items():
        options[(name,)] = _options(subparser)
        for child_name, child_parser in _subcommands(subparser).items():
            options[(name, child_name)] = _options(child_parser)
    return commands, options


@pytest.mark.parametrize(
    "guide",
    [USAGE_GUIDE, SPANISH_USAGE_GUIDE, USER_GUIDE, SPANISH_USER_GUIDE],
    ids=["usage-en", "usage-es", "user-en", "user-es"],
)
def test_usage_guide_lists_every_subcommand_and_cli_option(guide: Path) -> None:
    text = guide.read_text(encoding="utf-8")
    commands, options = _parser_metadata()
    assert {"doctor", "backup", "restore", "context", "provider"}.issubset(commands)

    for name in commands:
        assert re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text), (
            f"usage guide does not mention subcommand {name}"
        )
    for path, allowed in options.items():
        if len(path) == 1:
            label = path[0]
        elif len(path) > 1:
            label = " ".join(path)
            assert re.search(rf"(?<![\w-]){re.escape(path[-1])}(?![\w-])", text), (
                f"usage guide does not mention nested subcommand {label}"
            )
        for option in allowed:
            assert re.search(rf"(?<![\w-]){re.escape(option)}(?![\w-])", text), (
                f"usage guide does not mention option {option} of {' '.join(path) or 'pse'}"
            )


@pytest.mark.parametrize(
    "guide",
    [USAGE_GUIDE, SPANISH_USAGE_GUIDE, USER_GUIDE, SPANISH_USER_GUIDE],
    ids=["usage-en", "usage-es", "user-en", "user-es"],
)
def test_usage_guide_command_blocks_only_use_existing_options(guide: Path) -> None:
    text = guide.read_text(encoding="utf-8")
    commands, options = _parser_metadata()
    blocks = re.findall(
        r"^[ \t]*```(?:bat|cmd|powershell|ps1|pwsh)\n(.*?)^[ \t]*```$",
        text,
        re.M | re.S,
    )
    assert blocks, "usage guide must include command examples"

    invocations: list[str] = []
    errors: list[str] = []

    for block in blocks:
        for raw_line in block.splitlines():
            line = raw_line.strip()
            if not line or line.startswith(("#", "::", "REM ")):
                continue
            match = re.match(
                r"^(?:(?:python(?:\.exe)?|py)\s+-m\s+pse|pse)(?:\s+(.*))?$",
                line,
            )
            if match is None:
                continue
            invocations.append(line)
            try:
                args = shlex.split(match.group(1) or "", posix=False)
            except ValueError as exc:
                errors.append(f"{line}: could not tokenize: {exc}")
                continue

            subcommand: str | None = None
            nested: str | None = None
            index = 0
            while index < len(args):
                token = args[index]
                if token == "--":
                    index += 1
                    continue
                if token in {"--data-dir", "--language"}:
                    index += 2
                    continue
                if token.startswith("-"):
                    if token not in options[()]:
                        errors.append(f"{line}: unknown global option {token}")
                    index += 1
                    continue
                if token in commands:
                    subcommand = token
                    index += 1
                    break
                errors.append(f"{line}: unknown subcommand or misplaced argument {token}")
                index += 1

            if subcommand is None:
                allowed = options[()]
            else:
                allowed = options[()] | options[(subcommand,)]
                nested_commands = {
                    path[1] for path in options if len(path) == 2 and path[0] == subcommand
                }
                if nested_commands and index < len(args) and args[index] in nested_commands:
                    nested = args[index]
                    index += 1
                    allowed |= options[(subcommand, nested)]

            if subcommand is not None and nested is None:
                nested_commands = {
                    path[1] for path in options if len(path) == 2 and path[0] == subcommand
                }
                if nested_commands:
                    for token in args[index:]:
                        if token.startswith("-") and token != "--" and token not in allowed:
                            errors.append(f"{line}: unknown option {token} for {subcommand}")

            for token in args[index:]:
                if token.startswith("-") and token != "--" and token not in allowed:
                    errors.append(f"{line}: unknown option {token} for {subcommand or 'pse'}")

    assert len(invocations) >= 10, "usage guide must contain several PSE command examples"
    assert errors == [], "\n".join(errors)


def test_usage_guide_is_linked_from_readme_and_cli_docs() -> None:
    for path, target in (
        (README, "USAGE_GUIDE.md"),
        (CLI_DOC, "USAGE_GUIDE.md"),
        (README_ES, "USAGE_GUIDE.md"),
        (SPANISH_CLI_DOC, "USAGE_GUIDE.md"),
    ):
        text = path.read_text(encoding="utf-8")
        assert target in text, f"{path} must link to {target}"
    assert "CLI.md" in USAGE_GUIDE.read_text(encoding="utf-8")
    assert "CLI.md" in SPANISH_USAGE_GUIDE.read_text(encoding="utf-8")
    assert not (PROJECT_ROOT / "docs" / "GUIA_USO.md").exists()


def test_user_guide_is_linked_from_readmes_and_cli_docs() -> None:
    for path, target in (
        (README, "docs/USER_GUIDE.md"),
        (README_ES, "docs/es/USER_GUIDE.md"),
        (CLI_DOC, "USER_GUIDE.md"),
        (SPANISH_CLI_DOC, "USER_GUIDE.md"),
    ):
        text = path.read_text(encoding="utf-8")
        assert target in text, f"{path} must link to {target}"
    assert USER_GUIDE.is_file()
    assert SPANISH_USER_GUIDE.is_file()
    for guide in (USER_GUIDE, SPANISH_USER_GUIDE):
        text = guide.read_text(encoding="utf-8")
        assert "CONTRIBUTING.md" in text
        assert "SECURITY.md" in text
        assert "REFLECTION_BEAM.md" in text
        assert "CLI.md" in text
    assert not (PROJECT_ROOT / "docs" / "USER_GUIDE.es.md").exists()


@pytest.mark.parametrize(
    "guide",
    [USAGE_GUIDE, SPANISH_USAGE_GUIDE, USER_GUIDE, SPANISH_USER_GUIDE],
    ids=["usage-en", "usage-es", "user-en", "user-es"],
)
def test_usage_guide_documents_language_workflow(guide: Path) -> None:
    text = guide.read_text(encoding="utf-8")
    assert "pse language show" in text
    assert "pse language set" in text
    assert "--language" in text
    assert "PSE_LANGUAGE" in text
