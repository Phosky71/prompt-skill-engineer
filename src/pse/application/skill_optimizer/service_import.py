"""Safe import of an existing skill into a versioned PSE copy."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_manifest import (
    build_skill_manifest,
)
from pse.application.skill_optimizer.importer import ScannedSkill, scan_skill
from pse.application.skill_optimizer.service_base import SkillOptimizerBase
from pse.domain.errors import SkillImportError
from pse.domain.i18n import t
from pse.domain.models import (
    ArtifactKind,
    Project,
    Provenance,
    Session,
    SessionKind,
    SessionRole,
    SessionStatus,
    utc_now,
)
from pse.domain.skill import (
    SkillFile,
    SkillGeneration,
    SkillGenerationStatus,
    SkillSection,
)
from pse.domain.skill_optimizer import (
    ImportStatus,
    SkillImport,
    SkillImportResult,
)


class SkillImportOperations(SkillOptimizerBase):
    """Inspect and import skill directories without modifying the source."""

    async def inspect_skill(self, path: str | Path) -> ScannedSkill:
        scanned = scan_skill(path, self._config.import_limits)
        records: list[SkillImport] = []
        offset = 0
        while True:
            batch = await self._repos.imports.list(limit=200, offset=offset)
            if not batch:
                break
            records.extend(batch)
            if len(batch) < 200:
                break
            offset += 200
        duplicate = next(
            (record for record in records if record.source_hash == scanned.source_hash),
            None,
        )
        changed = next(
            (
                record
                for record in records
                if record.source_path == str(scanned.source_path)
                and record.source_hash != scanned.source_hash
            ),
            None,
        )
        if duplicate is not None or changed is not None:
            scanned = ScannedSkill(
                report=scanned.report.model_copy(
                    update={
                        "duplicate_of_session_id": (
                            duplicate.session_id if duplicate is not None else None
                        ),
                        "changed_from_session_id": (
                            changed.session_id if changed is not None else None
                        ),
                    }
                ),
                source_path=scanned.source_path,
                files=scanned.files,
                source_hash=scanned.source_hash,
                format=scanned.format,
                skill_id=scanned.skill_id,
                name=scanned.name,
                description=scanned.description,
            )
        return scanned

    async def import_skill(
        self,
        path: str | Path,
        *,
        session_id: UUID | None = None,
        reuse_duplicate: bool = True,
        allow_duplicate: bool = False,
    ) -> SkillImportResult:
        scanned = await self.inspect_skill(path)
        duplicate = scanned.report.duplicate_of_session_id
        if session_id is None and reuse_duplicate and duplicate is not None and not allow_duplicate:
            existing = await self._repos.imports.latest_for_session(duplicate)
            if existing is not None and existing.artifact_id is not None:
                generation = await self._skill_repos.generations.get(existing.generation_id)
                assert generation is not None
                return SkillImportResult(
                    import_record=existing,
                    report=existing.report,
                    session_id=existing.session_id,
                    generation_id=existing.generation_id,
                    artifact_id=existing.artifact_id,
                    version=generation.artifact_version or 1,
                )
        if session_id is not None:
            return await self._import_new_version(session_id, scanned)
        return await self._import_new_session(scanned)

    async def _import_new_session(self, scanned: ScannedSkill) -> SkillImportResult:
        project = Project(
            name=f"Imported: {scanned.name}"[:200],
            description=t(
                "application.skill_optimizer.service_import.SkillImportOperations._import_new_session.001"
            ),
        )
        session = Session(
            project_id=project.id,
            title=f"Optimization: {scanned.name}"[:200],
            kind=SessionKind.SKILL,
            role=SessionRole.SKILL_OPTIMIZATION,
            status=SessionStatus.COMPLETED,
        )
        files = self._files_from_scan(scanned)
        sections = self._sections_from_files(files)
        manifest = build_skill_manifest(scanned.skill_id, scanned.name, scanned.description, files)
        generation = SkillGeneration(
            session_id=session.id,
            project_id=project.id,
            status=SkillGenerationStatus.PENDING,
            template_version=self._templates.version,
            skill_id=scanned.skill_id,
            name=scanned.name,
            description=scanned.description,
            sections=self._masked_sections(sections),
            files=self._masked_files(files),
            spec_snapshot_hash=scanned.source_hash,
            expected_content_hash=self._hash(manifest),
        )
        record = SkillImport(
            session_id=session.id,
            project_id=project.id,
            generation_id=generation.id,
            artifact_id=None,
            source_path=str(scanned.source_path),
            source_label=self._source_label(scanned),
            source_hash=scanned.source_hash,
            format=scanned.format,
            status=ImportStatus.PENDING,
            report=scanned.report,
        )
        async with self._transactions.transaction():
            await self._projects.add(project)
            await self._sessions.add(session)
            await self._skill_repos.generations.add(generation)
            await self._repos.imports.add(record)
        try:
            stored = await self._artifact_store.create_artifact(
                project_id=project.id,
                session_id=session.id,
                kind=ArtifactKind.SKILL,
                title=f"Imported skill: {scanned.name}"[:200],
                relative_path=f"skills/{session.id}/manifest.json",
                content=manifest,
                author="import",
                origin=Provenance.IMPORTED,
                note=t(
                    "extra3.application.skill_optimizer.service_import.SkillImportOperations._import_new_session.001",
                    p1=record.source_label,
                    p2=scanned.source_hash[:12],
                ),
            )
        except Exception as error:
            await self._repos.imports.update(
                record.model_copy(update={"status": ImportStatus.FAILED, "updated_at": utc_now()})
            )
            await self._skill_repos.generations.update(
                generation.model_copy(
                    update={
                        "status": SkillGenerationStatus.FAILED,
                        "error_message": str(error)[:20_000],
                        "updated_at": utc_now(),
                    }
                )
            )
            raise SkillImportError(
                f"Could not persist imported skill: {type(error).__name__}",
                user_message=t(
                    "application.skill_optimizer.service_import.SkillImportOperations._import_new_session.002"
                ),
            ) from error
        completed = record.model_copy(
            update={
                "artifact_id": stored.artifact.id,
                "status": (
                    ImportStatus.PARTIAL if scanned.report.skipped_files else ImportStatus.COMPLETED
                ),
                "updated_at": utc_now(),
            }
        )
        updated_generation = generation.model_copy(
            update={
                "status": SkillGenerationStatus.GENERATED,
                "artifact_id": stored.artifact.id,
                "artifact_version": stored.version.version_number,
                "content_hash": stored.version.content_hash,
                "updated_at": utc_now(),
            }
        )
        async with self._transactions.transaction():
            await self._skill_repos.generations.update(updated_generation)
            await self._repos.imports.update(completed)
        return SkillImportResult(
            import_record=completed,
            report=completed.report,
            session_id=session.id,
            generation_id=generation.id,
            artifact_id=stored.artifact.id,
            version=stored.version.version_number,
        )

    async def _import_new_version(
        self, session_id: UUID, scanned: ScannedSkill
    ) -> SkillImportResult:
        existing = await self._repos.imports.latest_for_session(session_id)
        if existing is None or existing.artifact_id is None:
            raise SkillImportError(
                "The target optimization session has no imported skill",
                user_message=t(
                    "application.skill_optimizer.service_import.SkillImportOperations._import_new_version.001"
                ),
            )
        generation = await self._skill_repos.generations.get(existing.generation_id)
        if generation is None or generation.artifact_id is None:
            raise SkillImportError("The target generation is incomplete")
        if generation.skill_id != scanned.skill_id:
            raise SkillImportError(
                "Reimport changed the path-derived skill id",
                user_message=(
                    t(
                        "application.skill_optimizer.service_import.SkillImportOperations._import_new_version.002"
                    )
                ),
            )
        files = self._files_from_scan(scanned)
        sections = self._sections_from_files(files)
        manifest = build_skill_manifest(scanned.skill_id, scanned.name, scanned.description, files)
        version = await self._artifact_store.save_version(
            generation.artifact_id,
            manifest,
            author="import",
            origin=Provenance.IMPORTED,
            note=t(
                "extra3.application.skill_optimizer.service_import.SkillImportOperations._import_new_version.001",
                p1=self._source_label(scanned),
            ),
        )
        current = await self._artifact_store.get_current(generation.artifact_id)
        updated_generation = generation.model_copy(
            update={
                "name": scanned.name,
                "description": scanned.description,
                "files": self._masked_files(files),
                "sections": self._masked_sections(sections),
                "content_hash": current.version.content_hash,
                "artifact_version": version.version_number,
                "expected_content_hash": self._hash(manifest),
                "updated_at": utc_now(),
            }
        )
        record = SkillImport(
            id=uuid4(),
            session_id=session_id,
            project_id=existing.project_id,
            generation_id=generation.id,
            artifact_id=generation.artifact_id,
            source_path=str(scanned.source_path),
            source_label=self._source_label(scanned),
            source_hash=scanned.source_hash,
            format=scanned.format,
            status=(
                ImportStatus.PARTIAL if scanned.report.skipped_files else ImportStatus.COMPLETED
            ),
            report=scanned.report,
        )
        async with self._transactions.transaction():
            await self._skill_repos.generations.update(updated_generation)
            await self._repos.imports.add(record)
        return SkillImportResult(
            import_record=record,
            report=record.report,
            session_id=session_id,
            generation_id=generation.id,
            artifact_id=generation.artifact_id,
            version=version.version_number,
        )

    @staticmethod
    def _files_from_scan(scanned: ScannedSkill) -> tuple[SkillFile, ...]:
        files: list[SkillFile] = []
        for path, content, kind in scanned.files:
            files.append(
                SkillFile(
                    path=path,
                    content=content,
                    sha256=SkillImportOperations._hash(content),
                    kind=kind,
                )
            )
        return tuple(files)

    @staticmethod
    def _sections_from_files(files: tuple[SkillFile, ...]) -> tuple[SkillSection, ...]:
        skill_md = next((file.content for file in files if file.path == "SKILL.md"), "")
        parsed = parse_skill_sections(skill_md)
        return tuple(
            SkillSection(
                key=key[:80],
                title=(key.replace("_", " ").strip().title() or "Section")[:200],
                content=content,
            )
            for key, content in parsed.items()
        )

    @staticmethod
    def _source_label(scanned: ScannedSkill) -> str:
        if scanned.format == "opencode-single-skill-md":
            return f"{scanned.source_path.name}/SKILL.md"
        return scanned.source_path.name

    @staticmethod
    def _hash(value: str) -> str:
        import hashlib

        return hashlib.sha256(value.encode("utf-8")).hexdigest()
