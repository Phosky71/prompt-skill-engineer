from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from pse.application import artifacts as artifacts_module
from pse.application.artifacts import ArtifactStore, _version_id_from_filename
from pse.application.ports import Repositories
from pse.domain.errors import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    ArtifactPathError,
)
from pse.domain.models import Artifact, ArtifactKind, Project


async def _project(repositories: Repositories) -> Project:
    project = Project(name="Artifacts edges")
    await repositories.projects.add(project)
    return project


@pytest.mark.asyncio
async def test_artifact_store_private_error_branches(
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _project(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/edge.md",
        content="contenido",
    )
    missing = uuid4()
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.verify_artifact(missing)

    original_internal = artifact_store._paths.resolve_internal_path
    monkeypatch.setattr(
        artifact_store._paths,
        "resolve_internal_path",
        lambda path: (_ for _ in ()).throw(ArtifactPathError("escape")),
    )
    with pytest.raises(ArtifactIntegrityError, match="invalid"):
        await artifact_store.read_version(created.artifact.id, 1)
    monkeypatch.setattr(artifact_store._paths, "resolve_internal_path", original_internal)

    original_user = artifact_store._paths.resolve_user_path
    monkeypatch.setattr(
        artifact_store._paths,
        "resolve_user_path",
        lambda path: (_ for _ in ()).throw(ArtifactPathError("escape")),
    )
    with pytest.raises(ArtifactIntegrityError, match="invalid"):
        await artifact_store.get_current(created.artifact.id)
    monkeypatch.setattr(artifact_store._paths, "resolve_user_path", original_user)

    before_tmp = set((artifact_store.root / ".pse/tmp").iterdir())
    os_module = artifacts_module.os

    def fail_fdopen(fd: int, *args: object, **kwargs: object) -> object:
        os_module.close(fd)
        raise OSError("fdopen failed")

    monkeypatch.setattr(artifacts_module.os, "fdopen", fail_fdopen)
    with pytest.raises(OSError):
        artifact_store._write_temp(b"data")
    assert set((artifact_store.root / ".pse/tmp").iterdir()) == before_tmp
    monkeypatch.undo()

    entry = SimpleNamespace(version_id=uuid4(), to_json=lambda: {"x": 1})
    monkeypatch.setattr(
        artifact_store,
        "_publish",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("publish failed")),
    )
    with pytest.raises(RuntimeError):
        artifact_store._write_journal(entry)  # type: ignore[arg-type]
    assert set((artifact_store.root / ".pse/tmp").iterdir()) == before_tmp
    monkeypatch.undo()

    assert artifact_store._resolve_temp("../escape.md") is None
    assert artifact_store._resolve_temp(".pse/history/not-temp/x.md") is None
    temp = artifact_store.root / ".pse/tmp/sample.tmp"
    temp.write_text("x", encoding="utf-8")
    assert artifact_store._resolve_temp(".pse/tmp/sample.tmp") == temp.resolve()
    artifact_store._remove_relative("../escape.md", internal=True)
    artifact_store._remove_if_matches("../escape.md", "a" * 64, internal=True)
    artifact_store._remove_if_matches(".pse/tmp/absent.txt", "a" * 64, internal=True)

    assert _version_id_from_filename("v000001-" + "-" * 36 + ".md") is None


@pytest.mark.asyncio
async def test_adopt_external_changes_metadata_errors(
    artifact_store: ArtifactStore, repositories: Repositories
) -> None:
    project = await _project(repositories)
    legacy = Artifact(
        project_id=project.id,
        kind=ArtifactKind.OTHER,
        title="Legacy",
        relative_path="legacy/empty.md",
        current_version=0,
    )
    await repositories.artifacts.add(legacy)
    with pytest.raises(ArtifactNotFoundError, match="no versions"):
        await artifact_store.adopt_external_changes(legacy.id)

    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Broken pointer",
        relative_path="prompts/broken.md",
        content="v1",
    )
    artifact = await repositories.artifacts.get(created.artifact.id)
    assert artifact is not None
    broken = artifact.model_copy(update={"current_version": 2})
    assert await repositories.artifacts.update(broken) is True
    path = artifact_store.root / "prompts/broken.md"
    path.write_text("external", encoding="utf-8")
    with pytest.raises(ArtifactIntegrityError, match="missing version"):
        await artifact_store.adopt_external_changes(created.artifact.id)


@pytest.mark.asyncio
async def test_commit_update_detects_disappeared_artifact(
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _project(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Disappear",
        relative_path="prompts/disappear.md",
        content="v1",
    )

    async def fail_update(artifact: Artifact) -> bool:
        del artifact
        return False

    monkeypatch.setattr(repositories.artifacts, "update", fail_update)
    with pytest.raises(ArtifactNotFoundError, match="disappeared"):
        await artifact_store.save_version(created.artifact.id, "v2")
    artifact = await repositories.artifacts.get(created.artifact.id)
    assert artifact is not None and artifact.current_version == 1


@pytest.mark.asyncio
async def test_reconcile_handles_history_entries_and_orphans(
    artifact_store: ArtifactStore,
) -> None:
    history = artifact_store.root / ".pse/history"
    nested_dir = history / "group"
    nested_dir.mkdir(parents=True, exist_ok=True)
    (nested_dir / "not-a-file").mkdir()  # glob returns a directory: skipped
    (nested_dir / "bad-name.txt").write_text("orphan", encoding="utf-8")
    valid_name = f"v000001-{uuid4()}.md"
    (nested_dir / valid_name).write_text("unknown version", encoding="utf-8")
    report = await artifact_store.reconcile()
    assert report.quarantined_files >= 2
    orphans = list((artifact_store.root / ".pse/orphans").iterdir())
    assert orphans
    assert (nested_dir / "bad-name.txt").exists() is False


def test_fsync_directory_branches(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: list[str] = []

    class FakeOs:
        name = "posix"
        O_RDONLY = 0

        @staticmethod
        def open(path: object, flags: int) -> int:
            calls.append("open")
            return 7

        @staticmethod
        def fsync(descriptor: int) -> None:
            calls.append(f"fsync:{descriptor}")

        @staticmethod
        def close(descriptor: int) -> None:
            calls.append(f"close:{descriptor}")

    monkeypatch.setattr(artifacts_module, "os", FakeOs)
    artifacts_module._fsync_directory(tmp_path)
    assert calls == ["open", "fsync:7", "close:7"]

    calls.clear()

    class FailingOs(FakeOs):
        @staticmethod
        def open(path: object, flags: int) -> int:
            raise OSError("cannot open directory")

    monkeypatch.setattr(artifacts_module, "os", FailingOs)
    artifacts_module._fsync_directory(tmp_path)
    assert calls == []


def test_reconcile_history_filename_parser() -> None:
    version = uuid4()
    assert _version_id_from_filename(f"v000001-{version}.md") == version
    assert _version_id_from_filename("other.md") is None
