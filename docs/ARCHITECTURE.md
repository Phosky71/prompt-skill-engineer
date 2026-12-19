# Architecture

**English** | [Español](es/ARCHITECTURE.md)


## Style

Local-first modular monolith with ports and adapters architecture. UI, use cases, domain, persistence, and AI providers are separated. Dependencies point toward the domain.

## Layers

| Layer | Responsibility | Allowed dependencies |
|---|---|---|
| `domain/` | Entities, invariants, enums, errors, pure paths, redaction, dimensions, and sufficiency rules | Standard library and Pydantic |
| `application/` | Ports, pagination, `ArtifactStore`, session recovery, interview, prompts, skills, and imported skill optimization | `domain` |
| `intelligence/` | Neutral AI contracts, registry, adapters, and `InterviewModel`/`PromptModel` bridges | `domain`, Pydantic, httpx in the adapter |
| `infrastructure/` | Configuration, logging, SQLite, migrations, and repositories | `domain`, `application`, `intelligence` where applicable |
| `interface/` | Textual, screens, CLI, and error hook container | Textual, `bootstrap`, domain |
| `bootstrap.py` | Composition root: configuration, logging, DB, store, sessions, and UI | All layers |

Rules verified in `tests/test_architecture.py`:

- `domain` does not import Textual, SQLite, `aiosqlite`, httpx, `pydantic-settings`, or external layers.
- `application` does not import infrastructure, UI, intelligence, or SDKs.
- `intelligence` does not import infrastructure or UI.
- The UI contains no business rules or direct SQLite access.

`ArtifactStore` uses `pathlib`, `hashlib`, `difflib`, `tempfile`, `os.replace`, and JSON; it does not import infrastructure. It receives a `TransactionManager` structurally implemented by `Database`.

## Startup flow

1. `pse.interface.app.main` parses `--version`, `--data-dir`, and the `doctor`, `backup`, `restore`, and `context` subcommands. `context` is dispatched before loading `Settings` (it does not read `PSE_*`, does not use providers or network, and does not touch the database); the rest constructs `Settings` and, if the configuration is invalid, prints a comprehensible error to `stderr` and exits with code 2.
2. `PSEApp(settings)` is created; the Textual error boundary is installed in a single module (`interface/textual_compat.py`).
3. `PSEApp.on_mount` runs `bootstrap.startup(settings)`:
   - creates directories;
   - configures logging;
   - opens SQLite with `foreign_keys=ON`, WAL, `synchronous=FULL`, `busy_timeout=5000`, and `quick_check(1)`;
   - if the existing database has an older schema, creates a verified backup before migrating;
   - applies migrations up to schema 9;
   - builds repositories;
   - creates `ArtifactStore` and runs `reconcile()`;
   - creates `SessionRecoveryService`;
   - builds the interview and prompt models over the configured provider (without making requests);
   - creates `InterviewService`, `PromptService`, `SkillArchitectService`, `SkillOptimizerService`, `SuiteArchitectService`, and `ProjectKnowledgeService`, and runs reconciliation of prompts, skills, imports, suites, and knowledge;
   - returns `ApplicationContext`.
4. The `MainMenuScreen` screen shows the seven sections; all are functional.
5. `PSEApp.on_unmount` closes the SQLite connection and the provider models.

If initialization fails, the TUI shows `ErrorScreen` with a safe message and the log path. A traceback is never shown on screen. The private Textual hook is encapsulated and has a contract test that fails explicitly if the API changes; if it disappears at runtime, the issue is logged and Textual's default shutdown is used as a fallback.

## Configuration and logging

`Settings` is a Pydantic Settings `BaseSettings`. Precedence and variables are in [`CONFIGURATION.md`](CONFIGURATION.md). Derived paths (`database_path`, `artifacts_dir`, `logs_dir`) are computed from `data_dir`.

The `pse` logger writes to `logs_dir/pse.log` with 1 MB rotation and 5 backups. Console output is opt-in (`stderr`). `RedactingFormatter` masks known secrets and common patterns, including tracebacks.

## Persistence

SQLite stores metadata and references. Artifacts are regular files under `artifacts_dir`, with immutable internal snapshots. Details in [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md).

Current schema (migration 9):

| Table | Contents |
|---|---|
| `schema_migrations` | Schema version control |
| `projects` | Project: id, name, description, timestamps |
| `sessions` | Session: project, title, `kind`, `role`, status, timestamps |
| `artifacts` | Project, optional session, type, title, canonical path, `current_version` |
| `artifact_versions` | Number, snapshot path, SHA-256, size, author, origin, reason, date |
| `session_specifications` | Session, `SpecificationState` as JSON, update |
| `interview_sessions` | Initial idea, last turn, closure, and specification artifact |
| `interview_turns` | User/assistant turns, action, status, changes, and traceability |
| `interview_questions` | Questions by dimension, priority, and status |
| `interview_contradictions` | Involved items, description, status, and resolution |
| `prompt_generations` | Session, artifact/version, template, provider, sections, traces, and hashes |
| `prompt_reviews` | Combined deterministic/AI report as JSON |
| `prompt_proposals` | Proposed change, justification, findings, and status |
| `prompt_iterations` | Optimization iteration, applied proposals, and expected hash |
| `skill_imports` | Import: session, generation, artifact, origin, hash, and report |
| `skill_analyses` | Analysis run, provider/model, tokens, and report |
| `skill_suites` | Suite definition as JSON, version, status, and dates |
| `skill_suite_versions` | Immutable versions of the complete definition |
| `skill_suite_reviews` | Joint validations, verdict, and findings |
| `skill_suite_impacts` | Impact reports and classification |
| `skill_suite_changes` | Coordinated change sets, status, and rollback error |
| `knowledge_profiles` | Project state and context policy |
| `knowledge_types` | Configurable knowledge types |
| `knowledge_entries` | Entries, status, validity, hashes, and versioned artifact |
| `knowledge_entry_versions` | Historical metadata for each edit |
| `knowledge_links`, `knowledge_relations` | Validated links and typed relationships |
| `knowledge_imports` | Import jobs, report, and recovery |
| `knowledge_context_packages` | Packages, source kind/label/scan hash, budget, masked text, and hashes |
| `knowledge_sends`, `knowledge_usages` | Send audit (including scan hash) and usage traceability |
| `knowledge_session_contexts` | Package attached to a session |
| `knowledge_proposals`, `knowledge_analyses` | Reviewable proposals and analyses |
| `knowledge_search` | Normal index; optional FTS5 |

Rules:

- UUIDs as text; ISO 8601 UTC timestamps.
- Foreign keys enabled; cascades from project to sessions/artifacts/versions and from session to interview, turns, questions, and contradictions; from generation to reports, proposals, and iterations.
- `UNIQUE(project_id, relative_path)`, `UNIQUE(artifact_id, version_number)`, specification PK by session, and `UNIQUE(session_id, sequence)` on turns.
- Repositories with `add`, `get`, `update`, `delete/upsert`, and paginated listings.
- Versions are **append-only**: they are not updated or deleted from the ports. This protects the history; the store does not expose version deletion.
- Pagination with `Page[T]` (`items`, `total`, `limit`, `offset`, `has_more`); maximum limit 200. Non-paginated listings are not used in the UI.

### Migrations

`infrastructure/database/migrations.py` contains an ordered tuple. Migrations 1, 2, and 3 **are not modified**. Migration 4 adds the generation, report, proposal, and iteration tables; migration 5 adds the Skill Architect tables and `sessions.kind`; migration 6 adds `sessions.role`, imports, analyses, and preservation columns in proposals. `apply_migrations`:

1. Opens `BEGIN IMMEDIATE`.
2. Creates/reads `schema_migrations`.
3. Checks contiguity and that the schema is not newer than the code.
4. Runs each migration and records its row in the same transaction.
5. Commits; any failure rolls everything back.

Tests cover empty database, idempotent repetition, rollback, gaps, future schema, migration from each schema 1-9 with data, `integrity_check` and `foreign_key_check`, rejection of newer databases without modifying them, and restoration after a migration failure.


## Maintenance and packaging

`infrastructure/backups.py` uses SQLite's online API to create
consistent copies. By default it creates a portable ZIP with the database,
current files, and snapshots of artifacts referenced by the snapshot, plus a
manifest with format/app/schema version, date, sizes, SHA-256, and recorded
hashes. Consistency is checked file by file against the database; if a
concurrent write separates them, it retries a bounded number of times and fails
without publishing the backup. `--db-only` backups and pre-migration backups
are database-only (migrations do not modify files) and use the legacy
`.sqlite3` format.

Restore validates the manifest, paths, limits, hashes, SQLite integrity, and
database/artifact coherence before touching anything; rejects future schemas;
creates a full `pre-restore` backup; replaces with a recovery journal
(`.restore-journal.json`) that startup rolls back if the process dies halfway;
migrates older schemas with their prior backup; and reconciles `ArtifactStore`.
ZIPs are validated against zip-slip, absolute paths, `..`, symbolic links,
Windows reserved names, unexpected entries, and size/entry-count limits.

`infrastructure/doctor.py` opens the database with `mode=ro`, `query_only=ON`,
and `immutable=1` when there is no pending WAL, so it does not create
`-wal`/`-shm`; it checks integrity, foreign keys, artifacts against their hashes,
pending journals, FTS5, provider, present credentials (without value), logs,
latest backup (date, full/partial type, and rotation), pending restore journal,
and data size. `--repair` is the only write action and requires confirmation.

The package is built with Hatchling. The version is read from
`src/pse/__init__.py`; templates, `app.tcss`, and `py.typed` ship inside the
wheel and are loaded with `importlib.resources`. The MIT license is declared
with PEP 639 (`license`/`license-files`) and ships in `.dist-info/licenses/LICENSE`
and in the sdist. `tests/test_packaging.py` builds the wheel and sdist and
verifies resources, version, entry point, and absence of junk. Clean
installation is tested outside the repository on Python 3.11–3.14 from both
artifacts with `scripts/smoke_installation.py`.

## Project context (`pse context`)

`application/context.py` implements a read-only scanner that walks the project
without following symlinks or junctions, validates paths and names (reusing
`RESERVED_SEGMENTS` and `FORBIDDEN_CHARACTERS` from `domain.paths`), applies
`ImportLimits` limits, excludes sensitive files, masks secrets with
`redact_knowledge`, and renders deterministic Markdown with a tree, omissions,
and prioritized contents. `interface/cli_context.py` translates options, writes
UTF-8 to `stdout` or `--output`, and maps errors to codes 0/2/3/4/5/6/7. It does
not import intelligence, infrastructure, or network; `resolve_inside_root` in
`application/paths.py` is shared with `ArtifactPathResolver`. Product details
and options are in [`CLI.md`](CLI.md) and ADR-049 in [`DECISIONS.md`](DECISIONS.md).

## Domain model

Immutable Pydantic models, `extra="forbid"`, UTC timestamps, and UUID4. They are in [`DOMAIN_MODEL.md`](DOMAIN_MODEL.md). The model includes `ArtifactVersion.size_bytes/author/origin` and `SessionSpecification`, interview entities, generation, report, proposal, and iteration entities (`domain/prompt.py`), `SessionKind` and skill entities (`domain/skill.py`), `SessionRole`, imports, analyses, and comparison (`domain/skill_optimizer.py`), suite and impact entities (`domain/suite.py`), and knowledge, context, and audit entities (`domain/knowledge.py`).

The interview engine is documented in [`INTERVIEW_ENGINE.md`](INTERVIEW_ENGINE.md), the prompt flow in [`PROMPT_GENERATION.md`](PROMPT_GENERATION.md), the skill flow in [`SKILL_ARCHITECT.md`](SKILL_ARCHITECT.md), imported skill optimization in [`SKILL_OPTIMIZER.md`](SKILL_OPTIMIZER.md), suite composition in [`SKILL_SUITE.md`](SKILL_SUITE.md), and persistent knowledge in [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).

## Provider abstraction

`intelligence/types.py` defines `ChatMessage`, `ChatRequest`, `ChatResponse`, `TokenUsage`; `AIProvider` is a `Protocol`. The registry includes `fake` (deterministic, offline) and `reflection` (HTTP, non-streaming). `ProviderInterviewModel` and `ProviderPromptModel` adapt an `AIProvider` to the application ports and normalize content, provider, model, `request_id`, and tokens.

Models are constructed at startup, but **no request is made** until the user starts an interview or the prompt flow. If the Reflection key is missing, startup still works and the UI indicates that the provider is unavailable. Errors and timeouts are normalized; `CancelledError` is propagated. Details in [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Interface

`PSEApp` is a Textual `App[None]`. The menu uses `ListView`; Prompt Engineering chains interview list, creation, conversation, specification panel, and prompt workspace (generation, review, proposals, diff, export, and history). History & Versions chains paginated lists of artifacts and versions, content viewer, and diff. No sections remain pending; `PendingScreen` is kept only as an internal safeguard. `ErrorScreen` supports going back when the error occurs inside a stateful flow.

There is no web frontend or HTTP server.

## Security and privacy

- Imported content is treated as data and never executed.
- The entire project is not sent to providers. The interview limits context to the idea, specification, open questions/contradictions, and bounded history; generation sends specification and template; review sends specification and prompt; the optimizer sends only the imported skill, trimmed and with secrets masked.
- Credentials only in environment/`.env`; never in SQLite, logs, or screens.
- Secrets are masked in logs, UI, and context sent to the provider; the local imported copy keeps the original so identity is not lost.
- Artifact paths are resolved inside the root and symlinks that escape are rejected.
- Externally modified files are not overwritten: they are reported as an integrity error.
