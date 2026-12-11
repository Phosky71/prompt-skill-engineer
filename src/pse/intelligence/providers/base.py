"""Provider port and provider construction options."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from pse.intelligence.types import ChatRequest, ChatResponse


class ProviderConfig(BaseModel):
    """Provider-neutral construction options.

    ``api_key`` is a SecretStr so accidental repr/logging is masked. The value
    is only read inside the provider adapter.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    base_url: str | None = None
    api_key: SecretStr | None = None
    model: str | None = Field(default=None, min_length=1, max_length=200)
    timeout_seconds: float = Field(default=60.0, ge=1.0, le=600.0)
    max_completion_tokens: int | None = Field(default=None, gt=0)


@runtime_checkable
class AIProvider(Protocol):
    """The only interface application services should depend on."""

    @property
    def provider_id(self) -> str: ...

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse: ...

    async def aclose(self) -> None: ...
