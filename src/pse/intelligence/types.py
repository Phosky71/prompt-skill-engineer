"""Provider-independent request and response types."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class ChatRole(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class ReasoningEffort(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"
    MAX = "max"


MessageText = Annotated[str, StringConstraints(min_length=1)]


class ChatMessage(BaseModel):
    """One conversation message in provider-neutral form."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    role: ChatRole
    content: MessageText
    reasoning_content: str | None = None


class ChatRequest(BaseModel):
    """A single chat completion request.

    Timeouts and cancellation are transport concerns: providers accept an
    optional timeout override and let ``asyncio.CancelledError`` propagate.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    messages: tuple[ChatMessage, ...] = Field(min_length=1)
    model: str | None = Field(default=None, min_length=1, max_length=200)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_completion_tokens: int | None = Field(default=None, gt=0)
    reasoning_effort: ReasoningEffort | None = None


class TokenUsage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    reasoning_tokens: int | None = Field(default=None, ge=0)


class ChatResponse(BaseModel):
    """Normalised provider response; no provider-specific payload is exposed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    content: str
    provider: str
    model: str
    request_id: str | None = None
    finish_reason: str | None = None
    reasoning_content: str | None = None
    usage: TokenUsage | None = None
