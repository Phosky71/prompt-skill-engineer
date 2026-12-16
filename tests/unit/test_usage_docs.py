from __future__ import annotations

import argparse
import re
import shlex
from pathlib import Path

from pse.interface import app as app_module

PROJECT_ROOT = Path(__file__).resolve().parents[2]
USAGE_GUIDE = PROJECT_ROOT / "docs" / "GUIA_USO.md"
CLI_DOC = PROJECT_ROOT / "docs" / "CLI.md"
README = PROJECT_ROOT / "README.md"


def _subcommands(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def _options(parser: argparse.ArgumentParser) -> set[str]:
    return {option for action in parser._actions for option in action.option_strings}


def _parser_metadata() -> tuple[dict[str, argparse.ArgumentParser], dict[str, set[str]]]:
    parser = app_module._build_parser()
    commands = _subcommands(parser)
    options = {"": _options(parser)}
    for name, subparser in commands.items():
        options[name] = _options(subparser)
    return commands, options


def test_usage_guide_lists_every_subcommand_and_cli_option() -> None:
    text = USAGE_GUIDE.read_text(encoding="utf-8")
    commands, options = _parser_metadata()
    assert {"doctor", "backup", "restore", "context"}.issubset(commands)

    for name in commands:
        assert re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text), (
            f"usage guide does not mention subcommand {name}"
        )
        for option in options[name]:
            assert re.search(rf"(?<![\w-]){re.escape(option)}(?![\w-])", text), (
                f"usage guide does not mention option {option} of {name}"
            )

    for option in options[""]:
        assert re.search(rf"(?<![\w-]){re.escape(option)}(?![\w-])", text), (
            f"usage guide does not mention global option {option}"
        )


def test_usage_guide_command_blocks_only_use_existing_options() -> None:
    text = USAGE_GUIDE.read_text(encoding="utf-8")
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
            index = 0
            while index < len(args):
                token = args[index]
                if token == "--":
                    index += 1
                    continue
                if token == "--data-dir":
                    index += 2
                    continue
                if token.startswith("-"):
                    if token not in options[""]:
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
                allowed = options[""]
            else:
                allowed = options[""] | options[subcommand]

            for token in args[index:]:
                if token.startswith("-") and token != "--" and token not in allowed:
                    errors.append(f"{line}: unknown option {token} for {subcommand or 'pse'}")

    assert len(invocations) >= 10, "usage guide must contain several PSE command examples"
    assert errors == [], "\n".join(errors)


def test_usage_guide_is_linked_from_readme_and_cli_docs() -> None:
    for path in (README, CLI_DOC):
        text = path.read_text(encoding="utf-8")
        assert "GUIA_USO.md" in text, f"{path.name} must link to docs/GUIA_USO.md"
    assert "CLI.md" in USAGE_GUIDE.read_text(encoding="utf-8")
