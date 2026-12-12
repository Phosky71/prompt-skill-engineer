from __future__ import annotations

import pytest

from pse.application.interview.ports import InterviewModelRequest
from pse.application.interview.schemas import InterviewModelOutput
from pse.intelligence.interview_model import ProviderInterviewModel
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import FakeProvider


@pytest.mark.asyncio
async def test_provider_interview_adapter_wraps_fake() -> None:
    provider = FakeProvider(ProviderConfig(name="fake"))
    model = ProviderInterviewModel(provider, model="fake-model")
    try:
        response = await model.complete(
            InterviewModelRequest(
                system_prompt="PSE_INTERVIEW",
                user_prompt="Idea",
            )
        )
    finally:
        await model.aclose()
    assert response.provider == "fake"
    assert response.model
    assert response.request_id
    assert response.prompt_tokens is not None
    output = InterviewModelOutput.model_validate_json(response.content)
    assert output.analysis


@pytest.mark.asyncio
async def test_provider_interview_adapter_aclose_is_safe() -> None:
    model = ProviderInterviewModel(FakeProvider(ProviderConfig(name="fake")))
    await model.aclose()
    await model.aclose()
