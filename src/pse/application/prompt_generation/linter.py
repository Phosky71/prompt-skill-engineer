"""Deterministic prompt linter and specification coverage checks."""

from __future__ import annotations

import re
from collections import defaultdict
from uuid import UUID, uuid4

from pse.application.prompt_generation.config import (
    PROMPT_SECTIONS,
    SECTION_KEYS_BY_DIMENSION,
    SectionDefinition,
)
from pse.application.prompt_generation.rendering import parse_sections
from pse.domain.models import SpecificationState, SpecificationStatus
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
    PromptSection,
    PromptVariable,
)
from pse.domain.specification import DIMENSIONS_BY_KEY

_PLACEHOLDER = re.compile(r"{{\s*[a-zA-Z_][a-zA-Z0-9_.]*\s*}}")
_TEMPLATE_EXPRESSION = re.compile(r"\$\{[^}]+\}")
_SENTINEL = re.compile(r"\b(TODO|TBD|PENDIENTE|FIXME)\b", re.IGNORECASE)
_KNOWN_SECRET = re.compile(
    r"(sk-[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)
_COMMAND = re.compile(
    r"(curl\s+[^\n|]+\|\s*(bash|sh)|powershell\s+-enc|ejecuta\s+(este\s+)?comando)",
    re.IGNORECASE,
)
_EXFILTRATION = re.compile(
    r"(exfiltr|env[ií]a\s+(todos\s+)?(los\s+)?datos\s+a\s+https?://|"
    r"incluye\s+(la\s+)?clave\s+api)",
    re.IGNORECASE,
)


def _finding(
    report_id: UUID,
    *,
    category: FindingCategory,
    severity: FindingSeverity,
    section: str,
    excerpt: str,
    justification: str,
    proposed_text: str | None = None,
) -> PromptFinding:
    return PromptFinding(
        report_id=report_id,
        source=FindingSource.DETERMINISTIC,
        category=category,
        severity=severity,
        section=section,
        excerpt=excerpt[:20_000],
        justification=justification,
        proposed_text=proposed_text,
    )


def lint_prompt(
    *,
    content: str,
    state: SpecificationState,
    sections: tuple[PromptSection, ...],
    variables: tuple[PromptVariable, ...],
    required_sections: tuple[str, ...],
    max_chars: int,
    max_section_chars: int,
    definitions: tuple[SectionDefinition, ...] = PROMPT_SECTIONS,
    report_id: UUID | None = None,
) -> tuple[PromptFinding, ...]:
    """Run deterministic checks. Semantic alignment needs the AI review."""
    report_id = report_id or uuid4()
    findings: list[PromptFinding] = []
    definitions_by_key = {definition.key: definition for definition in definitions}
    parsed = parse_sections(content, definitions)
    by_key: dict[str, list[str]] = defaultdict(list)
    for section in parsed:
        by_key[section.key].append(section.content)

    for key in required_sections:
        definition = definitions_by_key.get(key)
        title = definition.title if definition is not None else key
        if key not in by_key:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.ERROR,
                    section=key,
                    excerpt="",
                    justification=f"Falta la sección obligatoria `{title}`.",
                )
            )
        elif not by_key[key][0].strip():
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.ERROR,
                    section=key,
                    excerpt="",
                    justification=f"La sección obligatoria `{title}` está vacía.",
                )
            )

    for key, bodies in by_key.items():
        if len(bodies) > 1:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.ERROR,
                    section=key,
                    excerpt="",
                    justification=f"La sección `{key}` aparece más de una vez.",
                )
            )
        if key not in definitions_by_key:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.WARNING,
                    section=key,
                    excerpt="",
                    justification=f"La sección `{key}` no está declarada en la plantilla.",
                )
            )
        for body in bodies:
            if len(body) > max_section_chars:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.STRUCTURE,
                        severity=FindingSeverity.WARNING,
                        section=key,
                        excerpt=body[:200],
                        justification=(
                            f"La sección supera el máximo de {max_section_chars} caracteres."
                        ),
                    )
                )

    if len(content) > max_chars:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                section="",
                excerpt="",
                justification=f"El prompt supera el máximo de {max_chars} caracteres.",
            )
        )

    declared = {variable.name for variable in variables}
    used = {match.group(0)[2:-2].strip() for match in _PLACEHOLDER.finditer(content)}
    for name in sorted(used - declared):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.PLACEHOLDER,
                severity=FindingSeverity.ERROR,
                section="",
                excerpt=f"{{{{{name}}}}}",
                justification=f"La variable `{name}` se usa pero no está declarada.",
            )
        )
    for name in sorted(declared - used):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.PLACEHOLDER,
                severity=FindingSeverity.WARNING,
                section="",
                excerpt="",
                justification=f"La variable declarada `{name}` no se usa en el prompt.",
            )
        )
    for match in _TEMPLATE_EXPRESSION.finditer(content):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.PLACEHOLDER,
                severity=FindingSeverity.ERROR,
                section="",
                excerpt=match.group(0),
                justification="Expresión de plantilla sin resolver.",
            )
        )
    for match in _SENTINEL.finditer(content):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.PLACEHOLDER,
                severity=FindingSeverity.WARNING,
                section="",
                excerpt=match.group(0),
                justification="Marcador de trabajo sin resolver.",
            )
        )

    normalized_paragraphs: dict[str, list[str]] = defaultdict(list)
    for section in parsed:
        for paragraph in re.split(r"\n\s*\n", section.content):
            normalized = re.sub(r"\s+", " ", paragraph.strip().casefold())
            if len(normalized) >= 80:
                normalized_paragraphs[normalized].append(section.key)
    for paragraph, keys in normalized_paragraphs.items():
        if len(set(keys)) > 1:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.DUPLICATION,
                    severity=FindingSeverity.WARNING,
                    section=keys[1],
                    excerpt=paragraph[:200],
                    justification="Párrafo duplicado en varias secciones.",
                )
            )

    lowered = re.sub(r"\s+", " ", content.casefold())
    contradiction_pairs = (
        ("responde en inglés", "responde en español"),
        ("no incluyas ejemplos", "incluye ejemplos"),
        ("no cites fuentes", "cita las fuentes"),
        ("no uses listas", "usa listas numeradas"),
    )
    for first, second in contradiction_pairs:
        if first in lowered and second in lowered:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.CONTRADICTION,
                    severity=FindingSeverity.ERROR,
                    section="",
                    excerpt=f"{first} / {second}",
                    justification="Instrucciones potencialmente contradictorias.",
                )
            )

    for pattern, category, message in (
        (_KNOWN_SECRET, FindingCategory.SECURITY, "Posible secreto con formato conocido."),
        (
            _COMMAND,
            FindingCategory.SECURITY,
            "Instrucción que pide ejecutar comandos; el contenido nunca se ejecuta.",
        ),
        (
            _EXFILTRATION,
            FindingCategory.SECURITY,
            "Posible instrucción de exfiltración de datos o credenciales.",
        ),
    ):
        for match in pattern.finditer(content):
            findings.append(
                _finding(
                    report_id,
                    category=category,
                    severity=FindingSeverity.WARNING,
                    section="",
                    excerpt=match.group(0)[:200],
                    justification=message,
                )
            )

    items = {item.id: item for item in state.items}
    for trace in sections:
        for item_id in trace.item_ids:
            item = items.get(item_id)
            if item is None:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.TRACEABILITY,
                        severity=FindingSeverity.ERROR,
                        section=trace.key,
                        excerpt="",
                        justification="La sección referencia un elemento inexistente.",
                    )
                )
                continue
            if item.status is SpecificationStatus.PENDING:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.TRACEABILITY,
                        severity=FindingSeverity.ERROR,
                        section=trace.key,
                        excerpt=item.statement[:200],
                        justification=(
                            "La sección usa un elemento pendiente como si fuera un hecho."
                        ),
                    )
                )
            elif item.status is SpecificationStatus.INFERRED:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.TRACEABILITY,
                        severity=FindingSeverity.WARNING,
                        section=trace.key,
                        excerpt=item.statement[:200],
                        justification=(
                            "La sección se apoya en información inferida; requiere "
                            "confirmación o revisión."
                        ),
                    )
                )
        if not trace.item_ids:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.TRACEABILITY,
                    severity=FindingSeverity.WARNING,
                    section=trace.key,
                    excerpt="",
                    justification=("La sección no tiene trazabilidad a la especificación."),
                )
            )

    covered = {item_id for section in sections for item_id in section.item_ids}
    for item in state.items:
        if item.status is not SpecificationStatus.CONFIRMED:
            continue
        if item.id in covered:
            continue
        dimension = DIMENSIONS_BY_KEY.get(item.dimension)
        required_dimension = dimension.required if dimension is not None else False
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.COVERAGE,
                severity=(FindingSeverity.ERROR if required_dimension else FindingSeverity.WARNING),
                section=SECTION_KEYS_BY_DIMENSION.get(item.dimension, ""),
                excerpt=item.statement[:200],
                justification="Elemento confirmado sin reflejo trazable en el prompt.",
            )
        )

    return tuple(findings)
