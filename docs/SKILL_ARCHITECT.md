# Skill Architect

**English** | [Español](es/SKILL_ARCHITECT.md)


Skill Architect creates portable skills from its own interview, validates them,
reviews them, proposes improvements, and exports them as editable files. It
does not share the final prompt data model: it reuses the application machinery
(interview, provider, artifacts, proposals, and UI) and maintains an internal
skill model independent of the destination format.

## Flow

```text
Skill interview
  -> sufficient specification and confirmed consequences
  -> validated structured generation
  -> deterministic linter + AI review
  -> proposals with diff
  -> atomic application of a new version
  -> export to SKILL.md + resources
```

The session is marked with `SessionKind.SKILL`. Legacy sessions remain
`SessionKind.PROMPT`, so Prompt Engineering does not change behavior. Listings,
repositories, and screens filter by type.

## Interview

Skill dimensions live in `application/skill_architect/config.py`:

| Dimension | Generated section | Required |
| --- | --- | --- |
| `purpose` | Purpose | Yes |
| `responsibilities` | Responsibilities | Yes |
| `scope` | Scope | Yes |
| `triggers` | When to use | Yes |
| `inputs` | Inputs | Yes |
| `outputs` | Outputs | Yes |
| `tools` | Tools | Yes |
| `constraints` | Constraints | Yes |
| `dependencies` | Dependencies | Yes |
| `examples` | Examples | No |
| `quality` | Quality criteria | Yes |
| `risks` | Risks | Yes |

`instructions` is always required as a synthesis section, but has no
dimension of its own: it is built from responsibilities, scope, and
activation.

Sufficiency is deterministic and decided by the application, not the model.
Closure requires coverage of mandatory dimensions, no open contradictions, and
no critical pending items. The interview persists every turn and can be closed
with pending items explicitly; in that case generation requires the
`allow_pending` option.

## Generation

The model returns strict JSON (`SkillGenerationOutput`):

- `skill_id`, `name`, `description`.
- `sections[]` with `key`, `title`, `content`, and `item_ids`.
- `resources[]` with `path`, `content`, and `kind`.

Main validations:

- `skill_id` must be kebab-case.
- Invented or repeated sections are not allowed.
- Each section must reference existing, confirmed items.
- Every confirmed item of a used dimension must be covered.
- Resources may only live in `references/`, `templates/`, or `scripts/`.
- Paths are validated with `ArtifactPath`; there is no traversal.
- Scripts are forced to `kind=script`.

If the JSON or validation fails, it is retried up to `skill_max_repair_attempts`
times with a bounded repair message. Generation saves the specification
snapshot (`spec_snapshot_hash`) and the versioned manifest with per-file hashes.

## Linter

`application/skill_architect/linter.py` is deterministic and executes nothing.
It detects:

- Structure: frontmatter, required sections, unknown sections, lengths,
  empty or excessive `description`.
- Coverage and traceability: pending or inferred items used as facts,
  confirmed items without coverage.
- Resource risks: secrets, destructive commands, remote execution,
  `eval`/`exec`, exfiltration, and references to nonexistent resources.
- Duplicate paragraphs across sections, placeholders, and sentinels
  (`TODO`, `TBD`, `FIXME`, `PENDIENTE`).

Scripts are inert: they are written as text and never executed.

## Review, proposals, and iterations

Review combines deterministic findings and AI findings. AI findings are
discarded if they point to a nonexistent section or resource; if they propose
text identical to the original, they become informational without a proposal.
When the session has an attached approved context package, skill generation and
AI review include its exact approved text as delimited untrusted data and the
context gate validates approval, hashes, active project, and `never_send` while
logging each provider attempt in the metadata-only send log.

Proposals are saved with `PromptProposal` and shown with a diff. Before
applying:

- The original text is checked to still exist exactly once.
- Obsolete or ambiguous proposals are detected.
- `skill_max_optimization_iterations` is respected.
- The manifest is saved as a new, atomic version.
- If the artifact was edited outside the application, it is blocked with
  `PromptArtifactEditedError`.

Recovery (`reconcile`) resolves pending generations and iterations after an
unexpected shutdown: it confirms those matching the current manifest and marks
those that do not as failed.

## Export

The service writes `<destination>/SKILL.md` and the resources at their relative
paths. Before moving the temporary directory:

- Rejects destinations that are files or symlinks.
- Requires the parent directory to exist.
- Does not overwrite an existing destination unless `overwrite=True`.
- Verifies the resolved path and the hash of each file.
- If anything fails, restores the previous directory.

The interface asks for confirmation (`Ctrl+E`) before overwriting. The OpenCode
format and paths are documented in
[`SKILL_FORMAT.md`](SKILL_FORMAT.md).

## Persistence

Migration 5 adds:

- `sessions.kind` (`prompt` or `skill`).
- `skill_generations`
- `skill_reviews`
- `skill_proposals`
- `skill_iterations`

Migrations 1–4 are not modified. The canonical manifest is saved at
`skills/<session_id>/manifest.json` via `ArtifactStore`.

## Interface

- Main menu → **Skill Creation**: lists skill sessions, allows creating a new
  interview, and resuming.
- `F5` in a skill interview generates or opens the workspace.
- `SkillWorkspaceScreen`:
  - `G`: generate or regenerate.
  - `V`: review (deterministic + AI).
  - `O`: create proposals.
  - `A` / `D`: accept or reject the selected proposal.
  - `Ctrl+A` / `Ctrl+D`: accept or reject all.
  - `Ctrl+S`: apply accepted proposals.
  - `M`: adopt a manual edit of the manifest.
  - `E`: export; `Ctrl+E`: confirm overwrite.
  - `H`: history; `Ctrl+X`: cancel the current task.

## Status

Skill Architect is implemented and tested with a deterministic fake provider,
with no network by default. Skill Optimization works on an
imported copy; see [`SKILL_OPTIMIZER.md`](SKILL_OPTIMIZER.md).

Verification with the real Reflection Beam is pending a
`PSE_AI_API_KEY`/`REFLECTION_API_KEY` key; it does not block the local flow.

Pending in later phases: Skill Suite and Project Knowledge.
