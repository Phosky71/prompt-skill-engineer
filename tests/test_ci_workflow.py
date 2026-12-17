from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".gitea" / "workflows" / "ci.yml"


def _workflow_text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def test_workflow_lives_only_in_gitea_directory() -> None:
    assert WORKFLOW.is_file()
    workflows = sorted((ROOT / ".gitea" / "workflows").glob("*.y*ml"))
    assert workflows == [WORKFLOW]


def test_workflow_actions_are_pinned_to_full_commit_shas() -> None:
    text = _workflow_text()
    references = re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)(.*)$", text, re.MULTILINE)
    assert references, "the CI workflow must declare action references"
    for reference, rest in references:
        match = re.fullmatch(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)@([0-9a-f]{40})", reference)
        assert match, f"action must be pinned by a full 40-character SHA: {reference}"
        assert re.search(r"#\s*v\d+\.\d+\.\d+\s*$", rest), (
            f"pinned action must keep a release tag comment: {reference}{rest}"
        )


def test_workflow_smokes_provider_show_language_and_bilingual_context() -> None:
    text = _workflow_text()
    assert 'provider show | grep -q "Provider: fake"' in text
    assert 'provider show | grep -q "Proveedor: fake"' in text
    assert 'language show | grep -q "Language: en"' in text
    assert "language set es" in text
    assert 'language show | grep -q "Idioma: es"' in text
    assert "context --no-date --output" in text
    assert 'grep -q "# Project context"' in text
    assert 'grep -q "# Contexto del proyecto"' in text
    assert "--cov-fail-under=96" in text
    assert "reflection live verification (opt-in)" in text


def test_workflow_uses_least_privilege_and_gitea_runner() -> None:
    text = _workflow_text()
    assert re.search(r"(?m)^permissions:\n  contents: read$", text)
    assert not re.search(r"(?mi)^\s+[a-z-]+:\s*write\s*$", text)
    runs_on = re.findall(r"(?m)^\s*runs-on:\s*(.+?)\s*$", text)
    assert runs_on
    assert set(runs_on) == {"ubuntu-latest"}
    assert "windows-" not in text.lower()
    assert "macos-" not in text.lower()
    checkout_steps = [
        step for step in re.split(r"(?m)^\s{6}- name:", text) if "actions/checkout@" in step
    ]
    assert len(checkout_steps) == 5
    for step in checkout_steps:
        assert re.search(r"(?m)^\s+persist-credentials: false$", step), (
            "every checkout step must disable persisted credentials"
        )
