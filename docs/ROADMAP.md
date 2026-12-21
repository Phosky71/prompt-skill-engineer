# Roadmap

**English** | [Español](es/ROADMAP.md)


> **Internal document:** repository development notes; not required to use PSE.

## Numbering correspondence

The execution contract calls the executable foundation **Phase 1 — technical foundation**. The repository's historical roadmap called that same work **Phase 0 — Repository foundation** and reserved **Phase 1** for the interview engine. To avoid rewriting the project's history:

- **Phase 0** = contract Phase 1 = technical foundation. **Completed.**
- **Contract Phase 2** = "Phase 0.5 — Artifact store and consolidation". **Completed.**
- **Contract Phase 3** = "Phase 1 - Persistent interview engine". **Completed.**
- **Contract Phase 4** = prompt generation, review, and optimization. **Completed.**
- **Contract Phase 5** = "Phase 3 - Skill Architect". **Completed.**
- **Contract Phase 6** = "Phase 4 - Import and Skill Optimizer". **Completed.**
- **Contract Phase 7** = "Phase 5 - Skill Suite Architect". **Completed.**
- **Contract Phase 8** = "Phase 6 - Knowledge and lifecycle". **Completed within its per-project knowledge scope.**
- **Contract Phases 9 and 9.1** = hardening, packaging, full backups, MIT license, and Textual upgrade. **Completed**; remote CI was completed in Phase 10.
- **Contract Phase 10** = release preparation and first remote CI. **Completed historically**; the former remote was archived and its CI was blocked by a spending limit. Active automatic CI runs on Gitea (Phases 11, 12, and 15); the GitHub Actions workflow is manual-only (`workflow_dispatch`).

## Phase 0 — Repository foundation — COMPLETED

- [x] `src/pse` package with `domain`, `application`, `infrastructure`, `intelligence`, and `interface` layers.
- [x] Pydantic configuration with documented precedence and masked secrets.
- [x] Logging with rotation, opt-in console output, and secret redaction.
- [x] Error hierarchy and global error screen in the TUI.
- [x] Initial domain models and repository ports.
- [x] SQLite with foreign keys, WAL, transactions, and idempotent versioned migrations.
- [x] SQLite repositories for projects, sessions, artifacts, and versions.
- [x] Neutral AI contract, provider registry, `fake`, and Reflection Beam adapter without streaming.
- [x] Textual shell with a seven-section menu, keyboard navigation, and pending screens.
- [x] Unit, SQLite integration, and TUI tests with pilot.
- [x] Documentation for architecture, configuration, Reflection, domain, and pending items.

Acceptance criteria verified in `docs/QUALITY_GATES.md` and in the phase report.

## Contract Phase 2 — Consolidation and versioned store — COMPLETED

- [x] Python 3.11, 3.12, 3.13, and 3.14 matrix with tests, ruff, format, and mypy.
- [x] Reproducible `uv.lock` and matrix CI workflow (configuration only; no push).
- [x] Private Textual hook encapsulated in `interface/textual_compat.py`, with contract test and fallback.
- [x] Ports with `update`, `delete`, `Page` pagination, append-only versions, and session recovery.
- [x] `ArtifactStore` with regular files, snapshots, SHA-256, size, author, origin, and reason.
- [x] Atomic writes with temporaries, `os.replace`, journal, and reconciliation; simulated-failure tests.
- [x] Snapshot and canonical archive integrity; detection of external tampering.
- [x] Path protection, reserved names, and symlinks outside the root.
- [x] Read-only diff and rollback as a new version.
- [x] `SpecificationState` persisted per session and `SessionRecoveryService`.
- [x] Migration 2 from the Phase 1 schema with data, without touching migration 1.
- [x] Functional History & Versions in the TUI (read-only: artifacts, versions, content, and diff).
- [x] Manual demo-data script.
- [x] Documentation for the store, architecture, domain, configuration, pending items, and changelog.

## Contract Phase 3 — Adaptive interview engine — COMPLETED

- [x] Persistent projects and interview sessions.
- [x] User and assistant turns with history, resumption, and traceability (`provider`, `model`, `request_id`, tokens).
- [x] Living specification with configurable dimensions as data, confidence, and provenance.
- [x] Adaptive questions, contradictions, and changes as persisted entities.
- [x] Pydantic JSON contract, bounded repair, and semantic validation in the application.
- [x] Deterministic sufficiency and forced closure as "closed with pending items".
- [x] Minimal context: idea, specification, open questions/contradictions, and bounded history.
- [x] Templates versioned as package resources and configurable language.
- [x] Atomic persistence per turn, resumption, and recoverable failed turns.
- [x] Specification saved as versioned Markdown via `ArtifactStore`; no final prompt.
- [x] Migration 3 from schema 2 with data, without touching earlier migrations.
- [x] Functional Prompt Engineering in the TUI: list, new interview, live panel, activity/cancellation, and closure.
- [x] Domain, repository, engine, adversarial, cancellation, resumption, and TUI smoke tests.
- [x] Documentation for the engine, architecture, domain, configuration, decisions, and quality.

## Contract Phase 4 — Prompt generation, review, and optimization — COMPLETED

- [x] Refactor of the interview engine into cohesive modules (<400 lines per module) without changing the public API.
- [x] Generation from a closed specification with a versioned template, Pydantic validation, and bounded repair.
- [x] Section → specification-element traceability; warnings for inferred and pending items.
- [x] Deterministic linter for structure, length, markers, variables, duplication, contradictions, and safety.
- [x] AI review with validated locations and combination into a report with provenance per finding.
- [x] Reviewable proposals with diff, detection of stale/ambiguous proposals, and overlaps.
- [x] Atomic application as a new version, deterministic revalidation, and iteration limit.
- [x] Detected manual editing adopted as a new version; explicit export without silent overwriting.
- [x] Migration 4 from schema 3 with data and reconciliation of interrupted generations/iterations.
- [x] Prompt workspace in the TUI: generate, review, propose, accept/reject, apply, export, history, and cancel.
- [x] Deterministic `fake` for generation/review and per-scenario scripts; adversarial tests and reference scenarios.
- [x] Documentation for generation, architecture, domain, configuration, decisions, pending items, and quality.

## Phase 2 — Prompt Architect — COMPLETED

- [x] Interview engine and living specification (Contract Phase 3).
- [x] Generation and review of the final prompt from the specification.
- [x] Reviewable optimization with diff and versioning.
- [x] Markdown export and version history.

## Contract Phase 5 - Skill Architect - COMPLETED

- [x] Skill interview with its own dimensions and sections, deterministic sufficiency, and closure with pending items.
- [x] Validated structured generation, bounded repair, and specification traceability.
- [x] Composite artifact versioned atomically in a canonical JSON manifest with a hash per file.
- [x] Deterministic linter for structure, coverage, traceability, duplication, placeholders, and script risks.
- [x] Combined review, proposals with diff, staleness/overlap, atomic application, and revalidation.
- [x] Export to `SKILL.md` and relative resources, with safe paths and overwrite confirmation.
- [x] Migration 5 from schema 4 with data and recovery of interrupted generations/iterations.
- [x] `SkillCreationScreen` and `SkillWorkspaceScreen` in the TUI, with generate, review, propose, apply, export, and history.
- [x] Deterministic `fake` for skill interview/generation/review and reference scenarios.
- [x] Documentation for format, skill architecture, configuration, decisions, pending items, and quality.

## Contract Phase 6 - Skill Optimizer - COMPLETED

- [x] Safe import of directories and standalone `SKILL.md`, with report, limits, hashes, and without following symlinks.
- [x] Versioned composite copy, immutable in v1, with duplicate detection and re-import without overwriting.
- [x] `role=skill_optimization` sessions and migration 6 from schema 5 with data.
- [x] Expanded deterministic analysis: structure, ambiguity, contradiction, redundancy, responsibilities, dependencies, and safety.
- [x] Validated AI analysis, bounded repair, discard of false locations, deduplication, and defense against injection.
- [x] Proposals with diff, category, impact, risk, staleness, overlap, and preservation guarantees.
- [x] Atomic application as a new version, revalidation with regression confirmation, and comparison with the original.
- [x] Safe export with reinforced confirmation for the original directory and round-trip verification.
- [x] Recovery of interrupted imports, analyses, and iterations.
- [x] Full Skill Optimization TUI, filters, and headless smoke tests; Project Knowledge remained pending and was completed in Phase 8.
- [x] Corpus of five defective skills, adversarial tests, and documentation.

## Phase 3 — Skill Architect

- [x] Skill format profile and portable output.
- [x] Metadata, instructions, examples, and validation.
- [x] Creation and review interview.

## Phase 4 — Import and Skill Optimizer

- [x] Individual directory and standalone `SKILL.md` import.
- [x] Static structural and AI-assisted analysis.
- [x] Findings with evidence, severity, and location.
- [x] Patch/diff proposal, approval, atomic application, and comparison.
- [ ] ZIP/URL import (out of scope for Phase 6).

## Phase 5 — Skill Suite Architect

- [x] Suite manifest and dependency graph.
- [x] Shared contracts and conventions.
- [x] Impact and compatibility analysis.
- [x] Joint validation and change sets.
- [x] Export to OpenCode directories + PSE manifest and management TUI.

## Contract Phase 7 - Skill Suite Architect - COMPLETED

- [x] Suite domain: pinned members, dependencies, contracts, interfaces, conventions, versions, reviews, impact, and change sets.
- [x] Migration 7 with `skill_suites`, `skill_suite_versions`, `skill_suite_reviews`, `skill_suite_impacts`, and `skill_suite_changes`.
- [x] Deterministic graph with canonical cycles, topological order, direct/indirect dependencies, and single points of failure detection.
- [x] Joint validation: IDs, pins, collisions, contracts, interfaces, conventions, responsibilities, text dependencies, individual linter, and safety propagation.
- [x] Deterministic impact on accepted proposals, with `compatible` / `potentially_incompatible` / `incompatible` classification and confirmations.
- [x] All-or-nothing coordinated changes with a new suite version, compensated rollback, and reconciliation of `applying` states.
- [x] Safe export with `pse-suite.json`, backup/restore, and SHA-256 verification.
- [x] Skill Suite Management TUI with list, creation, workspace, JSON editor, validation, impact, change sets, export, revert, and history.
- [x] Corpus of faulty and healthy suites, AI adversarial cases, impact scenarios, recovery, and headless smoke tests.
- [x] Documentation for suite, configuration, domain, decisions, changelog, and quality.

## Phase 6 — Knowledge and lifecycle — COMPLETED WITHIN ITS PER-PROJECT SCOPE

- [x] Per-project knowledge base with versioned entries, search, approved context packages, send log, import, analysis, proposals, and export.
- [x] Traceability across artifacts and approved context usage.
- [x] Snapshots and comparisons through the artifact store and History & Versions.
- [x] Direct Git repository integration is a deliberate non-goal for the per-project knowledge scope (deferred by decision).

## Phase 9 - Hardening and release preparation - COMPLETED

- [x] Suite stability: random order, parallelization, and race fixes.
- [x] Packaged resources, single-source version, wheel/sdist, and clean install 3.11–3.14.
- [x] Migrations from schemas 1–8 with integrity, rejection of future databases, and backups.
- [x] Read-only `pse doctor`, `pse backup`, and `pse restore`.
- [x] Security: `S` rules, dependency audit, permissions, logs, and architecture.
- [x] Hardened CI with OS matrix, build, clean install, and opt-in Reflection job.
- [x] User README, user guide, release process, and ADRs.

## Phase 9.1 - MIT License, full backups, coverage, and Textual - COMPLETED

- [x] MIT license with copyright holder and year, declared via PEP 639 and verified in wheel/sdist.
- [x] Full ZIP backup with database, artifacts, and manifest; concurrent inconsistency detection and rotation.
- [x] Restore validated before touching anything, full `pre-restore`, recovery journal, reconciliation, and migration of previous schemas.
- [x] Compatibility with `.sqlite3`/`--db-only` backups with warnings; `doctor` reports type and date of the last backup.
- [x] Coverage 96.10% (+1.10 margin over the 95% threshold), adversarial backup and volume tests.
- [x] Isolated evaluation of Textual 8.2.8 on 3.11–3.14 and range update with test shim.
- [x] Version 0.8.1, consistent documentation and `uv.lock`.
- [x] Initial remote CI run and tag `v0.8.1` (Phase 10).
- [x] Public GitHub repository at `https://github.com/Phosky71/prompt-skill-engineer`; publication on PyPI/GitHub Releases and new tags are deliberately deferred by owner decision.

## Phase 10 - Release preparation and first remote CI run - REMOTE COMPLETED

- [x] CI actions updated to Node 24 versions and pinned by full SHA verified against official tags.
- [x] Initial workflow with SHA-pinned actions, `persist-credentials: false`, and read-only permissions (historical; replaced by Gitea CI in Phase 11).
- [x] Audit job with `pip-audit==2.10.1` and clean install of wheel and sdist in the matrix.
- [x] Workflow regression test, sdist with the CI workflow, and updated release documentation.
- [x] Original remote and annotated tag `v0.8.1` (commit `2554dc7`); later archived locally without a new push and with CI blocked by a spending limit.
- [x] First historical remote CI green; CRLF and worker wait fixes documented in Git history.
- [x] Public GitHub repository at `https://github.com/Phosky71/prompt-skill-engineer`; publication on PyPI/GitHub Releases and new tags deliberately deferred.
- [x] Public history kept without rewriting authoring metadata; real Reflection verification and manual GitHub settings remain in current pending items.

## Phase 11 - Gitea migration and version 0.8.2 - COMPLETED

- [x] Prior backup in a verified bundle outside the working tree; history not rewritten and previous GitHub remote archived without push.
- [x] Gitea 1.27.3 configured as the automatic CI remote without storing remote URLs in versioned files; `main` and tag `v0.8.1` (commit `2554dc7`; no history rewrite).
- [x] CI migrated to `.gitea/workflows/ci.yml`; previous duplicate workflow removed; Linux × Python 3.11-3.14 matrix, SHA-pinned actions, audit, build, and clean-install; Reflection opt-in via `workflow_dispatch`.
- [x] Runner inventory (2026-12-15): one online Linux runner on Gitea; no repository/organization runners and no Windows/macOS runners; GitHub had no self-hosted runners; no additional runner was installed.
- [x] Obsolete references to runners and the previous remote removed from workflows, docs, and tests (history and CHANGELOG are preserved).
- [x] Version 0.8.2 in the single source and `uv.lock`; README with public links and `[project.urls]` configured; release notes in `docs/RELEASE_NOTES_0.8.2.md`.
- [x] Full local validation 3.11-3.14, coverage, ruff, format, mypy, `uv lock --check`, build, `twine check`, and clean install 8/8.
- [x] Historical run 150 of tag `v0.8.1` finished `cancelled`; it is closed and requires no further action.
- [x] Automatic CI on Gitea remains Linux-only; the manual GitHub workflow covers hosted Linux, Windows, and macOS.
- [x] Public GitHub repository, public project URLs, and publication on PyPI/GitHub Releases/new tags deliberately deferred; manual GitHub settings and real Reflection verification remain in current pending items.

## Phase 12 - `pse context` and documented CLI (0.9.0) - COMPLETED

- [x] Read-only `pse context [RUTA]` command with UTF-8 Markdown output via `stdout` or `--output`/`--force`.
- [x] Options `--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`, repeatable `--include`/`--exclude`, `--tree-only`, `--no-tree`, and `--no-date`, with defaults reused from `ImportLimits`.
- [x] Header, tree, omitted items with reason, masked secrets, and contents with language and safe fences; context priority and explicit truncation.
- [x] Security guarantees with tests: read-only, no execution, no network or provider/configuration, secrets non-includable and masked, root `.gitignore` with safe subset, symlinks/junctions not followed, safe paths, binaries and bounded reads, tolerant UTF-8, and exit codes 0/2/3/4/5/6/7.
- [x] `docs/CLI.md` in Spanish with actual help for all commands, global install/update/uninstall/`--editable`, CMD/PowerShell, `PSE_*` (`set`/`setx`), `doctor`/`backup`/`restore`, `pse context`, and troubleshooting; linked from README and `USER_GUIDE.md`.
- [x] README, `USER_GUIDE.md`, `CHANGELOG.md`, ADR-049, `PENDING.md`, `ROADMAP.md`, `project-state.md`, `ARCHITECTURE.md`, `CONFIGURATION.md`, `RELEASE.md`, `QUALITY_GATES.md`, and `RELEASE_NOTES_0.9.0.md` updated.
- [x] Version 0.9.0, verified lockfile, local matrix 3.11–3.14, coverage ≥96%, build/twine, clean install of wheel and sdist on all four versions with `pse context` smoke test from another directory.
- [x] Gitea CI on `main` green four times and annotated tag `v0.9.0` created and pushed after CI was green.
- [x] Deliberate scope decision: JSON/XML output and full/nested `.gitignore` in `pse context` remain out of scope for the current contract (see `PENDING.md`).

## Phase 13 - `openai_compatible` provider and credential store (0.10.0) - COMPLETED

- [x] `openai_compatible` provider, Chat Completions only without streaming and optional `GET /models` for verification; `fake` and `reflection` untouched.
- [x] Non-secret configuration `PSE_AI_PROVIDER`, `PSE_AI_BASE_URL`, `PSE_AI_MODEL` with `provider.json` profile under current precedence; strict URL validation, TLS always verified, no redirects, bounded timeout and response.
- [x] `keyring` store with service `pse`, stable user per profile, secure backends only, resolution environment/configuration > store > none, and absence of the key from logs, exceptions, `repr`, reports, SQLite, files, and output.
- [x] `pse provider set|show|clear` commands with hidden input/`--key-stdin`, textual confirmation for a new host, and `--yes`; `doctor` and `doctor --verify-provider` with host, model, source, backend, three minimal requests, and `/models` degradation.
- [x] Offline tests with `httpx.MockTransport` and in-memory keyring, coverage ≥96%, smoke tests for `pse provider show` and `pse context` in clean install, `docs/PROVIDERS.md` documentation and ADR-050, version 0.10.0, green CI, and annotated tag `v0.10.0` after verification.
- [x] Deliberate scope decisions: real Reflection verification remains a current pending item; native streaming/Responses/tools, publication on PyPI/GitHub Releases, new tags, and Windows/macOS automatic runners are out of scope or deferred.

## Phase 14 - English-first interface and selectable Spanish (0.11.0) - COMPLETED

- [x] English default with selectable Spanish through `--language {en,es}`, `PSE_LANGUAGE`, `.env`/`pse.toml`, persisted `provider.json` language, and `pse language show|set {en,es}`.
- [x] Packaged JSON catalogs under `pse/locales/` with stable keys, named placeholders, English fallback and safe logging; ADR-051.
- [x] Templates, interview prompts, linters, export boilerplate, `pse context` and Settings follow the active language; stored content is not rewritten; no schema migration.
- [x] Bilingual documentation, renamed `docs/USAGE_GUIDE.md`, Spanish under `docs/es/` and `README.es.md`, public/internal separation and repository positioning.
- [x] Tests for parity, orphan keys, static interface literals, bilingual CLI/TUI/context, docs sync and links; local matrix 3.11-3.14 and clean install of wheel/sdist with bilingual smoke.

## Phase 15 - Project scan context packages and version 0.12.0 - COMPLETED

- [x] Project scan context packages built from the deterministic date-free read-only `pse context` scanner with strict character/token budgets, source label, scan SHA-256, and package hash; the Project Knowledge context package screen accepts an optional local project folder.
- [x] Schema migration 9 adds source metadata columns without modifying earlier migrations and migrates schema 8 databases after a verified pre-migration backup.
- [x] Approved context reaches interviews (including the first turn), prompt/skill generation and review, and skill optimization analysis through the validated context gate; send logs remain metadata-only.
- [x] Bilingual documentation and tests; version 0.12.0, SQLite schema 9, and Python 3.11-3.14.
- [x] Public GitHub repository documentation cleanup; Dependabot configuration removed with manual `uv` and CI audit dependency review.
- [x] Automatic CI remains on Gitea; the GitHub Actions workflow is manual-only with hosted Linux, Windows, and macOS jobs.
- [ ] Current pending items are limited to owner-only manual GitHub settings (topics, `main` protection, private vulnerability reporting) and real Reflection verification with a real key.

## Policy

Not all phases are implemented at once. Each phase must have acceptance criteria, tests, documentation, and a reviewable commit. A `push` to a remote is never made without explicit user authorization.
