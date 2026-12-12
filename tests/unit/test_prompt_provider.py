from __future__ import annotations

import json
from uuid import uuid4

import pytest

from pse.application.prompt_generation.ports import PromptModelRequest
from pse.application.prompt_generation.prompt_loader import (
    PROMPT_TEMPLATE_VERSION,
    load_prompt_templates,
)
from pse.application.prompt_generation.schemas import (
    PromptGenerationOutput,
    PromptReviewOutput,
)
from pse.intelligence.prompt_model import ProviderPromptModel
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import (
    GENERATION_MARKER,
    REVIEW_MARKER,
    FakeProvider,
)
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole


def _request(marker: str, user: str) -> ChatRequest:
    return ChatRequest(
        messages=(
            ChatMessage(role=ChatRole.SYSTEM, content=marker),
            ChatMessage(role=ChatRole.USER, content=user),
        )
    )


@pytest.mark.asyncio
async def test_fake_default_generation_is_valid_and_traced() -> None:
    item_id = uuid4()
    specification = json.dumps(
        {
            "items": [
                {
                    "id": str(item_id),
                    "dimension": "objective",
                    "statement": "Revisar propuestas",
                    "status": "confirmed",
                },
                {
                    "id": str(uuid4()),
                    "dimension": "audience",
                    "statement": "Equipo de producto",
                    "status": "confirmed",
                },
            ]
        }
    )
    user = f"<<<SPECIFICATION\n{specification}\nSPECIFICATION>>>"
    provider = FakeProvider(ProviderConfig(name="fake"))
    response = await provider.complete(_request(GENERATION_MARKER, user))
    output = PromptGenerationOutput.model_validate_json(response.content)
    assert {section.key for section in output.sections} >= {"role", "objective", "instructions"}
    assert str(item_id) in {
        str(item_id) for section in output.sections for item_id in section.item_ids
    }


@pytest.mark.asyncio
async def test_fake_default_review_is_valid() -> None:
    sections = json.dumps(
        [
            {
                "key": "instructions",
                "title": "Instrucciones",
                "content": "Sigue las reglas.",
            }
        ]
    )
    user = f"<<<PROMPT_SECTIONS\n{sections}\nPROMPT_SECTIONS>>>"
    provider = FakeProvider(ProviderConfig(name="fake"))
    response = await provider.complete(_request(REVIEW_MARKER, user))
    output = PromptReviewOutput.model_validate_json(response.content)
    assert output.findings
    finding = output.findings[0]
    assert finding.section == "instructions"
    assert finding.excerpt in "Sigue las reglas."
    assert finding.proposed_text


@pytest.mark.asyncio
async def test_fake_scenario_scripts_override_defaults() -> None:
    provider = FakeProvider(
        ProviderConfig(name="fake"),
        scripts={GENERATION_MARKER: ("invalid-json",), REVIEW_MARKER: ('{"findings":[]}',)},
    )
    generation = await provider.complete(_request(GENERATION_MARKER, "x"))
    review = await provider.complete(_request(REVIEW_MARKER, "x"))
    assert generation.content == "invalid-json"
    assert json.loads(review.content) == {"findings": []}


@pytest.mark.asyncio
async def test_provider_prompt_adapter_wraps_fake() -> None:
    model = ProviderPromptModel(FakeProvider(ProviderConfig(name="fake")))
    try:
        response = await model.complete(
            PromptModelRequest(system_prompt="normal", user_prompt="hola")
        )
    finally:
        await model.aclose()
    assert response.provider == "fake"
    assert response.request_id
    assert response.total_tokens is not None


def test_prompt_templates_are_packaged_and_versioned() -> None:
    templates = load_prompt_templates()
    assert templates.version == PROMPT_TEMPLATE_VERSION
    assert "PSE_PROMPT_GENERATOR" in templates.generation_system
    assert "$schema" in templates.generation_system
    assert "PSE_PROMPT_REVIEWER" in templates.review_system
    assert "$sections" in templates.review_user


@pytest.mark.asyncio
async def test_fake_prompt_fallbacks_are_safe() -> None:
    provider = FakeProvider(ProviderConfig(name="fake"))
    bad_spec = await provider.complete(
        _request(GENERATION_MARKER, "<<<SPECIFICATION\nnot-json\nSPECIFICATION>>>")
    )
    parsed = json.loads(bad_spec.content)
    assert parsed["sections"]
    assert parsed["sections"][0]["item_ids"] == []

    for sections_json in ("not-json", "[]", '[{"key":"role","content":""}]'):
        response = await provider.complete(
            _request(
                REVIEW_MARKER,
                f"<<<PROMPT_SECTIONS\n{sections_json}\nPROMPT_SECTIONS>>>",
            )
        )
        assert json.loads(response.content) == {"findings": []}
