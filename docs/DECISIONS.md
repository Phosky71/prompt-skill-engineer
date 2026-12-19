# Architecture Decisions (ADR)

**English** | [Español](es/DECISIONS.md)


> **Internal document:** repository development notes; not required to use PSE.

## ADR-001: Local terminal application

**Status:** Accepted.

A local TUI is built, not a hosted web service. The flow is personal and file-centric; a web service would add deployment and operations without a demonstrated need.

## ADR-002: Textual for the TUI

**Status:** Accepted.

Textual enables screens, widgets, navigation, and interactive workflows with a rich terminal experience. `textual>=1.0,<2.0` was initially pinned with 1.0.0; after the Phase 9.1 evaluation the current range is `textual>=8.2.8,<9.0` (ADR-046).

## ADR-003: Python 3.11 or higher

**Status:** Accepted.

Python offers the right ecosystem for AI, structured data, and TUIs. The implementation is validated on Python 3.11, 3.12, 3.13, and 3.14 within the allowed range.

## ADR-004: SQLite for metadata and the file system for artifacts

**Status:** Accepted.

SQLite stores application state, sessions, relationships, versions, and references. Prompts and skills are plain, readable, portable files. Durable state and user artifacts are distinct responsibilities.

## ADR-005: Provider-independent AI boundary

**Status:** Accepted.

The domain and application layers are unaware of vendor SDKs or formats. `intelligence` defines a neutral contract and a provider registry; Reflection Beam is the first real adapter and `fake` is the deterministic local provider.

## ADR-006: Suite management as a first-class concept

**Status:** Accepted; implemented in Phase 7 (see ADR-031 to ADR-034).

Suites, dependencies, and shared contracts are modeled explicitly so that a change can be analyzed as a whole. Phase 1 only reserved the conceptual space; Phase 7 implements the graph, joint validation, impact analysis, and change sets.

## ADR-007: `fake` provider by default and opt-in Reflection

**Status:** Accepted.

The default value of `PSE_AI_PROVIDER` is `fake`. This avoids accidental external calls, allows starting without credentials, and makes tests deterministic. Reflection is enabled explicitly with `PSE_AI_PROVIDER=reflection` and `PSE_AI_API_KEY`. Startup does not instantiate any provider.

**Discarded alternative:** using Reflection by default. It would have made a missing key look like a startup failure and increased the risk of unintentional submissions.

## ADR-008: Configuration with Pydantic Settings and explicit precedence

**Status:** Accepted.

`pydantic-settings` is used because the project already included Pydantic and needs typed validation, `SecretStr`, environment/`.env` reading, and an optional TOML file. Precedence is: constructor > environment > `.env` > TOML > defaults. `PSE_CONFIG_FILE` selects the TOML file; `./pse.toml` is used only if it exists. Secrets are never persisted.

## ADR-009: SQLite with explicit transactions and versioned migrations

**Status:** Accepted.

One `aiosqlite` connection per process, `foreign_keys=ON`, WAL, `synchronous=FULL`, `busy_timeout`, and `BEGIN IMMEDIATE` for writes. Migrations run in a single transaction and are recorded in `schema_migrations`; they are idempotent and detect future schemas or gaps.

**Discarded alternative:** using an ORM. For the minimal schema it adds complexity and coupling without solving anything parameterized SQL does not solve.

## ADR-010: Ports with `Protocol` and SQLite adapters

**Status:** Accepted.

Application repositories are structural `Protocol`s. SQLite adapters implement those contracts without the domain importing SQLite. They are demonstrated with projects, sessions, artifacts, versions, and specifications, including update/delete, pagination, round-trip, and reconnection.

## ADR-011: Error hook for Textual 1.x

**Status:** Accepted with controlled risk.

Textual 1.x routes unhandled exceptions to `App._handle_exception`, which by default closes the application. Phase 2 encapsulates the hook in `interface/textual_compat.py`: `PSEApp` does not know the private name, a contract test fails with an explicit message if it disappears or its signature changes, and if the screen handler fails, `App.panic` is used as a fallback. When upgrading to Textual 2.x this module will need to be reviewed and probably removed.

## ADR-012: Strict Phase 1 scope and layer naming

**Status:** Accepted.

Skills, skill optimization, suites, and migration/import are not implemented. The scaffold name `interface/` is kept instead of introducing `ui/`. "Phase 1: Technical foundation" in the contract corresponds to "Phase 0 — Repository foundation"; Phase 2 adds the versioned store; Phase 3 the interview engine; Phase 4 prompt generation, review, and optimization. Skill Architect and later phases remain pending.

## ADR-013: Update, deletion, and pagination

**Status:** Accepted.

Ports have `update` and `delete` for projects, sessions, and artifacts; specifications use upsert-style `save`/`delete`. Listings use `Page[T]` with `items`, `total`, `limit`, `offset`, and `has_more`, validated between 1 and 200 items. Returning full lists was discarded: the UI and recovery must be able to bound work and show totals.

Artifact versions are **append-only** and do not expose update/delete. This is a deliberate exception to guarantee that history is never destroyed; rollback creates a new version. Aggregate deletion exists at the repository level, but `ArtifactStore` and the UI do not delete history.

## ADR-014: Artifact store with journal and reconciliation

**Status:** Accepted.

Files are the source of content; SQLite stores references and metadata. Each version has an immutable snapshot and the canonical artifact is published with `os.replace`. The order is: temp files + `fsync`, journal, snapshot, SQLite transaction, canonical file, journal deletion. Startup reconciliation completes pending publications or removes unregistered snapshots; unregistered internal files are quarantined, not silently deleted.

**Discarded alternatives:** storing content in SQLite (worse portability and export); deleting the previous file before commit (data loss); relying on a nonexistent file/DB transaction without a journal.

## ADR-015: Per-session specification and AI-free recovery

**Status:** Accepted.

`session_specifications` stores serialized `SpecificationState` and `updated_at`, with FK and cascade deletion. `SessionRecoveryService` lists sessions with pagination and returns session + specification. Phase 3 reuses this base and adds the persistent interview in its own tables; recovery remains the only way to load a session.

## ADR-016: Lockfile and CI with Python matrix

**Status:** Accepted.

`uv.lock` is generated with `uv 0.13.14` and CI synchronizes with `uv sync --frozen --extra dev` on Python 3.11–3.14, running tests, ruff, format, and mypy. The workflow is the only CI configuration and has not been executed or published from this environment.

## ADR-017: Read-only iteration in History & Versions

**Status:** Accepted.

The first History UI is read-only and compares a version with the previous one using `difflib`. No editor, arbitrary pair selection, or rollback button is added to keep scope. Rollback exists in `ArtifactStore` with tests and remains pending in the UI.

## ADR-018: Application-owned interview port

**Status:** Accepted.

The application defines `InterviewModel`, `InterviewModelRequest`, and `InterviewModelResponse` in `application/interview/ports.py`. `intelligence/interview_model.py` adapts the existing `AIProvider` to that port. Thus the application layer does not import intelligence, the engine is tested with a scripted model without network, and the provider can be replaced without touching the domain or use cases.

**Discarded alternative:** coupling the engine directly to `AIProvider`. It would have mixed the low-level chat contract with the interview's semantic contract.

## ADR-019: The model proposes JSON and the application validates and applies it

**Status:** Accepted.

Each turn is validated at two levels: Pydantic (`InterviewModelOutput`, strict fields, limits, and UUIDs) and application semantic rules (existing references, dimensions, transitions, protection of confirmed items, contradictions, and questions). Invalid JSON or a semantically invalid proposal is repaired at most `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` times. If attempts are exhausted, the user turn is preserved and a retryable failed turn is recorded.

The model never writes directly to SQLite, never confirms items, and never decides closure.

## ADR-020: Deterministic sufficiency and dimensions as data

**Status:** Accepted.

Dimensions live in `domain/specification.py` as data (`DimensionDefinition`) and sufficiency is computed from confirmed coverage of mandatory dimensions, open contradictions, and critical pending items. The model's `sufficiency_suggested` is display-only. The user may close earlier; the session becomes `completed` with `closure_reason="closed_with_pending"` and the artifact captures the pending items.

**Discarded alternative:** trusting the model's suggestion for closure. It would have made the result non-reproducible and difficult to audit.

## ADR-021: Versioned templates, minimal context, and Markdown specification

**Status:** Accepted.

System and turn prompts live as package resources (`prompts/system_v1.md`, `prompts/turn_v1.md`), are loaded with `importlib.resources`, and are substituted with `string.Template`. Context is limited to the initial idea, full specification, dimensions, open questions/contradictions, and bounded history. The interview output is saved as a versioned Markdown specification; **the final prompt is not generated** in this phase.

The fake provider includes a deterministic script of three responses for tests and demonstration; it does not aim to simulate a real model.

## ADR-022: Splitting the interview engine into cohesive modules

**Status:** Accepted.
`application/interview/engine.py` remains a facade for `InterviewService`; construction and helpers live in `base.py`, semantic validation in `validation.py`, rendering in `prompting.py`, Markdown in `markdown.py`, turns in `turn_operations.py`, and transitions in `state_operations.py`. No module exceeds ~310 lines. The public API and behavior are preserved; existing tests pass without contract changes.

**Rejected alternative:** keep the monolithic file and add prompt generation to the same module. It would have exceeded 1,500 lines and mixed two flows.

## ADR-023: Generation from a closed specification with a structured contract

**Status:** Accepted.

Generation requires a completed session and, if sufficiency is false, an explicit closure with pending items. The model returns sections with `item_ids`; the application validates keys, requiredness according to confirmed dimensions, references, pending items, and coverage. The template and its sections are versioned data. The trace is stored in SQLite, not embedded in the Markdown.

**Rejected alternative:** generate a free-form Markdown prompt without a contract. It would not allow validating coverage, repairing errors, or auditing traceability.

## ADR-024: Conservative deterministic linter and separate AI review

**Status:** Accepted.

The linter covers structure, lengths, markers, variables, duplication, simple contradictions, safety, and coverage. It does not aim to replace semantic review. The AI review returns findings with exact locations; those referencing nonexistent sections or fragments are discarded and the discard is reported. Both are combined with `source` per finding.

**Rejected alternative:** use only the model to decide whether the prompt is valid. It would have made the result non-reproducible and hard to audit.

## ADR-025: Optimization as proposals with atomic application and reconciliation

**Status:** Accepted.

Each proposal preserves the original text, proposed text, justification, and findings. Only accepted proposals are applied; the original is required to appear once and there must be no overlaps. Before publishing the version, a `pending` iteration is recorded with the expected hash; after the `ArtifactStore` commit it is marked as applied. On startup, a pending iteration is completed if the hash matches or marked as failed. Manual edits are adopted as a new version and never overwritten.

## ADR-026: Internal skill model and OpenCode exporter as an adapter

**Status:** Accepted.

A skill is represented as its own canonical JSON manifest (`pse-skill-manifest`) with files, hashes, and types; `ArtifactStore` versions the bundle atomically. Export translates that model into OpenCode's documented structure (`<skill-id>/SKILL.md` with frontmatter and relative resources). PyYAML is not added: frontmatter is serialized with valid JSON strings and the linter validates only the structures that PSE controls. Thus, a change in the target format is handled in the exporter without touching interview, generation, review, or persistence.

**Rejected alternative:** store OpenCode's Markdown directly as the source of truth. It would have coupled the domain to the external format and made versioning, per-file validation, and detection of external edits harder.

## ADR-027: Skill import as a versioned, read-only copy

**Status:** Accepted.

The Optimizer never edits the imported directory. It scans the path without following symlinks, validates limits, encoding, and names, and saves a composite copy in `ArtifactStore` with origin `imported`. Version 1 is immutable. Reimporting compares hashes: the same content reuses the session; different content creates a new version or session. The original changes only with `confirm_original_overwrite=True`.

**Rejected alternative:** work directly on the original directory. It would have made it impossible to guarantee integrity, rollback, and safe comparison.

## ADR-028: Optimization session via `role`

**Status:** Accepted.

Migration 5 set `CHECK (sessions.kind IN ('prompt','skill'))`. To avoid rebuilding the `sessions` table and all its foreign keys, Phase 6 adds `sessions.role` (`interview`/`skill_optimization`) in migration 6. Imported sessions use `kind=skill` and `role=skill_optimization`, with no interview row, so they do not appear in Skill Creation.

**Rejected alternative:** extend the `CHECK` with a table rebuild. It was considered riskier for an incremental migration and added no behavior.

## ADR-029: AI analysis with untrusted data and local validation

**Status:** Accepted.

Imported content is treated as data and sent delimited, escaped, and trimmed. The prompt explicitly states that internal instructions must not be followed. The Pydantic output is validated against real files, quotes, and lines; false locations are discarded. Secrets are masked before sending and in the UI. If the AI fails, the deterministic report is preserved.

**Rejected alternative:** trust the model to passively ignore the skill's instructions. It is neither demonstrable nor testable.

## ADR-030: Proposals with preservation and revalidation

**Status:** Accepted.

Proposals preserve the base hash, impact, risk, and confirmation flags. The code checks that a security restriction is not removed and that name/description are not changed without flagging a behavior change. Application creates a new version, with a pending iteration and revalidation; a worse score requires confirmation. High-impact proposals require individual confirmation.

**Rejected alternative:** apply AI-generated diffs directly. It would have allowed security restrictions to be degraded without a deterministic barrier.

## ADR-031: Suites as versioned JSON definitions

**Status:** Accepted.

A suite is persisted as a canonical JSON definition validated by Pydantic and an immutable snapshot per version. Editing, reverting, or applying a change creates a new version; an earlier version is never overwritten. Members store `generation_id`, `artifact_id`, and an optional pin. Storing suites in loose files was rejected: composition needs foreign keys, queries, and reconciliation with the rest of the domain.

**Rejected alternative:** a self-installing suite `SKILL.md`. OpenCode does not recognize compositions, and mixing manifests with skills would have made export ambiguous.

## ADR-032: Joint deterministic verification and bounded AI

**Status:** Accepted.

The graph, contracts, interfaces, conventions, responsibilities, and individual linter are evaluated in code. AI may suggest structure and add semantic findings, but these are filtered against real members and contracts and never produce the verdict. Impact classification is also decided by code based on errors, warnings, and simulated revalidation.

**Rejected alternative:** entrust the verdict to the model. It would not be reproducible, auditable, or deterministically testable.

## ADR-033: Coordinated changes with compensated rollback

**Status:** Accepted.

Change sets apply new skill versions in order and then update the suite. If a step fails, already saved versions are reverted and the change set is marked `failed`. On startup, `applying` states are reconciled by attempting to revert each previous version. A single SQLite transaction is not used because versions live in `ArtifactStore` files.

**Rejected alternative:** apply partial changes and leave the suite inconsistent. The requirement is all-or-nothing with preserved history.

## ADR-034: Export with a separate PSE manifest

**Status:** Accepted.

The suite is exported as `<destino>/<skill-id>/SKILL.md` plus resources and a `pse-suite.json` at the root, outside the skills. The manifest describes members, versions, hashes, dependencies, contracts, interfaces, and conventions. OpenCode can register the exported skills, but PSE does not install them or modify their configuration. Publishing uses a temporary directory and backup to avoid leaving a partially written destination.

**Rejected alternative:** include the suite manifest inside each `SKILL.md`. It would duplicate data and break skill portability.

## ADR-035: Knowledge entries as versioned Markdown artifacts

**Status:** Accepted.

Each entry is stored as Markdown in `ArtifactStore`, and its metadata, hashes, status, currency, links, and versions live in SQLite. Editing, reverting, or accepting a proposal creates a new version; an earlier version is never overwritten. The existing journal, integrity, and diff are reused instead of inventing another store.

**Rejected alternative:** content in a SQLite column. It lost readable files, diff, and direct export, and mixed data with the operational database.

## ADR-036: Optional FTS5 search with a deterministic fallback

**Status:** Accepted.

Search attempts to create FTS5; if SQLite does not support it or it fails, it uses the normal table with `LIKE` and the same deterministic ranking. Both paths share the contract, filters, pagination, and reasons. The index stores masked text, not sensitive content. No embeddings or external services are used.

**Rejected alternative:** require FTS5 or add a vector database. The former reduces portability; the latter introduces unjustified privacy, dependency, and latency concerns.

## ADR-037: Approved context package as the only path to the provider

**Status:** Accepted.

Knowledge is selected with explainable ranking, rendered as delimited untrusted data, masked, shown in a preview, and approved with a hash. Sending requires confirmation, an active project, and `never_send=False`; only the context service calls the model, and every attempt is audited. The text sent is the one stored in the package, not a reconstruction.

**Rejected alternative:** add knowledge directly to each flow's prompt. It would have made it impossible to demonstrate what was sent, when, and with what approval.

## ADR-038: Logical deletion of projects and shared artifacts

**Status:** Accepted.

Archiving or deleting a project changes the profile's state and marks its entries as deleted, but preserves the row and does not delete prompts, skills, or suites from the`ArtifactStore`. Those artifacts may belong to several projects and their
physical deletion is out of scope for this phase.

**Discarded alternative:** cascading physical deletion. It would have destroyed
shared artifacts and traceability without an explicit retention policy.

## ADR-039: Knowledge AI only with an approved bundle

**Status:** Accepted.

AI-assisted analysis and proposals receive only the approved bundle. The output
is validated with Pydantic, nonexistent entries/contracts are discarded, secrets
are masked, and the `ai` origin remains visible. Scoring and the final verdict
are computed in code.

**Discarded alternative:** sending all project entries to the model. It
contradicts the principle of minimal context and explicit consent.


## ADR-040: Consistent backup before migrating

**Status:** Accepted.

`pse` uses SQLite's online backup API, not a file copy, to obtain a consistent
snapshot even if WAL has pending pages. Before applying pending migrations to a
database with an older schema, it creates
`backups/pse-<timestamp>-pre-migration-vN.sqlite3`, verifies `integrity_check`,
and rotates backups according to `PSE_BACKUP_KEEP`. If the backup fails, the
migration does not start. Restoration verifies the source, creates a
`pre-restore` copy, and replaces the database only with the application stopped.

**Discarded alternative:** copying `pse.sqlite3` with the file system. It can
capture a half-written state between the database and the WAL and is not
verifiable. Since Phase 9.1 (ADR-045), the full manual backup adds artifacts and
a manifest; this database backup is kept for `--db-only` and for the step prior
to migrating, which does not touch files.

## ADR-041: Single version and packaged resources with Hatchling

**Status:** Accepted.

`src/pse/__init__.py` is the single source of the version; Hatchling reads it
with `[tool.hatch.version]` and the wheel metadata is generated from there. The
`.md` templates and `app.tcss` live inside the package, are loaded with
`importlib.resources`, and a test builds the wheel and sdist to check that no
resource is missing and that caches, databases, or logs do not sneak in.

**Discarded alternative:** duplicating the version in `pyproject.toml` and in the
package. It already produced outdated metadata (`0.1.0`) compared to
`pse --version`.

## ADR-042: Stability through root-cause fixes, random order, and parallelization

**Status:** Accepted.

The suite runs with `pytest-randomly` and `pytest-xdist`. UI waits are based on
observable conditions, not `sleep`; races are fixed in the code (for example,
serializing `_load` of the knowledge listing and restoring the selection). No
retries or `xfail` are used to hide failures. The criterion is 10 consecutive
runs on the primary version and 3 on each of the others, with 0 failures.

**Discarded alternative:** increasing timeouts and retrying tests. It would have
hidden a real UI defect: after a concurrent reload, Archive/Delete had no
selection and remained inert.

## ADR-043: Read-only diagnostics and explicit repair

**Status:** Accepted.

`pse doctor` opens SQLite with `mode=ro` and `query_only`, does not create
directories, and only reports. Artifact reconciliation requires `--repair` and
interactive confirmation. Credentials are reported as present/absent, never by
value. Real provider verification is another opt-in flag (`--verify-provider`)
and is not part of the suite.

**Discarded alternative:** a `doctor` that "fixes everything" on startup. It mixes
diagnostics and writes, and makes it impossible to distinguish a failure from a
repair.

## ADR-044: MIT License

**Status:** Accepted by the user.

The project is distributed under MIT with copyright holder **Antonio Juan
González-Conde Abril** and year 2026. `pyproject.toml` declares `license = "MIT"`
and `license-files = ["LICENSE"]` (PEP 639, supported by Hatchling 1.33.0); no
`License ::` classifier is added to avoid mixing it with the SPDX expression. The
copyright holder can be changed by editing `LICENSE` and the copyright if the
user decides to.

**Discarded alternative:** leaving the license undeclared or using the classic
form `{ file = "LICENSE" }`. The SPDX expression is the current form and
Hatchling 1.33.0 emits it as `License-Expression` and `License-File`.

## ADR-045: Full ZIP backup with manifest and recoverable restoration

**Status:** Accepted.

`pse backup` creates by default a single portable `.zip` with the online SQLite
snapshot, the artifact files referenced by that snapshot, and `manifest.json`
(format, app/schema version, date, sizes, SHA-256, and registered hashes).
Consistency is checked by comparing each file with the database row; if a
concurrent write separates them, it retries in a bounded way and fails without
producing a false backup. Transient journals are not included: the backup
represents a consistent commit point and reconciliation runs after restoring.

Restoration validates format, paths, limits, hashes, SQLite integrity, and
database/artifact consistency before touching anything; it creates a full
`pre-restore` backup, replaces with a recovery journal, and rolls back on
startup if interrupted. Old `.sqlite3` backups and `--db-only` are partial and
are restored with a warning. Pre-migration backups remain database-only because
migrations do not modify files; this is explicitly tested.

**Discarded alternatives:** copying the `artifacts/` directory separately (not
atomic or self-contained), a tar without a manifest (no hash cross-check or
inconsistency detection), and encrypting backups in this phase (out of scope;
documented as a privacy pending item).

## ADR-046: Updating Textual to 8.2.8 with a test shim

**Status:** Accepted after isolated evaluation.

`textual==8.2.8` (latest stable, 2026-06-30) was evaluated in disposable
environments with Python 3.11–3.14: 492 tests passed and 25 failed only because
the tests read `Static.renderable`/`Label.renderable`, removed in Textual 6 in
favor of `.content`. The private hook `App._handle_exception` keeps the signature
`(self, error)` and the contract passes. With a session fixture in
`tests/conftest.py` that exposes the alias only in tests, the suite passes fully
on all four versions and the application code does not change. The range is
raised to `textual>=8.2.8,<9.0`; the previous minimum (1.0.0, 2024) is outside
the range tested with the current lock.

**Discarded alternatives:** keeping `>=1.0,<2.0` (stops receiving fixes and
effectively pins 1.0.0), or updating without a shim (25 test failures due to a
removed API).

## ADR-047: CI actions pinned by SHA, explicit runners, and audit in CI

**Status:** Accepted.

The active Gitea CI uses the explicit runner `ubuntu-latest` and actions pinned
by full SHA verified against the official tags of their repositories, with the
version tag as a comment. References are kept at the stable versions that use
Node 24: `actions/checkout` `v7.0.1`, `astral-sh/setup-uv` `v10.4.2`,
`actions/upload-artifact` `v7.0.2`, and `actions/download-artifact` `v8.0.2`.
All `checkout` checks disable `persist-credentials`; `setup-uv` uses caching
disabled (`enable-cache: false`) to avoid unverified external dependencies;
`download-artifact` v8 fails on an incorrect digest. An `audit` job was added
with `pip-audit==2.10.1` over the locked environment, and the clean install
validates both wheel and sdist. `tests/test_ci_workflow.py` prevents returning
to mutable references or write `permissions`.

**Discarded alternatives:** keeping major tags (`@v4`, `@v6`) allows an action
change to alter CI without review; keeping Node 20 versions leaves out security
fixes; using complex expressions in `runs-on` is not supported by Gitea and
reduces portability.

## ADR-048: Avoiding double initial load when resuming screens

**Status:** Accepted.

Textual 8 emits `ScreenResume` also on the initial push of a screen. Screens
that loaded in `on_mount` and in `on_screen_resume` executed two loads; the
second could overwrite the state displayed after a user action and cause
intermittent timeouts in UI tests (observed in the Python 3.12 matrix).
`ResumeReloadMixin` registers `on_screen_suspend` and only reloads in
`on_screen_resume` if the screen was actually suspended: the initial push loads
once and returning from a child screen reloads as before. A regression test
checks one initial load and one subsequent reload.

**Discarded alternatives:** removing `on_mount` or `on_screen_resume` (losing the
guaranteed initial load or the refresh when returning from child screens) and
adding longer waits to tests (would have hidden the race).

## ADR-049: Read-only `pse context` with deterministic Markdown

**Status:** Accepted.

`pse context` is implemented in two modules: `application/context.py` for
scanning and rendering (no infrastructure, interface, intelligence, or network)
and `interface/cli_context.py` for CLI execution and exit codes. The `context`
branch of `pse.interface.app.main` is dispatched **before** `load_settings`, so
the command does not read `PSE_*`/`pse.toml`, does not construct providers, and
does not depend on external configuration. Project content is always treated as
inert text: there is no `eval`, `exec`, `subprocess`, or importing of project
modules, and the architecture and runtime tests guarantee this.

Existing utilities are reused instead of duplicated: limits and their default
values come from `ImportLimits` (100 files, 200,000 bytes per file, 2,000,000
total bytes, depth 6); secret redaction uses
`redact_knowledge`/`contains_secret` (extended to cover the full PEM block);
reserved names and forbidden characters come from `domain.paths`; and
`resolve_inside_root` was extracted from `ArtifactPathResolver` to share the
containment check after resolving links.

The Markdown output is deterministic except for the UTC date in the header,
which can be omitted with `--no-date`; tree and lists are sorted by path and
contents by context priority (README, metadata, documentation, entrypoints,
rest), with explicit truncation when the budget is exhausted and justified
omissions. The
code fences are widened if the content contains triple backticks. `stdout` is
reconfigured to UTF-8 for Windows consoles and `--output` writes UTF-8 with LF,
without overwriting without `--force`.

Secrets and paths are non-configurable security barriers: sensitive names
(`.env*`, `.envrc`, `*.pem`, `*.key`, `id_rsa*`, credentials, `.ssh`,
`.aws`, `.gnupg`) are always excluded and there is no option to include them;
secrets detected in text files are masked and the path is reported without
showing the value. Symlinks and junctions are not followed (Windows reparse
points are detected), traversal/reserved names/long paths are rejected, a set of
visited directories is kept to prevent loops, and unreadable entries are
skipped without aborting the rest. Binaries are detected by null bytes or
control-character ratio and skipped; invalid UTF-8 is decoded with replacement.
The root `.gitignore` is only interpreted if it uses the documented safe
subset; if it contains negations, `**`, classes, escapes, or is invalid, it is
marked as `not interpreted` without emulating it.

Distinct, documented exit codes: 0 success, 2 arguments/usage, 3 path does not
exist, 4 not a directory, 5 permissions, 6 output already exists without
`--force`, and 7 other I/O error.

**Discarded alternatives:** summarizing the project with an AI provider (the
command must work without network and without configuration), following
symlinks inside the root (larger escape surface and loops), skipping files with
invalid UTF-8 instead of substituting (contradicts the required tolerance),
interpreting the full `.gitignore` with negations and `**` (ambiguity and risk of
false exclusions), silently overwriting `--output`, and allowing secrets to be
included via an option.

**Consequences:** the generated context may contain project data; the user
decides where to paste or save it. The `.gitignore` subset and the absence of
JSON output remain as future improvements, not as implicit behavior.

## ADR-050: `openai_compatible` provider and key in the system secure store

**Status:** Accepted.

The `openai_compatible` provider is added as an independent adapter over the
existing `AIProvider` port. It only implements non-streaming Chat Completions
(`POST /chat/completions`) and the optional `GET /models` query for
verification; it does not implement Responses, streaming, tools, or extensions.
The `reflection` provider **is not** rewritten on top of the generic one: its
adapter retains the specific handling of `reasoning_content`/`reasoning_effort`,
errors, and defaults. Reflection's official documentation, re-verified on
2026-12-17, still uses `https://api.reflection.ai/openai/v1`; converting it to
the generic provider would have changed its behavior without benefit.

The base URL is validated in a pure domain module (`domain/provider_url.py`)
used by `Settings`, the provider, and the CLI: `https` required, `http` only on
loopback or explicitly allowed private networks with a warning, rejection of
embedded credentials, queries, fragments, and full endpoints, and normalization
of the trailing slash. The client uses fixed `verify=True`,
`follow_redirects=False` on client and request, a bounded timeout, and a
maximum response read of 2 MiB; error bodies are not even read, and messages
translate 401/403/404/429/5xx without headers or bodies.

The provider's non-secret configuration is persisted in
`<data_dir>/provider.json` as a lower-priority layer than environment, `.env`,
and TOML, so the current precedence is preserved. Hosts other than Reflection
require the text confirmation `CONFIRMAR` the first time and remain in
`approved_hosts`; the profile never accepts key fields. The key lives in
`PSE_AI_API_KEY` (environment/configuration) or in the system store via
`keyring` (`SERVICE_NAME="pse"`, stable user `<provider>@<host>[:<port>]`).
Resolution is environment/configuration > store > none, and reports show origin
and backend, never the value. Only secure system backends are allowed (Windows
Credential Manager, macOS Keychain, Secret Service/libsecret, KWallet, and
chains whose members are all secure), and `keyrings.alt`, `fail`, null, and
unknown backends are rejected; without a secure backend this is reported and
you can continue with the environment variable. Reads use explicit
`get_password`.

**Discarded alternatives:** storing the key in `.env` or SQLite (contradicts
the requirement not to persist it in plaintext); accepting any keyring backend
(`keyrings.alt` writes in plaintext); using the ambiguous `get_credential`;
reusing the Reflection adapter for the generic provider (would break its
specific contract); allowing `http` on any host or automatic redirects (key
leak); and writing the key as a CLI argument (visible in history and process
list).

## ADR-051: English-first interface with selectable Spanish and packaged catalogs

**Status:** Accepted.

English is the primary language of the application, CLI, generated content,
templates and repository documentation. Spanish remains a complete selectable
language. All user-facing strings live in flat JSON catalogs packaged under
`pse/locales/en.json` and `pse/locales/es.json`; keys are stable dotted names and
messages use named placeholders (for example `{p1}`). No third-party
internationalization dependency is introduced: the catalog loader, formatter and
`ContextVar`-backed active language are implemented in `pse.domain.i18n` with
typed functions.

Language precedence is `--language` > `PSE_LANGUAGE` > `.env` > `pse.toml` >
persisted `<data_dir>/provider.json` > English default. `pse language show`
reports the active code and `pse language set {en,es}` validates and persists the
choice in the non-secret provider profile; invalid values fail clearly (code 2)
without changing persisted state. Missing Spanish translations or formatting
errors never raise: they fall back to English or the raw template and log the
key without logging parameter values. A missing catalog fails safely.

The active language is passed to service configurations so templates,
interview questions, linters, export boilerplate and `pse context` follow it.
Content already stored in SQLite or artifacts is deliberately not rewritten and
no schema migration is added; existing specifications, prompts, skills and
knowledge keep their original language and are rendered by the deterministic
views with the active interface catalog. This limitation is documented.

Tests enforce catalog key and placeholder parity, absence of orphan keys,
static interface literals outside catalogs (with documented limits), bilingual
CLI and headless TUI behavior, deterministic `pse context` in both languages,
and Spanish/English documentation links.

**Discarded alternatives:** pulling a heavy i18n framework (unneeded dependency
and runtime overhead for two locales); generating catalogs at import time or
translating stored content in place (breaks deterministic artifacts and would
require a schema change); storing UI text in code (blocks translation and static
checks); and switching language only through environment variables (no
discoverable persistence or invalid-value feedback).

## ADR-052: Project scan context packages and gated orchestrator context

**Status:** Accepted.

`pse context` stays a standalone read-only scanner with no network, no
provider, and no writes except its explicit output. To use the same scanned
project context in PSE's orchestrator without duplicating the scanner or
weakening consent, a context package gains a second explicit source:
`source_kind=project_scan` with `source_label` and `source_scan_hash`. The TUI
Project Knowledge context package screen accepts an optional local project path
and builds a draft with the existing scanner, always date-free, normalized to
the folder name, strictly within the package's character and token budgets,
and with masked secrets and the existing exclusions. Preview, approval by exact
hash, `never_send`, and the metadata-only send log are preserved.

Migration 9 adds source metadata columns to `knowledge_context_packages` and
`source_scan_hash` to `knowledge_sends`; older rows default to curated
knowledge. A `SessionContextGate` port implemented by Project Knowledge is
injected into interview, prompt, skill, and optimizer services. Before every
provider call that includes an attached package, the gate revalidates status,
`approved_hash == rendered_hash`, content hash, active project, and
`never_send`; it appends the exact stored package text as delimited untrusted
data and logs each attempt with purpose, provider/model, package hash, scan
hash, sizes, and status, never content, paths, or keys. The `fake` provider
remains offline. Skill Optimization sessions created by safe import may attach
an approved package from the source project because their synthetic import
project is not a knowledge project.

**Discarded alternatives:** storing scans as synthetic knowledge entries
(pollutes curated knowledge, truncates to the item limit, and does not
guarantee the total package budget); adding separate CLI package management
and approval flows (duplicate consent surface and risk of bypass); and letting
each flow read package text directly (loses the single approval/hash/privacy
gate and auditability).

## Open decisions

- Real verification of Reflection with an account: available model, quotas, retention, and multi-turn behavior.
- Streaming strategy, tools, native structured outputs, and network retries.
- Skill format profiles and import compatibility.
- Manual editing of the specification/prompt from the UI and item-by-item confirmation.
- Git integration, snapshots, and version comparison.
- Publishing to PyPI/GitHub and remote configuration.
- Additional output formats for `pse context` (JSON/XML) and support for nested `.gitignore` or one with negations; the current safe subset is documented in ADR-049.
- Consent policy and data retention at providers.
- Migration checksums and coordination between multiple processes.
