# Reflection Beam Integration

**English** | [Español](es/REFLECTION_BEAM.md)


## Status

PSE includes a **Chat Completions-only adapter, without streaming**, on top
of the official Reflection API. No real call has been made: the development
environment has no configured credentials (`PSE_AI_API_KEY` and
`REFLECTION_API_KEY` are absent; re-verified on 2026-12-17). The official
documentation was reviewed again on **December 17, 2026**: the
`https://api.reflection.ai/openai/v1` base, `POST /chat/completions`,
`Authorization: Bearer`, model `Beam-1.0-501B-A23B`, OpenAI-style errors,
`x-request-id`, `Retry-After`, and `x-should-retry` are still current.

Since version 0.10.0 there is also the generic `openai_compatible` provider
([`PROVIDERS.md`](PROVIDERS.md)). The `reflection` provider remains **intact and
separate**: it keeps its specific handling of `reasoning_content`/`reasoning_effort`,
retention headers, and error translation; it has not been reworked as an
`openai_compatible` configuration to avoid risking its behavior. Both resolve
the key in the same order: `PSE_AI_API_KEY` (environment/configuration) > system
credential store for profile `reflection@api.reflection.ai` > none; the value
never appears in reports or logs.

The interview engine uses that adapter through `ProviderInterviewModel` for the
adaptive interview. `ProviderPromptModel` handles prompt generation and review,
imported skill analysis reuses it with trimmed context and masked secrets, and
knowledge and proposal analysis always start from an approved and logged
context package; knowledge is not sent by any other route.
There is still no live verification: the default provider is `fake` and the
tests do not use the network.

## Verified in official documentation

Sources:

- <https://developers.reflection.ai/quickstart>
- <https://developers.reflection.ai/api-overview>
- <https://developers.reflection.ai/api-reference/overview>
- <https://developers.reflection.ai/api-reference/chat/create-a-chat-completion>
- <https://developers.reflection.ai/models>
- <https://developers.reflection.ai/errors>

Cross-checked data (documentation re-verified on **2026-12-12**):

| Element | Verified value |
|---|---|
| OpenAI-compatible endpoint | `https://api.reflection.ai/openai/v1` |
| Create chat completion | `POST /openai/v1/chat/completions` |
| Authentication | `Authorization: Bearer <API key>` |
| Content-Type | `application/json` (required; without it, HTTP 415) |
| Model | `Beam-1.0-501B-A23B` |
| Context / output | 1M context tokens / 128K max output (per the models page) |
| Messages | `messages[]` with `role` and `content`; the model is text-only |
| Relevant parameters | `temperature`, `max_completion_tokens`, `reasoning_effort` (`low`, `medium`, `high`, `xhigh`, `max`), `stream`, `stream_options` |
| Response | `choices[0].message.content`, `reasoning_content`, `finish_reason`; `usage` with `prompt_tokens`, `completion_tokens`, `total_tokens`, and `completion_tokens_details.reasoning_tokens` |
| Request identifier | `x-request-id` header (and `id` in the body) |
| Errors | Body `{"error": {"message", "type", "param", "code"}}` |
| Rate limit | HTTP 429; `Retry-After`; `x-should-retry: false` when retrying is not appropriate |
| Retention | `reflection-data-retention` header (`zero`, `standard`, `contributor`) |

Additionally, the documentation states that:

- Beam reasoning cannot be disabled; `reasoning_effort` controls its intensity.
- In multi-turn conversations, previous `assistant` messages must return
  `reasoning_content`; if missing, the API may respond with 400. The
  `Reflection-Missing-Reasoning-Strategy` header (`default`/`auto`) exists, but
  it is not used by the adapter.
- Model endpoints, streaming, tool calling, and structured outputs exist. **They
  are not implemented yet.**
- `reflectionbeam.org` is a third-party site and was not used as an
  implementation source.

## What the adapter implements

`src/pse/intelligence/providers/reflection.py`:

- Builds `POST {base_url}/chat/completions` with `Authorization: Bearer` and JSON.
- Sends `model`, `messages`, `temperature`, `max_completion_tokens`, and
  `reasoning_effort` when present.
- Forwards `reasoning_content` from assistant messages if the caller provides it.
- Normalizes the response to `ChatResponse` (content, model, `request_id`,
  `finish_reason`, reasoning, and usage).
- Translates HTTP errors into the PSE hierarchy:
  - 401/403 → `ProviderAuthenticationError`
  - 429 → `ProviderRateLimitError` (with `Retry-After`)
  - remaining 4xx → `ProviderRequestError`
  - 5xx → `ProviderResponseError`
  - invalid JSON or missing `choices` → `ProviderResponseError`
- Translates timeouts to `ProviderTimeoutError` and network failures to
  `ProviderNetworkError`.
- Lets `asyncio.CancelledError` propagate.
- Does not log the key, authorization headers, or message content.
- Accepts an injected `httpx.AsyncClient` for offline tests (`httpx.MockTransport`).

Configuration: `PSE_AI_PROVIDER=reflection`, `PSE_AI_API_KEY=<key>` (or a key
saved with `pse provider set` for the Reflection profile); `PSE_AI_BASE_URL`
and `PSE_AI_MODEL` have verified defaults and are subject to common URL
validation. `PSE_AI_API_KEY` is not stored in SQLite or logged. The Reflection
adapter has not been modified in 0.10.0 except for common key resolution and
`Settings` URL validation.

## Use in the interview

`intelligence/interview_model.py` sends the versioned system prompt (including
the JSON contract) and the turn prompt, and normalizes the response to
`InterviewModelResponse`. JSON is validated with Pydantic in the application; it
does not rely on the provider's native structured outputs. If the provider
returns non-JSON text, the application attempts bounded repair and, if it fails,
preserves the user's turn so it can be retried.

The full project is not sent: only the initial idea, specification, dimensions,
open questions/contradictions, and limited history. The model's sufficiency
suggestion does not decide closure.

## Use in prompt generation and review

`intelligence/prompt_model.py` sends the generation template with the
specification (or the review template with the specification and the prompt) and
normalizes the response to `PromptModelResponse`. The application validates the
JSON with Pydantic, repairs at most `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` times, and
normalizes errors. No `response_format` or native structured outputs from the
provider are used. Tests use `fake` with responses derived from the
specification and per-scenario scripts; it has not been tested with real Beam.

## What is not implemented / pending verification

| Pending item | Reason |
|---|---|
| Real API call | No credentials in the development environment; results are not invented |
| Multi-turn interview verification with Beam | Depends on the real call and on provider retries/reasoning |
| Minimal connectivity/structure/error verification | Implemented as `pse doctor --verify-provider` (also with `openai_compatible`); **not executed** without a key |
| Generation/review verification with Beam | No key; the full flow was only tested with `fake` |
| Native structured outputs | The interview uses JSON in the prompt + Pydantic validation; the provider's `response_format` is not used |
| SSE streaming | Documented by Reflection (`stream: true`, `data: [DONE]`), out of scope for the adapter |
| Tool calling | Documented; will be implemented when a use case requires it |
| Structured outputs / JSON Schema | Documented; pending |
| List/query models | Documented (`GET /openai/v1/models`); pending to validate the organization's available model |
| Retries with backoff and `Retry-After` | The adapter exposes the data, but does not retry automatically |
| `Reflection-Missing-Reasoning-Strategy` | Need to decide whether to use `auto` for histories without reasoning or reject explicitly |
| `x-session-affinity` / `x-session-id` | Useful for prompt caching; not implemented |
| Data retention | The `reflection-data-retention` header is not propagated to the UI |
| Real organization limits | Depend on the account and plan; must be verified with a real key |
| Anthropic-compatible endpoint | Not used; the project chose OpenAI-compatible |
| Images | Beam is text-only; not supported |

## Opt-in verification

With a real key in the environment:

```powershell
$env:PSE_AI_PROVIDER = "reflection"
$env:PSE_AI_API_KEY = "<key>"
pse --data-dir <data> doctor --verify-provider
```

The command makes three minimal requests: connectivity/authentication (response
"OK"), structured generation validated against a Pydantic schema, and a request
with an invalid model to check error mapping. It reports latency, tokens, and
`request_id`; it never shows the key or the content. It is not part of the test
suite and is not run at application startup.

## Security criterion

- Project context is not sent automatically.
- The provider is constructed at startup, but no request is made until the user
  starts or answers an interview, generates/reviews a prompt, or analyzes an
  imported skill.
- The sent context is bounded and visible in the engine documentation.
- Any send must be explicit, bounded, and traceable per turn/generation.
- Errors show safe messages; technical detail remains in the redacted log.
