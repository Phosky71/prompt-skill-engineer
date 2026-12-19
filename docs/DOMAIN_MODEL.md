# Implemented domain model

**English** | [Español](es/DOMAIN_MODEL.md)


Models live in `src/pse/domain/models.py`, are immutable Pydantic models
(`frozen=True`), reject unknown fields (`extra="forbid"`) and do not depend on
Textual, SQLite, HTTP or SDKs. Pure path logic lives in `domain/paths.py`.

## Common invariants

- UUID4 by default.
- Timestamps with mandatory timezone; normalized to UTC. A timestamp without a
  timezone is invalid.
- `updated_at` cannot be earlier than `created_at`.
- Short texts trimmed, non-empty and at most 200 characters.
- Descriptions/notes trimmed, at most 20,000 characters.
- Corrupt rows when reading SQLite are translated to `PersistenceError`.

## Project

`id`, `name`, `description`, `created_at`, `updated_at`. A project is the
boundary for knowledge, sessions and artifacts.

## Session

`id`, `project_id`, `title`, `kind` (`prompt`/`skill`), `role`
(`interview`/`skill_optimization`), `status` (`active`, `paused`, `completed`,
`archived`), `created_at`, `updated_at`.

The session is resumable through `SessionRecoveryService`, which recovers its
`SessionSpecification`. A session with an interview adds turns, questions and
contradictions; the engine is described in
[`INTERVIEW_ENGINE.md`](INTERVIEW_ENGINE.md).

## Artifact

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | |
| `project_id` | UUID | |
| `session_id` | optional UUID | |
| `kind` | `ArtifactKind` | `prompt`, `skill`, `skill_suite`, `knowledge_note`, `other` |
| `title` | short text | |
| `relative_path` | `ArtifactPath` | Canonical user POSIX path |
| `current_version` | integer ≥ 0 | Updated by `ArtifactStore` in the same transaction as the version |
| `created_at` / `updated_at` | UTC datetime | |

`ArtifactPath` rejects absolute paths, `..`, backslashes, drive prefixes,
`.pse` as the first segment, control characters, `< > : " | ? *`, segments
ending in a dot/space, Windows reserved names and segments longer than 255
characters.

## ArtifactVersion

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | |
| `artifact_id` | UUID | |
| `version_number` | integer > 0 | Unique per artifact |
| `relative_path` | relative path | Internal snapshot in `.pse/history` |
| `content_hash` | hexadecimal SHA-256 | 64 characters; lowercase |
| `size_bytes` | integer ≥ 0 | Actual UTF-8 size |
| `author` | text ≤ 200 | Empty by default in legacy data |
| `origin` | `Provenance` | `user`, `imported`, `model`, `system` |
| `note` | text | Reason for the change |
| `created_at` | UTC datetime | |

Versions are **append-only**: they are never updated or deleted through the
ports. Reverting creates a new version with the previous content and a note
recording the source version.

## Specification state

### SpecificationItem

`id`, `dimension`, `statement`, `status` (`confirmed`, `inferred`, `pending`),
`provenance` (`initial_idea`, `user`, `imported`, `model`, `system`), optional
`confidence` (0–1), optional `source_turn_id`, optional `rationale` and
timestamps. The status does not promote inferences to confirmed facts: only an
explicit user confirmation can do that.

The dimension is a data identifier (`objective`, `audience`, `inputs`, etc.)
defined in `domain/specification.py`; the engine contains no list of topics
hardcoded in logic.

### SpecificationState

Immutable tuple of items with unique identifiers and `confirmed`, `inferred`
and `pending` properties.

### SessionSpecification

`session_id`, `state: SpecificationState`, `updated_at`. It is persisted in
`session_specifications` (state JSON + metadata) and recovered per session.

### Dimensions and sufficiency

`DimensionDefinition` describes key, label, description, suggested question,
requiredness, criticality and order. `evaluate_sufficiency` deterministically
decides whether the specification is complete: confirmed coverage of required
dimensions, zero open contradictions and critical pending items within the
threshold.

### Interview entities

- `InterviewSession`: `session_id`, `initial_idea`, `last_turn_sequence`,
  `closure_reason`, `specification_artifact_id` and timestamps.
- `InterviewTurn`: `session_id`, `sequence`, `role`, `action`, `status`,
  `content`, `changes`, `provider`, `model`, `request_id`, tokens and
  `related_user_turn_id`.
- `InterviewQuestion`: `dimension`, `text`, `rationale`, `priority`, `status`,
  `source_turn_id`, `answered_turn_id` and timestamps.
- `Contradiction`: `dimension`, `item_ids`, `description`, `status`,
  `resolution`, `source_turn_id` and timestamps.
- `SpecificationChange`: `item_id`, `kind`, `dimension`, `from_status` and
  `to_status`.

### Prompt entities

- `PromptSection`: key, title, content and specification UUID supporting the
  section.
- `PromptVariable`: name and description of a `{{name}}` variable.
- `PromptGeneration`: session, project, artifact/version, status, template,
  provider/model/request id/tokens, specification hash, sections, variables and
  content/expected hashes.
- `PromptFinding`: report, origin (`deterministic`/`ai`), category, severity,
  section, excerpt, rationale and optional proposed change.
- `PromptReview`: generation and tuple of findings.
- `PromptProposal`: generation, report, motivating findings, section, original/
  proposed text, rationale and status (`proposed`, `accepted`, `rejected`,
  `obsolete`, `applied`).
- `PromptIteration`: number, status, applied proposals, resulting version and
  expected hash for reconciliation.

### Skill entities

- `SkillFile`: validated relative path, content, SHA-256 and type (`document`,
  `reference`, `template`, `script`).
- `SkillSection`: key, title, content and specification UUID supporting it.
- `SkillGeneration`: session, project, artifact/version, status, template,
  `skill_id`, name, description, sections, files, specification/content hashes
  and provider traceability.
- `SkillExportResult`: skill, destination, file count and manifest hash.
- Reuses `PromptReview`, `PromptFinding`, `PromptProposal` and `PromptIteration`
  for skill reports, proposals and iterations.
- `PromptFinding` adds `file_path`, lines, impact, risk and `behavior_change`.
- `PromptProposal` adds category, impact, risk, explicit confirmation, behavior
  change and base hash.

### Skill Optimizer entities

- `SkillImportReport`: format, skill ID, name, description, accepted/skipped
  files, reasons, warnings, totals and duplicate/change detection.
- `SkillImport`: persisted link between session, generation, artifact, source
  path, hash and status.
- `SkillImportResult`: import result with session, generation, artifact and
  version.
- `SkillAnalysis`: analysis run, report, input hash, provider/model/tokens and
  status.
- `SkillOptimizationPreview`: resulting files/sections, findings and before/
  after score.
- `SkillVersionComparison`: original/current version, diff and applied
  proposals.

### Skill Suite entities

- `SuiteDefinition`: complete composition of a suite with status and version;
  representable even when invalid so the analyzer can report collisions.
- `SuiteMember`: skill with generation, artifact, ID, directory, role,
  responsibilities and optional `pinned_version`.
- `SuiteDependency`, `SuiteContract`, `SuiteInterface` and `SuiteConvention`:
  composition declarations validated jointly.
- `SuiteVersion`: immutable snapshot of a suite definition.
- `SuiteReview` and `SuiteFinding`: deterministic verdict and findings with
  category, severity and origin.
- `SuiteImpactReport`: compatibility classification, direct/indirect
  dependents, touched contracts/conventions and before/after verdicts.
- `SuiteChangeSet`: coordinated changes with status, before/after versions and
  rollback error.
- `SuiteWorkspace` and `SuiteExportResult`: workspace view and verifiable export
  result.

### Project Knowledge entities

- `KnowledgeTypeDefinition`: configurable knowledge type as data; initial types
  include objective, requirement, constraint, architecture decision,
  documentation, glossary, risk and open question.
- `KnowledgeEntry`: project entry with stable key, type, title, tags, status
  (`confirmed`/`inferred`/`pending`), lifecycle status, origin, source, hash,
  artifact and version.
- `KnowledgeEntryVersion`: metadata snapshot per edit; content remains in the
  `ArtifactStore`.
- `KnowledgeLink` and `KnowledgeRelation`: validated links to prompts, skills,
  suites, sessions, artifacts or entries, and `supersedes`, `contradicts`,
  `depends_on` or `derived_from` relations.
- `KnowledgeProjectProfile` and `KnowledgeContextPolicy`: project status,
  allowed types, inclusion of inferred items/secrets, budget and `never_send`.
- `KnowledgeContextPackage`, `KnowledgeContextItem` and `KnowledgeSendLog`:
  curated or project-scan source metadata, approved package, masked text,
  hashes and send audit including `source_scan_hash`.
- `KnowledgeImportJob`, `KnowledgeProposal`, `KnowledgeAnalysis` and
  `KnowledgeUsage`: import, reviewable feedback, analysis and usage
  traceability.

`SpecificationItem` accepts `knowledge_entry_id` and `Contradiction` accepts
`knowledge_entry_id` to trace preloading and contradictions between
specification and knowledge.

## Artifact store

Canonical content and snapshots are regular UTF-8 files. SQLite only stores
paths, hashes, sizes, author/origin, reason and dates. The write strategy,
journal, reconciliation, integrity, diff and revert are in
[`ARTIFACT_STORE.md`](ARTIFACT_STORE.md). Skills are stored as a composite
manifest in `skills/<session_id>/manifest.json`; details are in
[`SKILL_FORMAT.md`](SKILL_FORMAT.md).

## What is not modeled yet

- Prompt/skill ChangeSets integrated with Git.
- Free editing of the prompt or skill from the TUI (only an external edit is
  adopted).
- Import of ZIP, URL, PDF or other knowledge binaries.
