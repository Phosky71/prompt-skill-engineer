# Changelog

**English** | [Español](es/CHANGELOG.md)

## [Unreleased]

## [0.12.0] - 2026-12-19

### Added

- Project scan context packages: the Project Knowledge context package screen
  accepts an optional local folder, builds a deterministic date-free preview
  from the read-only `pse context` scanner with source label, scan SHA-256,
  package hash, and hard character/token budgets, and preserves preview,
  hash approval, `never_send`, and metadata-only send logging.
- Approved package text feeds interviews (including the first turn), prompt
  and skill generation/review, and skill optimization analysis as delimited
  untrusted data through a validated context gate; `pse context` CLI stays
  read-only with no network, provider, or package writes.

### Changed

- SQLite schema migration 9 adds project scan source metadata columns without
  modifying earlier migrations; existing schema 8 databases migrate to 9 after
  a verified pre-migration backup. Bilingual user/CLI/knowledge documentation
  describes the package and orchestration flow.
- Automatic CI remains on Gitea; the GitHub Actions workflow is manual-only
  (`workflow_dispatch`) with hosted Linux, Windows, and macOS Python 3.11-3.14
  jobs.

### Fixed

- Stabilized flaky backup and UI integration tests: bounded the backup volume
  test workload, added deterministic navigation checks in history UI tests,
  and added worker-completion waits in knowledge UI tests.

## [0.11.0] - 2026-12-17

### Added

- Packaged English/Spanish JSON catalogs (`src/pse/locales/`) with named
  placeholders and safe fallback logging.
- Global `--language {en,es}` option, `PSE_LANGUAGE` support and
  `pse language show|set {en,es}` commands persisting the choice in
  `provider.json` without touching other provider fields.
- ADR-051, bilingual documentation (`docs/es/`, `README.es.md`, renamed
  `docs/USAGE_GUIDE.md`) and language links.

### Changed

- English is the primary language for the interface, CLI, generated content,
  templates, linters, export boilerplate and `pse context`; Spanish is fully
  selectable.
- Settings shows the active language; documentation presents PSE as a local-first
  prompt orchestrator for the terminal with neutral format descriptions.

### Quality (0.11.0)

- Catalog parity/placeholder/orphan checks, static interface literal guard,
  bilingual CLI/TUI/context tests, bilingual documentation and link tests.
- Local matrix Python 3.11-3.14 with >= 96 % coverage, ruff, format, mypy, lock
  check, pip-audit, actionlint, build, twine check and clean installation.



> **Internal document:** repository development notes; not required to use PSE.

All relevant changes to the project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) and semantic versioning.

## [0.10.0] - 2026-12-17

### Added

- Generic `openai_compatible` provider compatible with OpenAI Chat Completions without streaming (`POST /chat/completions`) and optional `GET /models` query for verification (`openai_compatible.py`), reusing the existing `AIProvider` port, registry, limits, and redaction; `fake` and `reflection` keep their behavior.
- Non-secret configuration `PSE_AI_PROVIDER=openai_compatible`, `PSE_AI_BASE_URL`, and `PSE_AI_MODEL`, persisted by `pse provider set` in `<data_dir>/provider.json` (`provider`, `base_url`, `model`, `approved_hosts`) with precedence below environment/`.env`/TOML and never containing the key.
- Strict base URL validation in `domain/provider_url.py`, always applied in `Settings`, provider, and CLI: only `https`; `http` only on loopback (`localhost`, `127.0.0.0/8`, `::1`) or private networks with an explicit warning; rejection of embedded credentials, queries, fragments, and URLs ending in `/chat/completions`, `/responses`, or `/models`; trailing-slash normalization.
- HTTP client hardening: TLS always verified with no option to disable it, redirects not followed, bounded timeout, and response limited to 2 MiB; 401/403/404/429/5xx errors translated into readable messages without repeating bodies or headers.
- Credential store with `keyring>=25.7,<26.0` (`infrastructure/credentials.py`), service `pse` and stable username `<proveedor>@<host>[:<puerto>]`; only secure system backends, explicit rejection of `keyrings.alt`, `fail`, null, and unknown backends; explicit reads with `get_password`; resolution order `PSE_AI_API_KEY` (environment/configuration) > store > none, reporting origin and backend without the value.
- Commands `pse provider set` (interactive with hidden input or `--key-stdin`, no key as an argument), `pse provider show` (provider, host, model, origin, and backend), and `pse provider clear` (`BORRAR` confirmation or `--yes`); first configuration of a host other than Reflection with visible target host and textual confirmation `CONFIRMAR` persisted per host.
- `pse doctor` and `pse doctor --verify-provider` extended with host, model, key origin, backend, and warning for local HTTP; with `openai_compatible` they keep the three minimal Chat Completions requests and add the optional `GET /models` check, degrading with a clear message if the server does not offer it.
- New documentation `docs/PROVIDERS.md` and updates to `README.md`, `docs/CLI.md`, `docs/USAGE_GUIDE.md`, `docs/CONFIGURATION.md`, `docs/REFLECTION_BEAM.md`, `docs/DEPENDENCIES.md`, `docs/CHANGELOG.md`, `docs/DECISIONS.md` (ADR-050), `docs/PENDING.md`, `docs/ROADMAP.md`, and `docs/project-state.md`.
- Practical daily-use guide [`docs/USAGE_GUIDE.md`](USAGE_GUIDE.md) in Spanish for Windows (CMD and PowerShell), with global installation, real examples of every command, `pse context` in depth, configuration, backups, troubleshooting, and known limits; linked from `README.md` and `docs/CLI.md`, with a deterministic synchronization test against the real CLI help and verification that the sdist includes the guide.

### Changed

- Version **0.10.0** in `src/pse/__init__.py`, `uv.lock`, documentation, and packaging/version tests.
- `Settings` incorporates the non-secret `provider.json` profile as a lower-priority source and validates the base URL; `pse doctor` and `pse provider show` report the key origin and backend.
- Gitea CI: the clean wheel and sdist install smoke includes `pse provider show` in addition to `pse --version`, the headless smoke, `pse doctor`, and `pse context`.

### Security

- The key is never written to logs, exceptions, `repr`, `doctor` reports, SQLite, generated `.env`, `provider.json`, files, or program output; the suite uses an in-memory keyring backend and a fixture that blocks the real store, with dummy markers checked in outputs, logs, and files.
- URL validations applied on all paths; redirects not followed (single-request and configured-host test); verified TLS with no option to disable it; error bodies and headers not echoed; `pse context` still has no network, provider, or `PSE_*` configuration.
- `reflection` keeps its specific adapter without functional changes (verified again against the official documentation on 2026-12-17: base `https://api.reflection.ai/openai/v1`); `fake` still has no network or key reads.

### Quality (0.10.0)

- Local matrix Python 3.11.18, 3.12.16, 3.13.18, and 3.14.10: **781 tests passed** on each version; overall coverage **96.40%** (15,817 statements; 569/570 missing depending on version, `--cov-fail-under=96`); `ruff check`, `ruff format --check`, `mypy src`, `uv lock --check`, `actionlint`, and `pip-audit` all green.
- `uv build` and ephemeral `twine check` passed; clean install 8/8 for wheel and sdist on 3.11–3.14 with a smoke of `pse provider show` and `pse context` from another directory.
- Manual Windows verification with a simulated loopback server, host confirmation, temporary Credential Manager entry, and deletion with `provider clear`; no keys in outputs, logs, or files; tool state restored.
- Gitea CI on `main` (push and three `workflow_dispatch`) and on tag `v0.10.0`; actual results recorded in the task report and `docs/project-state.md`.

### Pending (0.10.0)

- Real Reflection verification without a key; native streaming/Responses/tools/structured outputs out of scope; publication on PyPI/GitHub Releases, public URL, visibility, Windows/macOS runners, run `150`, and authorship email remain pending authorization/decision (details in `docs/PENDING.md`).

## [0.9.0] - 2026-12-16

### Added (Phase 12)

- Read-only `pse context [RUTA]` command with `argparse`: prints UTF-8 Markdown to `stdout` or saves it with `-o/--output` (without overwriting without `--force`); options `--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`, repeatable `--include`/`--exclude`, `--tree-only`, `--no-tree`, and `--no-date`.
- Deterministic Markdown output with header (project relative path, omittable UTC date, counters, and applied limits), directory tree, omitted files and directories with reason, secrets masked by path, and code blocks with relative path, language by extension, and extended fences if the content contains triple backticks.
- Context prioritization (README, project metadata, main documentation, entrypoints, and the rest), byte budget with explicit truncation (`truncado: X de Y bytes`), and file/depth/traversal limits reported in the output.
- `pse context` security: read-only (only file created is `--output`), no code execution (`eval`, `exec`, `subprocess`, or importing project modules), no network or AI provider, and no reading of `PSE_*`/`pse.toml`; default exclusions for `.git`, `node_modules`, `.venv*`, caches, binaries, and logs; safe subset of the root `.gitignore` with explicit status (`interpretado`/`no interpretado`); no symlink or junction following; rejection of traversal, Windows reserved names, long paths, and loops; bounded reads; binaries omitted; invalid UTF-8 replaced without failing; continuation past unreadable entries.
- Secrets always excluded by name or directory (`.env*`, `.envrc`, `*.pem`, `*.key`, `id_rsa*`, known credentials, `.ssh`/`.aws`/`.gnupg`), with no option to include them; those detected in text are masked with the existing utility (`redact_knowledge`), extended to replace the entire PEM private key block. Each exclusion and masking is reported without showing the value.
- Exit codes documented for `pse context`: 0 success, 2 usage/arguments, 3 nonexistent path, 4 not a directory, 5 permissions, 6 existing `--output` without `--force`, and 7 other I/O error; clear errors without stack trace.
- `docs/CLI.md` in Spanish with global installation (`uv tool install`, `uv tool update-shell`, `where pse`/`where.exe pse`, update, uninstall, `--editable`), usage from CMD/PowerShell, global options, `PSE_*` variables (`set`/`setx`), actual help for all commands, `doctor`/`backup`/`restore`, `pse context`, exit codes, and troubleshooting; linked from README and `USER_GUIDE.md`.
- New tests: `tests/unit/test_context_unit.py`, `tests/integration/test_context_cli.py`, `tests/unit/test_cli_docs.py` (literal match of documented help), and architecture test for forbidden imports in the context modules; `pse context` smoke installed from another directory added to the `clean-install` job of Gitea Actions.
- ADR-049; documentation updated in README, `USER_GUIDE.md`, `CLI.md`, `ARCHITECTURE.md`, `CONFIGURATION.md`, `RELEASE.md`, `QUALITY_GATES.md`, `PENDING.md`, `ROADMAP.md`, `project-state.md`, and release notes `RELEASE_NOTES_0.9.0.md`.
- Version **0.9.0** in `src/pse/__init__.py`; `uv.lock` regenerated/verified with `uv lock --check`; annotated tag `v0.9.0` created after Gitea CI turned green.

### Changed

- `resolve_inside_root` extracted into `pse/application/paths.py` and reused by `ArtifactPathResolver` and by the `pse context` scanner.
- `redact_knowledge` now masks the entire `-----BEGIN ... PRIVATE KEY----- ... -----END ... PRIVATE KEY-----` block in addition to the existing patterns.
- Runner inventory (read-only, 2026-12-15): GitHub returns 0 self-hosted runners for the repository and the account has no accessible organizations; Gitea has 0 repository, 0 organization, and 1 instance runner (`instance-runner`, online, labels `ubuntu-latest` and `trusted-runner`); on the local machine no typical runner services, processes, or directories were found. No migration or installation (`INSTALAR_RUNNER_WINDOWS=no`).
- Documentation and test cleanup: obsolete references to runner labels and previous remote configurations removed; history and CHANGELOG preserve the historical record.
- Run `150` of the historical tag `v0.8.1` (previous workflow) is still queued: Gitea API 1.27.3 does not expose cancellation and `DELETE` rejects unfinished runs; it is documented as pending update or external intervention.

### Quality (0.9.0)
- Local matrix on Python 3.11.18, 3.12.16, 3.13.18, and 3.14.10: **608 tests passed** on each version; overall coverage **96.30%** (14963 statements, 553 missing; `pse/application/context.py` and `pse/interface/cli_context.py` at 100%).
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check`, and `actionlint` all green; wheel and sdist builds with ephemeral `twine check`; clean install of wheel and sdist on all four versions with a `pse context` smoke test from another directory.
- Gitea CI on `main` ran four times green and on tag `v0.9.0` green; no flakiness.

### Pending (0.9.0)

- The pending items remain: publication/public URL/visibility, real Reflection verification, Windows/macOS runners, removal of run `150`, and a decision on the authorship email; details in `PENDING.md`. `pse context` still does not include JSON output or full `.gitignore` interpretation (only the documented safe subset).

## [0.8.2] - 2026-12-15

### Added (Phase 10 and Gitea migration)

- Release preparation: CI with actions updated to Node 24 versions and pinned by full SHA verified against official tags (`actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2, `actions/upload-artifact` v7.0.2, `actions/download-artifact` v8.0.2).
- `audit` job with `pip-audit==2.10.1` on the locked environment.
- Clean installation of wheel and sdist in the matrix, with version, headless smoke test, and `pse doctor`.
- `tests/test_ci_workflow.py` to prevent mutable references, unauthorized runners, write permissions, or persisted credentials; the sdist includes `.gitea/workflows/ci.yml`.
- CI migration to Gitea Actions in `.gitea/workflows/ci.yml` (Gitea 1.27.3); the duplicate workflow was removed from `.github/workflows` and `.github` was removed from the sdist.
- Real Gitea runner `ubuntu-latest` (the only online runner, with labels `ubuntu-latest` and `trusted-runner`); CI matrix reduced to Linux × Python 3.11-3.14. Windows and macOS remain unverified in the new CI: Windows is only tested locally and macOS has no available runner.
- Gitea workflow adapted: `concurrency` removed, `setup-uv` cache disabled (`enable-cache: false`), compatible `timeout-minutes` and `permissions` retained, Linux-only shells/paths, and opt-in `reflection` job via `workflow_dispatch`.
- GitHub remote kept locally as `archived-remote` with no pushes after its CI was blocked by a spending limit; the new `origin` points to the private Gitea instance with no versioned public URL. `[project.urls]` removed and README uses relative links until an accessible public URL is available.
- Version 0.8.2 in `src/pse/__init__.py` and `uv.lock`; release notes renamed to `docs/RELEASE_NOTES_0.8.2.md`.
- ADR-047 and ADR-048; updates to `docs/RELEASE.md`, `QUALITY_GATES.md`, `PENDING.md`, `ROADMAP.md`, `project-state.md`, and `CONFIGURATION.md`.

### Fixed (Phase 10)

- Double initial screen load when receiving `ScreenResume` in Textual 8: `ResumeReloadMixin` ignores the initial resume and only reloads after an actual suspension, preventing the second load from overwriting the state of a user action (intermittent UI timeouts detected in the Python 3.12 matrix).
- Remote CI on Windows: `.gitattributes` sets `* text=auto eol=lf` to prevent Markdown fixtures from being converted to CRLF and breaking content checks.
- Remote CI on Ubuntu 3.11: the Knowledge UI test replaces fixed pauses with deterministic waits for worker completion, avoiding intermittent cancellations.

### Pending (Phase 10 / 0.8.2)

- Publication to PyPI and GitHub Releases: not authorized and no credentials; no publication workflow exists.
- Project public URL: not configured; `project.urls` remains empty and the README uses relative links until an accessible URL exists.
- Public visibility: the remote repository on Gitea remains private; it has not been changed.
- Real Reflection Beam verification: `PSE_AI_API_KEY` and `REFLECTION_API_KEY` missing.
- Authorship email in history: commits use `historical-authoring-address`; history was not rewritten and the decision remains pending before any eventual switch to public visibility.
- Windows/macOS runners on Gitea: unavailable; only the Linux runner `ubuntu-latest` exists.

## [0.8.1] - 2026-12-15

### Added (Phase 9.1)

- MIT license with holder Antonio Juan González-Conde Abril (2026), declared under PEP 639 (`license = "MIT"`, `license-files = ["LICENSE"]`), included in `.dist-info/licenses/LICENSE` of the wheel and at the root of the sdist, with a packaging test.
- Full portable `.zip` backup with an online SQLite snapshot, current files, artifact snapshots, and `manifest.json` (format, app/schema version, date, sizes, SHA-256, and recorded hashes).
- Detection of inconsistencies from concurrent writes with bounded retry and rejection without producing falsely complete backups.
- Safe restore: prior validation of manifest, paths, limits, hashes, SQLite integrity, and database/artifact consistency; zip-slip, symlink, reserved-name, and zip-bomb protection.
- Complete `pre-restore` copy, replacement with recovery journal, migration of earlier schemas with prior backup, and subsequent reconciliation.
- Compatibility with legacy `.sqlite3` backups and explicit partial mode `pse backup --db-only`, with visible warnings.
- `pse doctor` reports the last backup (date, full or database-only, rotation) and pending interrupted restores.
- `docs/DEPENDENCIES.md` with license compatibility review; ADR-044 (MIT), ADR-045 (backups), and ADR-046 (Textual).

### Changed (Phase 9.1)

- Version 0.8.1; 564 tests and 96.10% coverage (`--cov-fail-under=95`, margin of 1.10 points).
- Textual updated to `>=8.2.8,<9.0` after isolated evaluation on Python 3.11–3.14; session fixture in tests for the `renderable` alias removed in Textual 6.
- Previous migrations remain database-only: migrations do not touch files, a decision covered by a test.

### Security (Phase 9.1)

- Full backups contain complete artifacts, including possible secrets from imported skills, and are not encrypted; restrictive permissions and a documented warning. Encryption remains pending.
- Strict validation of backup ZIP files with limits on entries, size, and manifest.

### Added

- `pse doctor`: read-only diagnosis with SQLite integrity, foreign keys, artifacts against their hashes, pending journals, FTS5, provider, present credentials (without values), logs, backups, and data size; `--repair` requires confirmation.
- `pse doctor --verify-provider`: three minimal opt-in requests (connectivity/authentication, structured output, and invalid model), with latency, tokens, and `request_id`, without secrets.
- `pse backup` and `pse restore`: consistent backups via the SQLite API, verification, rotation, pre-restore safety copy, and tested restoration.
- Automatic, verified copy before applying migrations on a database with data; a backup failure blocks migration.
- Complete package metadata, classifiers, dynamic version from `src/pse/__init__.py`, and explicit inclusion of resources in sdist/wheel.
- `scripts/smoke_installation.py`: clean-install smoke test with version, templates, `app.tcss`, migrations, and real headless startup.
- `docs/USER_GUIDE.md`, `docs/RELEASE.md`, and `docs/DEPENDENCIES.md`.
- Optional CI job for real Reflection verification and Linux/Windows/macOS matrix.

### Changed

- The suite uses `pytest-randomly` and `pytest-xdist`; UI waits are condition-based.
- `pytest` updated to 9.2 and `pytest-asyncio` to 1.5 to eliminate PYSEC-2026-1845.
- `Database` runs `quick_check(1)` on connect and offers a read-only connection and bulk writes.
- Ruff `S` security rules enabled, with parameterized SQL and explicit justifications.
- Data directories and files restrict permissions on POSIX (0700/0600).
- The CI workflow pins `uv`, and adds build, clean install, and `uv lock --check`.

### Fixed

- Real race in Project Knowledge: concurrent list reloads could leave the `ListView` without a selection and the Archive/Delete actions inert. Reload is serialized and selection is restored.
- Backups on Windows: `sqlite3` context managers do not close the connection and `os.replace` failed due to the open handle; connections are now closed explicitly.
- Interview actions (save, close, confirm, reject, retry) and knowledge editor saves are no longer discarded if a previous worker was still finishing; the most recent action replaces the worker.
- Editable installation kept `0.1.0` metadata; the dynamic version and `uv sync` align it with `pse --version`.
- Corrupt databases produce a comprehensible message without modifying the file.

### Security

- Dependency audit with `pip-audit`: no known vulnerabilities after updating pytest.
- Architecture test prohibiting `eval`, `exec`, `compile`, `subprocess`, `pickle`, `marshal`, and `shelve` in the code.
- Knowledge operation logs contain no content or secrets, with a protection test.


## [0.8.0] - 2026-12-14

### Added

- Project Knowledge: projects, typed entries, confirmed/inferred/pending states, validity, and logical lifecycle.
- Entries versioned as Markdown in `ArtifactStore` with metadata, hashes, history, diff, and rollback as a new version.
- Validated links to prompts, skills, suites, sessions, artifacts, and entries; substitution, contradiction, dependency, and derivation relationships.
- Migration 8 with profiles, types, entries, versions, links, relationships, imports, packages, submissions, uses, proposals, analyses, and search index.
- Deterministic search with optional FTS5 and fallback over regular tables; ranking explainable by match, type, state, and validity.
- Context package with character/token budget, exact preview, approval, hash, inclusion/exclusion of entries, and summary of omissions.
- Privacy barrier: only an approved package reaches the provider; `never_send` mode, secret masking, and auditable send log.
- Safe import of `.md`/`.txt` with limits, UTF-8, binary detection, symlinks, duplicate detection by hash, report, and compensated recovery.
- Staleness detection by source, manual review, and Markdown export with `INDEX.md` and a verifiable manifest.
- Deterministic analysis and optional AI analysis of knowledge with validation, discarding of references, and provenance per finding.
- Deterministic and AI-assisted feedback proposals, explicitly accepted or rejected.
- Spec preloading as inferred with `knowledge_entry_id`, contradiction detection, and traceability of packages/entries used.
- Full Project Knowledge TUI: projects, editor, import, search, history, policy, packages, analysis, proposals, submissions, and export.
- Visible context controls in Prompt Engineering, Skill Creation, Skill Optimization, and Skill Suite Management.
- Public skill manifest codec reused by Skill Architect, Skill Optimizer, and Suite.

### Changed

- Project version to 0.8.0.
- Project Knowledge is no longer a pending section; all menu sections are functional.
- Suite rollback/reconciliation `except` blocks are narrowed to expected errors, and exceptional cases are logged.
- Knowledge provider errors are normalized as `KnowledgeError`; AI findings are filtered against the real package and suite.

### Fixed

- Approval and submission compare the hash of the previewed text; a later modification blocks submission.
- Archived entries remain indexed for explicit filters but are excluded from context and default search.
- The entries and diffs UI masks secrets without destroying the original content when saving an unmodified edit.
- Import reconciliation archives entries created by an interrupted job and marks the job as failed.
- Project deletions are logical and do not delete shared prompts, skills, or suites.

### Security

- All knowledge content is treated as untrusted data and is never executed.
- Knowledge only leaves to a provider through an approved package, with preview, hash, and submission record.
- Secrets are masked in the UI, logs, working SQLite, index, packages, and provider.
- `never_send` mode blocks submission even if the package is approved.
- Export requires overwrite confirmation, uses a backup, and verifies hashes.

### Tests

- 447 tests passed on Python 3.11, 3.12, 3.13, and 3.14.
- 95% coverage.
- `ruff`, `ruff format`, and `mypy --strict` green.
- Migration 8 from schema 7 with data and recovery of interrupted imports.
- Corpus of three projects, adversarial content, privacy tests with a spy provider, and headless smoke test of Project Knowledge.
- Real Reflection Beam: not verified due to missing key.

## [0.7.0] - 2026-12-14

### Added

- Skill Suite Architect: versioned definition of suites with members, pins, roles, responsibilities, dependencies, contracts, interfaces, and conventions.
- Migration 7: `skill_suites`, `skill_suite_versions`, `skill_suite_reviews`, `skill_suite_impacts`, and `skill_suite_changes`.
- Deterministic graph with canonical cycles, topological order, direct/indirect dependencies, orphans, and single points of failure.
- Joint validation of IDs, pins, collisions, contracts, interfaces, conventions, responsibilities, text dependencies, individual linter, and security propagation.
- Deterministic impact on accepted proposals with `compatible`, `potentially_incompatible`, and `incompatible` classification, touched contracts/conventions, and simulated revalidation.
- All-or-nothing coordinated change sets with new suite version, compensated rollback, and reconciliation of interrupted states.
- Export to OpenCode directories plus `pse-suite.json`, with backup, restoration, and round-trip SHA-256 verification.
- Skill Suite Management TUI: list, creation, workspace, JSON editor, validation, impact, change sets, application, export, revert, and history.
- Optional AI analysis of structure, review, and impact with filtering of nonexistent references and discarding of invalid outputs.
- Corpus of defective and healthy suites, AI adversarial tests, impact scenarios, recovery, and headless smoke test.
- Explicit secret warning in the skill import report.

### Changed

- Project version to 0.7.0.
- Skill Suite Management is no longer a pending section.
- `quality.py` and the Optimizer proposal operations are split into cohesive modules without changing the public API.
- Suite analysis is split into orchestration (`analysis.py`) and deterministic rules (`analysis_rules.py`).
- The suites TUI is separated into list, workspace, and editors to avoid monolithic modules.

### Fixed

- Graph cycle canonicalization: duplicates are removed and each cycle is closed with its real starting node.
- Impact classification uses the result of `impact_classification`; previously it was calculated and then discarded.
- A late change set failure restores the suite definition, removes the newly created suite version, and returns proposals to `accepted`.
- Default TUI export creates the `exports/` directory before publishing and preserves the target if writing fails.
- Suite AI context and findings returned by the model are redacted before being persisted or sent.
- AI context is bounded by `suite_analysis_max_context_chars`, and self-dependencies and self-interfaces are filtered from suggestions.

### Security

- Skill content is treated as data and never executed.
- Secrets are masked in the UI, logs, working SQLite, and provider.
- AI cannot introduce members, contracts, or dependencies that do not exist in the suite.
- Export requires overwrite confirmation and restores the target if publishing fails.

### Tests

- 390 tests passed on Python 3.11, 3.12, 3.13, and 3.14.
- 95% coverage.
- `ruff`, `ruff format`, and `mypy --strict` green.
- Migration 7 from schema 6 with data, without modifying previous migrations.
- Suite UI smoke test: create, add member, validate, impact, change set, apply, export, revert, and history.
- Real Reflection Beam: not verified due to missing key.

## [0.6.0] - 2026-12-12

### Added

- Skill Optimizer: safe import of directories and standalone `SKILL.md`, with report, limits, hashes, and without following symlinks.
- Versioned, immutable composite copy in v1, duplicate/change detection, and reimport without overwrite.
- Migration 6: `sessions.role`, `skill_imports`, `skill_analyses`, and preservation metadata in proposals.
- Expanded deterministic analysis: structure, ambiguity, contradictions, redundancy, responsibilities, dependencies, and security.
- Validated AI analysis with discarding of false locations, bounded repair, deduplication, and injection defense.
- Proposals with category, impact, risk, staleness, overlap, and explicit high-impact confirmation.
- Atomic application as a new version, revalidation with regression confirmation, and comparison with the original.
- Export with reinforced confirmation of the source directory and round-trip verification.
- Recovery of interrupted imports and analyses.
- Skill Optimization TUI: list, importer with preview, workspace, filters, proposals, comparison, and export.
- Corpus of five defective skills, adversarial tests, and import scenarios.

### Changed

- Project version to 0.6.0.
- Skill Optimization is no longer a pending section.
- Skill frontmatter is documented according to OpenCode verification: optional, with ID derived from the path.
- The Prompt and Skill Creation workspace reuses shared presentation components.

### Security

- Imported content is treated as data and never executed; architecture test expanded.
- Secrets are masked in the UI, logs, findings, and context sent to the provider.
- Exporting to the original directory requires explicit confirmation.
- Proposals that weaken security or change protected metadata require confirmation.

### Tests

- 355 tests passed on Python 3.11, 3.12, 3.13, and 3.14.
- 95% coverage.
- `ruff`, `ruff format`, and `mypy --strict` green.
- Migration 6 from schema 5 with data, skill corpus, adversarial tests, and headless smoke test of Skill Optimization.
- Real Reflection Beam: not verified due to missing key.

## [0.5.0] - 2026-12-12

### Added

- Skill Architect: dedicated interview with skill dimensions and sections, deterministic sufficiency, and per-turn persistence.
- Structured skill generation with validation of sections, coverage, paths, resources, and inert scripts.
- Composite artifact versioned atomically in `skills/<session_id>/manifest.json`, with hash per file.
- Deterministic linter for structure, coverage, traceability, duplication, placeholders, secrets, and risks in scripts.
- Combined review (linter + AI), proposals with diff, staleness/overlap detection, and revalidation.
- Export to editable files `SKILL.md` + `references/`, `templates/`, and `scripts/`, with overwrite confirmation.
- Migration 5: `sessions.kind` and tables `skill_generations`, `skill_reviews`, `skill_proposals`, and `skill_iterations`.
- Recovery of interrupted skill generations and iterations.
- `SkillCreationScreen` and `SkillWorkspaceScreen` in the TUI, with generation, review, proposals, application, export, and history.
- Deterministic `fake` provider for skill interview, generation, and review.

### Changed

- Project version to 0.5.0.
- `SessionKind` distinguishes prompt and skill sessions; old sessions remain `prompt`.
- The main menu enables **Skill Creation** and keeps the Prompt Engineering flow.

### Security

- Skill scripts are treated as data and never executed.
- Resource paths are validated against traversal and reserved names.
- Export rejects files, symlinks, and overwriting without explicit confirmation.
- Manual manifest editing is adopted as a new version; it is not silently overwritten.

### Tests

- 305 tests passed on Python 3.11, 3.12, 3.13, and 3.14.
- 95% coverage.
- `ruff`, `ruff format`, and `mypy --strict` green.
- Migration 5 from schema 4, reference scenarios, adversarial tests and skill TUI smoke tests.
- Real Reflection Beam: not verified due to missing key.

## [0.4.0] - 2026-12-12

### Added

- Prompt generation from a closed specification, with validated JSON output, bounded repair and normalized error reporting.
- Section template versioned as a resource and section → specification items traceability.
- Warnings for inferred or pending items and blocking of pending items as facts.
- Deterministic linter for structure, lengths, markers, variables, duplication, contradictions and safety.
- AI review with location validation, discarding of invalid findings and combined report with origin.
- Optimization proposals with diff, accept/reject, detection of obsolete or ambiguous proposals and overlaps.
- Atomic application as a new version, deterministic revalidation and configurable iteration limit.
- Detection of external edits and explicit adoption as a new version.
- Export to a chosen path, with directory/symlink validation and no silent overwriting.
- Migration 4 for generations, reports, proposals and iterations, tested from schema 3 with data.
- Startup reconciliation for interrupted generations and iterations.
- Prompt workspace in the TUI: generate, review, propose, accept/reject, apply, export, history and cancellation.
- Deterministic `fake` for generation and review, with scripts per scenario.
- Refactor of the interview engine into cohesive modules (`base`, `validation`, `prompting`, `turn_operations`, `state_operations`, `markdown`).

### Changed

- Project version to 0.4.0.
- Prompt Engineering includes the full Prompt Architect flow (F5 from a closed interview).
- The prompt provider is built at startup without making requests; the UI shows the active provider.

### Security

- The model only proposes JSON; the application validates references, sections, coverage and transitions.
- Specification and prompt data are escaped before entering templates.
- The linter flags secrets, commands and exfiltration as warnings; content is never executed.
- Export rejects directories, symlinks and overwriting without explicit confirmation.
- Manual editing does not destroy history: it is adopted as a new version.

### Tests

- 278 tests passed on Python 3.11, 3.12, 3.13 and 3.14.
- 95% coverage.
- `ruff`, `ruff format` and `mypy --strict` green.
- Migration 4 from schema 3, reference scenarios, adversarial tests and full TUI smoke test.
- Real Reflection Beam: not verified due to missing key.

## [0.3.0] - 2026-12-11

### Added

- Adaptive interview engine for Prompt Architect with sessions, turns, questions, contradictions and persisted changes.
- `SpecificationItem` with dimension, confidence and originating turn; configurable dimensions as data and transition rules.
- Deterministic sufficiency by mandatory coverage, open contradictions and critical pending items; forced closure as "closed with pending items".
- `InterviewModelOutput` contract with Pydantic, bounded repair and semantic validation in the application.
- `InterviewModel` port and `ProviderInterviewModel` adapter over the existing AI provider.
- Templates versioned as package resources, configurable language and minimal context with bounded history.
- Atomic persistence per turn, retryable failed turns, provider/model/tokens/request id traceability and resumption.
- Specification saved as versioned Markdown through `ArtifactStore`; the final prompt is not generated.
- Migration 3 (`interview_sessions`, `interview_turns`, `interview_questions`, `interview_contradictions`) from schema 2 with data.
- **Prompt Engineering** screen: session list, new interview with multiline idea, conversation and live specification panel, activity/cancellation, confirmation/rejection, retry, saving and closing.
- Configuration `PSE_INTERVIEW_LANGUAGE`, `PSE_INTERVIEW_HISTORY_LIMIT`, `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` and `PSE_INTERVIEW_MAX_CRITICAL_PENDING`.

### Changed

- Project version to 0.3.0.
- The menu shows Prompt Engineering as available; the remaining functional modules are still pending.
- The interview provider is built at startup without making requests; if the key is missing, the UI indicates it and allows retrying configuration.
- The fake provider includes a deterministic interview script activated by the `PSE_INTERVIEW` flag.

### Security

- The model only proposes JSON; the application validates references, dimensions and transitions and protects confirmed items.
- User and model content is escaped so it cannot close the prompt's structural delimiters.
- The context sent is limited to the idea, specification, open questions/contradictions and bounded history.
- Failed turns keep the user's message without applying invalid proposals.
- The UI shows safe errors; details remain in the redacted log.

### Tests

- 238 tests passed on Python 3.11, 3.12, 3.13 and 3.14.
- 95% coverage.
- `ruff`, `ruff format` and `mypy --strict` green.
- Migration 3 tested from schema 2 with data; full Prompt Engineering flow in the headless TUI.

## [0.2.0] - 2026-12-11

### Added

- `ArtifactStore` with canonical files, immutable snapshots, SHA-256, size, author, origin and reason.
- Write protocol with temporary files, `os.replace`, journal and startup reconciliation.
- Detection of missing/modified files and protection against silent overwrite.
- Read-only textual diff and rollback as a new version with a reference to the source version.
- `Page[T]` and pagination in ports/repositories; `update`/`delete` of aggregates.
- `SpecificationState` persisted per session and `SessionRecoveryService`.
- Migration 2 (version columns and `session_specifications`) from the Phase 1 schema.
- History & Versions in the TUI: artifacts, versions, content and diff, with empty states and integrity errors.
- Private Textual hook encapsulated in `interface/textual_compat.py`, with contract test and fallback.
- `uv.lock`, CI workflow across the Python 3.11–3.14 matrix and reproducibility documentation.
- Manual script `scripts/create_demo_data.py` for isolated demo data.
- Full validation on Python 3.11, 3.12, 3.13 and 3.14.

### Changed

- Project version to 0.2.0.
- Repository listings return `Page` instead of complete lists.
- `ArtifactVersion` adds `size_bytes`, `author` and `origin`.
- Menu: History & Versions is no longer pending; the remaining modules are still pending.
- `Settings`/error UI allow returning from History errors.

### Security

- Artifact paths resolved and checked against the root; rejection of escaping symlinks.
- Unregistered journals and snapshots are deleted or quarantined, never executed.
- The UI shows safe messages; details remain in the redacted log.
- History is not destroyed: versions are append-only.

### Tests

- 192 tests passed on each of the four Python versions.
- 94% coverage.
- `ruff`, `ruff format` and `mypy --strict` green.
- CI prepared, not executed or published.

## [0.1.0] - 2026-12-11

### Added

- Modular architecture `domain`, `application`, `infrastructure`, `intelligence`, `interface` with `bootstrap` as composition root.
- Pydantic Settings configuration with documented precedence, cross-platform paths, `SecretStr` and masked summary.
- Rotated file logging, opt-in console on `stderr` and secret-redaction formatter.
- PSE error hierarchy, global error screen in Textual and clean SQLite shutdown.
- Domain models: `Project`, `Session`, `Artifact`, `ArtifactVersion`, `SpecificationItem` and `SpecificationState`.
- Repository ports with `Protocol` and SQLite adapters for projects, sessions, artifacts and versions.
- SQLite with foreign keys, WAL, `synchronous=FULL`, `BEGIN IMMEDIATE` transactions and idempotent versioned migrations.
- AI provider abstraction, registry, deterministic `fake` provider and Reflection Beam adapter without streaming.
- TUI with a seven-section menu, keyboard navigation, pending screens and Settings with masked secrets.
- Unit tests, real SQLite integration tests and TUI tests with pilot.
- Documentation on architecture, configuration, Reflection Beam, domain, decisions, roadmap, quality and pending items.

### Security

- The default provider is `fake`; no external calls are made in Phase 1.
- Keys are read from the environment/`.env`, not stored in SQLite and masked in logs and screens.
- Artifact paths are validated to prevent directory escapes.
- Imported content is treated as data and never executed.

### Tests

- 115 tests passed.
- 94% coverage.
- `ruff`, `ruff format` and `mypy --strict` green.
