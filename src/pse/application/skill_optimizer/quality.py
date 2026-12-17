"""Deterministic quality analysis for imported skill files."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from uuid import uuid4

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
from pse.application.skill_optimizer.quality_support import (
    _deduplicate,
    _finding,
    _headings,
    _line_of,
    _normalize,
    _paragraphs,
    _prose_lines,
    _section_of,
    score_findings,
)
from pse.domain.i18n import t
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    PromptFinding,
)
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
                justification=t("quality.missing_skill_md"),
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
                justification=t(
                    "application.skill_optimizer.quality.analyze_skill_files.001",
                    p1=frontmatter.error,
                ),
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
                justification=t("application.skill_optimizer.quality.analyze_skill_files.002"),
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
                justification=(t("application.skill_optimizer.quality.analyze_skill_files.003")),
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
                justification=(
                    t(
                        "application.skill_optimizer.quality.analyze_skill_files.004",
                        p1=limits.max_description_chars,
                    )
                ),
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
                justification=t("application.skill_optimizer.quality.analyze_skill_files.005"),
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
                justification=t("application.skill_optimizer.quality.analyze_skill_files.006"),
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
                    justification=t("application.skill_optimizer.quality.analyze_skill_files.007"),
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
                        justification=t(
                            "application.skill_optimizer.quality.analyze_skill_files.008"
                        ),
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
                    justification=t(
                        "extra3.application.skill_optimizer.quality.analyze_skill_files.001"
                    ),
                    file_path=file.path,
                    line_start=_line_of(file.content, offset),
                )
            )
        for pattern, category, message in (
            (_DESTRUCTIVE, FindingCategory.SECURITY, t("quality.destructive_command")),
            (
                _REMOTE_EXEC,
                FindingCategory.SECURITY,
                t("application.skill_optimizer.quality.analyze_skill_files.009"),
            ),
            (
                _CODE_EXEC,
                FindingCategory.SECURITY,
                t("application.skill_optimizer.quality.analyze_skill_files.010"),
            ),
            (
                _EXFILTRATION,
                FindingCategory.SECURITY,
                t("application.skill_optimizer.quality.analyze_skill_files.011"),
            ),
        ):
            for match in pattern.finditer(file.content):
                findings.append(
                    _finding(
                        report_id,
                        category=category,
                        severity=FindingSeverity.WARNING,
                        target=file.path,
                        excerpt=match.group(0),
                        justification=message
                        + t("extra.application.skill_optimizer.quality.analyze_skill_files.001"),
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
                        justification=t(
                            "application.skill_optimizer.quality.analyze_skill_files.012"
                        ),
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
                    justification=(
                        t(
                            "application.skill_optimizer.quality.analyze_skill_files.013",
                            p1=ambiguous.group(0),
                        )
                    ),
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
                        justification=t(
                            "application.skill_optimizer.quality.analyze_skill_files.014"
                        ),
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
                        justification=t(
                            "application.skill_optimizer.quality.analyze_skill_files.015",
                            p1=previous[0],
                        ),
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
                                t(
                                    "application.skill_optimizer.quality.analyze_skill_files.016",
                                    p1=other_file,
                                    p2=other_line,
                                    p3=ratio,
                                )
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
        if "scope" in key
        or t("application.skill_optimizer.quality.analyze_skill_files.017") in key
        or "ambito" in key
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
                justification=t("application.skill_optimizer.quality.analyze_skill_files.018"),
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
                justification=t("application.skill_optimizer.quality.analyze_skill_files.019"),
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
                justification=t("application.skill_optimizer.quality.analyze_skill_files.020"),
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
                    justification=t(
                        "extra.application.skill_optimizer.quality.analyze_skill_files.002"
                    ),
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
                    justification=t("application.skill_optimizer.quality.analyze_skill_files.021"),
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
                    justification=t(
                        "extra.application.skill_optimizer.quality.analyze_skill_files.003"
                    ),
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
                justification=t("application.skill_optimizer.quality.analyze_skill_files.022"),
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
                    justification=t("application.skill_optimizer.quality.analyze_skill_files.023"),
                    file_path="SKILL.md",
                    line_start=current_line,
                )
            )

    return _deduplicate(tuple(findings))


__all__ = ["AnalysisLimits", "analyze_skill_files", "score_findings"]
