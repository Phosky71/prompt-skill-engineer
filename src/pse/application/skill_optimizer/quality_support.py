"""Shared helpers for deterministic skill quality analysis."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
)
from pse.domain.redaction import redact_text

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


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
