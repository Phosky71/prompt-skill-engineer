"""Knowledge entry creation, immutable versions, links and freshness."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from uuid import UUID, uuid4

from pse.application.knowledge.ports import KnowledgeEntryFilters
from pse.application.knowledge.security import contains_secret, redact_knowledge
from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.application.pagination import Page
from pse.domain.errors import (
    KnowledgeError,
    KnowledgeNotFoundError,
    KnowledgeValidationError,
    PSEError,
)
from pse.domain.i18n import t
from pse.domain.knowledge import (
    KnowledgeEntry,
    KnowledgeEntryState,
    KnowledgeEntryStatus,
    KnowledgeEntryVersion,
    KnowledgeFreshness,
    KnowledgeLink,
    KnowledgeLinkKind,
    KnowledgeMetadata,
    KnowledgeRelation,
    KnowledgeRelationKind,
    mark_possibly_obsolete,
    transition_knowledge_state,
)
from pse.domain.models import (
    ArtifactKind,
    ContentHash,
    Provenance,
    utc_now,
)

_SLUG = re.compile(r"[^a-z0-9]+")


def stable_key_for(title: str) -> str:
    value = _SLUG.sub("-", title.casefold()).strip("-")
    return (value or "entry")[:120]


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class KnowledgeEntryOperations(KnowledgeServiceBase):
    async def create_entry(
        self,
        project_id: UUID,
        *,
        stable_key: str,
        metadata: KnowledgeMetadata,
        content: str,
        note: str = "",
        confirm_state: bool = False,
        import_job_id: UUID | None = None,
    ) -> KnowledgeEntry:
        await self._project(project_id)
        profile = await self.profile(project_id)
        if profile.status.value != "active":
            raise KnowledgeValidationError("The project is archived or deleted")
        if not content.strip():
            raise KnowledgeValidationError("Knowledge content must not be empty")
        if len(content) > self._config.max_entry_content_chars:
            raise KnowledgeValidationError("Knowledge content exceeds the configured limit")
        await self._validate_type(metadata.type_key)
        if metadata.state is KnowledgeEntryState.CONFIRMED and not confirm_state:
            raise KnowledgeValidationError("Confirming knowledge requires explicit confirmation")
        for entry in await self._repos.entries.list_all(project_id, include_deleted=True):
            if entry.stable_key == stable_key:
                raise KnowledgeValidationError("The knowledge stable key already exists")
        entry_id = uuid4()
        has_secrets = contains_secret(content) or any(
            contains_secret(value)
            for value in (
                metadata.title,
                *metadata.tags,
                *metadata.details.keys(),
                *metadata.details.values(),
            )
        )
        title = redact_knowledge(metadata.title)
        tags = tuple(redact_knowledge(tag) for tag in metadata.tags)
        details = {
            redact_knowledge(key): redact_knowledge(value)
            for key, value in metadata.details.items()
        }
        stored = await self._artifact_store.create_artifact(
            project_id=project_id,
            kind=ArtifactKind.KNOWLEDGE_NOTE,
            title=title,
            relative_path=f"knowledge/{project_id}/{entry_id}.md",
            content=content,
            author="user",
            origin=Provenance.USER,
            note=note or "Knowledge entry created.",
        )
        now = utc_now()
        entry = KnowledgeEntry(
            id=entry_id,
            project_id=project_id,
            stable_key=stable_key,
            type_key=metadata.type_key,
            title=title,
            tags=tags,
            state=metadata.state,
            origin=metadata.origin,
            source_ref=metadata.source_ref,
            source_hash=metadata.source_hash,
            content_hash=stored.version.content_hash,
            artifact_id=stored.artifact.id,
            artifact_version=stored.version.version_number,
            freshness=KnowledgeFreshness.CURRENT,
            has_secrets=has_secrets,
            details=details,
            import_job_id=import_job_id,
            created_at=now,
            updated_at=now,
        )
        version = KnowledgeEntryVersion(
            entry_id=entry.id,
            version=1,
            artifact_version=1,
            title=title,
            content_hash=stored.version.content_hash,
            state=entry.state,
            freshness=entry.freshness,
            details=details,
            note=note or "Knowledge entry created.",
            created_at=now,
        )
        async with self._transactions.transaction():
            await self._repos.entries.add(entry)
            await self._repos.versions.add(version)
        await self._index_entry(entry, content)
        return entry

    async def update_entry(
        self,
        entry_id: UUID,
        *,
        metadata: KnowledgeMetadata,
        content: str,
        note: str = "",
        confirm_state: bool = False,
    ) -> KnowledgeEntry:
        current = await self._get_entry(entry_id)
        if not content.strip():
            raise KnowledgeValidationError("Knowledge content must not be empty")
        if len(content) > self._config.max_entry_content_chars:
            raise KnowledgeValidationError("Knowledge content exceeds the configured limit")
        await self._validate_type(metadata.type_key)
        if not transition_knowledge_state(
            current.state, metadata.state, user_confirmation=confirm_state
        ):
            raise KnowledgeValidationError("Only explicit confirmation may promote knowledge")
        new_version = current.artifact_version + 1
        stored = await self._artifact_store.save_version(
            current.artifact_id,
            content,
            author="user",
            origin=Provenance.USER,
            note=note or "Knowledge entry updated.",
        )
        if stored.version_number != new_version:
            raise KnowledgeError("The artifact version sequence changed")
        title = redact_knowledge(metadata.title)
        tags = tuple(redact_knowledge(tag) for tag in metadata.tags)
        details = {
            redact_knowledge(key): redact_knowledge(value)
            for key, value in metadata.details.items()
        }
        has_secrets = contains_secret(content) or current.has_secrets
        now = utc_now()
        updated = current.model_copy(
            update={
                "type_key": metadata.type_key,
                "title": title,
                "tags": tags,
                "state": metadata.state,
                "origin": metadata.origin,
                "source_ref": metadata.source_ref,
                "source_hash": metadata.source_hash,
                "content_hash": stored.content_hash,
                "artifact_version": stored.version_number,
                "freshness": KnowledgeFreshness.CURRENT,
                "freshness_reason": "",
                "has_secrets": has_secrets,
                "details": details,
                "updated_at": now,
            }
        )
        version = KnowledgeEntryVersion(
            entry_id=current.id,
            version=current.artifact_version + 1,
            artifact_version=stored.version_number,
            title=title,
            content_hash=stored.content_hash,
            state=updated.state,
            freshness=updated.freshness,
            details=details,
            note=note or "Knowledge entry updated.",
            created_at=now,
        )
        try:
            async with self._transactions.transaction():
                await self._repos.entries.update(updated)
                await self._repos.versions.add(version)
        except Exception:
            # Metadata persistence failure is compensated by appending the
            # previous artifact version and reindexing it.
            await self._artifact_store.revert_version(
                current.artifact_id,
                current.artifact_version,
                author="PSE",
                note="Rollback of failed knowledge metadata update.",
            )
            await self._index_entry(current, await self._content(current))
            raise
        await self._index_entry(updated, content)
        return updated

    async def confirm_entry(self, entry_id: UUID, *, note: str = "") -> KnowledgeEntry:
        entry = await self._get_entry(entry_id)
        confirmed = entry.model_copy(
            update={
                "state": KnowledgeEntryState.CONFIRMED,
                "updated_at": utc_now(),
            }
        )
        async with self._transactions.transaction():
            await self._repos.entries.update(confirmed)
            await self._append_metadata_version(confirmed, note or "Knowledge entry confirmed.")
        return confirmed

    async def archive_entry(self, entry_id: UUID) -> KnowledgeEntry:
        entry = await self._get_entry(entry_id)
        archived = entry.model_copy(
            update={"status": KnowledgeEntryStatus.ARCHIVED, "updated_at": utc_now()}
        )
        await self._repos.entries.update(archived)
        await self._index_entry(archived, await self._content(archived))
        return archived

    async def delete_entry(self, entry_id: UUID, *, confirm: bool = False) -> KnowledgeEntry:
        if not confirm:
            raise KnowledgeError("Deleting a knowledge entry requires explicit confirmation")
        entry = await self._get_entry(entry_id)
        deleted = entry.model_copy(
            update={"status": KnowledgeEntryStatus.DELETED, "updated_at": utc_now()}
        )
        await self._repos.entries.update(deleted)
        await self._repos.search.remove(entry_id)
        return deleted

    async def _append_metadata_version(self, entry: KnowledgeEntry, note: str) -> None:
        versions = await self._repos.versions.list_for_entry(entry.id)
        next_version = (versions[0].version + 1) if versions else 1
        await self._repos.versions.add(
            KnowledgeEntryVersion(
                entry_id=entry.id,
                version=next_version,
                artifact_version=entry.artifact_version,
                title=entry.title,
                content_hash=entry.content_hash,
                state=entry.state,
                freshness=entry.freshness,
                details=entry.details,
                note=note,
            )
        )

    async def revert_entry(self, entry_id: UUID, version: int, *, note: str = "") -> KnowledgeEntry:
        entry = await self._get_entry(entry_id)
        historical = await self._repos.versions.get(entry_id, version)
        if historical is None:
            raise KnowledgeNotFoundError("The knowledge version does not exist")
        stored = await self._artifact_store.read_version(
            entry.artifact_id, historical.artifact_version
        )
        reverted = await self._artifact_store.revert_version(
            entry.artifact_id,
            historical.artifact_version,
            author="user",
            note=note or f"Knowledge reverted from version {version}.",
        )
        now = utc_now()
        updated = entry.model_copy(
            update={
                "title": historical.title,
                "details": historical.details,
                "state": historical.state,
                "freshness": KnowledgeFreshness.CURRENT,
                "freshness_reason": "",
                "content_hash": stored.version.content_hash,
                "artifact_version": reverted.version_number,
                "updated_at": now,
            }
        )
        new_version = KnowledgeEntryVersion(
            entry_id=entry.id,
            version=(await self._repos.versions.list_for_entry(entry.id))[0].version + 1,
            artifact_version=reverted.version_number,
            title=updated.title,
            content_hash=updated.content_hash,
            state=updated.state,
            freshness=updated.freshness,
            details=updated.details,
            note=note or f"Knowledge reverted from version {version}.",
            created_at=now,
        )
        async with self._transactions.transaction():
            await self._repos.entries.update(updated)
            await self._repos.versions.add(new_version)
        await self._index_entry(updated, stored.content)
        return updated

    async def entry_versions(self, entry_id: UUID) -> tuple[KnowledgeEntryVersion, ...]:
        await self._get_entry(entry_id)
        return await self._repos.versions.list_for_entry(entry_id)

    async def get_entry(self, entry_id: UUID) -> KnowledgeEntry:
        return await self._get_entry(entry_id)

    async def diff_versions(self, entry_id: UUID, from_version: int, to_version: int) -> str:
        entry = await self._get_entry(entry_id)
        before = await self._repos.versions.get(entry_id, from_version)
        after = await self._repos.versions.get(entry_id, to_version)
        if before is None or after is None:
            raise KnowledgeNotFoundError("One of the knowledge versions does not exist")
        return await self._artifact_store.diff_versions(
            entry.artifact_id, before.artifact_version, after.artifact_version
        )

    async def list_entries(
        self,
        project_id: UUID,
        *,
        filters: KnowledgeEntryFilters | None = None,
        include_archived: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[KnowledgeEntry]:
        await self._project(project_id)
        return await self._repos.entries.list_for_project(
            project_id,
            filters=filters,
            include_deleted=include_archived,
            limit=limit,
            offset=offset,
        )

    async def link_entry(
        self,
        entry_id: UUID,
        *,
        kind: KnowledgeLinkKind,
        target_id: UUID,
        label: str = "",
    ) -> KnowledgeLink:
        entry = await self._get_entry(entry_id)
        await self._validate_link_target(entry.project_id, kind, target_id)
        link = KnowledgeLink(
            project_id=entry.project_id,
            entry_id=entry.id,
            target_kind=kind,
            target_id=target_id,
            label=label,
        )
        await self._repos.links.add(link)
        return link

    async def links_for_entry(self, entry_id: UUID) -> tuple[KnowledgeLink, ...]:
        await self._get_entry(entry_id)
        return await self._repos.links.list_for_entry(entry_id)

    async def add_relation(
        self,
        project_id: UUID,
        *,
        from_entry_id: UUID,
        to_entry_id: UUID,
        kind: KnowledgeRelationKind,
        note: str = "",
    ) -> KnowledgeRelation:
        await self._project(project_id)
        left = await self._get_entry(from_entry_id)
        right = await self._get_entry(to_entry_id)
        if left.project_id != project_id or right.project_id != project_id:
            raise KnowledgeValidationError("Knowledge relations must stay inside a project")
        if from_entry_id == to_entry_id:
            raise KnowledgeValidationError("A knowledge relation needs two distinct entries")
        relation = KnowledgeRelation(
            project_id=project_id,
            from_entry_id=from_entry_id,
            to_entry_id=to_entry_id,
            kind=kind,
            note=note,
        )
        await self._repos.relations.add(relation)
        return relation

    async def relations_for_project(self, project_id: UUID) -> tuple[KnowledgeRelation, ...]:
        await self._project(project_id)
        return await self._repos.relations.list_for_project(project_id)

    async def relations_for_entry(self, entry_id: UUID) -> tuple[KnowledgeRelation, ...]:
        await self._get_entry(entry_id)
        return await self._repos.relations.list_for_entry(entry_id)

    async def check_freshness(self, project_id: UUID) -> tuple[KnowledgeEntry, ...]:
        """Mark entries as possibly obsolete; never archive or rewrite content."""
        await self._project(project_id)
        changed: list[KnowledgeEntry] = []
        entries = await self._repos.entries.list_all(
            project_id, include_deleted=False, limit=self._config.max_entries_per_project
        )
        for entry in entries:
            source_hash: ContentHash | None = None
            if entry.source_ref.startswith("artifact:"):
                try:
                    artifact_id = UUID(entry.source_ref.split(":", 1)[1])
                except ValueError:
                    artifact_id = None
                if artifact_id is not None:
                    try:
                        stored = await self._artifact_store.get_current(artifact_id)
                    except (PSEError, OSError):
                        source_hash = None
                    else:
                        source_hash = stored.version.content_hash
            elif entry.source_ref.startswith("file:"):
                path = Path(entry.source_ref.split(":", 1)[1])
                try:
                    source_hash = _sha256(path.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError):
                    source_hash = None
            if source_hash is None or entry.source_hash is None:
                continue
            freshness, reason = mark_possibly_obsolete(
                entry.freshness,
                source_changed=source_hash != entry.source_hash,
                reason=t(
                    "application.knowledge.service_entries.KnowledgeEntryOperations.check_freshness.001"
                ),
            )
            if freshness is entry.freshness:
                continue
            updated = entry.model_copy(
                update={
                    "freshness": freshness,
                    "freshness_reason": reason,
                    "updated_at": utc_now(),
                }
            )
            await self._repos.entries.update(updated)
            changed.append(updated)
        return tuple(changed)

    async def confirm_freshness(
        self, entry_id: UUID, *, obsolete: bool = False, note: str = ""
    ) -> KnowledgeEntry:
        entry = await self._get_entry(entry_id)
        freshness = KnowledgeFreshness.OBSOLETE if obsolete else KnowledgeFreshness.CURRENT
        updated = entry.model_copy(
            update={
                "freshness": freshness,
                "freshness_reason": note,
                "updated_at": utc_now(),
            }
        )
        await self._repos.entries.update(updated)
        await self._append_metadata_version(updated, note or "Knowledge freshness reviewed.")
        return updated


__all__ = ["KnowledgeEntryOperations", "stable_key_for"]
