from __future__ import annotations

from pathlib import Path

import pytest

from pse.domain.errors import ArtifactPathError
from pse.domain.paths import validate_artifact_path, validate_version_path


@pytest.mark.parametrize(
    "path",
    [
        "",
        "   ",
        "a\\b.md",
        "/absolute.md",
        "../escape.md",
        "a/../escape.md",
        ".",
        ".pse/x.md",
        "a" * 256,
        "bad\x01name.md",
        "bad?name.md",
        "bad:name.md",
        "trailing.",
        "CON",
        "lpt1.txt",
    ],
)
def test_unsafe_artifact_paths_are_rejected(path: str) -> None:
    with pytest.raises(ArtifactPathError):
        validate_artifact_path(path)


@pytest.mark.parametrize(
    "path",
    [
        "",
        "a\\b.md",
        "/absolute.md",
        "../escape.md",
        ".",
        "a" * 256,
        "bad\x01name.md",
        "bad?name.md",
        "trailing.",
    ],
)
def test_unsafe_version_paths_are_rejected(path: str) -> None:
    with pytest.raises(ArtifactPathError):
        validate_version_path(path)


def test_safe_paths_are_normalised() -> None:
    assert validate_artifact_path("prompts/demo.md") == "prompts/demo.md"
    assert validate_artifact_path("a//b.md") == "a/b.md"
    assert validate_version_path(".pse/history/a/v000001-id.md") == (".pse/history/a/v000001-id.md")


def test_symlink_escape_is_rejected(tmp_path: Path) -> None:
    import os

    from pse.application.paths import ArtifactPathResolver

    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("outside", encoding="utf-8")
    os.symlink(outside, root / "link", target_is_directory=True)
    resolver = ArtifactPathResolver(root)
    with pytest.raises(ArtifactPathError):
        resolver.resolve_user_path("link/secret.txt")
