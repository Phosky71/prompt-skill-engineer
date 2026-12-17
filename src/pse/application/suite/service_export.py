"""Safe export of a suite as OpenCode skill directories plus PSE manifest."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from uuid import UUID, uuid4

from pse.application.suite.service_base import SuiteServiceBase
from pse.domain.errors import SuiteError
from pse.domain.i18n import t
from pse.domain.suite import SuiteExportResult


class SuiteExportOperations(SuiteServiceBase):
    async def export_suite(
        self,
        suite_id: UUID,
        destination: str | Path,
        *,
        overwrite: bool = False,
    ) -> SuiteExportResult:
        suite = await self.get_suite(suite_id)
        snapshots = await self.snapshots(suite)
        if len(snapshots) != len(suite.members):
            raise SuiteError("Not all suite members are resolvable; cannot export")
        target = Path(destination).expanduser()
        if not target.is_absolute():
            target = Path.cwd() / target
        if target.is_symlink():
            raise SuiteError("Suite destination cannot be a symlink")
        if target.exists() and not target.is_dir():
            raise SuiteError("Suite destination must be a directory")
        if target.exists() and not overwrite:
            raise SuiteError(
                "Suite destination already exists",
                user_message=t(
                    "application.suite.service_export.SuiteExportOperations.export_suite.001"
                ),
            )
        if not target.parent.is_dir():
            raise SuiteError("Suite destination parent does not exist")
        temp_root = Path(tempfile.mkdtemp(prefix=".pse-suite-", dir=target.parent))
        backup: Path | None = None
        manifest_members: list[dict[str, object]] = []
        files_written = 0
        try:
            for member in suite.members:
                snapshot = snapshots[member.skill_id]
                base = temp_root / member.skill_id
                for file in snapshot.files:
                    path = base / file.path
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(file.content.encode("utf-8"))
                    files_written += 1
                manifest_members.append(
                    {
                        "skill_id": member.skill_id,
                        "version": snapshot.artifact_version,
                        "files": [
                            {"path": file.path, "sha256": file.sha256} for file in snapshot.files
                        ],
                    }
                )
            manifest = {
                "format": "pse-suite-manifest",
                "format_version": 1,
                "suite_id": str(suite.id),
                "suite_version": suite.version,
                "name": suite.name,
                "description": suite.description,
                "members": manifest_members,
                "dependencies": [item.model_dump(mode="json") for item in suite.dependencies],
                "contracts": [item.model_dump(mode="json") for item in suite.contracts],
                "interfaces": [item.model_dump(mode="json") for item in suite.interfaces],
                "conventions": [item.model_dump(mode="json") for item in suite.conventions],
            }
            manifest_content = json.dumps(
                manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            (temp_root / "pse-suite.json").write_text(manifest_content, encoding="utf-8")
            files_written += 1
            if target.exists():
                backup = target.parent / f".pse-suite-backup-{uuid4().hex}"
                target.rename(backup)
            temp_root.rename(target)
        except Exception:
            # Publication is compensated for any failure: restore the backup
            # and remove the temporary directory before re-raising the error.
            if backup is not None and backup.exists() and not target.exists():
                backup.rename(target)
            shutil.rmtree(temp_root, ignore_errors=True)
            raise
        finally:
            if backup is not None and backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
        return SuiteExportResult(
            suite_id=suite.id,
            destination=str(target),
            skills_exported=len(suite.members),
            manifest_hash=hashlib.sha256(manifest_content.encode("utf-8")).hexdigest(),
            files_written=files_written,
        )

    async def verify_export(
        self, suite_id: UUID, destination: str | Path
    ) -> tuple[int, tuple[str, ...]]:
        suite = await self.get_suite(suite_id)
        target = Path(destination).expanduser().resolve()
        manifest_path = target / "pse-suite.json"
        if not manifest_path.is_file():
            return 0, ("missing:pse-suite.json",)
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0, ("invalid:pse-suite.json",)
        mismatches: list[str] = []
        checked = 1
        for member in manifest.get("members", []):
            skill_dir = target / str(member.get("skill_id", ""))
            for file in member.get("files", []):
                path = skill_dir / str(file.get("path", ""))
                if not path.is_file():
                    mismatches.append(f"missing:{member.get('skill_id')}/{file.get('path')}")
                    continue
                checked += 1
                try:
                    content = path.read_bytes().decode("utf-8", errors="strict")
                except (OSError, UnicodeDecodeError):
                    mismatches.append(f"unreadable:{member.get('skill_id')}/{file.get('path')}")
                    continue
                digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
                if digest != file.get("sha256"):
                    mismatches.append(f"hash:{member.get('skill_id')}/{file.get('path')}")
        if int(manifest.get("suite_version", 0)) != suite.version:
            mismatches.append("version:suite")
        return checked, tuple(mismatches)


__all__ = ["SuiteExportOperations"]
