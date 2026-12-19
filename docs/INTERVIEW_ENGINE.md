# Adaptive Interview Engine

**English** | [Español](es/INTERVIEW_ENGINE.md)


## Scope

PSE implements the **Prompt Architect interview engine**; the subsequent workspace handles generation, review, and optimization. The interview ends in a living, traceable specification; the final prompt is generated in the prompt workspace.

The engine is deterministic in its business decisions. The language model **only proposes JSON**; the application validates, normalizes, and applies every proposal. An invalid response never modifies the specification.

## Components

| Path | Responsibility |
|---|---|
| `domain/specification.py` | Dimensions as data, transition rules, and sufficiency calculation |
| `domain/interview.py` | Interview session, turns, questions, contradictions, and changes |
| `application/interview/engine.py` | `InterviewService` facade |
| `application/interview/base.py` | Construction, projects, loading, and shared helpers |
| `application/interview/validation.py` | Deterministic validation of proposals, questions, and sufficiency |
| `application/interview/prompting.py` | Prompt rendering with bounded context and delimiter escaping |
| `application/interview/turn_operations.py` | Starting, answering, and retrying turns |
| `application/interview/state_operations.py` | Confirmations, closure, resolution, resumption, and Markdown artifact |
| `application/interview/markdown.py` | Specification rendering |
| `application/interview/schemas.py` | Pydantic `InterviewModelOutput` contract |
| `application/interview/ports.py` | `InterviewModel`, `InterviewRepositories`, and request/response DTOs |
| `application/interview/prompts/` | Versioned `system_v1.md` and `turn_v1.md` templates bundled as package resources |
| `infrastructure/repositories/interview_sqlite.py` | Persistence of turns, questions, contradictions, and interview session |
| `intelligence/interview_model.py` | `InterviewModel` adapter over the existing `AIProvider` |
| `interface/screens/prompt_engineering.py` | Session list, interview creation, and conversation screen |

The application layer depends on its own port (`InterviewModel`) and does not import `intelligence`. The concrete adapter is injected in `bootstrap`.

## Turn flow

1. The user sends a multiline message. It is validated (non-empty, maximum 20,000 characters) and the user turn is persisted together with the update to open questions.
2. The application builds a minimal context: initial idea, full specification, dimensions, open questions and contradictions, and a bounded history (`interview_history_limit`, default 8 turns). The full project, project descriptions, and data unrelated to the interview are not sent.
3. The model receives the versioned templates and returns JSON with `analysis`, `updates`, `contradictions`, `questions`, and `sufficiency_suggested`.
4. The application validates the JSON with Pydantic and applies semantic rules:
   - only references to existing items of the same session;
   - one update per item and no dimension changes;
   - a confirmed item cannot be rewritten or downgraded;
   - the model cannot confirm items or add them as confirmed;
   - contradictions reference two distinct items and are not duplicated;
   - repeated questions are not stored;
   - sufficiency is decided by the domain, not by the model's suggestion.
5. If the output is invalid, it is retried with a bounded repair message (`interview_max_repair_attempts`, default 1). If retries are exhausted, the user turn is preserved, a safe `failed` turn is recorded, and the UI allows retrying.
6. A valid turn is applied in a single transaction: specification, assistant turn with changes, contradictions, question, interview session, and session. Sufficiency is then evaluated.

## Entities

- `InterviewSession`: initial idea, sequence of the last turn, closure reason, and reference to the specification artifact.
- `InterviewTurn`: role (`user`/`assistant`), action (`user_message`, `analysis`, `confirmation`, `rejection`, `resolution`, `forced_close`), state (`completed`/`failed`), content, changes, and traceability (`provider`, `model`, `request_id`, tokens).
- `InterviewQuestion`: dimension, text, priority, state (`open`, `asked`, `answered`, `discarded`), and originating/answering turn.
- `Contradiction`: two or more items involved, description, state (`open`, `resolved`, `dismissed`), and resolution.
- `SpecificationChange`: snapshot of each applied change (`added`, `updated`, `confirmed`, `rejected`) with previous and new state.

The tables are `interview_sessions`, `interview_turns`, `interview_questions`, and `interview_contradictions` (migration 3). All have FKs and cascade deletion from the session/project.

## Sufficiency and closure

Sufficiency is deterministic and computed in `evaluate_sufficiency`:

- every mandatory dimension has at least one **confirmed** item;
- there are no open contradictions;
- pending items in critical dimensions do not exceed `interview_max_critical_pending` (0 by default).

The model's `sufficiency_suggested` is shown for information only; it cannot close the interview. When sufficiency is true, the service saves the specification as a Markdown artifact and marks the session as `completed` with `closure_reason="sufficient"`.

The user can close early with **F3**: a `forced_close` turn is recorded, the artifact is saved, and the session becomes `completed` with `closure_reason="closed_with_pending"`. A closed session accepts no further turns or confirmations.

## Specification artifact

`save_specification` creates or versions a `knowledge_note` artifact at `specifications/<session_id>.md` via `ArtifactStore`:

- sections for confirmed, inferred, pending, open contradictions, and open questions;
- current closure and session data;
- preserves the store's version history;
- the title is limited to 200 characters.

No final prompt is generated. The artifact is a readable and editable specification, not an executable skill.

## Traceability and privacy

Each assistant turn stores provider, model, `request_id`, and tokens when the adapter provides them. No keys, authorization headers, or secrets are stored. UI error messages are safe; technical detail remains in the redacted log. Values entered by the user and the model are escaped so they cannot close the structural delimiters of the prompt; in addition, the system instructions explicitly state that all such content is DATA.

With `ai_provider=fake`, the interview is fully local and deterministic. The fake provider's default script has three chained responses and is intended for tests and demonstration; it does not simulate an intelligent model. If exhausted, it repeats the last response, so a demo session should not be extended indefinitely.

## Interface

**Prompt Engineering** is available in the menu. It includes:

- list of resumable interviews with status and date;
- interview creation with project and multiline initial idea;
- conversation panel and live specification panel;
- sufficiency progress, pending items, and contradictions;
- confirmation/rejection of inferences, retry, cancellation of the current turn, and forced closure;
- activity indicator, visible active provider, and manual specification saving;
- resumption of closed sessions in read-only mode;
- `F5` opens the prompt workspace to generate, review, optimize, export, and view history.

All menu sections are available. Prompt Engineering and Skill Creation accept an approved context package: when starting an interview the package is attached before the first provider call, so every turn—including the first—includes its exact approved text as delimited untrusted data. Curated knowledge packages also preload items as `inferred` with `knowledge_entry_id`; the user confirms or rejects them, and the engine records open contradictions with confirmed knowledge. Project scan packages add no inferred items. Each provider attempt with package content is gated by approval, hashes, active project, and `never_send`, and logged in the metadata-only send log with its purpose and package/scan hashes. The package and entries used are traced when generating the artifact; no knowledge or project context is sent without the approval described in [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).

## Configuration

| Variable | Default | Effect |
|---|---|---|
| `PSE_INTERVIEW_LANGUAGE` | `es` | Language requested in the templates |
| `PSE_INTERVIEW_HISTORY_LIMIT` | `8` | Previous turns included in context (2–50) |
| `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` | `1` | Repair retries per turn (0–3) |
| `PSE_INTERVIEW_MAX_CRITICAL_PENDING` | `0` | Critical pending items tolerated for closure |

## Verification

Tests cover domain rules, migration 3 from schema 2 with data, repositories, multi-turn turns, JSON repair, invalid references, attempts to downgrade confirmed items, repeated questions, instruction injection in the user message, cancellation, resumption, forced closure, and the full TUI flow in headless mode.

No real call to Reflection Beam has been made: there is no key in the environment. The integration remains **unverified live**.
