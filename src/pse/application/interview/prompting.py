"""Provider prompt construction with bounded, delimited context."""

from __future__ import annotations

import json
from string import Template

from pydantic import ValidationError

from pse.application.interview.config import InterviewConfig
from pse.application.interview.prompt_loader import InterviewPromptTemplates
from pse.domain.i18n import t
from pse.domain.interview import (
    Contradiction,
    ContradictionStatus,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
    QuestionStatus,
    TurnStatus,
)
from pse.domain.models import SpecificationState


class InterviewPromptRenderer:
    """Render versioned interview prompts without leaking project context."""

    def __init__(
        self,
        *,
        prompts: InterviewPromptTemplates,
        config: InterviewConfig,
        schema: str,
    ) -> None:
        self._prompts = prompts
        self._config = config
        self._schema = schema

    @property
    def version(self) -> str:
        return self._prompts.version

    def system_prompt(self) -> str:
        return Template(self._prompts.system).safe_substitute(
            language=self._config.language,
            schema=self._schema,
        )

    def user_prompt(
        self,
        *,
        interview: InterviewSession,
        state: SpecificationState,
        turns: tuple[InterviewTurn, ...],
        questions: tuple[InterviewQuestion, ...],
        contradictions: tuple[Contradiction, ...],
        user_turn: InterviewTurn,
        feedback: str,
    ) -> str:
        prior = [
            turn
            for turn in turns
            if turn.id != user_turn.id and turn.status is TurnStatus.COMPLETED
        ]
        omitted = max(0, len(prior) - self._config.history_limit)
        visible = prior[-self._config.history_limit :]
        lines: list[str] = []
        if omitted:
            lines.append(
                f"{omitted} earlier turns omitted; the full confirmed specification "
                "is included above."
            )
        for turn in visible:
            lines.append(f"{turn.role.value}/{turn.action.value}: {self.as_data(turn.content)}")
        if not lines:
            lines.append(
                t("extra3.application.interview.prompting.InterviewPromptRenderer.user_prompt.001")
            )
        dimensions = [dimension.model_dump(mode="json") for dimension in self._config.dimensions]
        repair_note = (
            "\nPREVIOUS ATTEMPT WAS REJECTED. Fix it and return valid JSON:\n"
            f"{self.as_data(feedback)}"
            if feedback
            else ""
        )
        open_questions = [
            {
                "dimension": question.dimension,
                "text": question.text,
                "status": question.status.value,
            }
            for question in questions
            if question.status in {QuestionStatus.ASKED, QuestionStatus.OPEN}
        ]
        open_contradictions = [
            {
                "dimension": contradiction.dimension,
                "description": contradiction.description,
                "item_ids": [str(item_id) for item_id in contradiction.item_ids],
            }
            for contradiction in contradictions
            if contradiction.status is ContradictionStatus.OPEN
        ]
        return Template(self._prompts.turn).safe_substitute(
            turn_number=user_turn.sequence,
            language=self._config.language,
            idea=self.as_data(interview.initial_idea),
            specification=self.as_data(
                json.dumps(state.model_dump(mode="json"), ensure_ascii=False)
            ),
            dimensions=self.as_data(json.dumps(dimensions, ensure_ascii=False)),
            history="\n".join(lines),
            user_message=self.as_data(user_turn.content),
            open_questions=self.as_data(json.dumps(open_questions, ensure_ascii=False)),
            open_contradictions=self.as_data(json.dumps(open_contradictions, ensure_ascii=False)),
            repair_note=repair_note,
        )

    @staticmethod
    def as_data(value: str) -> str:
        """Prevent data from closing structural prompt delimiters."""
        return value.replace("<<<", "< < <").replace(">>>", "> > >")

    @staticmethod
    def repair_feedback(error: Exception) -> str:
        messages: list[str] = []
        if isinstance(error, ValidationError):
            for detail in error.errors(include_url=False):
                messages.append(f"{'.'.join(map(str, detail['loc']))}: {detail['msg']}")
        else:
            messages.append(str(error))
        return "\n".join(messages)[:4_000]
