from __future__ import annotations

from pse.application.interview.prompt_loader import (
    PROMPT_VERSION,
    load_interview_prompts,
)
from pse.application.interview.schemas import InterviewModelOutput


def test_prompt_templates_are_packaged_and_versioned() -> None:
    prompts = load_interview_prompts()
    assert prompts.version == PROMPT_VERSION
    assert "PSE_INTERVIEW" in prompts.system
    assert "$schema" in prompts.system
    assert "$user_message" in prompts.turn
    assert "$open_questions" in prompts.turn
    assert "$open_contradictions" in prompts.turn


def test_schema_is_generated_from_the_application_contract() -> None:
    schema = InterviewModelOutput.model_json_schema()
    assert schema["type"] == "object"
    assert "updates" in schema["properties"]
    assert "questions" in schema["properties"]
    assert "sufficiency_suggested" in schema["properties"]
