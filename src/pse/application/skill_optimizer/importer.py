"""Safe, read-only scanner for OpenCode skill directories."""

from __future__ import annotations

import hashlib
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from pse.application.skill_architect.linter import _SECRET
from pse.application.skill_optimizer.frontmatter import parse_frontmatter
from pse.domain.errors import SkillImportError
from pse.domain.skill import SkillFileKind
from pse.domain.skill_optimizer import (
    ImportedFileStatus,
    SkillImportFile,
    SkillImportReport,
)

_SKILL_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_RESERVED_NAMES = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{index}" for index in range(1, 10)),
    *(f"lpt{index}" for index in range(1, 10)),
}
_SKIP_DIRECTORIES = {".git", ".svn", "node_modules", "__pycache__"}


@dataclass(frozen=True, slots=True)
class ImportLimits:
    max_files: int = 100
    max_file_bytes: int = 200_000
    max_total_bytes: int = 2_000_000
    max_depth: int = 6

    def __post_init__(self) -> None:
        if min(self.max_files, self.max_file_bytes, self.max_total_bytes, self.max_depth) < 1:
            raise ValueError("import limits must be positive")


@dataclass(frozen=True, slots=True)
class ScannedSkill:
    report: SkillImportReport
    source_path: Path
    files: tuple[tuple[str, str, SkillFileKind], ...]
    source_hash: str
    format: str
    skill_id: str
    name: str
    description: str


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _kind(path: str) -> SkillFileKind:
    if path == "SKILL.md":
        return SkillFileKind.DOCUMENT
    if path.startswith("scripts/"):
        return SkillFileKind.SCRIPT
    if path.startswith("templates/"):
        return SkillFileKind.TEMPLATE
    return SkillFileKind.REFERENCE


def _unsafe_name(name: str) -> str:
    if not name or name in {".", ".."}:
        return "nombre vacío o reservado"
    if name.startswith("."):
        return "archivo oculto"
    if any(ord(character) < 32 for character in name):
        return "caracteres de control en el nombre"
    if name.rstrip(" .") != name:
        return "espacio o punto final en el nombre"
    stem = name.split(".", 1)[0].casefold()
    if stem in _RESERVED_NAMES:
        return "nombre reservado del sistema"
    return ""


def _label(path: Path, single_file: bool) -> str:
    if single_file:
        return f"{path.parent.name}/{path.name}"
    return path.name


def scan_skill(source: str | Path, limits: ImportLimits) -> ScannedSkill:
    """Scan without following symlinks and without executing anything."""
    raw = Path(source).expanduser()
    try:
        if raw.is_symlink():
            raise SkillImportError(
                "La ruta de importación no puede ser un symlink.",
                user_message="No se importan symlinks como raíz de una skill.",
            )
        path = raw.resolve(strict=True)
    except FileNotFoundError as error:
        raise SkillImportError(
            "The import path does not exist",
            user_message="La ruta de importación no existe.",
        ) from error
    except OSError as error:
        raise SkillImportError(
            f"Could not resolve import path: {type(error).__name__}",
            user_message="No se pudo leer la ruta de importación.",
        ) from error

    single_file = path.is_file()
    if single_file:
        if path.name != "SKILL.md":
            raise SkillImportError(
                "Only SKILL.md files can be imported directly",
                user_message="Selecciona un directorio de skill o un archivo SKILL.md.",
            )
        root = path.parent
        skill_id = root.name
        scan_root = root
    elif path.is_dir():
        root = path
        skill_id = path.name
        scan_root = path
    else:
        raise SkillImportError(
            "The import path is not a regular file or directory",
            user_message="La ruta de importación no es un archivo ni un directorio.",
        )
    if not _SKILL_ID.match(skill_id) or len(skill_id) > 64:
        raise SkillImportError(
            f"Invalid path-derived skill id: {skill_id[:64]}",
            user_message=(
                "El nombre del directorio debe ser un ID kebab-case de 1–64 "
                "caracteres para importar la skill."
            ),
        )

    report_files: list[SkillImportFile] = []
    accepted: list[tuple[str, str, SkillFileKind]] = []
    warnings: list[str] = []
    total_accepted = 0
    scanned = 0
    scan_cap = limits.max_files * 2 + 20

    def inspect(file_path: Path, relative: str, depth: int) -> None:
        nonlocal total_accepted, scanned
        scanned += 1
        if scanned > scan_cap:
            warnings.append("Se alcanzó el límite de exploración; hay rutas no inspeccionadas.")
            return
        if len(relative) > 300:
            report_files.append(
                SkillImportFile(
                    path=relative[:300],
                    status=ImportedFileStatus.SKIPPED,
                    reason="ruta demasiado larga",
                )
            )
            return
        unsafe = _unsafe_name(file_path.name)
        if unsafe:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    reason=unsafe,
                )
            )
            return
        if relative != "SKILL.md" and relative.casefold().endswith("/skill.md"):
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    reason="SKILL.md anidado reservado",
                )
            )
            return
        try:
            info = file_path.stat(follow_symlinks=False)
        except OSError:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    reason="no se pudo leer el archivo",
                )
            )
            return
        if not stat.S_ISREG(info.st_mode):
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    size_bytes=max(info.st_size, 0),
                    reason="no es un archivo regular",
                )
            )
            return
        if info.st_size > limits.max_file_bytes:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    size_bytes=info.st_size,
                    reason="supera el límite por archivo",
                )
            )
            return
        if len(accepted) >= limits.max_files:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    size_bytes=info.st_size,
                    reason="supera el límite de número de archivos",
                )
            )
            return
        try:
            data = file_path.read_bytes()
        except OSError:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    size_bytes=info.st_size,
                    reason="no se pudo leer el archivo",
                )
            )
            return
        if b"\x00" in data[:8_192]:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    size_bytes=len(data),
                    reason="binario detectado",
                )
            )
            return
        try:
            content = data.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    size_bytes=len(data),
                    reason="codificación distinta de UTF-8",
                )
            )
            return
        if relative == "SKILL.md" and not content.strip():
            raise SkillImportError(
                "SKILL.md is empty",
                user_message="SKILL.md está vacío y no se puede importar.",
            )
        total_accepted += len(data)
        if total_accepted > limits.max_total_bytes:
            report_files.append(
                SkillImportFile(
                    path=relative,
                    status=ImportedFileStatus.SKIPPED,
                    size_bytes=len(data),
                    reason="supera el límite total",
                )
            )
            total_accepted -= len(data)
            return
        digest = _sha256(content)
        report_files.append(
            SkillImportFile(
                path=relative,
                status=ImportedFileStatus.ACCEPTED,
                kind=_kind(relative),
                size_bytes=len(data),
                sha256=digest,
            )
        )
        accepted.append((relative, content, _kind(relative)))

    def walk(directory: Path, depth: int) -> None:
        if depth > limits.max_depth:
            warnings.append(f"Profundidad máxima {limits.max_depth} alcanzada.")
            return
        try:
            entries = sorted(os.scandir(directory), key=lambda entry: entry.name.casefold())
        except OSError:
            warnings.append(f"No se pudo listar {directory.name}.")
            return
        for entry in entries:
            if len(report_files) >= limits.max_files + 50:
                warnings.append("Se alcanzó el límite de archivos; informe truncado.")
                return
            try:
                is_symlink = entry.is_symlink()
            except OSError:
                is_symlink = False
            entry_path = Path(entry.path)
            relative_path = entry_path.relative_to(root).as_posix()
            if is_symlink:
                report_files.append(
                    SkillImportFile(
                        path=relative_path,
                        status=ImportedFileStatus.SKIPPED,
                        reason="symlink no seguido",
                    )
                )
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name.casefold() in _SKIP_DIRECTORIES or entry.name.startswith("."):
                    report_files.append(
                        SkillImportFile(
                            path=relative_path,
                            status=ImportedFileStatus.SKIPPED,
                            reason="directorio ignorado por el escáner",
                        )
                    )
                    continue
                walk(entry_path, depth + 1)
                continue
            if entry.is_file(follow_symlinks=False):
                inspect(entry_path, relative_path, depth)

    if single_file:
        inspect(path, "SKILL.md", 0)
    else:
        skill_md = root / "SKILL.md"
        if not skill_md.is_file() or skill_md.is_symlink():
            raise SkillImportError(
                "The directory does not contain a regular SKILL.md",
                user_message="El directorio seleccionado no contiene un SKILL.md regular.",
            )
        walk(scan_root, 0)

    accepted.sort(key=lambda item: (item[0] != "SKILL.md", item[0]))
    if not any(path == "SKILL.md" and content.strip() for path, content, _ in accepted):
        raise SkillImportError(
            "SKILL.md was not accepted",
            user_message="No se pudo aceptar SKILL.md; revisa la codificación y los límites.",
        )
    skill_content = next(content for path, content, _ in accepted if path == "SKILL.md")
    frontmatter = parse_frontmatter(skill_content)
    if frontmatter.error:
        warnings.append(f"Frontmatter: {frontmatter.error}.")
    if not frontmatter.has_block:
        warnings.append("Sin frontmatter; se usará el ID de la ruta como nombre.")
    if not frontmatter.description:
        warnings.append("Sin description; OpenCode no anunciará esta skill.")
    name = frontmatter.name or skill_id
    if len(name) > 200:
        name = name[:200]
        warnings.append("El nombre se truncó a 200 caracteres.")
    secret_warnings = tuple(
        f"Posible secreto en {path} (se enmascara en UI, SQLite y proveedor)."
        for path, content, _ in accepted
        if _SECRET.search(content)
    )
    warnings.extend(secret_warnings)
    source_hash = _sha256(
        "\n".join(
            [
                "opencode-import-v1",
                skill_id,
                *(f"{path}:{_sha256(content)}" for path, content, _ in accepted),
            ]
        )
    )
    report = SkillImportReport(
        format="opencode-single-skill-md" if single_file else "opencode-directory",
        skill_id=skill_id,
        name=name,
        description=frontmatter.description,
        files=tuple(report_files),
        warnings=tuple(warnings),
        secret_warnings=secret_warnings,
        total_bytes=sum(
            item.size_bytes for item in report_files if item.status is ImportedFileStatus.ACCEPTED
        ),
        max_files=limits.max_files,
        max_file_bytes=limits.max_file_bytes,
        max_total_bytes=limits.max_total_bytes,
        max_depth=limits.max_depth,
    )
    return ScannedSkill(
        report=report,
        source_path=root,
        files=tuple(accepted),
        source_hash=source_hash,
        format=report.format,
        skill_id=skill_id,
        name=name,
        description=frontmatter.description,
    )


__all__ = ["ImportLimits", "ScannedSkill", "scan_skill"]
