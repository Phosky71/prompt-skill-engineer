"""Markdown rendering for the living specification artifact."""

from __future__ import annotations

from pse.domain.i18n import t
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
            lines.append(
                t("extra3.application.interview.markdown.render_specification_markdown.section.001")
            )
        for item in items:
            dimension = item.dimension
            lines.append(f"- **{dimension}**: {item.statement}")
            if item.rationale:
                lines.append(
                    t(
                        "extra5.application.interview.markdown.render_specification_markdown.section.001",
                        p1=item.rationale,
                    )
                )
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
            t("application.interview.markdown.render_specification_markdown.001", p1=session.title),
            "",
            t("application.interview.markdown.render_specification_markdown.002", p1=session.id),
            t(
                "extra5.application.interview.markdown.render_specification_markdown.001",
                p1=interview.initial_idea,
            ),
            "",
            section(t("markdown.spec.confirmed"), SpecificationStatus.CONFIRMED),
            section(t("markdown.spec.inferred"), SpecificationStatus.INFERRED),
            section(t("markdown.spec.pending"), SpecificationStatus.PENDING),
            t("extra4.application.interview.markdown.render_specification_markdown.001"),
            "",
            *(
                contradiction_lines
                if contradiction_lines
                else [t("extra3.application.interview.markdown.render_specification_markdown.001")]
            ),
            "",
            t("extra4.application.interview.markdown.render_specification_markdown.002"),
            "",
            *(
                question_lines
                if question_lines
                else [t("extra3.application.interview.markdown.render_specification_markdown.002")]
            ),
            "",
            t(
                "markdown.spec.closure",
                p1=interview.closure_reason
                or t("extra4.application.interview.markdown.render_specification_markdown.003"),
            ),
        ]
    )
