"""Safe documentation import with reports, duplicates and recovery."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.domain.errors import KnowledgeImportError, KnowledgeNotFoundError
from pse.domain.i18n import t
from pse.domain.knowledge import (
    KnowledgeEntry,
    KnowledgeEntryState,
    KnowledgeImportFile,
    KnowledgeImportJob,
    KnowledgeImportReport,
    KnowledgeImportStatus,
    KnowledgeMetadata,
    KnowledgeOrigin,
)
from pse.domain.models import utc_now


def _hash_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


@dataclass(frozen=True, slots=True)
class _ScannedDocument:
    relative: str
    absolute: Path
    content: str
    content_hash: str
    size_bytes: int


def _label_hash(label: str) -> str:
    return _hash_bytes(label.encode("utf-8", errors="replace"))


def _safe_label(relative: str) -> str:
    label = relative.replace("\\", "/").strip()
    if not label or label.startswith("/") or ".." in Path(label).parts:
        raise KnowledgeImportError("Document path is not safe")
    return label[:500]


class KnowledgeImportOperations(KnowledgeServiceBase):
    async def preview_documents(self, project_id: UUID, path: str | Path) -> KnowledgeImportReport:
        await self._project(project_id)
        accepted, skipped, total, warnings = self._scan(Path(path))
        existing = await self._existing_hashes(project_id)
        accepted_report: list[KnowledgeImportFile] = []
        skipped_report = list(skipped)
        duplicate_ids: list[str] = []
        for document in accepted:
            if document.content_hash in existing:
                skipped_report.append(
                    KnowledgeImportFile(
                        label=document.relative,
                        path_hash=_label_hash(document.relative),
                        size_bytes=document.size_bytes,
                        content_hash=document.content_hash,
                        status="skipped",
                        reason="duplicate content hash",
                    )
                )
                duplicate_ids.append(document.relative)
            else:
                accepted_report.append(
                    KnowledgeImportFile(
                        label=document.relative,
                        path_hash=_label_hash(document.relative),
                        size_bytes=document.size_bytes,
                        content_hash=document.content_hash,
                        status="accepted",
                    )
                )
        if duplicate_ids:
            warnings.append(
                t(
                    "extra3.application.knowledge.service_imports.KnowledgeImportOperations.preview_documents.001",
                    p1=len(duplicate_ids),
                )
            )
        return KnowledgeImportReport(
            job_id=uuid4(),
            project_id=project_id,
            accepted=tuple(accepted_report),
            skipped=tuple(skipped_report),
            warnings=tuple(warnings),
            total_bytes=total,
        )

    async def import_documents(self, project_id: UUID, path: str | Path) -> KnowledgeImportReport:
        await self._project(project_id)
        accepted, skipped, total, warnings = self._scan(Path(path))
        existing = await self._existing_hashes(project_id)
        source_root = Path(path).expanduser()
        all_files = [
            KnowledgeImportFile(
                label=document.relative,
                path_hash=_label_hash(document.relative),
                size_bytes=document.size_bytes,
                content_hash=document.content_hash,
                status="accepted",
            )
            for document in accepted
        ] + list(skipped)
        job = KnowledgeImportJob(
            project_id=project_id,
            source_label=source_root.name or "documentos",
            source_hash=_hash_bytes(
                "\n".join(sorted(item.content_hash or "" for item in all_files)).encode()
            ),
            files=tuple(all_files),
        )
        await self._repos.imports.add(job)
        created: list[KnowledgeEntry] = []
        try:
            for document in accepted:
                if document.content_hash in existing:
                    continue
                entry = await self.create_entry(
                    project_id,
                    stable_key=self._stable_key(document.relative, document.content_hash),
                    metadata=KnowledgeMetadata(
                        type_key="documentation",
                        title=Path(document.relative).stem,
                        state=KnowledgeEntryState.INFERRED,
                        origin=KnowledgeOrigin.IMPORTED,
                        source_ref=f"file:{document.absolute}",
                        source_hash=document.content_hash,
                    ),
                    content=document.content,
                    note=f"Imported document: {document.relative}",
                    import_job_id=job.id,
                )
                created.append(entry)
                existing.add(document.content_hash)
        except Exception as error:
            # Any failure after partial creates is compensated by archiving
            # every entry linked to the import job before re-raising.
            await self._archive_created_entries(tuple(entry.id for entry in created))
            failed = job.model_copy(
                update={
                    "status": KnowledgeImportStatus.FAILED,
                    "created_entry_ids": tuple(entry.id for entry in created),
                    "error_message": str(error)[:20_000],
                    "updated_at": utc_now(),
                }
            )
            await self._repos.imports.update(failed)
            raise KnowledgeImportError("The documentation import failed") from error
        accepted_files: list[KnowledgeImportFile] = []
        skipped_files = list(skipped)
        for document in accepted:
            if any(entry.content_hash == document.content_hash for entry in created):
                accepted_files.append(
                    KnowledgeImportFile(
                        label=document.relative,
                        path_hash=_label_hash(document.relative),
                        size_bytes=document.size_bytes,
                        content_hash=document.content_hash,
                        status="imported",
                    )
                )
            else:
                skipped_files.append(
                    KnowledgeImportFile(
                        label=document.relative,
                        path_hash=_label_hash(document.relative),
                        size_bytes=document.size_bytes,
                        content_hash=document.content_hash,
                        status="skipped",
                        reason="duplicate content hash",
                    )
                )
        completed = job.model_copy(
            update={
                "status": KnowledgeImportStatus.COMPLETED,
                "files": tuple((*accepted_files, *skipped_files)),
                "created_entry_ids": tuple(entry.id for entry in created),
                "updated_at": utc_now(),
            }
        )
        await self._repos.imports.update(completed)
        return KnowledgeImportReport(
            job_id=job.id,
            project_id=project_id,
            accepted=tuple(accepted_files),
            skipped=tuple(skipped_files),
            created_entry_ids=tuple(entry.id for entry in created),
            warnings=tuple(warnings),
            total_bytes=total,
        )

    async def reconcile_imports(self) -> int:
        recovered = 0
        for job in await self._repos.imports.list_applying():
            entries = await self._repos.entries.list_all(
                job.project_id,
                include_deleted=True,
                limit=self._config.max_entries_per_project,
            )
            created = tuple(entry.id for entry in entries if entry.import_job_id == job.id)
            await self._archive_created_entries(created or job.created_entry_ids)
            failed = job.model_copy(
                update={
                    "status": KnowledgeImportStatus.FAILED,
                    "created_entry_ids": created or job.created_entry_ids,
                    "error_message": "Interrupted documentation import rolled back.",
                    "updated_at": utc_now(),
                }
            )
            await self._repos.imports.update(failed)
            recovered += 1
        return recovered

    async def import_job(self, job_id: UUID) -> KnowledgeImportJob:
        job = await self._repos.imports.get(job_id)
        if job is None:
            raise KnowledgeNotFoundError("The import job does not exist")
        return job

    def _scan(
        self, root: Path
    ) -> tuple[tuple[_ScannedDocument, ...], tuple[KnowledgeImportFile, ...], int, list[str]]:
        root = root.expanduser()
        if not root.exists() or not root.is_dir():
            raise KnowledgeImportError("The documentation source must be a directory")
        if root.is_symlink():
            raise KnowledgeImportError("The documentation root cannot be a symlink")
        accepted: list[_ScannedDocument] = []
        skipped: list[KnowledgeImportFile] = []
        warnings: list[str] = []
        total_bytes = 0
        scanned = 0
        stack: list[tuple[Path, int]] = [(root, 0)]
        while stack:
            directory, depth = stack.pop()
            if depth > self._config.max_import_depth:
                warnings.append(
                    t(
                        "application.knowledge.service_imports.KnowledgeImportOperations._scan.001",
                        p1=directory.name,
                    )
                )
                continue
            try:
                entries = sorted(os.scandir(directory), key=lambda entry: entry.name)
            except OSError as error:
                warnings.append(
                    t(
                        "extra.application.knowledge.service_imports.KnowledgeImportOperations._scan.001",
                        p1=directory.name,
                        p2=type(error).__name__,
                    )
                )
                continue
            for entry in entries:
                scanned += 1
                if scanned > self._config.max_import_files:
                    warnings.append(
                        t(
                            "application.knowledge.service_imports.KnowledgeImportOperations._scan.002"
                        )
                    )
                    stack.clear()
                    break
                path = Path(entry.path)
                relative = path.relative_to(root).as_posix()
                if entry.is_symlink():
                    skipped.append(self._skip(relative, 0, "symlink"))
                    continue
                if entry.is_dir(follow_symlinks=False):
                    stack.append((path, depth + 1))
                    continue
                if path.suffix.casefold() not in {".md", ".txt"}:
                    skipped.append(
                        self._skip(relative, path.stat().st_size, "unsupported extension")
                    )
                    continue
                try:
                    data = path.read_bytes()
                except OSError as error:
                    skipped.append(self._skip(relative, 0, f"read error: {type(error).__name__}"))
                    continue
                size = len(data)
                if size > self._config.max_import_file_bytes:
                    skipped.append(self._skip(relative, size, "file too large"))
                    continue
                if total_bytes + size > self._config.max_import_total_bytes:
                    skipped.append(self._skip(relative, size, "total size limit"))
                    continue
                if b"\x00" in data:
                    skipped.append(self._skip(relative, size, "binary content"))
                    continue
                try:
                    content = data.decode("utf-8")
                except UnicodeDecodeError:
                    skipped.append(self._skip(relative, size, "invalid UTF-8"))
                    continue
                if not content.strip():
                    skipped.append(self._skip(relative, size, "empty document"))
                    continue
                total_bytes += size
                accepted.append(
                    _ScannedDocument(
                        relative=relative,
                        absolute=path.resolve(),
                        content=content,
                        content_hash=_hash_bytes(data),
                        size_bytes=size,
                    )
                )
        return tuple(accepted), tuple(skipped), total_bytes, warnings

    def _skip(self, relative: str, size: int, reason: str) -> KnowledgeImportFile:
        return KnowledgeImportFile(
            label=_safe_label(relative),
            path_hash=_label_hash(relative),
            size_bytes=size,
            status="skipped",
            reason=reason,
        )

    def _stable_key(self, relative: str, content_hash: str) -> str:
        stem = Path(relative).stem
        prefix = (
            "".join(
                character if character.isalnum() else "-" for character in stem.casefold()
            ).strip("-")
            or "document"
        )
        return f"{prefix[:90]}-{content_hash[:8]}"

    async def _existing_hashes(self, project_id: UUID) -> set[str]:
        entries = await self._repos.entries.list_all(
            project_id, include_deleted=False, limit=self._config.max_entries_per_project
        )
        return {entry.content_hash for entry in entries}


__all__ = ["KnowledgeImportOperations"]
