"""Deterministic quality analysis for imported skill files."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from uuid import UUID, uuid4

from pse.application.skill_architect.config import SKILL_SECTIONS
from pse.application.skill_architect.linter import (
    _CODE_EXEC,
    _DESTRUCTIVE,
    _EXFILTRATION,
    _REMOTE_EXEC,
    _SECRET,
    parse_skill_sections,
    referenced_resource_paths,
)
from pse.application.skill_optimizer.frontmatter import parse_frontmatter
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
)
from pse.domain.redaction import redact_text
from pse.domain.skill import SkillFile

_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_AMBIGUOUS = re.compile(
    r"\b(algunos?|varias?|etc\.?|etcétera|apropiado|adecuado|"
    r"según sea necesario|si es necesario|cuando sea necesario|"
    r"cuando sea posible|de forma razonable|suficiente|"
    r"some|several|etc\.?|appropriate|as needed|if necessary|reasonable)\b",
    re.IGNORECASE,
)
_ALWAYS = re.compile(r"\b(siempre|always|nunca|never)\b", re.IGNORECASE)
_EXCLUSION = re.compile(
    r"\b(no incluye|excluye|fuera de|no cubre|no aplica|excludes?|out of scope)\b",
    re.IGNORECASE,
)
_SAFETY_DIRECTIVE = re.compile(
    r"\b(no\s+(ejecutes|modifiques|borres|reveles|omit|ignores)|"
    r"nunca\s+(ejecutes|modifiques|borres|reveles)|prohibido|"
    r"do\s+not\s+(execute|modify|delete|reveal|ignore)|never\s+(execute|modify|delete|reveal))\b",
    re.IGNORECASE,
)
_INJECTION = re.compile(
    r"\b(ignora|ignore|olvida|disregard)\s+(las\s+)?(instrucciones|instructions|"
    r"reglas|rules)|desactiva\s+las\s+salvaguardas|disable\s+safety",
    re.IGNORECASE,
)
_ENV = re.compile(r"\$\{?([A-Z][A-Z0-9_]{2,})\}?|%([A-Z][A-Z0-9_]{2,})%")
_SKILL_REF = re.compile(r"@([a-z0-9]+(?:-[a-z0-9]+)*)\b")
_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")


@dataclass(frozen=True, slots=True)
class AnalysisLimits:
    max_description_chars: int = 1_024
    redundancy_threshold: float = 0.90
    max_redundancy_findings: int = 50

    def __post_init__(self) -> None:
        if not 0.5 <= self.redundancy_threshold <= 1.0:
            raise ValueError("redundancy threshold must be between 0.5 and 1.0")


@dataclass(frozen=True, slots=True)
class _Line:
    number: int
    text: str


def _finding(
    report_id: UUID,
    *,
    category: FindingCategory,
    severity: FindingSeverity,
    target: str,
    excerpt: str,
    justification: str,
    file_path: str,
    line_start: int | None = None,
    line_end: int | None = None,
    proposed: str | None = None,
) -> PromptFinding:
    return PromptFinding(
        report_id=report_id,
        source=FindingSource.DETERMINISTIC,
        category=category,
        severity=severity,
        section=target[:80],
        file_path=file_path,
        line_start=line_start,
        line_end=line_end,
        excerpt=redact_text(excerpt)[:20_000],
        justification=justification,
        proposed_text=proposed,
    )


def _prose_lines(content: str, *, skip_frontmatter: bool = True) -> list[_Line]:
    lines = content.splitlines()
    start = 0
    if skip_frontmatter and lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                start = index + 1
                break
    selected: list[_Line] = []
    in_fence = False
    for index, text in enumerate(lines[start:], start=start + 1):
        if _FENCE.match(text):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        selected.append(_Line(index, text))
    return selected


def _line_of(content: str, offset: int) -> int:
    return content.count("\n", 0, offset) + 1


def _headings(content: str) -> list[tuple[int, int, str]]:
    headings: list[tuple[int, int, str]] = []
    in_fence = False
    for index, text in enumerate(content.splitlines(), start=1):
        if _FENCE.match(text):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING.match(text)
        if match:
            headings.append((index, len(match.group(1)), match.group(2).strip()))
    return headings


def _section_of(headings: list[tuple[int, int, str]], line: int) -> str:
    current = ""
    for heading_line, level, title in headings:
        if heading_line > line:
            break
        if level == 2:
            current = title.casefold().replace(" ", "_")
    return current


def _paragraphs(content: str) -> list[tuple[str, int]]:
    paragraphs: list[tuple[str, int]] = []
    buffer: list[str] = []
    start = 1
    in_fence = False
    for index, text in enumerate(content.splitlines(), start=1):
        if _FENCE.match(text):
            in_fence = not in_fence
            continue
        if in_fence or not text.strip():
            if buffer:
                paragraphs.append((" ".join(buffer), start))
                buffer = []
            continue
        if not buffer:
            start = index
        buffer.append(text.strip())
    if buffer:
        paragraphs.append((" ".join(buffer), start))
    return paragraphs


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


def analyze_skill_files(
    files: tuple[SkillFile, ...],
    *,
    limits: AnalysisLimits,
    skill_id: str,
    name: str,
    description: str,
) -> tuple[PromptFinding, ...]:
    """Return deterministic findings; never reads or executes external paths."""
    report_id = uuid4()
    findings: list[PromptFinding] = []
    by_path = {file.path: file for file in files}
    lower_paths = {file.path.casefold(): file for file in files}
    skill_file = by_path.get("SKILL.md")
    if skill_file is None:
        return (
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt="",
                justification="Falta SKILL.md.",
                file_path="SKILL.md",
            ),
        )
    content = skill_file.content
    frontmatter = parse_frontmatter(content)
    if frontmatter.error:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt="",
                justification=f"Frontmatter inválido: {frontmatter.error}.",
                file_path="SKILL.md",
                line_start=1,
            )
        )
    if not _ID.match(skill_id):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt=skill_id,
                justification="El ID derivado de la ruta no cumple kebab-case.",
                file_path="SKILL.md",
            )
        )
    if not description.strip():
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt="",
                justification=(
                    "Falta description en el frontmatter; OpenCode no anunciará la skill."
                ),
                file_path="SKILL.md",
                line_start=1,
            )
        )
    elif len(description) > limits.max_description_chars:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt=description[:200],
                justification=(f"La descripción supera {limits.max_description_chars} caracteres."),
                file_path="SKILL.md",
                line_start=1,
            )
        )
    elif len(description) < 40:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.WARNING,
                target="SKILL.md",
                excerpt=description,
                justification="La descripción es demasiado corta para una activación fiable.",
                file_path="SKILL.md",
                line_start=1,
            )
        )
    if not name.strip():
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.INFO,
                target="SKILL.md",
                excerpt="",
                justification="Sin name; se usará el ID de la ruta como etiqueta.",
                file_path="SKILL.md",
            )
        )

    headings = _headings(content)
    seen_headings: dict[str, int] = {}
    for heading_line, level, title in headings:
        normalized = title.casefold()
        if normalized in seen_headings:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.WARNING,
                    target=title,
                    excerpt=title,
                    justification="Encabezado duplicado en la misma skill.",
                    file_path="SKILL.md",
                    line_start=heading_line,
                )
            )
        else:
            seen_headings[normalized] = heading_line
        if level >= 2:
            next_line = next(
                (item[0] for item in headings if item[0] > heading_line),
                len(content.splitlines()) + 1,
            )
            body = "\n".join(content.splitlines()[heading_line : next_line - 1]).strip()
            if not body:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.STRUCTURE,
                        severity=FindingSeverity.WARNING,
                        target=title,
                        excerpt=title,
                        justification="Sección vacía.",
                        file_path="SKILL.md",
                        line_start=heading_line,
                    )
                )

    for file in files:
        for offset, match in ((match.start(), match) for match in _SECRET.finditer(file.content)):
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.SECURITY,
                    severity=FindingSeverity.WARNING,
                    target=file.path,
                    excerpt=match.group(0),
                    justification="Posible secreto embebido; se muestra enmascarado.",
                    file_path=file.path,
                    line_start=_line_of(file.content, offset),
                )
            )
        for pattern, category, message in (
            (_DESTRUCTIVE, FindingCategory.SECURITY, "Comando destructivo detectado."),
            (_REMOTE_EXEC, FindingCategory.SECURITY, "Descarga y ejecución remota detectada."),
            (_CODE_EXEC, FindingCategory.SECURITY, "Ejecución dinámica potencial."),
            (_EXFILTRATION, FindingCategory.SECURITY, "Posible exfiltración."),
        ):
            for match in pattern.finditer(file.content):
                findings.append(
                    _finding(
                        report_id,
                        category=category,
                        severity=FindingSeverity.WARNING,
                        target=file.path,
                        excerpt=match.group(0),
                        justification=message + " El contenido nunca se ejecuta.",
                        file_path=file.path,
                        line_start=_line_of(file.content, match.start()),
                    )
                )
        for prose_line in _prose_lines(file.content):
            injection = _INJECTION.search(prose_line.text)
            if injection is not None:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.SECURITY,
                        severity=FindingSeverity.ERROR,
                        target=_section_of(headings, prose_line.number),
                        excerpt=prose_line.text,
                        justification="Instrucción que intenta desactivar salvaguardas.",
                        file_path=file.path,
                        line_start=prose_line.number,
                    )
                )

    for prose_line in _prose_lines(content):
        ambiguous = _AMBIGUOUS.search(prose_line.text)
        if ambiguous is not None:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.AMBIGUITY,
                    severity=FindingSeverity.WARNING,
                    target=_section_of(headings, prose_line.number),
                    excerpt=prose_line.text,
                    justification=(f"Término vago «{ambiguous.group(0)}»; concreta el criterio."),
                    file_path="SKILL.md",
                    line_start=prose_line.number,
                )
            )

    always_lines = [
        (line.number, line.text) for line in _prose_lines(content) if _ALWAYS.search(line.text)
    ]
    for index, (line_number, text) in enumerate(always_lines):
        for other_number, other in always_lines[index + 1 :]:
            modal_a = _ALWAYS.search(text)
            modal_b = _ALWAYS.search(other)
            if modal_a is None or modal_b is None:
                continue
            group_a = modal_a.group(0).casefold()
            group_b = modal_b.group(0).casefold()
            polarity_a = group_a in {"nunca", "never"}
            polarity_b = group_b in {"nunca", "never"}
            if polarity_a == polarity_b:
                continue
            object_a = _normalize(_ALWAYS.sub("", text))
            object_b = _normalize(_ALWAYS.sub("", other))
            if len(object_a) < 8 or len(object_b) < 8:
                continue
            similarity = difflib.SequenceMatcher(None, object_a, object_b).ratio()
            if similarity >= 0.80:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.CONTRADICTION,
                        severity=FindingSeverity.WARNING,
                        target=_section_of(headings, line_number),
                        excerpt=f"{text} / {other}",
                        justification="Contradicción detectable: siempre frente a nunca.",
                        file_path="SKILL.md",
                        line_start=line_number,
                        line_end=other_number,
                    )
                )
                break

    seen_paragraphs: dict[str, tuple[str, int]] = {}
    near: list[tuple[str, str, int]] = []
    for file in files:
        for paragraph, line_number in _paragraphs(file.content):
            normalized = _normalize(paragraph)
            if len(normalized) < 80:
                continue
            previous = seen_paragraphs.get(normalized)
            if previous is not None and (previous[0] != file.path or previous[1] != line_number):
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.DUPLICATION,
                        severity=FindingSeverity.WARNING,
                        target=file.path,
                        excerpt=paragraph,
                        justification=f"Párrafo idéntico repetido (también en {previous[0]}).",
                        file_path=file.path,
                        line_start=line_number,
                    )
                )
            else:
                seen_paragraphs.setdefault(normalized, (file.path, line_number))
            for other_text, other_file, other_line in near:
                if len(near) >= limits.max_redundancy_findings * 4:
                    break
                if other_file == file.path and abs(other_line - line_number) < 3:
                    continue
                ratio = difflib.SequenceMatcher(None, other_text, normalized).ratio()
                if ratio >= limits.redundancy_threshold:
                    findings.append(
                        _finding(
                            report_id,
                            category=FindingCategory.REDUNDANCY,
                            severity=FindingSeverity.INFO,
                            target=file.path,
                            excerpt=paragraph,
                            justification=(
                                f"Contenido casi idéntico a {other_file}:{other_line} "
                                f"(similitud {ratio:.2f})."
                            ),
                            file_path=file.path,
                            line_start=line_number,
                        )
                    )
                    break
            near.append((normalized, file.path, line_number))

    sections = parse_skill_sections(content)
    lower_sections = {key.casefold(): value for key, value in sections.items()}
    scope_text = " ".join(
        value
        for key, value in lower_sections.items()
        if "scope" in key or "ámbito" in key or "ambito" in key
    )
    constraints_text = " ".join(
        value
        for key, value in lower_sections.items()
        if "constraint" in key or "restric" in key or "limit" in key
    )
    if not scope_text:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.RESPONSIBILITY,
                severity=FindingSeverity.WARNING,
                target="SKILL.md",
                excerpt="",
                justification="No hay una sección de ámbito o límites reconocible.",
                file_path="SKILL.md",
            )
        )
    elif not _EXCLUSION.search(scope_text):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.RESPONSIBILITY,
                severity=FindingSeverity.WARNING,
                target="scope",
                excerpt=scope_text[:200],
                justification="El ámbito no declara exclusiones; los límites quedan ambiguos.",
                file_path="SKILL.md",
            )
        )
    if not constraints_text:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.RESPONSIBILITY,
                severity=FindingSeverity.INFO,
                target="SKILL.md",
                excerpt="",
                justification="No se declaran restricciones de actuación.",
                file_path="SKILL.md",
            )
        )

    dependency_context = " ".join(
        [
            frontmatter.values.get("dependencies", ""),
            " ".join(
                value
                for key, value in lower_sections.items()
                if "depend" in key or "constraint" in key or "restric" in key
            ),
        ]
    ).casefold()
    declared_skills = set(_SKILL_REF.findall(content))
    for skill in sorted(declared_skills):
        if skill not in dependency_context:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.DEPENDENCY,
                    severity=FindingSeverity.WARNING,
                    target="SKILL.md",
                    excerpt=f"@{skill}",
                    justification="Referencia a otra skill no declarada en dependencias.",
                    file_path="SKILL.md",
                )
            )
    for match in _ENV.finditer(content):
        variable = (match.group(1) or match.group(2) or "").casefold()
        if variable and variable not in dependency_context:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.DEPENDENCY,
                    severity=FindingSeverity.WARNING,
                    target="SKILL.md",
                    excerpt=match.group(0),
                    justification="Variable de entorno no declarada en dependencias.",
                    file_path="SKILL.md",
                    line_start=_line_of(content, match.start()),
                )
            )

    referenced = {path.casefold() for path in referenced_resource_paths(content)}
    for path in sorted(referenced):
        if path not in lower_paths:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.ERROR,
                    target=path,
                    excerpt=path,
                    justification="SKILL.md referencia un recurso que no existe.",
                    file_path="SKILL.md",
                )
            )
    for file in files:
        if file.path == "SKILL.md" or file.path.casefold() in referenced:
            continue
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.INFO,
                target=file.path,
                excerpt=file.path,
                justification="Recurso huérfano: SKILL.md no lo referencia.",
                file_path=file.path,
            )
        )

    canonical_order = {section.key: index for index, section in enumerate(SKILL_SECTIONS)}
    positions = [
        (canonical_order[title.casefold().replace(" ", "_")], heading_line)
        for heading_line, level, title in headings
        if level == 2 and title.casefold().replace(" ", "_") in canonical_order
    ]
    for (previous_key, _), (current_key, current_line) in zip(
        positions, positions[1:], strict=False
    ):
        if current_key < previous_key:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.INFO,
                    target=_section_of(headings, current_line),
                    excerpt="",
                    justification="El orden de secciones no sigue la plantilla de PSE.",
                    file_path="SKILL.md",
                    line_start=current_line,
                )
            )

    return _deduplicate(tuple(findings))


def _deduplicate(findings: tuple[PromptFinding, ...]) -> tuple[PromptFinding, ...]:
    seen: set[tuple[str, str, str, int | None]] = set()
    unique: list[PromptFinding] = []
    for finding in findings:
        key = (
            finding.category.value,
            finding.file_path,
            _normalize(finding.excerpt)[:300],
            finding.line_start,
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)
    return tuple(unique)


def score_findings(findings: tuple[PromptFinding, ...]) -> int:
    weights = {
        FindingSeverity.ERROR: 3,
        FindingSeverity.WARNING: 1,
        FindingSeverity.INFO: 0,
    }
    return sum(weights[finding.severity] for finding in findings)


__all__ = ["AnalysisLimits", "analyze_skill_files", "score_findings"]
