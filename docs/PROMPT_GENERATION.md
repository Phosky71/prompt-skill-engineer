# Prompt generation, review, and optimization

**English** | [Español](es/PROMPT_GENERATION.md)


## Scope

The **Prompt Architect** flow: from a closed interview, it generates a professional prompt, reviews it with deterministic rules and with the model, proposes reviewable optimizations, and versions each application. It **does not generate skills or suites** and does not execute the generated prompt.

The principle holds: the model proposes JSON; the application validates, normalizes, and applies. Nothing is written to the artifact without explicit acceptance.

## Flow

```text
Closed interview
  -> generate prompt (validation + bounded repair)
  -> versioned Markdown artifact
  -> deterministic review
  -> AI review (opt-in via the TUI V button)
  -> proposals with diff
  -> accept / reject
  -> apply accepted
  -> new version + deterministic revalidation
  -> export (explicit path)
```

Generation requires a `completed` session. If the specification is not sufficient, it is only allowed when the interview was explicitly closed with `closed_with_pending` or with `allow_pending=True` in the API.

## Template and sections

Sections live as data in `application/prompt_generation/config.py`:

| Key | Title | Required | Specification dimension |
|---|---|---|---|
| `role` | Role | Yes | — |
| `context` | Context | If there is a confirmed audience | `audience` |
| `objective` | Objective | Yes | `objective` |
| `inputs` | Inputs | If there are confirmed inputs | `inputs` |
| `instructions` | Instructions | Yes | — |
| `output_format` | Output format | If there are confirmed outputs | `outputs` |
| `constraints` | Constraints | If there are confirmed constraints | `constraints` |
| `examples` | Examples | Only if there are examples | `examples` |
| `quality_criteria` | Quality criteria | If there is confirmed quality | `quality` |

The model receives the allowed list and the required keys for that specification. It cannot add sections outside the template. A section without specification items is not generated; it is not filled with invented data.

Templates versioned as package resources:

- `prompts/system_v1.md` and `prompts/user_v1.md` for generation.
- `prompts/review_system_v1.md` and `prompts/review_user_v1.md` for review.
- Version recorded on each generation (`template_version`).

## Structured contract

`PromptGenerationOutput` includes `title`, `sections`, and `variables`. Each section provides `key`, `title`, `content`, and `item_ids`.

Application validations:

- allowed keys and required sections present;
- no duplicate keys and no empty sections (Pydantic);
- all `item_ids` exist in the session's specification;
- no section uses pending items as facts;
- every confirmed item of a mapped dimension is covered by at least one section;
- declared variables have valid names and no duplicates.

If the JSON or semantics fail, it is retried with bounded feedback (`prompt_max_repair_attempts`). If exhausted, `PromptModelError` is returned and no artifact is created.

## Traceability

Each persisted section stores the UUIDs of the items that support it. The UI shows the trace (`section: dimension:state`) and the report warns about inferred or pending items. The trace is **not embedded in the deliverable Markdown**: it is metadata in SQLite. The prompt contains only professional content.

The artifact is `prompts/<session_id>.md`, of type `prompt`, with author `PSE`, origin `model`, and template note. It is versioned with `ArtifactStore`; a version is never overwritten.

## Deterministic linter

The report combines deterministic rules and AI findings. The deterministic part checks:

- required sections present and non-empty;
- duplicate or undeclared sections;
- total and per-section length (`prompt_max_chars`, `prompt_max_section_chars`);
- unresolved markers (`TODO`, `TBD`, `PENDIENTE`, `FIXME`), `${...}` expressions, and `{{...}}` variables used without being declared or declared without being used;
- identical paragraphs of 80+ characters in different sections;
- simple contradictions: English/Spanish language, include/do not include examples, cite/do not cite sources, lists/no lists;
- secrets with known formats, requests to execute commands, and exfiltration;
- coverage of confirmed items and traceability of inferred (warning) and pending (error) items;
- references to nonexistent specification items.

**Limits:** it does not evaluate fine semantics, real quality of the instructions, or contradictions that do not fit the rules. Those checks belong to AI review and human review. It also does not verify that a section's text literally mentions the traced item; it checks the coverage declared by the model.

## AI review

When the session has an attached approved context package (including a
date-free project scan package built from `pse context`), prompt generation and
AI review append the exact approved package text to the user prompt as
delimited untrusted data. Before every provider call the context gate checks
approval, preview hashes, active project, and `never_send`; each attempt is
recorded in the metadata-only send log with purpose, package/scan hashes,
provider, model, sizes, and status. With no attached package the prompts are
unchanged.

`PromptReviewOutput` returns findings with category, severity, section, exact fragment, justification, and optional proposed change. The application:

- discards findings that reference nonexistent sections or fragments that are not literally in the section;
- adds an informational finding with the number of discards;
- combines deterministic and AI findings in a single report with `source` per finding;
- saves the report with its findings and allows retrieving it.

## Proposals and application

Each AI finding with `proposed_text` can become a `PromptProposal`: section, original text, proposed text, justification, findings motivating it, and state (`proposed`, `accepted`, `rejected`, `obsolete`, `applied`).

When applying:

1. the artifact's current hash is required to match the one from generation;
2. accepted proposals, existing section, and **exactly one** occurrence of the original text are checked;
3. overlaps between ranges in the same section are rejected;
4. a `pending` iteration is created with the expected hash;
5. a new version is saved with `ArtifactStore`;
6. proposals and iteration are marked as applied and the generation is updated;
7. the linter is re-run and a new deterministic report is saved.

The `prompt_max_optimization_iterations` limit prevents loops. An interruption between 4 and 6 is reconciled on startup: if the current hash matches the expected one, the iteration is marked applied; otherwise it is marked failed and no partial version is created.

## Manual editing and export

- `adopt_manual_edit` detects that the canonical file differs from its recorded version and adopts it as a **new version** with user origin. No history is lost.
- Export requires an explicit path, an existing directory, a destination that is neither a directory nor a symlink, and does not overwrite without `overwrite=True`. It is written with a temporary file and `os.replace`.
- By default, the TUI exports to `<data_dir>/exports/prompt-<session_id>.md` if the field is left empty.

## Recovery

`PromptService.reconcile()` runs on startup, after `ArtifactStore.reconcile()`:

- `pending` generations: if the current artifact matches the expected hash, it is marked `generated`; otherwise `failed`;
- `pending` iterations: logically applied if the hash matches; otherwise `failed`.

`ArtifactStore` guarantees there are no half-written files or versions. An interruption may leave pending metadata, but not a corrupt artifact.

## Providers

`ProviderPromptModel` adapts the existing `AIProvider` to the `PromptModel` port. There is no streaming, tool calling, or native structured outputs. The `fake` provider generates deterministic responses from the specification for generation and review, and accepts per-scenario scripts (`scripts={marker: (...)}`) for adversarial tests.

Reflection Beam has not been verified live: there is no key in the environment. Tests do not use the network.

## Limits and pending work

- The final prompt of a skill is not generated or reviewed.
- There is no free-form prompt editing from the TUI (only adopted external edits).
- AI review depends on the provider; its findings are not considered objective truth.
- The deterministic linter is deliberately conservative and limited.
- Export does not offer an interactive overwrite confirmation dialog; the API requires `overwrite=True` and the UI reports the conflict.
