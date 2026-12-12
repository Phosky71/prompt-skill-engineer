"""Markdown rendering for the living specification artifact."""

from __future__ import annotations

from pse.domain.interview import (
    Contradiction,
    ContradictionStatus,
    InterviewQuestion,
    InterviewSession,
    QuestionStatus,
)
from pse.domain.models import (
    Session,
    SpecificationState,
    SpecificationStatus,
)


def render_specification_markdown(
    session: Session,
    interview: InterviewSession,
    state: SpecificationState,
    questions: tuple[InterviewQuestion, ...] = (),
    contradictions: tuple[Contradiction, ...] = (),
) -> str:
    def section(title: str, status: SpecificationStatus) -> str:
        items = [item for item in state.items if item.status is status]
        lines = [f"## {title}", ""]
        if not items:
            lines.append("_(sin elementos)_")
        for item in items:
            dimension = item.dimension
            lines.append(f"- **{dimension}**: {item.statement}")
            if item.rationale:
                lines.append(f"  - Motivo: {item.rationale}")
        lines.append("")
        return "\n".join(lines)

    contradiction_lines = [
        f"- **{contradiction.dimension}**: {contradiction.description}"
        for contradiction in contradictions
        if contradiction.status is ContradictionStatus.OPEN
    ]
    question_lines = [
        f"- **{question.dimension}**: {question.text}"
        for question in questions
        if question.status in {QuestionStatus.ASKED, QuestionStatus.OPEN}
    ]
    return "\n".join(
        [
            f"# Especificación del prompt: {session.title}",
            "",
            f"Sesión: `{session.id}`",
            f"Idea inicial: {interview.initial_idea}",
            "",
            section("Confirmado", SpecificationStatus.CONFIRMED),
            section("Inferido", SpecificationStatus.INFERRED),
            section("Pendiente", SpecificationStatus.PENDING),
            "## Contradicciones abiertas",
            "",
            *(contradiction_lines if contradiction_lines else ["_(sin contradicciones abiertas)_"]),
            "",
            "## Preguntas abiertas",
            "",
            *(question_lines if question_lines else ["_(sin preguntas abiertas)_"]),
            "",
            f"Cierre: {interview.closure_reason or 'en curso'}",
        ]
    )
