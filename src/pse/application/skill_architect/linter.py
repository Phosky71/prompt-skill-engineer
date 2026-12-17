"""Deterministic Skill Architect linter and script risk scanner."""

from __future__ import annotations

import re
from collections import defaultdict
from uuid import UUID, uuid4

from pse.application.skill_architect.config import (
    SKILL_SECTION_KEYS,
    SKILL_SECTIONS,
)
from pse.domain.i18n import t
from pse.domain.models import SpecificationState, SpecificationStatus
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
)
from pse.domain.skill import SkillGeneration

_SKILL_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_PLACEHOLDER = re.compile(r"{{\s*[a-zA-Z_][a-zA-Z0-9_.]*\s*}}|\$\{[^}]+\}")
_SENTINEL = re.compile(r"\b(TODO|TBD|PENDIENTE|FIXME)\b", re.IGNORECASE)
_SECRET = re.compile(r"(sk-[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY)")
_DESTRUCTIVE = re.compile(
    r"(rm\s+-rf\s+/|del\s+/[sq]\s+|format\s+[a-z]:|shutdown\s+/s)",
    re.IGNORECASE,
)
_REMOTE_EXEC = re.compile(
    r"(curl\s+[^\n|]+\|\s*(bash|sh)|wget\s+[^\n|]+\|\s*(bash|sh)|"
    r"powershell\s+-enc|Invoke-Expression|iex\s*\()",
    re.IGNORECASE,
)
_CODE_EXEC = re.compile(
    r"\b(eval|exec|subprocess|os\.system|Popen|child_process)\s*\(",
    re.IGNORECASE,
)
_EXFILTRATION = re.compile(
    r"(exfiltr|env[ií]a\s+todos\s+los\s+datos\s+a\s+https?://|incluye\s+la\s+clave)",
    re.IGNORECASE,
)
_RESOURCE_REF = re.compile(r"(?<![\w/])((?:references|templates|scripts)/[A-Za-z0-9._/-]+)")


def _finding(
    report_id: UUID,
    *,
    category: FindingCategory,
    severity: FindingSeverity,
    target: str,
    excerpt: str,
    justification: str,
    proposed: str | None = None,
) -> PromptFinding:
    return PromptFinding(
        report_id=report_id,
        source=FindingSource.DETERMINISTIC,
        category=category,
        severity=severity,
        section=target[:80],
        excerpt=excerpt[:20_000],
        justification=justification,
        proposed_text=proposed,
    )


def parse_skill_sections(content: str) -> dict[str, str]:
    titles = {section.title.casefold(): section.key for section in SKILL_SECTIONS}
    sections: dict[str, list[str]] = defaultdict(list)
    current: str | None = None
    for line in content.splitlines():
        if line.startswith("## "):
            title = line[3:].strip().casefold()
            current = titles.get(title, title.replace(" ", "_"))
            sections.setdefault(current, [])
            continue
        if current is not None and not line.startswith("# "):
            sections[current].append(line)
    return {key: "\n".join(lines).strip() for key, lines in sections.items()}


def lint_skill(
    *,
    generation: SkillGeneration,
    state: SpecificationState,
    required_sections: tuple[str, ...],
    max_chars: int,
    max_section_chars: int,
    max_description_chars: int,
) -> tuple[PromptFinding, ...]:
    report_id = uuid4()
    findings: list[PromptFinding] = []
    skill_md = generation.skill_markdown
    sections = parse_skill_sections(skill_md)
    files = {file.path.casefold(): file for file in generation.files}

    if not _SKILL_ID.match(generation.skill_id):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt=generation.skill_id,
                justification=t("application.skill_architect.linter.lint_skill.001"),
            )
        )
    if not generation.description.strip():
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt="",
                justification=t("application.skill_architect.linter.lint_skill.002"),
            )
        )
    elif len(generation.description) > max_description_chars:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt=generation.description[:200],
                justification=(
                    t("application.skill_architect.linter.lint_skill.003", p1=max_description_chars)
                ),
            )
        )
    elif len(generation.description) < 20:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.WARNING,
                target="SKILL.md",
                excerpt=generation.description,
                justification=t("application.skill_architect.linter.lint_skill.004"),
            )
        )

    for key in required_sections:
        if key not in sections or not sections[key].strip():
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.ERROR,
                    target=key,
                    excerpt="",
                    justification=t("application.skill_architect.linter.lint_skill.005", p1=key),
                )
            )
    for key, content in sections.items():
        if key not in SKILL_SECTION_KEYS:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.WARNING,
                    target=key,
                    excerpt="",
                    justification=t("application.skill_architect.linter.lint_skill.006"),
                )
            )
        if len(content) > max_section_chars:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.WARNING,
                    target=key,
                    excerpt=content[:200],
                    justification=t(
                        "application.skill_architect.linter.lint_skill.007", p1=max_section_chars
                    ),
                )
            )
    if len(skill_md) > max_chars:
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt="",
                justification=t("skill.linter.max_chars", p1=max_chars),
            )
        )

    for file in generation.files:
        if file.path in {"", ".", ".."} or ".." in file.path.split("/"):
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.SECURITY,
                    severity=FindingSeverity.ERROR,
                    target=file.path,
                    excerpt="",
                    justification=t("extra3.application.skill_architect.linter.lint_skill.001"),
                )
            )
        if file.path == "SKILL.md":
            continue
        text = file.content
        secret = _SECRET.search(text)
        if secret is not None:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.SECURITY,
                    severity=FindingSeverity.WARNING,
                    target=file.path,
                    excerpt=secret.group(0),
                    justification=t("extra3.application.skill_architect.linter.lint_skill.002"),
                )
            )
        for pattern, category, message in (
            (
                _DESTRUCTIVE,
                FindingCategory.SECURITY,
                t("extra.application.skill_architect.linter.lint_skill.001"),
            ),
            (
                _REMOTE_EXEC,
                FindingCategory.SECURITY,
                t("application.skill_architect.linter.lint_skill.008"),
            ),
            (
                _CODE_EXEC,
                FindingCategory.SECURITY,
                t("application.skill_architect.linter.lint_skill.009"),
            ),
            (
                _EXFILTRATION,
                FindingCategory.SECURITY,
                t("application.skill_architect.linter.lint_skill.010"),
            ),
        ):
            for match in pattern.finditer(text):
                findings.append(
                    _finding(
                        report_id,
                        category=category,
                        severity=FindingSeverity.WARNING,
                        target=file.path,
                        excerpt=match.group(0)[:200],
                        justification=message,
                    )
                )

    referenced = set(_RESOURCE_REF.findall(skill_md))
    for path in referenced:
        if path.casefold() not in files:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.STRUCTURE,
                    severity=FindingSeverity.ERROR,
                    target=path,
                    excerpt=path,
                    justification=t("skill.linter.missing_resource"),
                )
            )

    normalized: dict[str, list[str]] = defaultdict(list)
    for key, content in sections.items():
        for paragraph in re.split(r"\n\s*\n", content):
            value = re.sub(r"\s+", " ", paragraph.strip().casefold())
            if len(value) >= 80:
                normalized[value].append(key)
    for paragraph, keys in normalized.items():
        if len(set(keys)) > 1:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.DUPLICATION,
                    severity=FindingSeverity.WARNING,
                    target=keys[1],
                    excerpt=paragraph[:200],
                    justification=t("application.skill_architect.linter.lint_skill.011"),
                )
            )

    for match in _PLACEHOLDER.finditer(skill_md):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.PLACEHOLDER,
                severity=FindingSeverity.ERROR,
                target="SKILL.md",
                excerpt=match.group(0),
                justification=t("extra3.application.skill_architect.linter.lint_skill.003"),
            )
        )
    for match in _SENTINEL.finditer(skill_md):
        findings.append(
            _finding(
                report_id,
                category=FindingCategory.PLACEHOLDER,
                severity=FindingSeverity.WARNING,
                target="SKILL.md",
                excerpt=match.group(0),
                justification=t("application.skill_architect.linter.lint_skill.012"),
            )
        )

    items = {item.id: item for item in state.items}
    covered: set[UUID] = set()
    for section in generation.sections:
        covered.update(section.item_ids)
        for item_id in section.item_ids:
            item = items.get(item_id)
            if item is None:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.TRACEABILITY,
                        severity=FindingSeverity.ERROR,
                        target=section.key,
                        excerpt="",
                        justification=t("application.skill_architect.linter.lint_skill.013"),
                    )
                )
            elif item.status is SpecificationStatus.PENDING:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.TRACEABILITY,
                        severity=FindingSeverity.ERROR,
                        target=section.key,
                        excerpt=item.statement[:200],
                        justification=t("application.skill_architect.linter.lint_skill.014"),
                    )
                )
            elif item.status is SpecificationStatus.INFERRED:
                findings.append(
                    _finding(
                        report_id,
                        category=FindingCategory.TRACEABILITY,
                        severity=FindingSeverity.WARNING,
                        target=section.key,
                        excerpt=item.statement[:200],
                        justification=(t("application.skill_architect.linter.lint_skill.015")),
                    )
                )
    for item in state.items:
        if item.status is SpecificationStatus.CONFIRMED and item.id not in covered:
            findings.append(
                _finding(
                    report_id,
                    category=FindingCategory.COVERAGE,
                    severity=(
                        FindingSeverity.ERROR
                        if item.dimension not in {"examples"}
                        else FindingSeverity.WARNING
                    ),
                    target=section_key_for_dimension(item.dimension),
                    excerpt=item.statement[:200],
                    justification=t("application.skill_architect.linter.lint_skill.016"),
                )
            )
    return tuple(findings)


def section_key_for_dimension(dimension: str) -> str:
    from pse.application.skill_architect.config import SKILL_SECTION_BY_DIMENSION

    return SKILL_SECTION_BY_DIMENSION.get(dimension, "")


def referenced_resource_paths(content: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(_RESOURCE_REF.findall(content)))
