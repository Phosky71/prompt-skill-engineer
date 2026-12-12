"""Versioned, file-backed artifact store.

Files are the canonical content. SQLite only stores metadata and references.
Each write uses this order:

1. write snapshot and canonical current files to a private temp directory;
2. write a recovery journal;
3. publish the immutable snapshot atomically;
4. commit version metadata and ``current_version`` in one SQLite transaction;
5. publish the current file atomically;
6. remove the journal.

If the process stops before step 4, reconciliation removes the unpublished
snapshot. If it stops between steps 4 and 5, reconciliation completes the
current-file publication from the journal. The old current file is never
destroyed before the database commit succeeds.
"""

from __future__ import annotations

import asyncio
import difflib
import hashlib
import json
import logging
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from pse.application.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, Page
from pse.application.paths import ArtifactPathResolver
from pse.application.ports import Repositories, TransactionManager
from pse.domain.errors import (
    ArtifactConflictError,
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    ArtifactPathError,
)
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    ArtifactVersion,
    Provenance,
    utc_now,
)

logger = logging.getLogger(__name__)

_HISTORY_ROOT = ".pse/history"
_TMP_ROOT = ".pse/tmp"
_PENDING_ROOT = ".pse/pending"
_ORPHANS_ROOT = ".pse/orphans"


@dataclass(frozen=True, slots=True)
class StoredVersion:
    """Verified content plus the metadata that describes it."""

    artifact: Artifact
    version: ArtifactVersion
    content: str


@dataclass(frozen=True, slots=True)
class ReconcileReport:
    """What the startup recovery pass changed."""

    completed_pending: int
    removed_pending: int
    quarantined_files: int
    cleaned_temp_files: int


@dataclass(frozen=True, slots=True)
class _JournalEntry:
    version_id: UUID
    artifact_id: UUID
    snapshot_relative: str
    current_relative: str
    snapshot_temp_relative: str
    current_temp_relative: str
    content_hash: str
    size_bytes: int

    def to_json(self) -> dict[str, object]:
        return {
            "version_id": str(self.version_id),
            "artifact_id": str(self.artifact_id),
            "snapshot_relative": self.snapshot_relative,
            "current_relative": self.current_relative,
            "snapshot_temp_relative": self.snapshot_temp_relative,
            "current_temp_relative": self.current_temp_relative,
            "content_hash": self.content_hash,
            "size_bytes": self.size_bytes,
        }

    @classmethod
    def from_json(cls, payload: object) -> _JournalEntry:
        if not isinstance(payload, dict):
            raise ValueError("journal is not an object")
        return cls(
            version_id=UUID(str(payload["version_id"])),
            artifact_id=UUID(str(payload["artifact_id"])),
            snapshot_relative=str(payload["snapshot_relative"]),
            current_relative=str(payload["current_relative"]),
            snapshot_temp_relative=str(payload["snapshot_temp_relative"]),
            current_temp_relative=str(payload["current_temp_relative"]),
            content_hash=str(payload["content_hash"]),
            size_bytes=int(payload["size_bytes"]),
        )


class ArtifactStore:
    """Create, version, verify, diff and revert normal text artifacts."""

    def __init__(
        self,
        repositories: Repositories,
        transactions: TransactionManager,
        artifacts_root: Path,
    ) -> None:
        self._repos = repositories
        self._transactions = transactions
        self._paths = ArtifactPathResolver(artifacts_root)
        self._history_root = self._paths.root / _HISTORY_ROOT
        self._tmp_root = self._paths.root / _TMP_ROOT
        self._pending_root = self._paths.root / _PENDING_ROOT
        self._orphans_root = self._paths.root / _ORPHANS_ROOT
        for directory in (
            self._history_root,
            self._tmp_root,
            self._pending_root,
            self._orphans_root,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        self._write_lock = asyncio.Lock()

    @property
    def root(self) -> Path:
        return self._paths.root

    async def list_artifacts(
        self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> Page[Artifact]:
        return await self._repos.artifacts.list(limit=limit, offset=offset)

    async def list_versions(
        self,
        artifact_id: UUID,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> Page[ArtifactVersion]:
        if await self._repos.artifacts.get(artifact_id) is None:
            raise ArtifactNotFoundError(f"Artifact does not exist: {artifact_id}")
        return await self._repos.artifact_versions.list_for_artifact(
            artifact_id, limit=limit, offset=offset
        )

    async def create_artifact(
        self,
        *,
        project_id: UUID,
        kind: ArtifactKind,
        title: str,
        relative_path: str,
        content: str,
        session_id: UUID | None = None,
        author: str = "user",
        origin: Provenance = Provenance.USER,
        note: str = "",
    ) -> StoredVersion:
        """Create an artifact and its first immutable version."""
        now = utc_now()
        artifact = Artifact(
            project_id=project_id,
            session_id=session_id,
            kind=kind,
            title=title,
            relative_path=relative_path,
            current_version=1,
            created_at=now,
            updated_at=now,
        )
        version = self._build_version(
            artifact=artifact,
            version_number=1,
            content=content,
            author=author,
            origin=origin,
            note=note,
            created_at=now,
        )
        async with self._write_lock:
            target = self._paths.resolve_user_path(artifact.relative_path)
            if target.exists():
                raise ArtifactConflictError(
                    f"A file already exists at artifact path {artifact.relative_path}"
                )
            await self._write_and_commit(
                artifact=artifact,
                version=version,
                content=content,
                create=True,
            )
        return StoredVersion(artifact=artifact, version=version, content=content)

    async def save_version(
        self,
        artifact_id: UUID,
        content: str,
        *,
        author: str = "user",
        origin: Provenance = Provenance.USER,
        note: str = "",
    ) -> ArtifactVersion:
        """Append a new version and update the current canonical file."""
        async with self._write_lock:
            return await self._save_version_locked(
                artifact_id,
                content,
                author=author,
                origin=origin,
                note=note,
            )

    async def revert_version(
        self,
        artifact_id: UUID,
        version_number: int,
        *,
        author: str = "user",
        note: str = "",
    ) -> ArtifactVersion:
        """Restore an earlier content by appending a new version."""
        async with self._write_lock:
            source = await self.read_version(artifact_id, version_number)
            reason = f"Reverted from version {version_number}"
            if note:
                reason = f"{reason}: {note}"
            return await self._save_version_locked(
                artifact_id,
                source.content,
                author=author,
                origin=Provenance.USER,
                note=reason,
            )

    async def adopt_external_changes(
        self,
        artifact_id: UUID,
        *,
        author: str = "user",
        note: str = "Adopted external edit",
    ) -> StoredVersion:
        """Record an explicit external edit as a new immutable version.

        The caller decides to adopt the edit. This method proves the file exists
        and differs from the current version, then publishes it through the same
        journaled path as any other version. Previous versions remain intact.
        """
        async with self._write_lock:
            artifact = await self._repos.artifacts.get(artifact_id)
            if artifact is None:
                raise ArtifactNotFoundError(f"Artifact does not exist: {artifact_id}")
            if artifact.current_version < 1:
                raise ArtifactNotFoundError(f"Artifact has no versions: {artifact_id}")
            current = await self._repos.artifact_versions.get_by_number(
                artifact_id, artifact.current_version
            )
            if current is None:
                raise ArtifactIntegrityError(
                    f"Artifact {artifact_id} points to missing version {artifact.current_version}"
                )
            path = self._paths.resolve_user_path(artifact.relative_path)
            try:
                data = path.read_bytes()
            except OSError as exc:
                raise ArtifactNotFoundError(
                    f"Artifact file is not readable: {artifact.relative_path}"
                ) from exc
            try:
                content = data.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ArtifactIntegrityError("External artifact file is not UTF-8 text") from exc
            digest = _content_hash(content)
            if digest == current.content_hash and len(data) == current.size_bytes:
                raise ArtifactConflictError("The artifact has no external changes")
            now = utc_now()
            version = self._build_version(
                artifact=artifact,
                version_number=artifact.current_version + 1,
                content=content,
                author=author,
                origin=Provenance.USER,
                note=note,
                created_at=now,
            )
            updated_artifact = artifact.model_copy(
                update={"current_version": version.version_number, "updated_at": now}
            )
            await self._write_and_commit(
                artifact=updated_artifact,
                version=version,
                content=content,
                create=False,
            )
            return StoredVersion(
                artifact=updated_artifact,
                version=version,
                content=content,
            )

    async def read_version(self, artifact_id: UUID, version_number: int) -> StoredVersion:
        artifact = await self._repos.artifacts.get(artifact_id)
        if artifact is None:
            raise ArtifactNotFoundError(f"Artifact does not exist: {artifact_id}")
        version = await self._repos.artifact_versions.get_by_number(artifact_id, version_number)
        if version is None:
            raise ArtifactNotFoundError(
                f"Version {version_number} does not exist for artifact {artifact_id}"
            )
        content = await self._read_snapshot(version)
        return StoredVersion(artifact=artifact, version=version, content=content)

    async def get_current(self, artifact_id: UUID) -> StoredVersion:
        artifact = await self._repos.artifacts.get(artifact_id)
        if artifact is None:
            raise ArtifactNotFoundError(f"Artifact does not exist: {artifact_id}")
        if artifact.current_version < 1:
            raise ArtifactNotFoundError(f"Artifact has no versions: {artifact_id}")
        version = await self._repos.artifact_versions.get_by_number(
            artifact_id, artifact.current_version
        )
        if version is None:
            raise ArtifactIntegrityError(
                f"Artifact {artifact_id} points to missing version {artifact.current_version}"
            )
        content = await self._read_snapshot(version)
        await self._verify_current_file(artifact, version)
        return StoredVersion(artifact=artifact, version=version, content=content)

    async def verify_artifact(self, artifact_id: UUID) -> int:
        """Verify every snapshot and the current canonical file; return count."""
        artifact = await self._repos.artifacts.get(artifact_id)
        if artifact is None:
            raise ArtifactNotFoundError(f"Artifact does not exist: {artifact_id}")
        offset = 0
        verified = 0
        while True:
            page = await self._repos.artifact_versions.list_for_artifact(
                artifact_id, limit=MAX_PAGE_SIZE, offset=offset
            )
            for version in page.items:
                await self._read_snapshot(version)
                verified += 1
            if not page.has_more:
                break
            offset = page.next_offset
        if artifact.current_version >= 1:
            current = await self._repos.artifact_versions.get_by_number(
                artifact_id, artifact.current_version
            )
            if current is None:
                raise ArtifactIntegrityError(
                    f"Artifact {artifact_id} points to missing version {artifact.current_version}"
                )
            await self._verify_current_file(artifact, current)
        return verified

    async def diff_versions(
        self,
        artifact_id: UUID,
        from_version: int,
        to_version: int,
    ) -> str:
        """Return a read-only unified diff between two verified versions."""
        before = await self.read_version(artifact_id, from_version)
        after = await self.read_version(artifact_id, to_version)
        diff = difflib.unified_diff(
            before.content.splitlines(keepends=True),
            after.content.splitlines(keepends=True),
            fromfile=f"version {from_version}",
            tofile=f"version {to_version}",
        )
        return "".join(diff)

    async def reconcile(self) -> ReconcileReport:
        """Complete or roll back interrupted writes before the UI starts."""
        async with self._write_lock:
            completed = 0
            removed = 0
            quarantined = 0
            for journal_path in sorted(self._pending_root.glob("*.json")):
                try:
                    payload = json.loads(journal_path.read_text(encoding="utf-8"))
                    entry = _JournalEntry.from_json(payload)
                except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
                    self._quarantine(journal_path)
                    quarantined += 1
                    continue
                version = await self._repos.artifact_versions.get(entry.version_id)
                if version is not None:
                    self._complete_current_publication(entry)
                    journal_path.unlink(missing_ok=True)
                    completed += 1
                else:
                    self._remove_if_matches(
                        entry.snapshot_relative, entry.content_hash, internal=True
                    )
                    self._remove_relative(entry.snapshot_temp_relative, internal=True)
                    self._remove_relative(entry.current_temp_relative, internal=True)
                    journal_path.unlink(missing_ok=True)
                    removed += 1

            for history_file in sorted(self._history_root.glob("*/*")):
                if not history_file.is_file():
                    continue
                version_id = _version_id_from_filename(history_file.name)
                if version_id is None:
                    self._quarantine(history_file)
                    quarantined += 1
                    continue
                if await self._repos.artifact_versions.get(version_id) is None:
                    self._quarantine(history_file)
                    quarantined += 1
            cleaned = self._clean_temp_files()
            return ReconcileReport(
                completed_pending=completed,
                removed_pending=removed,
                quarantined_files=quarantined,
                cleaned_temp_files=cleaned,
            )

    async def _save_version_locked(
        self,
        artifact_id: UUID,
        content: str,
        *,
        author: str,
        origin: Provenance,
        note: str,
    ) -> ArtifactVersion:
        artifact = await self._repos.artifacts.get(artifact_id)
        if artifact is None:
            raise ArtifactNotFoundError(f"Artifact does not exist: {artifact_id}")
        if artifact.current_version >= 1:
            current = await self._repos.artifact_versions.get_by_number(
                artifact_id, artifact.current_version
            )
            if current is None:
                raise ArtifactIntegrityError(
                    f"Artifact {artifact_id} points to missing version {artifact.current_version}"
                )
            await self._read_snapshot(current)
            await self._verify_current_file(artifact, current)
            next_number = artifact.current_version + 1
        else:
            target = self._paths.resolve_user_path(artifact.relative_path)
            if target.exists():
                raise ArtifactConflictError(
                    f"A file exists without a registered version: {artifact.relative_path}"
                )
            next_number = 1
        now = utc_now()
        version = self._build_version(
            artifact=artifact,
            version_number=next_number,
            content=content,
            author=author,
            origin=origin,
            note=note,
            created_at=now,
        )
        updated_artifact = artifact.model_copy(
            update={"current_version": next_number, "updated_at": now}
        )
        await self._write_and_commit(
            artifact=updated_artifact,
            version=version,
            content=content,
            create=False,
        )
        return version

    def _build_version(
        self,
        *,
        artifact: Artifact,
        version_number: int,
        content: str,
        author: str,
        origin: Provenance,
        note: str,
        created_at: datetime,
    ) -> ArtifactVersion:
        digest = _content_hash(content)
        version_id = uuid4()
        suffix = Path(artifact.relative_path).suffix
        snapshot_relative = (
            f"{_HISTORY_ROOT}/{artifact.id}/v{version_number:06d}-{version_id}{suffix}"
        )
        return ArtifactVersion(
            id=version_id,
            artifact_id=artifact.id,
            version_number=version_number,
            relative_path=snapshot_relative,
            content_hash=digest,
            size_bytes=len(content.encode("utf-8")),
            author=author,
            origin=origin,
            note=note,
            created_at=created_at,
        )

    async def _write_and_commit(
        self,
        *,
        artifact: Artifact,
        version: ArtifactVersion,
        content: str,
        create: bool,
    ) -> None:
        data = content.encode("utf-8")
        if _content_hash(content) != version.content_hash:
            raise ArtifactIntegrityError("Version hash changed before persistence")
        snapshot_path = self._paths.resolve_internal_path(version.relative_path)
        current_path = self._paths.resolve_user_path(artifact.relative_path)
        snapshot_temp: Path | None = None
        current_temp: Path | None = None
        journal_path: Path | None = None
        snapshot_published = False
        committed = False
        try:
            snapshot_temp = self._write_temp(data)
            current_temp = self._write_temp(data)
            entry = _JournalEntry(
                version_id=version.id,
                artifact_id=artifact.id,
                snapshot_relative=version.relative_path,
                current_relative=artifact.relative_path,
                snapshot_temp_relative=self._relative(snapshot_temp),
                current_temp_relative=self._relative(current_temp),
                content_hash=version.content_hash,
                size_bytes=version.size_bytes,
            )
            journal_path = self._write_journal(entry)
            self._publish(snapshot_temp, snapshot_path)
            snapshot_published = True
            if create:
                await self._commit_create(artifact, version)
            else:
                await self._commit_update(artifact, version)
            committed = True
            self._publish(current_temp, current_path)
            current_temp = None
            try:
                journal_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Could not remove completed artifact journal: %s", journal_path)
            logger.info(
                "Artifact version stored artifact_id=%s version=%s",
                artifact.id,
                version.version_number,
            )
        except BaseException:
            if not committed:
                if snapshot_published:
                    snapshot_path.unlink(missing_ok=True)
                self._remove_temp(snapshot_temp)
                self._remove_temp(current_temp)
                if journal_path is not None:
                    journal_path.unlink(missing_ok=True)
            else:
                logger.error(
                    "Artifact committed but current file publication failed; "
                    "journal retained for reconciliation: %s",
                    journal_path,
                )
            raise

    async def _commit_create(self, artifact: Artifact, version: ArtifactVersion) -> None:
        async with self._transactions.transaction():
            await self._repos.artifacts.add(artifact)
            await self._repos.artifact_versions.add(version)

    async def _commit_update(self, artifact: Artifact, version: ArtifactVersion) -> None:
        async with self._transactions.transaction():
            updated = await self._repos.artifacts.update(artifact)
            if not updated:
                raise ArtifactNotFoundError(f"Artifact disappeared: {artifact.id}")
            await self._repos.artifact_versions.add(version)

    async def _read_snapshot(self, version: ArtifactVersion) -> str:
        try:
            path = self._paths.resolve_internal_path(version.relative_path)
        except ArtifactPathError as exc:
            raise ArtifactIntegrityError(
                f"Stored version path is invalid for version {version.version_number}"
            ) from exc
        data = self._read_bytes(path, f"snapshot of version {version.version_number}")
        self._verify_bytes(
            data,
            version.content_hash,
            version.size_bytes,
            f"snapshot of version {version.version_number}",
        )
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ArtifactIntegrityError(
                f"Snapshot of version {version.version_number} is not UTF-8 text"
            ) from exc

    async def _verify_current_file(self, artifact: Artifact, version: ArtifactVersion) -> None:
        try:
            path = self._paths.resolve_user_path(artifact.relative_path)
        except ArtifactPathError as exc:
            raise ArtifactIntegrityError("Stored artifact path is invalid") from exc
        data = self._read_bytes(path, "current artifact file")
        self._verify_bytes(
            data,
            version.content_hash,
            version.size_bytes,
            "current artifact file",
        )

    def _read_bytes(self, path: Path, description: str) -> bytes:
        try:
            if not path.is_file():
                raise FileNotFoundError(path)
            return path.read_bytes()
        except OSError as exc:
            raise ArtifactIntegrityError(
                f"Artifact file is missing or unreadable ({description})"
            ) from exc

    def _verify_bytes(
        self,
        data: bytes,
        expected_hash: str,
        expected_size: int,
        description: str,
    ) -> None:
        if len(data) != expected_size or _hash_bytes(data) != expected_hash:
            raise ArtifactIntegrityError(
                f"Artifact content does not match metadata ({description})"
            )

    def _write_temp(self, data: bytes) -> Path:
        file_descriptor, name = tempfile.mkstemp(prefix="pse-", suffix=".tmp", dir=self._tmp_root)
        path = Path(name)
        try:
            with os.fdopen(file_descriptor, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return path

    def _write_journal(self, entry: _JournalEntry) -> Path:
        journal_path = self._pending_root / f"{entry.version_id}.json"
        data = json.dumps(entry.to_json(), ensure_ascii=False, indent=2).encode("utf-8")
        temp = self._write_temp(data)
        try:
            self._publish(temp, journal_path)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
        return journal_path

    def _publish(self, temp_path: Path, target_path: Path) -> None:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        os.replace(temp_path, target_path)
        _fsync_directory(target_path.parent)

    def _complete_current_publication(self, entry: _JournalEntry) -> None:
        snapshot_path = self._paths.resolve_internal_path(entry.snapshot_relative)
        if not snapshot_path.is_file():
            temp_snapshot = self._resolve_temp(entry.snapshot_temp_relative)
            if temp_snapshot is not None and temp_snapshot.is_file():
                self._publish(temp_snapshot, snapshot_path)
        self._verify_bytes(
            self._read_bytes(snapshot_path, "version snapshot"),
            entry.content_hash,
            entry.size_bytes,
            "version snapshot",
        )
        current_path = self._paths.resolve_user_path(entry.current_relative)
        current_temp = self._resolve_temp(entry.current_temp_relative)
        if current_temp is not None and current_temp.is_file():
            self._publish(current_temp, current_path)
        self._remove_relative(entry.snapshot_temp_relative, internal=True)
        self._remove_relative(entry.current_temp_relative, internal=True)
        self._verify_bytes(
            self._read_bytes(current_path, "current artifact file"),
            entry.content_hash,
            entry.size_bytes,
            "current artifact file",
        )

    def _resolve_temp(self, relative_path: str) -> Path | None:
        try:
            path = self._paths.resolve_internal_path(relative_path)
        except ArtifactPathError:
            return None
        if self._tmp_root not in path.parents:
            return None
        return path

    def _remove_temp(self, temp: Path | None) -> None:
        if temp is not None:
            temp.unlink(missing_ok=True)

    def _remove_relative(self, relative_path: str, *, internal: bool) -> None:
        try:
            path = (
                self._paths.resolve_internal_path(relative_path)
                if internal
                else self._paths.resolve_user_path(relative_path)
            )
            path.unlink(missing_ok=True)
        except (ArtifactPathError, OSError):
            logger.warning("Could not clean file referenced by journal: %s", relative_path)

    def _remove_if_matches(self, relative_path: str, expected_hash: str, *, internal: bool) -> None:
        try:
            path = (
                self._paths.resolve_internal_path(relative_path)
                if internal
                else self._paths.resolve_user_path(relative_path)
            )
            if not path.is_file():
                return
            if _hash_bytes(path.read_bytes()) == expected_hash:
                path.unlink(missing_ok=True)
        except (ArtifactPathError, OSError):
            logger.warning("Could not inspect file referenced by journal: %s", relative_path)

    def _clean_temp_files(self) -> int:
        removed = 0
        for path in self._tmp_root.iterdir():
            if path.is_file():
                path.unlink(missing_ok=True)
                removed += 1
        return removed

    def _quarantine(self, path: Path) -> Path:
        destination = self._orphans_root / f"{uuid4()}-{path.name}"
        path.parent.mkdir(parents=True, exist_ok=True)
        self._orphans_root.mkdir(parents=True, exist_ok=True)
        os.replace(path, destination)
        logger.warning("Quarantined unregistered artifact file: %s", destination.name)
        return destination

    def _relative(self, path: Path) -> str:
        return path.relative_to(self._paths.root).as_posix()


def _hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _content_hash(content: str) -> str:
    return _hash_bytes(content.encode("utf-8"))


def _version_id_from_filename(filename: str) -> UUID | None:
    match = re.match(r"^v\d{6}-([0-9a-fA-F-]{36})", filename)
    if match is None:
        return None
    try:
        return UUID(match.group(1))
    except ValueError:
        return None


def _fsync_directory(path: Path) -> None:
    if os.name == "nt":
        return
    try:
        descriptor = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
