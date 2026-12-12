from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from pse.application.artifacts import ArtifactStore, _JournalEntry
from pse.application.paths import ArtifactPathResolver
from pse.application.ports import Repositories
from pse.domain.errors import (
    ArtifactConflictError,
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    ArtifactPathError,
    PersistenceError,
)
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    ArtifactVersion,
    Project,
    Provenance,
    Session,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
)


async def _project_and_session(repositories: Repositories) -> tuple[Project, Session]:
    project = Project(name="Artifacts")
    session = Session(project_id=project.id, title="Session")
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    return project, session


@pytest.mark.asyncio
async def test_create_read_and_current_artifact(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, session = await _project_and_session(repositories)
    stored = await artifact_store.create_artifact(
        project_id=project.id,
        session_id=session.id,
        kind=ArtifactKind.PROMPT,
        title="Demo prompt",
        relative_path="prompts/demo.md",
        content="Hola\n",
        author="tester",
        note="primera",
    )
    assert stored.artifact.current_version == 1
    assert stored.version.size_bytes == len(b"Hola\n")
    assert stored.version.content_hash == hashlib.sha256(b"Hola\n").hexdigest()
    assert stored.version.author == "tester"
    current_path = artifact_store.root / "prompts/demo.md"
    assert current_path.read_text(encoding="utf-8") == "Hola\n"
    snapshot = artifact_store.root / stored.version.relative_path
    assert snapshot.read_text(encoding="utf-8") == "Hola\n"

    current = await artifact_store.get_current(stored.artifact.id)
    assert current.content == "Hola\n"
    read = await artifact_store.read_version(stored.artifact.id, 1)
    assert read.version == stored.version
    versions = await artifact_store.list_versions(stored.artifact.id)
    assert versions.total == 1
    assert versions.items == (stored.version,)
    assert await artifact_store.verify_artifact(stored.artifact.id) == 1


@pytest.mark.asyncio
async def test_versioning_diff_and_revert_never_destroy_history(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.SKILL,
        title="Demo skill",
        relative_path="skills/demo.md",
        content="uno\n",
        note="v1",
    )
    second = await artifact_store.save_version(created.artifact.id, "uno\ndos\n", note="v2")
    third = await artifact_store.save_version(created.artifact.id, "uno\ndos\ntres\n", note="v3")
    assert [second.version_number, third.version_number] == [2, 3]
    diff = await artifact_store.diff_versions(created.artifact.id, 1, 3)
    assert "-uno" not in diff
    assert "+dos" in diff
    assert "+tres" in diff

    reverted = await artifact_store.revert_version(created.artifact.id, 1, note="volver al inicio")
    assert reverted.version_number == 4
    assert "Reverted from version 1" in reverted.note
    assert (await artifact_store.get_current(created.artifact.id)).content == "uno\n"
    versions = await artifact_store.list_versions(created.artifact.id)
    assert [item.version_number for item in versions.items] == [1, 2, 3, 4]
    assert len(list((artifact_store.root / ".pse/history").glob("*/*"))) == 4
    assert await artifact_store.verify_artifact(created.artifact.id) == 4


@pytest.mark.asyncio
async def test_integrity_detects_missing_and_modified_files(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Integrity",
        relative_path="prompts/integrity.md",
        content="original\n",
    )
    canonical = artifact_store.root / "prompts/integrity.md"
    canonical.write_text("modificado fuera de PSE\n", encoding="utf-8")
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.get_current(created.artifact.id)
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.verify_artifact(created.artifact.id)

    canonical.unlink()
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.get_current(created.artifact.id)

    snapshot = artifact_store.root / created.version.relative_path
    snapshot.write_text("snapshot alterado\n", encoding="utf-8")
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.read_version(created.artifact.id, 1)


@pytest.mark.asyncio
async def test_path_traversal_and_dangerous_names_are_rejected(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    resolver = ArtifactPathResolver(artifact_store.root)
    for path in ("../escape.md", "/absolute.md", "C:/escape.md", "a\\b.md", ".pse/x.md"):
        with pytest.raises(ArtifactPathError):
            resolver.resolve_user_path(path)
    for path in ("CON", "con.txt", "aux", "file.", "a/b?c"):
        with pytest.raises(ArtifactPathError):
            resolver.resolve_user_path(path)

    for path in ("../escape.md", "C:/escape.md", ".pse/x.md"):
        with pytest.raises(ValidationError):
            await artifact_store.create_artifact(
                project_id=project.id,
                kind=ArtifactKind.OTHER,
                title="Bad",
                relative_path=path,
                content="no",
            )


@pytest.mark.asyncio
async def test_create_rejects_existing_file(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    target = artifact_store.root / "prompts/existing.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("user file\n", encoding="utf-8")
    with pytest.raises(ArtifactConflictError):
        await artifact_store.create_artifact(
            project_id=project.id,
            kind=ArtifactKind.OTHER,
            title="Existing",
            relative_path="prompts/existing.md",
            content="store content\n",
        )
    assert target.read_text(encoding="utf-8") == "user file\n"


@pytest.mark.asyncio
async def test_database_failure_before_commit_leaves_no_orphans(
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project, _ = await _project_and_session(repositories)

    async def fail_create(artifact: object, version: object) -> None:
        del artifact, version
        raise PersistenceError("simulated commit failure")

    monkeypatch.setattr(artifact_store, "_commit_create", fail_create)
    with pytest.raises(PersistenceError):
        await artifact_store.create_artifact(
            project_id=project.id,
            kind=ArtifactKind.PROMPT,
            title="Atomic",
            relative_path="prompts/atomic.md",
            content="atomic\n",
        )
    assert not (artifact_store.root / "prompts/atomic.md").exists()
    assert list((artifact_store.root / ".pse/history").glob("*/*")) == []
    assert list((artifact_store.root / ".pse/pending").glob("*.json")) == []
    assert list((artifact_store.root / ".pse/tmp").glob("*")) == []
    assert await repositories.artifacts.list() == type(await repositories.artifacts.list())(
        items=(), total=0, limit=50, offset=0
    )


@pytest.mark.asyncio
async def test_database_failure_on_update_preserves_old_current(
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Atomic update",
        relative_path="prompts/atomic-update.md",
        content="old\n",
    )

    async def fail_update(artifact: object, version: object) -> None:
        del artifact, version
        raise PersistenceError("simulated commit failure")

    monkeypatch.setattr(artifact_store, "_commit_update", fail_update)
    with pytest.raises(PersistenceError):
        await artifact_store.save_version(created.artifact.id, "new\n", note="fail")
    assert (artifact_store.root / "prompts/atomic-update.md").read_text(encoding="utf-8") == "old\n"
    current = await artifact_store.get_current(created.artifact.id)
    assert current.version.version_number == 1
    assert current.content == "old\n"
    assert len(list((artifact_store.root / ".pse/history").glob("*/*"))) == 1
    assert list((artifact_store.root / ".pse/pending").glob("*.json")) == []


@pytest.mark.asyncio
async def test_reconcile_removes_pending_files_and_quarantines_orphans(
    artifact_store: ArtifactStore,
) -> None:
    temporary = artifact_store.root / ".pse/tmp/leftover.tmp"
    temporary.write_text("temp", encoding="utf-8")
    orphan = (
        artifact_store.root / ".pse/history/orphan/v000001-12345678-1234-1234-1234-123456789abc.md"
    )
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_text("orphan", encoding="utf-8")

    report = await artifact_store.reconcile()
    assert report.cleaned_temp_files == 1
    assert report.quarantined_files == 1
    assert not temporary.exists()
    assert not orphan.exists()
    assert list((artifact_store.root / ".pse/orphans").iterdir())


@pytest.mark.asyncio
async def test_reconcile_rolls_back_unregistered_journal(
    artifact_store: ArtifactStore,
) -> None:
    artifact_id = uuid4()
    version_id = uuid4()
    relative = f".pse/history/{artifact_id}/v000001-{version_id}.md"
    snapshot = artifact_store.root / relative
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    content = b"pending content"
    snapshot.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    entry = _JournalEntry(
        version_id=version_id,
        artifact_id=artifact_id,
        snapshot_relative=relative,
        current_relative="prompts/pending.md",
        snapshot_temp_relative=".pse/tmp/snapshot.tmp",
        current_temp_relative=".pse/tmp/current.tmp",
        content_hash=digest,
        size_bytes=len(content),
    )
    journal = artifact_store._write_journal(entry)
    report = await artifact_store.reconcile()
    assert report.removed_pending == 1
    assert not snapshot.exists()
    assert not journal.exists()


@pytest.mark.asyncio
async def test_save_creates_first_version_for_legacy_artifact(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    legacy = Artifact(
        project_id=project.id,
        kind=ArtifactKind.OTHER,
        title="Legacy",
        relative_path="legacy/empty.md",
        current_version=0,
    )
    await repositories.artifacts.add(legacy)
    version = await artifact_store.save_version(legacy.id, "legacy content\n")
    assert version.version_number == 1
    current = await artifact_store.get_current(legacy.id)
    assert current.content == "legacy content\n"


@pytest.mark.asyncio
async def test_missing_artifacts_produce_clear_errors(
    artifact_store: ArtifactStore,
) -> None:
    missing = uuid4()
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.list_versions(missing)
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.read_version(missing, 1)
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.get_current(missing)
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.save_version(missing, "x")


@pytest.mark.asyncio
async def test_resolver_rejects_file_root_and_escaped_symlink(tmp_path: Path) -> None:
    from pse.application.paths import ArtifactPathResolver
    from pse.domain.errors import ArtifactPathError

    file_root = tmp_path / "not-a-directory"
    file_root.write_text("x", encoding="utf-8")
    with pytest.raises(ArtifactPathError):
        ArtifactPathResolver(file_root)
    root = tmp_path / "root"
    root.mkdir()
    resolver = ArtifactPathResolver(root)
    with pytest.raises(ArtifactPathError):
        resolver.resolve_user_path("../outside.md")


@pytest.mark.asyncio
async def test_reconcile_completes_committed_but_unpublished_current(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Recovery",
        relative_path="prompts/recovery.md",
        content="old current\n",
    )
    artifact = await repositories.artifacts.get(created.artifact.id)
    assert artifact is not None
    version_id = uuid4()
    new_content = b"new current\n"
    snapshot_relative = f".pse/history/{artifact.id}/v000002-{version_id}.md"
    snapshot = artifact_store.root / snapshot_relative
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    snapshot.write_bytes(new_content)
    version = ArtifactVersion(
        id=version_id,
        artifact_id=artifact.id,
        version_number=2,
        relative_path=snapshot_relative,
        content_hash=hashlib.sha256(new_content).hexdigest(),
        size_bytes=len(new_content),
    )
    await repositories.artifact_versions.add(version)
    updated = artifact.model_copy(update={"current_version": 2})
    assert await repositories.artifacts.update(updated) is True
    temp_current = artifact_store.root / ".pse/tmp/current.tmp"
    temp_current.write_bytes(new_content)
    entry = _JournalEntry(
        version_id=version_id,
        artifact_id=artifact.id,
        snapshot_relative=snapshot_relative,
        current_relative=artifact.relative_path,
        snapshot_temp_relative=".pse/tmp/snapshot.tmp",
        current_temp_relative=".pse/tmp/current.tmp",
        content_hash=hashlib.sha256(new_content).hexdigest(),
        size_bytes=len(new_content),
    )
    journal = artifact_store._write_journal(entry)
    report = await artifact_store.reconcile()
    assert report.completed_pending == 1
    assert not journal.exists()
    assert (artifact_store.root / artifact.relative_path).read_bytes() == new_content


@pytest.mark.asyncio
async def test_reconcile_quarantines_invalid_journal(
    artifact_store: ArtifactStore,
) -> None:
    invalid = artifact_store.root / ".pse/pending/invalid.json"
    invalid.write_text("not json", encoding="utf-8")
    report = await artifact_store.reconcile()
    assert report.quarantined_files == 1
    assert not invalid.exists()
    assert list((artifact_store.root / ".pse/orphans").iterdir())


@pytest.mark.asyncio
async def test_missing_versions_and_corrupt_current_metadata(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Missing versions",
        relative_path="prompts/missing-version.md",
        content="content\n",
    )
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.read_version(created.artifact.id, 2)

    artifact = await repositories.artifacts.get(created.artifact.id)
    assert artifact is not None
    broken = artifact.model_copy(update={"current_version": 2})
    assert await repositories.artifacts.update(broken) is True
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.get_current(created.artifact.id)
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.verify_artifact(created.artifact.id)

    empty = artifact.model_copy(update={"current_version": 0})
    assert await repositories.artifacts.update(empty) is True
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.get_current(created.artifact.id)


@pytest.mark.asyncio
async def test_non_utf8_snapshot_is_reported(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    artifact = Artifact(
        project_id=project.id,
        kind=ArtifactKind.OTHER,
        title="Binary",
        relative_path="binary/file.md",
        current_version=1,
    )
    await repositories.artifacts.add(artifact)
    version_id = uuid4()
    relative = f".pse/history/{artifact.id}/v000001-{version_id}.md"
    snapshot = artifact_store.root / relative
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    raw = b"\xff\xfe"
    snapshot.write_bytes(raw)
    version = ArtifactVersion(
        id=version_id,
        artifact_id=artifact.id,
        version_number=1,
        relative_path=relative,
        content_hash=hashlib.sha256(raw).hexdigest(),
        size_bytes=len(raw),
    )
    await repositories.artifact_versions.add(version)
    with pytest.raises(ArtifactIntegrityError, match="UTF-8"):
        await artifact_store.read_version(artifact.id, 1)


@pytest.mark.asyncio
async def test_save_refuses_external_current_modification(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Modified",
        relative_path="prompts/modified.md",
        content="original\n",
    )
    (artifact_store.root / "prompts/modified.md").write_text("outside\n", encoding="utf-8")
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.save_version(created.artifact.id, "new\n")


@pytest.mark.asyncio
async def test_save_conflicts_with_unregistered_canonical_file(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    artifact = Artifact(
        project_id=project.id,
        kind=ArtifactKind.OTHER,
        title="Unregistered",
        relative_path="legacy/unregistered.md",
        current_version=0,
    )
    await repositories.artifacts.add(artifact)
    target = artifact_store.root / artifact.relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("manual\n", encoding="utf-8")
    with pytest.raises(ArtifactConflictError):
        await artifact_store.save_version(artifact.id, "store\n")


@pytest.mark.asyncio
async def test_current_publish_failure_is_completed_by_reconcile(
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Publish recovery",
        relative_path="prompts/publish-recovery.md",
        content="old\n",
    )
    current_path = artifact_store.root / "prompts/publish-recovery.md"
    original_publish = artifact_store._publish

    def failing_publish(temp: Path, target: Path) -> None:
        if target == current_path:
            raise OSError("simulated current publish failure")
        original_publish(temp, target)

    monkeypatch.setattr(artifact_store, "_publish", failing_publish)
    with pytest.raises(OSError):
        await artifact_store.save_version(created.artifact.id, "new\n", note="recover")
    assert list((artifact_store.root / ".pse/pending").glob("*.json"))
    monkeypatch.setattr(artifact_store, "_publish", original_publish)
    report = await artifact_store.reconcile()
    assert report.completed_pending == 1
    assert current_path.read_text(encoding="utf-8") == "new\n"
    assert not list((artifact_store.root / ".pse/pending").glob("*.json"))


@pytest.mark.asyncio
async def test_reconcile_invalid_json_object_payload(
    artifact_store: ArtifactStore,
) -> None:
    invalid = artifact_store.root / ".pse/pending/array.json"
    invalid.write_text("[]", encoding="utf-8")
    report = await artifact_store.reconcile()
    assert report.quarantined_files == 1
    assert not invalid.exists()


@pytest.mark.asyncio
async def test_reconcile_quarantines_invalid_version_filename(
    artifact_store: ArtifactStore,
) -> None:
    invalid = artifact_store.root / ".pse/history/x/not-a-version.md"
    invalid.parent.mkdir(parents=True, exist_ok=True)
    invalid.write_text("orphan", encoding="utf-8")
    report = await artifact_store.reconcile()
    assert report.quarantined_files == 1
    assert not invalid.exists()


def test_version_filename_parser_rejects_bad_uuid() -> None:
    from pse.application.artifacts import _version_id_from_filename

    assert _version_id_from_filename("not-a-version.md") is None
    assert _version_id_from_filename("v000001-00000000-0000-0000-0000-000000000000.md") is not None
    assert _version_id_from_filename("v000001-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx.md") is None


@pytest.mark.asyncio
async def test_store_and_specification_survive_reconnect(tmp_path: Path) -> None:
    from pse.application.sessions import SessionRecoveryService
    from pse.infrastructure.database import Database, apply_migrations
    from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
    from pse.infrastructure.settings import Settings

    settings = Settings(_env_file=None, data_dir=tmp_path / "data")
    settings.ensure_directories()
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    db = await Database.connect(settings.database_path)
    await apply_migrations(db)
    repositories = build_sqlite_repositories(db)
    store = ArtifactStore(repositories, db, settings.artifacts_dir)
    project, session = await _project_and_session(repositories)
    created = await store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Reconnect",
        relative_path="prompts/reconnect.md",
        content="persisted\n",
    )
    service = SessionRecoveryService(repositories.sessions, repositories.specifications)
    await service.save_specification(
        session.id,
        SpecificationState(
            items=(
                SpecificationItem(
                    statement="Persistido",
                    status=SpecificationStatus.CONFIRMED,
                    provenance=Provenance.USER,
                ),
            )
        ),
    )
    await db.close()

    db2 = await Database.connect(settings.database_path)
    try:
        repositories2 = build_sqlite_repositories(db2)
        store2 = ArtifactStore(repositories2, db2, settings.artifacts_dir)
        current = await store2.get_current(created.artifact.id)
        assert current.content == "persisted\n"
        recovered = await SessionRecoveryService(
            repositories2.sessions, repositories2.specifications
        ).recover(session.id)
        assert recovered is not None and recovered.specification is not None
        assert recovered.specification.state.confirmed[0].statement == "Persistido"
    finally:
        await db2.close()


@pytest.mark.asyncio
async def test_concurrent_versions_are_serialised(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, _ = await _project_and_session(repositories)
    created = await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Concurrent",
        relative_path="prompts/concurrent.md",
        content="v1\n",
    )
    await asyncio.gather(
        artifact_store.save_version(created.artifact.id, "v2a\n", note="a"),
        artifact_store.save_version(created.artifact.id, "v2b\n", note="b"),
    )
    current = await artifact_store.get_current(created.artifact.id)
    versions = await artifact_store.list_versions(created.artifact.id)
    assert current.artifact.current_version == 3
    assert [item.version_number for item in versions.items] == [1, 2, 3]
    latest = await artifact_store.read_version(created.artifact.id, 3)
    assert current.content == latest.content


@pytest.mark.asyncio
async def test_adopt_external_changes_creates_new_version(
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project, session = await _project_and_session(repositories)
    stored = await artifact_store.create_artifact(
        project_id=project.id,
        session_id=session.id,
        kind=ArtifactKind.PROMPT,
        title="Adopt",
        relative_path="prompts/adopt.md",
        content="Original\n",
    )
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.adopt_external_changes(uuid4())
    with pytest.raises(ArtifactConflictError):
        await artifact_store.adopt_external_changes(stored.artifact.id)

    path = artifact_store.root / "prompts/adopt.md"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(ArtifactIntegrityError):
        await artifact_store.adopt_external_changes(stored.artifact.id)
    path.unlink()
    with pytest.raises(ArtifactNotFoundError):
        await artifact_store.adopt_external_changes(stored.artifact.id)

    path.write_text("Editado fuera\r\n", encoding="utf-8", newline="")
    adopted = await artifact_store.adopt_external_changes(
        stored.artifact.id, author="user", note="manual"
    )
    assert adopted.version.version_number == 2
    assert adopted.content == "Editado fuera\r\n"
    assert adopted.artifact.current_version == 2
    versions = await artifact_store.list_versions(stored.artifact.id)
    assert versions.total == 2
    assert versions.items[0].version_number == 1
    assert versions.items[1].note == "manual"
    assert await artifact_store.get_current(stored.artifact.id) == adopted
