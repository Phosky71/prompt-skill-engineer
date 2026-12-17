from __future__ import annotations

import re
from pathlib import Path

import pytest

from pse.interface import app as app_module

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLI_DOCS = {
    "en": PROJECT_ROOT / "docs" / "CLI.md",
    "es": PROJECT_ROOT / "docs" / "es" / "CLI.md",
}


def _documented_help(language: str, label: str) -> str:
    text = CLI_DOCS[language].read_text(encoding="utf-8")
    pattern = re.compile(
        rf"### `{re.escape(label)} --help`\n\n```text\n(.*?)```",
        re.DOTALL,
    )
    match = pattern.search(text)
    assert match is not None, f"missing documented help block for {label} in {language}"
    return match.group(1)


def _normalize_whitespace(text: str) -> str:
    # Python 3.11/3.12 render argparse aliases on a separate line while
    # 3.13/3.14 inline them; also normalize wrapping and option columns.
    text = text.replace("-o FILE, --output FILE", "-o, --output FILE")
    text = text.replace("-o ARCHIVO, --output ARCHIVO", "-o, --output ARCHIVO")
    return " ".join(text.split())


@pytest.mark.parametrize("language", ["en", "es"])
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
        ("pse language", ["language", "--help"]),
        ("pse language show", ["language", "show", "--help"]),
        ("pse language set", ["language", "set", "--help"]),
    ],
)
def test_cli_docs_help_blocks_match_real_help(
    language: str,
    label: str,
    argv: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("COLUMNS", "80")
    monkeypatch.setenv("PSE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("PSE_LANGUAGE", raising=False)
    full_argv = ([] if language == "en" else ["--language", "es"]) + argv
    with pytest.raises(SystemExit) as raised:
        app_module.main(full_argv)
    assert raised.value.code == 0
    actual = capsys.readouterr().out
    assert _normalize_whitespace(_documented_help(language, label)) == _normalize_whitespace(actual)
