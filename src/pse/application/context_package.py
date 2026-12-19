"""Build budgeted, deterministic project context packages from the pse context scanner."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace

from pse.application.context import (
    ContextOptions,
    build_project_context,
    render_context,
    resolve_project_root,
)
from pse.application.knowledge.security import redact_knowledge
from pse.domain.errors import ContextPathNotFoundError, KnowledgeError
from pse.domain.i18n import t

PROJECT_CONTEXT_PURPOSE = "project_context"
SCAN_OPEN_MARKER = "<<<PSE_PROJECT_CONTEXT>>>"
SCAN_CLOSE_MARKER = "<<<END_PSE_PROJECT_CONTEXT>>>"
_MAX_TASK_PREVIEW = 60
_MAX_LABEL_PREVIEW = 40


@dataclass(frozen=True, slots=True)
class ProjectContextPackageContent:
    """Rendered project scan package and its reproducible source metadata."""

    rendered_text: str
    scan_hash: str
    source_label: str
    omitted_summary: str
    truncated: bool
    scan_chars: int


def _escape_untrusted(value: str) -> str:
    return (
        value.replace("<<<", "< < <")
        .replace(">>>", "> > >")
        .replace("PSE_PROJECT_CONTEXT", "PSE PROJECT CONTEXT")
    )


def _preview(value: str, limit: int) -> str:
    clean = value.strip()
    if limit <= 0:
        return ""
    if len(clean) <= limit:
        return clean
    if limit <= 3:
        return clean[:limit]
    return clean[: limit - 3] + "..."


def _wrap_scan(
    *,
    scan: str,
    source_label: str,
    scan_hash: str,
    task: str,
    allowed_chars: int,
) -> tuple[str, bool, int]:
    safe_task = _escape_untrusted(redact_knowledge(task))
    safe_label = _escape_untrusted(source_label)
    header = t("knowledge.project_context.header")
    notice = t("knowledge.project_context.notice")
    suffix = "\n" + SCAN_CLOSE_MARKER + "\n"
    prefix = ""
    available = -1
    fallback_steps = (
        (_MAX_TASK_PREVIEW, _MAX_LABEL_PREVIEW, True),
        (40, 20, True),
        (20, 10, True),
        (0, 0, True),
        (0, 0, False),
    )
    for task_limit, label_limit, include_notice in fallback_steps:
        task_preview = _preview(safe_task, task_limit)
        label_preview = _preview(safe_label, label_limit)
        lines = [header]
        if include_notice:
            lines.append(notice)
        lines.extend(
            (
                t("knowledge.project_context.task_line", p1=task_preview),
                t(
                    "knowledge.project_context.source_line",
                    p1=label_preview or "-",
                    p2=scan_hash,
                ),
                "",
                SCAN_OPEN_MARKER,
            )
        )
        prefix = "\n".join(lines) + "\n"
        available = allowed_chars - len(prefix) - len(suffix)
        if available >= 0:
            break
    if available < 0:
        raise KnowledgeError(
            "The package budget is too small for the project context package.",
            user_message=t("knowledge.project_context.budget_too_small"),
        )
    scan_body = _escape_untrusted(scan)
    if scan_body.endswith("\n"):
        scan_body = scan_body[:-1]
    truncated = len(scan_body) > available
    if not truncated:
        body = scan_body
    else:
        marker = t("knowledge.project_context.truncated")
        if available <= len(marker):
            body = marker[:available]
        else:
            keep = available - len(marker) - 1
            body = (scan_body[:keep].rstrip() + "\n" + marker) if keep > 0 else marker[:available]
            if len(body) > available:
                body = marker[:available]
    rendered = prefix + body + suffix
    if len(rendered) > allowed_chars:
        raise KnowledgeError(
            "The project context package exceeded its character budget.",
            user_message=t("knowledge.project_context.budget_too_small"),
        )
    return rendered, truncated, len(scan_body)


def build_project_context_package_content(
    path: str,
    *,
    task: str,
    budget_chars: int,
    budget_tokens: int,
    options: ContextOptions | None = None,
) -> ProjectContextPackageContent:
    """Scan *path* read-only and render a date-free package within budget."""
    raw_path = str(path).strip()
    if not raw_path:
        raise ContextPathNotFoundError(
            "A project path is required.",
            user_message=t("knowledge.project_context.path_required"),
        )
    clean_task = task.strip()
    if not clean_task:
        raise KnowledgeError(
            "A context task is required.",
            user_message=t("knowledge.project_context.task_required"),
        )
    if budget_chars < 1 or budget_tokens < 1:
        raise KnowledgeError(
            "The package budget must be positive.",
            user_message=t("knowledge.project_context.budget_too_small"),
        )
    allowed_chars = min(budget_chars, budget_tokens * 4)
    if allowed_chars < 1:
        raise KnowledgeError(
            "The package budget is too small for the project context package.",
            user_message=t("knowledge.project_context.budget_too_small"),
        )
    root = resolve_project_root(raw_path)
    source_label = root.name or "."
    scan_options = replace(
        options or ContextOptions(),
        include_date=False,
        project_label=source_label,
    )
    result = build_project_context(root, options=scan_options)
    scan_markdown = render_context(result)
    scan_hash = hashlib.sha256(scan_markdown.encode("utf-8")).hexdigest()
    rendered, truncated, scan_chars = _wrap_scan(
        scan=scan_markdown,
        source_label=source_label,
        scan_hash=scan_hash,
        task=clean_task,
        allowed_chars=allowed_chars,
    )
    omitted_files = sum(1 for item in result.omitted if not item.is_directory)
    omitted_dirs = sum(1 for item in result.omitted if item.is_directory)
    masked_files = sum(1 for item in result.files if item.masked)
    summary_parts: list[str] = []
    if omitted_files or omitted_dirs:
        summary_parts.append(
            t(
                "knowledge.project_context.omitted_summary",
                p1=omitted_files,
                p2=omitted_dirs,
            )
        )
    if masked_files:
        summary_parts.append(t("knowledge.project_context.masked_summary", p1=masked_files))
    if truncated:
        summary_parts.append(
            t(
                "knowledge.project_context.budget_summary",
                p1=len(rendered),
                p2=budget_chars,
                p3=budget_tokens,
            )
        )
    return ProjectContextPackageContent(
        rendered_text=rendered,
        scan_hash=scan_hash,
        source_label=source_label,
        omitted_summary="; ".join(summary_parts)[:4_000],
        truncated=truncated,
        scan_chars=scan_chars,
    )


__all__ = [
    "PROJECT_CONTEXT_PURPOSE",
    "ProjectContextPackageContent",
    "build_project_context_package_content",
]
