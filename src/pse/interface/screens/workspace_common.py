"""Shared read-only widgets for prompt, skill and optimizer workspaces."""

from __future__ import annotations

import difflib
from collections.abc import Sequence

from rich.text import Text

from pse.domain.prompt import FindingSeverity, FindingSource, PromptFinding, PromptProposal
from pse.domain.redaction import redact_text


def review_text(
    findings: Sequence[PromptFinding],
    *,
    empty_message: str = "Sin informe de revisión.",
) -> Text:
    text = Text()
    if not findings:
        text.append(empty_message + "\n", style="dim")
    for source, label in (
        (FindingSource.DETERMINISTIC, "DETERMINISTA"),
        (FindingSource.AI, "IA"),
    ):
        selected = [item for item in findings if item.source is source]
        text.append(f"{label} ({len(selected)})\n", style="bold")
        if not selected:
            text.append("  (sin hallazgos)\n", style="dim")
        for finding in selected:
            style = {
                FindingSeverity.ERROR: "red",
                FindingSeverity.WARNING: "yellow",
                FindingSeverity.INFO: "cyan",
            }[finding.severity]
            location = finding.file_path or finding.section or "global"
            if finding.line_start is not None:
                location = f"{location}:{finding.line_start}"
            text.append(f"  [{finding.severity.value}] ", style=style)
            text.append(f"{finding.category.value} · {location}\n")
            text.append(f"    {finding.justification}\n", style="dim")
            if finding.excerpt:
                text.append(f"    «{redact_text(finding.excerpt)[:180]}»\n", style="italic")
    return text


def proposal_label(proposal: PromptProposal) -> str:
    category = proposal.category.value if proposal.category is not None else "change"
    flag = " ⚠" if proposal.requires_confirmation else ""
    return (
        f"[{proposal.status.value}] {category} · {proposal.section} · "
        f"{proposal.justification[:80]}{flag}"
    )


def diff_text(proposal: PromptProposal | None) -> Text:
    text = Text()
    if proposal is None:
        text.append("Selecciona una propuesta para ver su diff.", style="dim")
        return text
    diff = difflib.unified_diff(
        redact_text(proposal.original_text).splitlines(),
        redact_text(proposal.proposed_text).splitlines(),
        fromfile="original",
        tofile="propuesta",
        lineterm="",
    )
    for line in diff:
        style = "red" if line.startswith("-") else "green" if line.startswith("+") else ""
        text.append(f"{line}\n", style=style)
    return text


__all__ = ["diff_text", "proposal_label", "review_text"]
