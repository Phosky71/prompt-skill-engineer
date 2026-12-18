from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GITEA_WORKFLOW = ROOT / ".gitea" / "workflows" / "ci.yml"
GITHUB_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def _workflow_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _trigger_block(text: str) -> str:
    match = re.search(r"(?ms)^on:\n(.*?)(?=^\S)", text)
    assert match is not None, "workflow must define on triggers before the next top-level key"
    return match.group(1).rstrip()


def _job_blocks(text: str) -> dict[str, str]:
    """Return top-level job blocks from a workflow text using indentation."""
    match = re.search(r"(?ms)^jobs:\n(.*)$", text)
    assert match is not None, "workflow must define jobs"
    jobs_text = match.group(1)
    headers = list(re.finditer(r"(?m)^  ([a-z0-9-]+):\n", jobs_text))
    blocks: dict[str, str] = {}
    for index, header in enumerate(headers):
        start = header.end()
        end = headers[index + 1].start() if index + 1 < len(headers) else len(jobs_text)
        blocks[header.group(1)] = jobs_text[start:end]
    assert blocks, "workflow must define at least one job"
    return blocks


def test_workflow_files_live_in_their_platform_directories() -> None:
    assert GITEA_WORKFLOW.is_file()
    assert GITHUB_WORKFLOW.is_file()
    assert sorted((ROOT / ".gitea" / "workflows").glob("*.y*ml")) == [GITEA_WORKFLOW]
    assert sorted((ROOT / ".github" / "workflows").glob("*.y*ml")) == [GITHUB_WORKFLOW]


def test_workflow_actions_are_pinned_to_full_commit_shas() -> None:
    for path in (GITEA_WORKFLOW, GITHUB_WORKFLOW):
        text = _workflow_text(path)
        references = re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)(.*)$", text, re.MULTILINE)
        assert references, f"{path} must declare action references"
        for reference, rest in references:
            match = re.fullmatch(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)@([0-9a-f]{40})", reference)
            assert match, f"action must be pinned by a full 40-character SHA: {reference}"
            assert re.search(r"#\s*v\d+\.\d+\.\d+\s*$", rest), (
                f"pinned action must keep a release tag comment: {reference}{rest}"
            )


def test_gitea_workflow_smokes_provider_show_language_and_bilingual_context() -> None:
    text = _workflow_text(GITEA_WORKFLOW)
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


def test_gitea_workflow_uses_least_privilege_and_only_single_gitea_runner() -> None:
    text = _workflow_text(GITEA_WORKFLOW)
    assert re.search(r"(?m)^permissions:\n  contents: read$", text)
    assert not re.search(r"(?mi)^\s+[a-z-]+:\s*write\s*$", text)
    runs_on = re.findall(r"(?m)^\s*runs-on:\s*(.+?)\s*$", text)
    assert runs_on
    assert set(runs_on) == {"ubuntu-latest"}
    assert "windows-" not in text.lower()
    assert "macos-" not in text.lower()
    assert "self-hosted" not in text.lower()
    assert "pull_request_target" not in text
    for job, block in _job_blocks(text).items():
        assert "timeout-minutes:" in block, f"Gitea job {job} needs timeout-minutes"
    checkout_steps = [
        step for step in re.split(r"(?m)^\s{6}- name:", text) if "actions/checkout@" in step
    ]
    assert len(checkout_steps) == 5
    for step in checkout_steps:
        assert re.search(r"(?m)^\s+persist-credentials: false$", step), (
            "every checkout step must disable persisted credentials"
        )


def test_gitea_workflow_has_automatic_and_manual_triggers() -> None:
    trigger = _trigger_block(_workflow_text(GITEA_WORKFLOW))
    events = re.findall(r"(?m)^  ([a-z_]+):", trigger)
    assert events == ["push", "pull_request", "workflow_dispatch"]
    assert re.search(r"(?m)^  push:\s*$", trigger)
    assert re.search(r"(?m)^  pull_request:\s*$", trigger)
    assert re.search(r"(?m)^  workflow_dispatch:\s*$", trigger)
    assert re.search(r"(?m)^      verify_provider:\s*$", trigger)
    assert re.search(r"(?m)^        type: boolean\s*$", trigger)
    assert re.search(r"(?m)^        default: false\s*$", trigger)
    assert "pull_request_target" not in trigger


def test_github_workflow_is_manual_only() -> None:
    text = _workflow_text(GITHUB_WORKFLOW)
    assert _trigger_block(text) == "  workflow_dispatch:"
    assert "pull_request_target" not in text
    assert "reflection" not in text.lower()


def test_only_gitea_reflection_job_references_pse_ai_api_key_secret() -> None:
    github_text = _workflow_text(GITHUB_WORKFLOW)
    gitea_text = _workflow_text(GITEA_WORKFLOW)
    assert re.findall(r"\bsecrets\.[A-Za-z0-9_]+", github_text) == []
    assert set(re.findall(r"\bsecrets\.[A-Za-z0-9_]+", gitea_text)) == {"secrets.PSE_AI_API_KEY"}
    for job, block in _job_blocks(gitea_text).items():
        references = re.findall(r"\bsecrets\.[A-Za-z0-9_]+", block)
        if job == "reflection":
            assert references == ["secrets.PSE_AI_API_KEY"]
            assert "github.event_name == 'workflow_dispatch' && inputs.verify_provider" in block
        else:
            assert references == [], f"Gitea job {job} must not reference secrets"


def test_github_workflow_uses_hosted_runners_python_matrix_and_least_privilege() -> None:
    text = _workflow_text(GITHUB_WORKFLOW)
    assert _trigger_block(text) == "  workflow_dispatch:"
    assert "pull_request_target" not in text
    assert "workflow_dispatch:" in text
    assert re.search(r"(?m)^permissions:\n  contents: read$", text)
    assert not re.search(r"(?mi)^\s+[a-z-]+:\s*write\s*$", text)
    assert "secrets." not in text
    assert "self-hosted" not in text.lower()
    runs_on = re.findall(r"(?m)^\s*runs-on:\s*(.+?)\s*$", text)
    assert set(runs_on) == {"ubuntu-latest", "windows-latest", "macos-latest"}
    for version in ("3.11", "3.12", "3.13", "3.14"):
        assert f'"{version}"' in text
    assert "--cov-fail-under=96" in text
    blocks = _job_blocks(text)
    assert {"quality-linux", "quality-windows", "quality-macos"}.issubset(blocks)
    for job, block in blocks.items():
        assert "timeout-minutes:" in block, f"GitHub job {job} needs timeout-minutes"
        assert "github.server_url == 'https://github.com'" in block, (
            f"GitHub job {job} must be guarded with github.server_url"
        )
    checkout_steps = [
        step for step in re.split(r"(?m)^\s{6}- name:", text) if "actions/checkout@" in step
    ]
    assert len(checkout_steps) == len(blocks)
    for step in checkout_steps:
        assert re.search(r"(?m)^\s+persist-credentials: false$", step), (
            "every checkout step must disable persisted credentials"
        )


def test_github_workflow_guards_every_job_against_gitea_execution() -> None:
    text = _workflow_text(GITHUB_WORKFLOW)
    for job, block in _job_blocks(text).items():
        assert re.search(
            r"(?m)^    if: \$\{\{ github\.server_url == 'https://github\.com' \}\}$",
            block,
        ), f"job {job} lacks the github.server_url guard"
