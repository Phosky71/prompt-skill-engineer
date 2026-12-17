"""Read-only diagnostics and explicit repairs (``pse doctor``)."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import platform
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from pse import __version__
from pse.application.ports import Repositories
from pse.bootstrap import provider_config_from_settings
from pse.domain.errors import PersistenceError, ProviderCapabilityUnavailableError, PSEError
from pse.domain.i18n import t
from pse.infrastructure.backups import BackupInfo, list_backups
from pse.infrastructure.credentials import resolve_provider_credential
from pse.infrastructure.database import Database
from pse.infrastructure.database.migrations import (
    LATEST_SCHEMA_VERSION,
    current_schema_version,
)
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.settings import Settings
from pse.intelligence.providers import default_registry
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole

logger = logging.getLogger(__name__)

Status = Literal["ok", "warning", "error", "info"]


@dataclass(frozen=True, slots=True)
class DoctorCheck:
    name: str
    status: Status
    detail: str


@dataclass(frozen=True, slots=True)
class ProviderVerification:
    status: Status
    detail: str
    responses: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DoctorReport:
    app_version: str
    python_version: str
    schema_version: int
    latest_schema_version: int
    data_dir: Path
    database_path: Path
    artifacts_dir: Path
    logs_dir: Path
    checks: tuple[DoctorCheck, ...]
    provider: str
    model: str
    credentials_present: bool
    data_bytes: int
    backups: tuple[BackupInfo, ...]
    verification: ProviderVerification | None = None
    extra: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    base_url: str = ""
    base_url_host: str = ""
    credential_origin: str = "ninguna"
    credential_backend: str | None = None
    base_url_warning: str | None = None

    @property
    def ok(self) -> bool:
        return not any(check.status == "error" for check in self.checks)


def _check(name: str, status: Status, detail: str) -> DoctorCheck:
    return DoctorCheck(name=name, status=status, detail=detail)


def _summarise_errors(errors: list[str], limit: int = 3) -> str:
    if not errors:
        return ""
    shown = "; ".join(errors[:limit])
    remaining = len(errors) - limit
    return shown + (
        t("infrastructure.doctor._summarise_errors.001", p1=remaining) if remaining > 0 else ""
    )


def _artifact_rows(rows: list[sqlite3.Row]) -> tuple[tuple[str, str, int, str, int], ...]:
    prepared: list[tuple[str, str, int, str, int]] = []
    for row in rows:
        prepared.append(
            (
                str(row["id"]),
                str(row["relative_path"]),
                int(row["current_version"]),
                str(row["content_hash"] or ""),
                int(row["size_bytes"] or 0),
            )
        )
    return tuple(prepared)


def _scan_artifacts(
    root: Path, rows: tuple[tuple[str, str, int, str, int], ...]
) -> tuple[int, list[str]]:
    resolved_root = root.resolve()
    verified = 0
    errors: list[str] = []
    for _artifact_id, relative_path, version, expected_hash, size_bytes in rows:
        candidate = (resolved_root / relative_path).resolve(strict=False)
        if candidate == resolved_root or not candidate.is_relative_to(resolved_root):
            errors.append(t("infrastructure.doctor._scan_artifacts.001", p1=relative_path))
            continue
        if not candidate.is_file():
            errors.append(t("extra5.infrastructure.doctor._scan_artifacts.001", p1=relative_path))
            continue
        try:
            data = candidate.read_bytes()
        except OSError as exc:
            errors.append(
                t(
                    "extra.infrastructure.doctor._scan_artifacts.001",
                    p1=relative_path,
                    p2=exc.__class__.__name__,
                )
            )
            continue
        if len(data) != size_bytes:
            errors.append(
                t(
                    "infrastructure.doctor._scan_artifacts.002",
                    p1=relative_path,
                    p2=len(data),
                    p3=size_bytes,
                    p4=version,
                )
            )
            continue
        if hashlib.sha256(data).hexdigest() != expected_hash:
            errors.append(
                t("extra3.infrastructure.doctor._scan_artifacts.001", p1=relative_path, p2=version)
            )
            continue
        verified += 1
    return verified, errors


def _fts5_available() -> bool:
    try:
        with sqlite3.connect(":memory:") as connection:
            connection.execute("CREATE VIRTUAL TABLE probe USING fts5(value)")
    except sqlite3.Error:
        return False
    return True


def _directory_size(path: Path) -> int:
    total = 0
    if not path.is_dir():
        return 0
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_dir(follow_symlinks=False):
                    total += _directory_size(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    total += entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
    except OSError:
        return total
    return total


def _count_files(path: Path, pattern: str) -> int:
    if not path.is_dir():
        return 0
    try:
        return sum(1 for item in path.glob(pattern) if item.is_file())
    except OSError:
        return 0


async def collect_report(settings: Settings) -> DoctorReport:
    """Inspect an existing installation without creating or modifying files."""
    checks: list[DoctorCheck] = []
    schema_version = 0
    extra: list[tuple[str, str]] = []
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    assert settings.logs_dir is not None

    if not settings.database_path.is_file():
        checks.append(
            _check(
                t("extra3.infrastructure.doctor.collect_report.001"),
                "warning",
                t("infrastructure.doctor.collect_report.001"),
            )
        )
    else:
        try:
            database = await Database.connect_read_only(settings.database_path)
        except PersistenceError as exc:
            checks.append(
                _check(
                    t("extra3.infrastructure.doctor.collect_report.002"), "error", exc.user_message
                )
            )
        else:
            prepared: tuple[tuple[str, str, int, str, int], ...] = ()
            try:
                schema_version = await current_schema_version(database)
            except PSEError as exc:
                checks.append(
                    _check(
                        t("extra4.infrastructure.doctor.collect_report.001"),
                        "error",
                        exc.user_message,
                    )
                )
            else:
                checks.append(
                    _check(
                        t("extra4.infrastructure.doctor.collect_report.002"),
                        "ok" if schema_version == LATEST_SCHEMA_VERSION else "warning",
                        t(
                            "infrastructure.doctor.collect_report.002",
                            p1=schema_version,
                            p2=LATEST_SCHEMA_VERSION,
                        ),
                    )
                )
                if schema_version > LATEST_SCHEMA_VERSION:
                    checks.append(
                        _check(
                            t("doctor.check.compatibility"),
                            "error",
                            t("infrastructure.doctor.collect_report.003"),
                        )
                    )
            try:
                integrity = await database.fetch_one("PRAGMA integrity_check")
                value = (
                    str(integrity[0])
                    if integrity
                    else t("extra3.infrastructure.doctor.collect_report.003")
                )
                checks.append(
                    _check(
                        t("extra4.infrastructure.doctor.collect_report.003"),
                        "ok" if value == "ok" else "error",
                        value,
                    )
                )
                foreign = await database.fetch_all("PRAGMA foreign_key_check")
                checks.append(
                    _check(
                        t("infrastructure.doctor.collect_report.004"),
                        "ok" if not foreign else "error",
                        t("extra3.infrastructure.doctor.collect_report.004")
                        if not foreign
                        else t("infrastructure.doctor.collect_report.005", p1=len(foreign)),
                    )
                )
                if schema_version >= 2:
                    count_sql = (
                        "SELECT "
                        "(SELECT COUNT(*) FROM projects) AS projects, "
                        "(SELECT COUNT(*) FROM sessions) AS sessions, "
                        "(SELECT COUNT(*) FROM artifacts) AS artifacts, "
                        "(SELECT COUNT(*) FROM artifact_versions) AS versions, "
                    )
                    if schema_version >= 8:
                        count_sql += "(SELECT COUNT(*) FROM knowledge_entries) AS knowledge"
                    else:
                        count_sql += "0 AS knowledge"
                    count_rows = await database.fetch_all(count_sql)
                    if count_rows:
                        row = count_rows[0]
                        extra.append(
                            (
                                t("doctor.extra.content"),
                                t(
                                    "extra3.infrastructure.doctor.collect_report.005",
                                    p1=row["projects"],
                                    p2=row["sessions"],
                                    p3=row["artifacts"],
                                    p4=row["versions"],
                                    p5=row["knowledge"],
                                ),
                            )
                        )
                    artifact_rows = await database.fetch_all(
                        "SELECT a.id, a.relative_path, a.current_version, "
                        "v.content_hash, v.size_bytes "
                        "FROM artifacts a LEFT JOIN artifact_versions v "
                        "ON v.artifact_id = a.id AND v.version_number = a.current_version "
                        "ORDER BY a.relative_path"
                    )
                    prepared = _artifact_rows(artifact_rows)
            except PSEError as exc:
                checks.append(
                    _check(t("infrastructure.doctor.collect_report.006"), "error", exc.user_message)
                )
            finally:
                await database.close()

            if schema_version >= 2:
                verified, errors = await asyncio.to_thread(
                    _scan_artifacts, settings.artifacts_dir, prepared
                )
                checks.append(
                    _check(
                        t("doctor.check.artifacts"),
                        "ok" if not errors else "error",
                        (
                            t("extra5.infrastructure.doctor.collect_report.001", p1=verified)
                            if not errors
                            else t(
                                "doctor.artifacts.partial",
                                p1=verified,
                                p2=_summarise_errors(errors),
                            )
                        ),
                    )
                )

    pending = _count_files(settings.artifacts_dir / ".pse" / "pending", "*.json")
    temporary = _count_files(settings.artifacts_dir / ".pse" / "tmp", "*")
    orphans = _count_files(settings.artifacts_dir / ".pse" / "orphans", "*")
    checks.append(
        _check(
            t("infrastructure.doctor.collect_report.007"),
            "warning" if pending else "ok",
            (
                t(
                    "extra5.infrastructure.doctor.collect_report.002",
                    p1=pending,
                    p2=temporary,
                    p3=orphans,
                )
                if pending or temporary or orphans
                else t("extra4.infrastructure.doctor.collect_report.004")
            ),
        )
    )
    fts5 = _fts5_available()
    checks.append(
        _check(
            "FTS5",
            "ok" if fts5 else "warning",
            t("doctor.fts.available") if fts5 else t("infrastructure.doctor.collect_report.008"),
        )
    )

    available = default_registry().available()
    provider_ok = settings.ai_provider in available
    credential = resolve_provider_credential(
        settings.ai_provider, str(settings.ai_base_url), settings.ai_api_key_value
    )
    credentials = credential.has_value
    if settings.ai_provider.strip().lower() == "fake":
        credential_backend = t("extra4.infrastructure.doctor.collect_report.005")
    elif credential.backend is not None:
        credential_backend = credential.backend.describe()
    else:
        credential_backend = t("extra4.infrastructure.doctor.collect_report.006")
    checks.append(
        _check(
            t("doctor.check.provider"),
            "ok" if provider_ok else "error",
            t(
                "extra5.infrastructure.doctor.collect_report.003",
                p1=settings.ai_provider,
                p2=t("doctor.provider.registered") if provider_ok else t("doctor.provider.unknown"),
                p3=t("common.present") if credentials else t("common.absent"),
                p4=credential.origin_label,
            ),
        )
    )
    url_warning = settings.ai_base_url_warning
    url_detail = f"{settings.ai_base_url_host} ({settings.ai_base_url})"
    if url_warning is not None:
        url_detail += f"; {url_warning}"
    checks.append(
        _check(
            t("doctor.check.base_url"),
            "warning" if url_warning is not None else "ok",
            url_detail,
        )
    )

    log_path = settings.logs_dir / "pse.log"
    rotated = _count_files(settings.logs_dir, "pse.log.*")
    if log_path.is_file():
        size = log_path.stat().st_size
        checks.append(
            _check(
                "Log",
                "ok",
                t("extra5.infrastructure.doctor.collect_report.004", p1=size, p2=rotated),
            )
        )
    else:
        checks.append(_check("Log", "info", t("infrastructure.doctor.collect_report.009")))

    backups = list_backups(settings)
    if backups:
        last = backups[-1]
        kind_label = {
            "full": t("doctor.backup.kind.full"),
            "db-only": t("extra3.infrastructure.doctor.collect_report.006"),
            "unknown": t("extra4.infrastructure.doctor.collect_report.007"),
        }[last.kind]
        within_rotation = len(backups) <= settings.backup_keep
        status: Status = "ok"
        if last.kind != "full" or not within_rotation:
            status = "warning"
        detail = t(
            "infrastructure.doctor.collect_report.010",
            p1=len(backups),
            p2=settings.backup_keep,
            p3=last.path.name,
            p4=last.created_at.isoformat(),
            p5=kind_label,
        )
        if not within_rotation:
            detail += t("infrastructure.doctor.collect_report.011")
        if last.kind != "full":
            detail += t("extra4.infrastructure.doctor.collect_report.008")
        checks.append(_check("Backups", status, detail))
    else:
        checks.append(_check("Backups", "info", t("infrastructure.doctor.collect_report.012")))
    restore_journal = settings.data_dir / ".restore-journal.json"
    if restore_journal.is_file():
        checks.append(
            _check(
                t("infrastructure.doctor.collect_report.013"),
                "warning",
                t("infrastructure.doctor.collect_report.014"),
            )
        )

    data_bytes = await asyncio.to_thread(_directory_size, settings.data_dir)
    return DoctorReport(
        app_version=__version__,
        python_version=platform.python_version(),
        schema_version=schema_version,
        latest_schema_version=LATEST_SCHEMA_VERSION,
        data_dir=settings.data_dir,
        database_path=settings.database_path,
        artifacts_dir=settings.artifacts_dir,
        logs_dir=settings.logs_dir,
        checks=tuple(checks),
        provider=settings.ai_provider,
        model=settings.ai_model,
        credentials_present=credentials,
        data_bytes=data_bytes,
        backups=backups,
        verification=None,
        extra=tuple(extra),
        base_url=str(settings.ai_base_url),
        base_url_host=settings.ai_base_url_host,
        credential_origin=credential.origin_label,
        credential_backend=credential_backend,
        base_url_warning=url_warning,
    )


def format_report(report: DoctorReport) -> str:
    """Render a report with paths and status only; credentials never appear."""
    lines = [
        "PSE doctor",
        t("infrastructure.doctor.format_report.001", p1=report.app_version),
        f"Python: {report.python_version}",
        t(
            "infrastructure.doctor.format_report.002",
            p1=report.schema_version,
            p2=report.latest_schema_version,
        ),
        t("extra5.infrastructure.doctor.format_report.001", p1=report.data_dir),
        t("extra3.infrastructure.doctor.format_report.001", p1=report.database_path),
        t("doctor.format.artifacts_path", p1=report.artifacts_dir),
        f"Logs: {report.logs_dir}",
        t(
            "extra5.infrastructure.doctor.format_report.002",
            p1=report.provider,
            p2=report.model,
            p3=t("common.present") if report.credentials_present else t("common.absent"),
        ),
        t("infrastructure.doctor.format_report.003", p1=report.data_bytes),
    ]
    if report.base_url_host:
        lines.append(
            t(
                "extra3.infrastructure.doctor.format_report.002",
                p1=report.base_url_host,
                p2=report.base_url,
            )
        )
        lines.append(t("cli.provider.output.model", p1=report.model))
    if report.credential_origin:
        lines.append(t("infrastructure.doctor.format_report.004", p1=report.credential_origin))
    if report.credential_backend:
        lines.append(
            t("extra3.infrastructure.doctor.format_report.003", p1=report.credential_backend)
        )
    lines.extend(
        [
            "",
            t("extra4.infrastructure.doctor.format_report.001"),
        ]
    )
    symbols = {
        "ok": "OK",
        "warning": t("doctor.status.warning"),
        "error": "ERROR",
        "info": "INFO",
    }
    for check in report.checks:
        lines.append(f"[{symbols[check.status]}] {check.name}: {check.detail}")
    for name, detail in report.extra:
        lines.append(f"[INFO] {name}: {detail}")
    if report.verification is not None:
        lines.extend(
            [
                "",
                t(
                    "infrastructure.doctor.format_report.005",
                    p1=symbols[report.verification.status],
                    p2=report.verification.detail,
                ),
            ]
        )
        for response in report.verification.responses:
            lines.append(f"  - {response}")
    lines.extend(
        [
            "",
            t("infrastructure.doctor.format_report.006"),
            t("extra3.infrastructure.doctor.format_report.004"),
        ]
    )
    return "\n".join(lines)


class _StructuredProbe(BaseModel):
    status: str
    number: int


def _extract_json(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = [line for line in stripped.splitlines() if not line.strip().startswith("```")]
        stripped = "\n".join(lines).strip()
    return stripped


async def verify_provider(settings: Settings) -> ProviderVerification:
    """Make three small, explicit requests; never called by the default suite."""
    if settings.ai_provider == "fake":
        return ProviderVerification(
            status="info", detail=t("extra.infrastructure.doctor.verify_provider.001")
        )
    host = settings.ai_base_url_host
    credential = resolve_provider_credential(
        settings.ai_provider, str(settings.ai_base_url), settings.ai_api_key_value
    )
    context = t(
        "infrastructure.doctor.verify_provider.001",
        p1=host,
        p2=settings.ai_model,
        p3=credential.origin_label,
    )
    if not credential.has_value:
        detail = t("infrastructure.doctor.verify_provider.002", p1=context)
        if credential.backend is not None and not credential.backend.usable:
            detail += t(
                "infrastructure.doctor.verify_provider.003",
                p1=credential.backend.reason or credential.backend.label,
            )
        detail += ")"
        return ProviderVerification(
            status="warning",
            detail=detail,
            responses=(t("extra5.infrastructure.doctor.verify_provider.001", p1=context),),
        )

    from pse.bootstrap import create_provider

    responses: list[str] = [t("extra5.infrastructure.doctor.verify_provider.002", p1=context)]
    provider = create_provider(settings)
    try:
        models_probe = getattr(provider, "list_models", None)
        if callable(models_probe):
            try:
                models = await models_probe(timeout_seconds=min(settings.ai_timeout_seconds, 30.0))
            except ProviderCapabilityUnavailableError as exc:
                responses.append(
                    t("infrastructure.doctor.verify_provider.004", p1=exc.user_message)
                )
            except PSEError as exc:
                responses.append(
                    t(
                        "infrastructure.doctor.verify_provider.005",
                        p1=exc.user_message,
                        p2=exc.__class__.__name__,
                    )
                )
            else:
                present = settings.ai_model in models
                responses.append(
                    t(
                        "infrastructure.doctor.verify_provider.006",
                        p1=len(models),
                        p2=t("common.present") if present else t("common.absent"),
                    )
                )
        started = time.perf_counter()
        try:
            ping = await provider.complete(
                ChatRequest(
                    messages=(
                        ChatMessage(
                            role=ChatRole.SYSTEM,
                            content=t("extra3.infrastructure.doctor.verify_provider.001"),
                        ),
                        ChatMessage(role=ChatRole.USER, content="ping"),
                    ),
                    max_completion_tokens=8,
                    temperature=0.0,
                ),
                timeout_seconds=min(settings.ai_timeout_seconds, 30.0),
            )
        except PSEError as exc:
            return ProviderVerification(
                status="error",
                detail=(
                    t(
                        "infrastructure.doctor.verify_provider.007",
                        p1=exc.user_message,
                        p2=exc.__class__.__name__,
                        p3=context,
                    )
                ),
                responses=tuple(responses),
            )
        latency_ms = (time.perf_counter() - started) * 1000
        usage = ping.usage.total_tokens if ping.usage is not None else 0
        responses.append(
            t(
                "extra5.infrastructure.doctor.verify_provider.003",
                p1=ping.model,
                p2=latency_ms,
                p3=usage,
                p4=ping.request_id or t("extra4.infrastructure.doctor.verify_provider.001"),
            )
        )

        structured_request = ChatRequest(
            messages=(
                ChatMessage(
                    role=ChatRole.SYSTEM,
                    content=(t("extra.infrastructure.doctor.verify_provider.002")),
                ),
                ChatMessage(
                    role=ChatRole.USER,
                    content=t("extra4.infrastructure.doctor.verify_provider.002"),
                ),
            ),
            temperature=0.0,
        )
        started = time.perf_counter()
        try:
            structured = await provider.complete(
                structured_request,
                timeout_seconds=min(settings.ai_timeout_seconds, 30.0),
            )
        except PSEError as exc:
            return ProviderVerification(
                status="error",
                detail=(
                    t(
                        "infrastructure.doctor.verify_provider.008",
                        p1=exc.user_message,
                        p2=exc.__class__.__name__,
                        p3=context,
                    )
                ),
                responses=tuple(responses),
            )
        latency_ms = (time.perf_counter() - started) * 1000
        try:
            probe = _StructuredProbe.model_validate_json(_extract_json(structured.content))
        except (ValidationError, ValueError):
            return ProviderVerification(
                status="error",
                detail=t("infrastructure.doctor.verify_provider.009", p1=context),
                responses=tuple(responses),
            )
        usage = structured.usage.total_tokens if structured.usage is not None else 0
        responses.append(
            t(
                "extra5.infrastructure.doctor.verify_provider.004",
                p1=probe.status,
                p2=probe.number,
                p3=latency_ms,
                p4=usage,
                p5=structured.request_id or t("extra4.infrastructure.doctor.verify_provider.003"),
            )
        )

        invalid_config = provider_config_from_settings(settings).model_copy(
            update={"model": "pse-invalid-model-probe"}
        )
        invalid = default_registry().create(invalid_config)
        try:
            await invalid.complete(
                ChatRequest(
                    messages=(ChatMessage(role=ChatRole.USER, content="ping"),),
                    max_completion_tokens=8,
                ),
                timeout_seconds=min(settings.ai_timeout_seconds, 30.0),
            )
        except PSEError as exc:
            responses.append(
                t(
                    "infrastructure.doctor.verify_provider.010",
                    p1=exc.user_message,
                    p2=exc.__class__.__name__,
                )
            )
        else:
            responses.append(t("infrastructure.doctor.verify_provider.011"))
        finally:
            await invalid.aclose()
    finally:
        await provider.aclose()

    return ProviderVerification(
        status="ok",
        detail=(t("infrastructure.doctor.verify_provider.012", p1=context)),
        responses=tuple(responses),
    )


async def repair_artifacts(settings: Settings) -> str:
    """Run the artifact reconciliation explicitly requested by the operator."""
    from pse.application.artifacts import ArtifactStore

    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    database = await Database.connect(settings.database_path)
    try:
        repositories: Repositories = build_sqlite_repositories(database)
        store = ArtifactStore(repositories, database, settings.artifacts_dir)
        report = await store.reconcile()
    finally:
        await database.close()
    return t(
        "infrastructure.doctor.repair_artifacts.001",
        p1=report.completed_pending,
        p2=report.removed_pending,
        p3=report.quarantined_files,
        p4=report.cleaned_temp_files,
    )
