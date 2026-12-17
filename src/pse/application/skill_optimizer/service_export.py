"""Export safety and startup recovery for imported skills."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from pse.application.skill_manifest import (
    parse_skill_manifest,
)
from pse.application.skill_optimizer.service_base import SkillOptimizerBase
from pse.domain.errors import SkillImportError
from pse.domain.i18n import t
from pse.domain.models import utc_now
from pse.domain.skill import SkillExportResult
from pse.domain.skill_optimizer import SkillAnalysisStatus, SkillImportResult


class SkillExportOperations(SkillOptimizerBase):
    """Export a version without silently touching the source directory."""

    async def export_skill(
        self,
        session_id: UUID,
        destination: str | Path,
        *,
        overwrite: bool = False,
        confirm_original_overwrite: bool = False,
    ) -> SkillExportResult:
        record = await self._repos.imports.latest_for_session(session_id)
        if record is None:
            raise SkillImportError(
                t(
                    "extra2.application.skill_optimizer.service_export.SkillExportOperations.export_skill.001"
                )
            )
        target = Path(destination).expanduser()
        if not target.is_absolute():
            target = Path.cwd() / target
        try:
            same_as_source = target.resolve() == Path(record.source_path).resolve()
        except OSError:
            same_as_source = False
        if same_as_source and not confirm_original_overwrite:
            raise SkillImportError(
                "Refusing to overwrite the original import directory",
                user_message=(
                    t(
                        "application.skill_optimizer.service_export.SkillExportOperations.export_skill.001"
                    )
                ),
            )
        return await self._skill_service.export_skill(session_id, target, overwrite=overwrite)

    async def verify_export(
        self, session_id: UUID, destination: str | Path
    ) -> tuple[int, tuple[str, ...]]:
        context = await self._context(session_id)
        files, _ = parse_skill_manifest(context.current.content)
        target = Path(destination).expanduser().resolve()
        mismatches: list[str] = []
        checked = 0
        for file in files:
            path = target / file.path
            if not path.is_file():
                mismatches.append(f"missing:{file.path}")
                continue
            try:
                content = path.read_bytes().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                mismatches.append(f"unreadable:{file.path}")
                continue
            checked += 1
            if self._hash(content) != file.sha256:
                mismatches.append(f"hash:{file.path}")
        return checked, tuple(mismatches)

    async def reconcile(self) -> None:
        offset = 0
        while True:
            records = await self._repos.imports.list(limit=200, offset=offset)
            for record in records:
                if record.status.value == "pending":
                    completed = await self._complete_import(record)
                    if not completed:
                        await self._mark_import_failed(record)
            if len(records) < 200:
                break
            offset += 200
        for analysis in await self._repos.analyses.list_pending():
            await self._repos.analyses.update(
                analysis.model_copy(
                    update={
                        "status": SkillAnalysisStatus.FAILED,
                        "error_message": "Interrupted analysis was not completed",
                        "updated_at": utc_now(),
                    }
                )
            )
        await self._skill_service.reconcile()

    async def import_summary(self, session_id: UUID) -> SkillImportResult:
        record = await self._repos.imports.latest_for_session(session_id)
        if record is None or record.artifact_id is None:
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_export.SkillExportOperations.import_summary.001"
                )
            )
        generation = await self._skill_repos.generations.get(record.generation_id)
        if generation is None:
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_export.SkillExportOperations.import_summary.002"
                )
            )
        return SkillImportResult(
            import_record=record,
            report=record.report,
            session_id=record.session_id,
            generation_id=record.generation_id,
            artifact_id=record.artifact_id,
            version=generation.artifact_version or 1,
        )


__all__ = ["SkillExportOperations"]
