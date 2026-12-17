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
    return shown + (f"; y {remaining} más" if remaining > 0 else "")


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
            errors.append(f"{relative_path}: ruta fuera del directorio de artefactos")
            continue
        if not candidate.is_file():
            errors.append(f"{relative_path}: archivo actual ausente")
            continue
        try:
            data = candidate.read_bytes()
        except OSError as exc:
            errors.append(f"{relative_path}: no se pudo leer ({exc.__class__.__name__})")
            continue
        if len(data) != size_bytes:
            errors.append(f"{relative_path}: tamaño {len(data)} != {size_bytes} (v{version})")
            continue
        if hashlib.sha256(data).hexdigest() != expected_hash:
            errors.append(f"{relative_path}: hash distinto del registrado (v{version})")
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
            _check("Base de datos", "warning", "todavía no existe; se creará al arrancar")
        )
    else:
        try:
            database = await Database.connect_read_only(settings.database_path)
        except PersistenceError as exc:
            checks.append(_check("Base de datos", "error", exc.user_message))
        else:
            prepared: tuple[tuple[str, str, int, str, int], ...] = ()
            try:
                schema_version = await current_schema_version(database)
            except PSEError as exc:
                checks.append(_check("Esquema SQLite", "error", exc.user_message))
            else:
                checks.append(
                    _check(
                        "Esquema SQLite",
                        "ok" if schema_version == LATEST_SCHEMA_VERSION else "warning",
                        f"{schema_version} (último: {LATEST_SCHEMA_VERSION})",
                    )
                )
                if schema_version > LATEST_SCHEMA_VERSION:
                    checks.append(
                        _check(
                            "Compatibilidad",
                            "error",
                            "la base es más nueva que esta aplicación; no se modificará",
                        )
                    )
            try:
                integrity = await database.fetch_one("PRAGMA integrity_check")
                value = str(integrity[0]) if integrity else "sin resultado"
                checks.append(
                    _check(
                        "Integridad SQLite",
                        "ok" if value == "ok" else "error",
                        value,
                    )
                )
                foreign = await database.fetch_all("PRAGMA foreign_key_check")
                checks.append(
                    _check(
                        "Claves foráneas",
                        "ok" if not foreign else "error",
                        "sin violaciones" if not foreign else f"{len(foreign)} violación(es)",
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
                                "Contenido",
                                f"{row['projects']} proyectos, {row['sessions']} sesiones, "
                                f"{row['artifacts']} artefactos, {row['versions']} versiones, "
                                f"{row['knowledge']} entradas de conocimiento",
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
                checks.append(_check("Inspección SQLite", "error", exc.user_message))
            finally:
                await database.close()

            if schema_version >= 2:
                verified, errors = await asyncio.to_thread(
                    _scan_artifacts, settings.artifacts_dir, prepared
                )
                checks.append(
                    _check(
                        "Artefactos",
                        "ok" if not errors else "error",
                        (
                            f"{verified} verificados"
                            if not errors
                            else f"{verified} correctos; {_summarise_errors(errors)}"
                        ),
                    )
                )

    pending = _count_files(settings.artifacts_dir / ".pse" / "pending", "*.json")
    temporary = _count_files(settings.artifacts_dir / ".pse" / "tmp", "*")
    orphans = _count_files(settings.artifacts_dir / ".pse" / "orphans", "*")
    checks.append(
        _check(
            "Reconciliación pendiente",
            "warning" if pending else "ok",
            (
                f"{pending} journal(es), {temporary} temporal(es), {orphans} en cuarentena"
                if pending or temporary or orphans
                else "nada pendiente"
            ),
        )
    )
    fts5 = _fts5_available()
    checks.append(
        _check(
            "FTS5",
            "ok" if fts5 else "warning",
            "disponible" if fts5 else "no disponible; se usará la alternativa",
        )
    )

    available = default_registry().available()
    provider_ok = settings.ai_provider in available
    credential = resolve_provider_credential(
        settings.ai_provider, str(settings.ai_base_url), settings.ai_api_key_value
    )
    credentials = credential.has_value
    if settings.ai_provider.strip().lower() == "fake":
        credential_backend = "no aplica (proveedor fake)"
    elif credential.backend is not None:
        credential_backend = credential.backend.describe()
    else:
        credential_backend = "no consultado"
    checks.append(
        _check(
            "Proveedor",
            "ok" if provider_ok else "error",
            f"{settings.ai_provider} ({'registrado' if provider_ok else 'desconocido'}; "
            f"credencial {'presente' if credentials else 'ausente'}; "
            f"origen: {credential.origin_label})",
        )
    )
    url_warning = settings.ai_base_url_warning
    url_detail = f"{settings.ai_base_url_host} ({settings.ai_base_url})"
    if url_warning is not None:
        url_detail += f"; {url_warning}"
    checks.append(
        _check(
            "URL base",
            "warning" if url_warning is not None else "ok",
            url_detail,
        )
    )

    log_path = settings.logs_dir / "pse.log"
    rotated = _count_files(settings.logs_dir, "pse.log.*")
    if log_path.is_file():
        size = log_path.stat().st_size
        checks.append(_check("Log", "ok", f"pse.log {size} bytes; {rotated} rotado(s)"))
    else:
        checks.append(_check("Log", "info", "pse.log todavía no existe"))

    backups = list_backups(settings)
    if backups:
        last = backups[-1]
        kind_label = {
            "full": "completo",
            "db-only": "solo base de datos",
            "unknown": "formato desconocido",
        }[last.kind]
        within_rotation = len(backups) <= settings.backup_keep
        status: Status = "ok"
        if last.kind != "full" or not within_rotation:
            status = "warning"
        detail = (
            f"{len(backups)}/{settings.backup_keep} en rotación; último {last.path.name} "
            f"({last.created_at.isoformat()}, {kind_label})"
        )
        if not within_rotation:
            detail += "; fuera de la política de rotación"
        if last.kind != "full":
            detail += "; no incluye artefactos"
        checks.append(_check("Backups", status, detail))
    else:
        checks.append(_check("Backups", "info", "ninguno todavía (se crean antes de migrar)"))
    restore_journal = settings.data_dir / ".restore-journal.json"
    if restore_journal.is_file():
        checks.append(
            _check(
                "Restauración interrumpida",
                "warning",
                "hay un journal de restauración pendiente; se recuperará al arrancar PSE",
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
        f"Aplicación: {report.app_version}",
        f"Python: {report.python_version}",
        f"Esquema: {report.schema_version} (último: {report.latest_schema_version})",
        f"Datos: {report.data_dir}",
        f"Base de datos: {report.database_path}",
        f"Artefactos: {report.artifacts_dir}",
        f"Logs: {report.logs_dir}",
        f"Proveedor: {report.provider} / {report.model} "
        f"(credencial {'presente' if report.credentials_present else 'ausente'})",
        f"Tamaño de datos: {report.data_bytes} bytes",
    ]
    if report.base_url_host:
        lines.append(f"Host de destino: {report.base_url_host} ({report.base_url})")
        lines.append(f"Modelo: {report.model}")
    if report.credential_origin:
        lines.append(f"Origen de la clave: {report.credential_origin}")
    if report.credential_backend:
        lines.append(f"Backend de credenciales: {report.credential_backend}")
    lines.extend(
        [
            "",
            "Comprobaciones:",
        ]
    )
    symbols = {"ok": "OK", "warning": "AVISO", "error": "ERROR", "info": "INFO"}
    for check in report.checks:
        lines.append(f"[{symbols[check.status]}] {check.name}: {check.detail}")
    for name, detail in report.extra:
        lines.append(f"[INFO] {name}: {detail}")
    if report.verification is not None:
        lines.extend(
            [
                "",
                f"Verificación del proveedor: [{symbols[report.verification.status]}] "
                f"{report.verification.detail}",
            ]
        )
        for response in report.verification.responses:
            lines.append(f"  - {response}")
    lines.extend(
        [
            "",
            "Diagnóstico de solo lectura. Nada se ha modificado.",
            "Para reparar reconciliaciones pendientes: pse doctor --repair",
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
            status="info", detail="proveedor fake: no hay servicio remoto que verificar"
        )
    host = settings.ai_base_url_host
    credential = resolve_provider_credential(
        settings.ai_provider, str(settings.ai_base_url), settings.ai_api_key_value
    )
    context = (
        f"host={host}; modelo={settings.ai_model}; origen de la clave={credential.origin_label}"
    )
    if not credential.has_value:
        detail = f"no hay credencial configurada; verificación en vivo no ejecutada ({context}"
        if credential.backend is not None and not credential.backend.usable:
            detail += f"; almacén: {credential.backend.reason or credential.backend.label}"
        detail += ")"
        return ProviderVerification(
            status="warning",
            detail=detail,
            responses=(f"destino: {context}",),
        )

    from pse.bootstrap import create_provider

    responses: list[str] = [f"destino: {context}"]
    provider = create_provider(settings)
    try:
        models_probe = getattr(provider, "list_models", None)
        if callable(models_probe):
            try:
                models = await models_probe(timeout_seconds=min(settings.ai_timeout_seconds, 30.0))
            except ProviderCapabilityUnavailableError as exc:
                responses.append(f"catálogo de modelos: {exc.user_message}")
            except PSEError as exc:
                responses.append(
                    f"catálogo de modelos no comprobado: {exc.user_message} "
                    f"[{exc.__class__.__name__}]"
                )
            else:
                present = settings.ai_model in models
                responses.append(
                    f"catálogo de modelos: {len(models)} disponibles; modelo configurado "
                    f"{'presente' if present else 'ausente'} (GET /models)"
                )
        started = time.perf_counter()
        try:
            ping = await provider.complete(
                ChatRequest(
                    messages=(
                        ChatMessage(role=ChatRole.SYSTEM, content="Responde solo con OK."),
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
                    f"conectividad/autenticación falló: {exc.user_message} "
                    f"[{exc.__class__.__name__}]; {context}"
                ),
                responses=tuple(responses),
            )
        latency_ms = (time.perf_counter() - started) * 1000
        usage = ping.usage.total_tokens if ping.usage is not None else 0
        responses.append(
            f"conectividad: modelo={ping.model}, latencia={latency_ms:.0f} ms, "
            f"tokens={usage}, request_id={ping.request_id or 'no expuesto'}"
        )

        structured_request = ChatRequest(
            messages=(
                ChatMessage(
                    role=ChatRole.SYSTEM,
                    content=(
                        "Devuelve exclusivamente un objeto JSON con las claves "
                        '"status" (string) y "number" (entero). Sin markdown.'
                    ),
                ),
                ChatMessage(
                    role=ChatRole.USER,
                    content='Genera {"status":"ok","number":1}.',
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
                    f"generación estructurada falló: {exc.user_message} "
                    f"[{exc.__class__.__name__}]; {context}"
                ),
                responses=tuple(responses),
            )
        latency_ms = (time.perf_counter() - started) * 1000
        try:
            probe = _StructuredProbe.model_validate_json(_extract_json(structured.content))
        except (ValidationError, ValueError):
            return ProviderVerification(
                status="error",
                detail=f"la salida estructurada no cumple el esquema solicitado; {context}",
                responses=tuple(responses),
            )
        usage = structured.usage.total_tokens if structured.usage is not None else 0
        responses.append(
            f"estructurado: status={probe.status}, number={probe.number}, "
            f"latencia={latency_ms:.0f} ms, tokens={usage}, "
            f"request_id={structured.request_id or 'no expuesto'}"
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
                f"error esperado con modelo inválido: {exc.user_message} [{exc.__class__.__name__}]"
            )
        else:
            responses.append("modelo inválido aceptado: el mapeo de errores no se pudo comprobar")
        finally:
            await invalid.aclose()
    finally:
        await provider.aclose()

    return ProviderVerification(
        status="ok",
        detail=(
            f"conectividad, autenticación, salida estructurada y errores comprobados; {context}"
        ),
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
    return (
        f"reconciliación completada: {report.completed_pending} publicados, "
        f"{report.removed_pending} descartados, {report.quarantined_files} en cuarentena, "
        f"{report.cleaned_temp_files} temporales limpiados"
    )
