"""Deterministic project knowledge analysis."""

from __future__ import annotations

import difflib
from collections.abc import Mapping
from uuid import UUID

from pse.application.knowledge.config import KnowledgeConfig
from pse.domain.knowledge import (
    KnowledgeAnalysisCategory,
    KnowledgeAnalysisFinding,
    KnowledgeAnalysisSeverity,
    KnowledgeEntry,
    KnowledgeEntryState,
    KnowledgeEntryStatus,
    KnowledgeFindingSource,
    KnowledgeFreshness,
    KnowledgeRelation,
    KnowledgeRelationKind,
)


def _finding(
    category: KnowledgeAnalysisCategory,
    severity: KnowledgeAnalysisSeverity,
    justification: str,
    *,
    entry_ids: tuple[UUID, ...] = (),
    excerpt: str = "",
) -> KnowledgeAnalysisFinding:
    return KnowledgeAnalysisFinding(
        category=category,
        severity=severity,
        source=KnowledgeFindingSource.DETERMINISTIC,
        entry_ids=entry_ids,
        justification=justification,
        excerpt=excerpt[:20_000],
    )


def analyze_knowledge(
    entries: tuple[KnowledgeEntry, ...],
    contents: Mapping[UUID, str],
    relations: tuple[KnowledgeRelation, ...],
    config: KnowledgeConfig,
    *,
    broken_link_entry_ids: tuple[UUID, ...] = (),
) -> tuple[tuple[KnowledgeAnalysisFinding, ...], int]:
    """Analyse entries without executing or modifying their content."""
    visible = tuple(entry for entry in entries if entry.status is KnowledgeEntryStatus.ACTIVE)
    findings: list[KnowledgeAnalysisFinding] = []
    for entry in visible:
        content = contents.get(entry.id, "")
        if len(content.strip()) < 40:
            findings.append(
                _finding(
                    KnowledgeAnalysisCategory.VAGUE,
                    KnowledgeAnalysisSeverity.WARNING,
                    "La entrada tiene muy poco contenido para ser reutilizable.",
                    entry_ids=(entry.id,),
                    excerpt=entry.title,
                )
            )
        if (
            entry.type_key == "requirement"
            and not entry.details.get("acceptance_criteria", "").strip()
        ):
            findings.append(
                _finding(
                    KnowledgeAnalysisCategory.MISSING_ACCEPTANCE,
                    KnowledgeAnalysisSeverity.WARNING,
                    "El requisito no declara criterios de aceptación.",
                    entry_ids=(entry.id,),
                    excerpt=entry.title,
                )
            )
        if entry.type_key == "architecture-decision":
            missing = [
                key
                for key in ("alternatives", "consequences")
                if not entry.details.get(key, "").strip()
            ]
            if missing:
                findings.append(
                    _finding(
                        KnowledgeAnalysisCategory.INCOMPLETE_DECISION,
                        KnowledgeAnalysisSeverity.WARNING,
                        "La decisión no documenta: " + ", ".join(missing) + ".",
                        entry_ids=(entry.id,),
                        excerpt=entry.title,
                    )
                )
        if entry.freshness is KnowledgeFreshness.POSSIBLY_OBSOLETE:
            findings.append(
                _finding(
                    KnowledgeAnalysisCategory.OBSOLETE,
                    KnowledgeAnalysisSeverity.WARNING,
                    "La fuente cambió; revisa la vigencia antes de reutilizarla.",
                    entry_ids=(entry.id,),
                    excerpt=entry.title,
                )
            )
    for relation in relations:
        if relation.kind is not KnowledgeRelationKind.CONTRADICTS:
            continue
        by_id = {entry.id: entry for entry in visible}
        left = by_id.get(relation.from_entry_id)
        right = by_id.get(relation.to_entry_id)
        if (
            left is not None
            and right is not None
            and left.state is KnowledgeEntryState.CONFIRMED
            and right.state is KnowledgeEntryState.CONFIRMED
        ):
            findings.append(
                _finding(
                    KnowledgeAnalysisCategory.CONTRADICTION,
                    KnowledgeAnalysisSeverity.ERROR,
                    "Dos entradas confirmadas se contradicen.",
                    entry_ids=(left.id, right.id),
                )
            )
    for index, first in enumerate(visible):
        first_content = contents.get(first.id, "")
        for second in visible[index + 1 :]:
            second_content = contents.get(second.id, "")
            if first.content_hash == second.content_hash:
                ratio = 1.0
            elif not first_content or not second_content:
                continue
            else:
                ratio = difflib.SequenceMatcher(
                    None, first_content.casefold(), second_content.casefold()
                ).ratio()
            if ratio >= config.duplicate_similarity:
                findings.append(
                    _finding(
                        KnowledgeAnalysisCategory.DUPLICATE,
                        KnowledgeAnalysisSeverity.WARNING,
                        f"Entradas casi duplicadas (similitud {ratio:.2f}).",
                        entry_ids=(first.id, second.id),
                        excerpt=f"{first.stable_key} / {second.stable_key}",
                    )
                )
    if broken_link_entry_ids:
        findings.append(
            _finding(
                KnowledgeAnalysisCategory.BROKEN_LINK,
                KnowledgeAnalysisSeverity.ERROR,
                "Hay enlaces de conocimiento a entidades que ya no existen.",
                entry_ids=tuple(broken_link_entry_ids),
            )
        )
    present = {entry.type_key for entry in visible}
    for expected, label in (
        ("objective", "objetivo"),
        ("constraint", "restricción"),
        ("architecture-decision", "decisión arquitectónica"),
    ):
        if expected not in present:
            findings.append(
                _finding(
                    KnowledgeAnalysisCategory.GAP,
                    KnowledgeAnalysisSeverity.INFO,
                    f"No hay ninguna entrada de tipo {label}.",
                )
            )
    penalty = sum(
        20
        if item.severity is KnowledgeAnalysisSeverity.ERROR
        else 8
        if item.severity is KnowledgeAnalysisSeverity.WARNING
        else 1
        for item in findings
    )
    return tuple(findings), max(0, 100 - penalty)


__all__ = ["analyze_knowledge"]
