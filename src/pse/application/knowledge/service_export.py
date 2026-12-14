"""Markdown project knowledge export with manifest and round-trip verification."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from uuid import UUID, uuid4

from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.domain.errors import KnowledgeExportError
from pse.domain.knowledge import KnowledgeEntry, KnowledgeEntryStatus, KnowledgeExportResult


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _frontmatter(entry: KnowledgeEntry) -> str:
    fields = {
        "pse_knowledge_entry": True,
        "id": str(entry.id),
        "project_id": str(entry.project_id),
        "stable_key": entry.stable_key,
        "type": entry.type_key,
        "title": entry.title,
        "state": entry.state.value,
        "status": entry.status.value,
        "freshness": entry.freshness.value,
        "origin": entry.origin.value,
        "version": entry.artifact_version,
        "content_hash": entry.content_hash,
        "tags": list(entry.tags),
        "details": entry.details,
    }
    lines = ["---"]
    for key, value in fields.items():
        lines.append(f"{key}: {json.dumps(value, ensure_ascii=False, sort_keys=True)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


class KnowledgeExportOperations(KnowledgeServiceBase):
    async def export_project(
        self,
        project_id: UUID,
        destination: str | Path,
        *,
        overwrite: bool = False,
        include_archived: bool = True,
    ) -> KnowledgeExportResult:
        await self._project(project_id)
        entries = await self._repos.entries.list_all(
            project_id, include_deleted=False, limit=self._config.max_entries_per_project
        )
        if not include_archived:
            entries = tuple(
                entry for entry in entries if entry.status is KnowledgeEntryStatus.ACTIVE
            )
        target = Path(destination).expanduser()
        if not target.is_absolute():
            target = Path.cwd() / target
        if target.is_symlink():
            raise KnowledgeExportError("The export destination cannot be a symlink")
        if target.exists() and not target.is_dir():
            raise KnowledgeExportError("The export destination must be a directory")
        if target.exists() and not overwrite:
            raise KnowledgeExportError("The export destination already exists")
        if not target.parent.is_dir():
            raise KnowledgeExportError("The export destination parent does not exist")
        temp_root = Path(tempfile.mkdtemp(prefix=".pse-knowledge-", dir=target.parent))
        backup: Path | None = None
        manifest_entries: list[dict[str, object]] = []
        files_written = 0
        try:
            for entry in entries:
                content = await self._content(entry)
                filename = f"{entry.stable_key}-{entry.id.hex[:8]}.md"
                payload = _frontmatter(entry) + content
                (temp_root / filename).write_text(payload, encoding="utf-8")
                manifest_entries.append(
                    {
                        "entry_id": str(entry.id),
                        "stable_key": entry.stable_key,
                        "file": filename,
                        "version": entry.artifact_version,
                        "sha256": _hash(payload),
                    }
                )
                files_written += 1
            index_lines = [
                "# Project knowledge index",
                "",
                f"- Project: {project_id}",
                f"- Entries: {len(manifest_entries)}",
                "",
                "| Stable key | Type | State | Freshness | File |",
                "|---|---|---|---|---|",
            ]
            for item in manifest_entries:
                index_lines.append(
                    f"| {item['stable_key']} | {self._type_for_entry(entries, item['entry_id'])} "
                    f"| {self._state_for_entry(entries, item['entry_id'])} "
                    f"| {self._freshness_for_entry(entries, item['entry_id'])} "
                    f"| [{item['file']}]({item['file']}) |"
                )
            (temp_root / "INDEX.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
            manifest = {
                "format": "pse-knowledge-export",
                "format_version": 1,
                "project_id": str(project_id),
                "entries": manifest_entries,
            }
            manifest_text = json.dumps(
                manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            (temp_root / "knowledge-manifest.json").write_text(manifest_text, encoding="utf-8")
            files_written += 2
            if target.exists():
                backup = target.parent / f".pse-knowledge-backup-{uuid4().hex}"
                target.rename(backup)
            temp_root.rename(target)
        except Exception:
            # Publication is compensated for any failure; the original target is
            # restored and the temporary directory is removed before re-raising.
            if backup is not None and backup.exists() and not target.exists():
                backup.rename(target)
            shutil.rmtree(temp_root, ignore_errors=True)
            raise
        finally:
            if backup is not None and backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
        return KnowledgeExportResult(
            project_id=project_id,
            destination=str(target),
            entries_exported=len(entries),
            files_written=files_written,
            manifest_hash=_hash(manifest_text),
        )

    async def verify_export(
        self, project_id: UUID, destination: str | Path
    ) -> tuple[int, tuple[str, ...]]:
        await self._project(project_id)
        target = Path(destination).expanduser().resolve()
        manifest_path = target / "knowledge-manifest.json"
        if not manifest_path.is_file():
            return 0, ("missing:knowledge-manifest.json",)
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0, ("invalid:knowledge-manifest.json",)
        if manifest.get("project_id") != str(project_id):
            return 0, ("project:mismatch",)
        mismatches: list[str] = []
        checked = 1
        entries = await self._repos.entries.list_all(
            project_id, include_deleted=False, limit=self._config.max_entries_per_project
        )
        expected = {str(entry.id) for entry in entries}
        for item in manifest.get("entries", []):
            entry_id = str(item.get("entry_id", ""))
            filename = str(item.get("file", ""))
            if entry_id not in expected:
                mismatches.append(f"entry:{entry_id}")
                continue
            path = target / filename
            if not path.is_file():
                mismatches.append(f"missing:{filename}")
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                mismatches.append(f"unreadable:{filename}")
                continue
            checked += 1
            if _hash(content) != item.get("sha256"):
                mismatches.append(f"hash:{filename}")
        if not (target / "INDEX.md").is_file():
            mismatches.append("missing:INDEX.md")
        else:
            checked += 1
        return checked, tuple(mismatches)

    @staticmethod
    def _entry_by_id(
        entries: tuple[KnowledgeEntry, ...], entry_id: object
    ) -> KnowledgeEntry | None:
        return next((entry for entry in entries if str(entry.id) == str(entry_id)), None)

    def _type_for_entry(self, entries: tuple[KnowledgeEntry, ...], entry_id: object) -> str:
        entry = self._entry_by_id(entries, entry_id)
        return entry.type_key if entry is not None else ""

    def _state_for_entry(self, entries: tuple[KnowledgeEntry, ...], entry_id: object) -> str:
        entry = self._entry_by_id(entries, entry_id)
        return entry.state.value if entry is not None else ""

    def _freshness_for_entry(self, entries: tuple[KnowledgeEntry, ...], entry_id: object) -> str:
        entry = self._entry_by_id(entries, entry_id)
        return entry.freshness.value if entry is not None else ""


__all__ = ["KnowledgeExportOperations"]
