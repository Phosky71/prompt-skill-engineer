from __future__ import annotations

import re
from pathlib import Path

import pytest

from pse.interface import app as app_module

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLI_DOC = PROJECT_ROOT / "docs" / "CLI.md"


def _documented_help(label: str) -> str:
    text = CLI_DOC.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"### `{re.escape(label)} --help`\n\n```text\n(.*?)```",
        re.DOTALL,
    )
    match = pattern.search(text)
    assert match is not None, f"missing documented help block for {label}"
    return match.group(1)


@pytest.mark.parametrize(
    "label, argv",
    [
        ("pse", ["--help"]),
        ("pse doctor", ["doctor", "--help"]),
        ("pse backup", ["backup", "--help"]),
        ("pse restore", ["restore", "--help"]),
        ("pse context", ["context", "--help"]),
        ("pse provider", ["provider", "--help"]),
        ("pse provider set", ["provider", "set", "--help"]),
        ("pse provider show", ["provider", "show", "--help"]),
        ("pse provider clear", ["provider", "clear", "--help"]),
    ],
)
def test_cli_docs_help_blocks_match_real_help(
    label: str,
    argv: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("COLUMNS", "80")
    with pytest.raises(SystemExit) as raised:
        app_module.main(argv)
    assert raised.value.code == 0
    actual = capsys.readouterr().out
    if label == "pse context":
        # argparse < 3.14 repeats the metavar for each alias and wraps the line.
        actual = actual.replace(
            "  -o ARCHIVO, --output ARCHIVO\n                        Escribe",
            "  -o, --output ARCHIVO  Escribe",
        )
    assert _documented_help(label) == actual
