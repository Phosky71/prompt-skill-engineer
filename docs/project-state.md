# Project state

**English** | [Español](es/project-state.md)


> **Internal document:** repository development notes; not required to use PSE.

## Identity

**Prompt & Skill Engineer (PSE)** is a local terminal application (TUI)
for prompt engineering, skill creation, and skill suite composition.
State lives in SQLite and artifacts are regular, editable files.
It is not a web service and does not depend on an external agent to start.

- Repository: private remote on Gitea (internal URL only in local Git
  configuration; no public URL); the previous remote is kept locally
  as `archived-remote` with no new pushes
- Version: **0.12.0** (no `v0.12.0` tag created); tag **v0.11.0** at
  `1cef122` created after CI passed green; tags `v0.9.0` at `97858f9`, `v0.8.2` at `5ceed7e`, and `v0.8.1` at
  `2554dc7` (history not rewritten)
- License: **MIT** (Antonio Juan González-Conde Abril, 2026)
- Providers: `fake` (default), `reflection`, and `openai_compatible`;
  credentials in `PSE_AI_API_KEY` or secure `keyring` store (service `pse`)
- Textual: **8.2.8** (`>=8.2.8,<9.0`)
- Current SQLite schema: **9**
- Language: Python **3.11-3.14**
- Command: `pse` (`src/pse/interface/app.py:main`)
- Remote CI: **Gitea Actions** (`.gitea/workflows/ci.yml`), instance runner
  `instance-runner` online with labels `ubuntu-latest` and `trusted-runner`
  (0 repository/org runners); no Windows or macOS runners on Gitea. The GitHub
  Actions workflow (`.github/workflows/ci.yml`) is manual-only (`workflow_dispatch`,
  Actions → CI → Run workflow)

## Current state

**Phase 9.1 - MIT License, full backups, coverage, and Textual** is
implemented. **Phase 10 - Launch preparation and first remote CI**
was completed on GitHub, but its CI was blocked by a spending limit and the
remote is kept locally as `archived-remote`, currently unused. **Phase 11 - Migration to
Gitea and version 0.8.2** migrated the active remote to Gitea 1.27.3 (private), adapted
CI to `.gitea/workflows/ci.yml` with a Linux runner, removed GitHub URLs
from metadata/README, and bumped the version to 0.8.2. History was not rewritten.
**Phase 12 - `pse context` and documented CLI** was completed in version
0.9.0. **Phase 13 - `openai_compatible` provider and credential store**
is completed in version 0.10.0: generic Chat Completions-only provider
without streaming and optional `GET /models`, strict URL validation, commands
`pse provider set|show|clear`, key in `keyring` with secure backends
only, resolution order environment/configuration > store > none, and
`doctor --verify-provider` with host, model, and source without exposing the key.
Still pending are the public URL, publication to PyPI/GitHub Releases,
Windows/macOS runners on Gitea, real verification of Reflection without a key,
and the decision on the authorship email in history. Beyond the
earlier phases, the application covers:

1. Prompt Architect: interview, generation, linter, AI review, proposals,
   atomic apply, and export.
2. Skill Architect: creation of portable skills with resources and OpenCode
   export.
3. Skill Optimizer: safe import, deterministic + AI analysis, proposals,
   versioning, comparison, and export.
4. Skill Suite Architect: versioned suites with dependencies, contracts,
   interfaces, conventions, joint validation, impact analysis, and
   coordinated all-or-nothing changes.
5. Project Knowledge: project-versioned entries, links, relations, FTS5/fallback
   search, approved context packages, send log, import, staleness, analysis,
   proposals, and export.
6. History & Versions: browsing artifacts, versions, content, and diffs.

All main menu sections are available.

## Recent changes

- Version 0.12.0 (no new tag or release): project scan context packages from the deterministic date-free read-only `pse context` scanner with strict character/token budgets, source label and scan/package hashes; schema migration 9 adds source metadata and migrates existing schema 8 databases after a verified pre-migration backup; approved context reaches interviews (including the first turn), prompt/skill generation and review, and skill optimization analysis through the validated context gate with metadata-only send logs; flaky backup and UI integration tests were stabilized; automatic CI remains on Gitea and the GitHub Actions workflow is manual-only.
- Phase 13 (generic provider, secure key, and version 0.10.0): `openai_compatible` (non-streaming Chat Completions and optional `GET /models` for verification) with validated base URL (`https`, `http` only loopback/private network with warning, no credentials/queries/fragments/endpoints, trailing slash normalized), TLS always verified, no redirects, timeout and response capped at 2 MiB, and 401/403/404/429/5xx errors translated without bodies or headers; non-secret profile `<data_dir>/provider.json` under the current precedence; `keyring>=25.7,<26.0` with service `pse`, user `provider@host`, secure backends only, rejection of `keyrings.alt`/fail/null/unknown, and order `PSE_AI_API_KEY` > store > none; commands `pse provider set|show|clear` with hidden input/`--key-stdin` and textual confirmation for a new host; `doctor`/`--verify-provider` show host, model, source, and backend; `docs/PROVIDERS.md`, ADR-050, and offline tests with in-memory keyring; `fake`, `reflection`, and `pse context` keep their behavior; manual Windows verification with a simulated server and temporary Windows Credential Manager entry cleaned up.
- Phase 12 (`pse context`, CLI, and version 0.9.0): new read-only command `pse context [RUTA]` with `--output`/`--force`, limits `--max-files` (100), `--max-bytes` (2,000,000), `--max-file-bytes` (200,000), `--max-depth` (6), repeatable `--include`/`--exclude`, `--tree-only`, `--no-tree`, and `--no-date`; deterministic Markdown output with header, tree, omitted items with reason, masked secrets, and contents with language/safe fences; README/metadata/docs/entrypoints prioritization and explicit truncation; secrets always excluded and masked with `redact_knowledge` extended to PEM blocks; root `.gitignore` with reported safe subset; symlinks/junctions not followed; binaries omitted; invalid UTF-8 replaced; codes 0/2/3/4/5/6/7; `docs/CLI.md` with real help and global install guide; ADR-049; version 0.9.0, verified `uv.lock`, and tag `v0.9.0` after green CI.
- Daily usage guide [`USAGE_GUIDE.md`](USAGE_GUIDE.md) in Spanish for Windows (CMD and PowerShell): global installation, usage from any directory, real examples of every command, `pse context` in depth, configuration, backups, troubleshooting, and known limits; linked from README and `CLI.md`, with a deterministic sync test against real help and sdist verification.
- Phase 11 (Gitea migration and version 0.8.2): verified safety bundle; private Gitea remote configured locally as `origin` (no internal URL in versioned files); CI moved to `.gitea/workflows/ci.yml` with instance runner `instance-runner` (labels `ubuntu-latest`/`trusted-runner`), SHA-pinned actions, audit, build, and clean-install; previous duplicate workflow removed; version 0.8.2 in `src/pse/__init__.py` and `uv.lock`; `[project.urls]` removed and README with relative links; notes renamed to `docs/RELEASE_NOTES_0.8.2.md`; history not rewritten.
- Phase 10 (remote completed, later archived): commits `dcc267d` (CI with Node 24 actions pinned by SHA, `audit` job with `pip-audit==2.10.1`, clean install of wheel/sdist, regression tests, ADR-047/048, and fix for double screen loading), `c2d3497` (`.gitattributes` LF for Windows), and `2554dc7` (deterministic waits for workers in the Knowledge UI test); previous remote archived locally as `archived-remote` due to CI spending-limit block; no publication or visibility change.
- Phase 9.1 (local session commits): MIT license, full ZIP backups with manifest and recoverable restore, legacy/--db-only compatibility, coverage ≥96%, Textual 8.2.8, and version 0.8.1.
- Phase 9 (commits `7f2619e`, `faf835e`, `7dddaad`, `0289e01`, `9259c72`, `ada592e`, `0306e08`): `pse doctor`, database backups, packaged resources, clean install, test stability, hardened CI, and user documentation.
- Fix for a real race in Project Knowledge: concurrent reloads left the list without a selection and Archive/Delete inert.
- The suite goes from 167-191 s serial to 38-70 s with 4 workers and random order.
- Knowledge reaches the provider only through an approved package, with preview, hash, masking, and send log.
- Projects and entries use soft deletion; shared artifacts are not removed.

## Recorded validation

- **Phase 13 (0.10.0):** **781 tests** passed on Python 3.11.18, 3.12.16, 3.13.18, and 3.14.10; 0 failures and 0 skipped; global coverage **96.40%** (15,817 statements; 569/570 missing depending on version; `--cov-fail-under=96`). `ruff check`, `ruff format --check`, `mypy src` (171 files), `uv lock --check` (project 0.10.0, `keyring` 25.7.0), `actionlint`, and `pip-audit` (no known vulnerabilities; project not published on PyPI and skipped) green. `uv build` with wheel and sdist 0.10.0, ephemeral `twine check` passed, and clean install 8/8 of wheel/sdist on 3.11–3.14 with smoke of `pse provider show` and `pse context` from another directory. Manual Windows verification with simulated loopback server: new host confirmed with `CONFIRMAR`, key in Windows Credential Manager (`pse`, unique user `openai_compatible@127.0.0.1:<puerto>`), `provider show` without key, `doctor --verify-provider` with `GET /models` + 3 Chat Completions and exit codes 0, `provider clear` deleted the temporary entry, and clean sandbox; previous tool state restored. Live Reflection: not verified (no keys in environment).
- **Phase 12 (0.9.0):** **611 tests** passed on Python 3.11.18, 3.12.16, 3.13.18, and 3.14.10; 0 failures and 0 skipped.
- Global coverage: **96.30%** (14,963 statements, 554 missing; measured with 3.14); `pse/application/context.py` and `pse/interface/cli_context.py` at 100%.
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check` (project 0.9.0, Textual 8.2.8), and `actionlint` green.
- `pse context`: 40 new tests (unit, integration, architecture, and matching of `docs/CLI.md` against real `--help`); `docs/USAGE_GUIDE.md` linked from README and `CLI.md`, with a sync test against real help (`tests/unit/test_usage_docs.py`) and sdist verification; clean install of wheel and sdist on 3.11–3.14 with smoke of `pse context` run from another directory; Gitea CI green four times on `main` and on tag `v0.9.0`.
- Phase 10 stability: 19 runs with random order and 4 workers, 0 failures (567 tests per run).
- Migrations from every schema 1-9 with integrity and foreign keys; rejection of future schema and corruption.
- Wheel and sdist (with `LICENSE` in `.dist-info/licenses/LICENSE` and sdist) installed cleanly on 3.11-3.14, with headless smoke and `pse doctor`; ephemeral `twine check` passed.
- Complete backups: round-trip with data from all phases, 40 backup tests (round-trip and adversarial), volume of 1,000 artifacts, concurrency, zip-slip/zip bombs, future schema, and interruption recovery.
- `pip-audit` (2.10.1) with no known vulnerabilities; `actionlint 1.7.12` with no errors on the Gitea workflow.
- Gitea workflow with actions pinned by SHA, `ubuntu-latest` runner, audit job, and wheel/sdist smoke test; `tests/test_ci_workflow.py` and packaging green.
- Runner inventory (2026-12-15): GitHub returns 0 self-hosted runners in the repository and the account has no accessible organizations; on the local machine there are no runner services, processes, or typical directories; Gitea has 0 repository runners, 0 organization runners, and 1 instance runner (`instance-runner`, online, labels `ubuntu-latest` and `trusted-runner`). No migration or installation (`INSTALAR_RUNNER_WINDOWS=no`).
- Historical CI from the former remote archived locally as `archived-remote`, later blocked by a spending limit; it is not the active CI.

## Active work and pending items

- Real verification of Reflection Beam: there is no `PSE_AI_API_KEY` or
  `REFLECTION_API_KEY` in the environment (rechecked on 2026-12-17).
- Providers: `openai_compatible` does not implement streaming, Responses API, tool
  calling, or native structured outputs; `/models` is optional and degrades with
  a clear message. On Linux without a graphical session/D-Bus there is no credentials
  backend and `PSE_AI_API_KEY` is used; the key is not stored in plaintext.
- Re-import of the exported knowledge Markdown format.
- Bulk editing and navigable visualization of the knowledge graph.
- Re-import of an exported suite to rebuild the definition.
- Removal of suite members from the TUI; the application layer already exposes it.
- Pin synchronization for skill changes outside a change set.
- Suite catalog, search, and filters.
- Real verification of Reflection Beam: there is no `PSE_AI_API_KEY` or
  `REFLECTION_API_KEY` in the environment.
- Accessible public URL: not configured; `[project.urls]` empty and README with
  relative links until one exists.
- Publishing to PyPI/GitHub Releases and switch to public visibility: not
  authorized; the Gitea repository remains private and without a publication
  workflow.
- Windows/macOS runners on Gitea: not available; Windows is only tested
  locally and macOS is not verified in the new CI.
- Decision on the authoring email `historical-authoring-address` present in the
  history before any eventual switch to public visibility; history was not
  rewritten.
- Run `150` of the historical tag `v0.8.1` is still queued: the Gitea 1.27.3 API does not
  expose run cancellation and `DELETE` rejects unfinished runs; it requires
  a Gitea upgrade or external intervention.
- `pse context`: deliberate pending items for JSON/XML output and for full/nested `.gitignore`
  (only the safe subset of the root; see `CLI.md` and ADR-049).

## Known issues and technical debt

- `apply_change_set` concentrates preparation, writing, and compensation; it is
  covered by failure tests, but it is the most delicate point of the domain.
- Gitea CI limited to Linux: only one online runner exists with labels
  `ubuntu-latest` and `trusted-runner`; there are no Windows/macOS runners. The `setup-uv`
  cache is disabled to avoid unverified dependencies.
- The former remote is kept locally as `archived-remote` and its CI
  was blocked by a spending limit; it is not used or pushed to.
- Run `150` of the historical tag `v0.8.1` remains queued due to a limitation of the
  Gitea 1.27.3 API (no cancellation endpoint; `DELETE` requires a finished run).
- `pse context` interprets only the safe subset of the root `.gitignore`;
  if it contains negations, `**`, character classes, escapes, or is invalid, it marks it
  as `no interpretado` without simulating it.
- Migrations without checksum; an applied and edited migration is not detected.
- Backup encryption and salvaging an already inconsistent current state are out of scope (documented in `PENDING.md`).

## Recent decisions

- **ADR-031 to ADR-034:** versioned suites, deterministic verification, compensated rollback, and export with manifest.
- **ADR-035:** knowledge entries as versioned Markdown in `ArtifactStore`.
- **ADR-036:** optional FTS5 search with a deterministic fallback and no embeddings.
- **ADR-037:** approved context bundle as the only path to the provider.
- **ADR-038:** soft deletion of shared projects and artifacts.
- **ADR-039:** knowledge AI only with an approved bundle.
- **ADR-040:** consistent backup with the SQLite API before migrating.
- **ADR-041:** single version and resources packaged with Hatchling.
- **ADR-042:** root-cause stability, randomized order, and parallelization.
- **ADR-043:** read-only diagnostics and explicit repair.
- **ADR-044:** MIT license.
- **ADR-045:** full ZIP backup with manifest and recoverable restore.
- **ADR-046:** upgrade to Textual 8.2.8 with a test shim.
- **ADR-047:** CI actions pinned by SHA, explicit runners, and CI auditing.
- **ADR-048:** avoid double initial load when resuming screens in Textual 8.
- **ADR-049:** read-only `pse context` with deterministic Markdown, reuse of limits/redaction/paths, and secrets that cannot be included.
- **ADR-050:** isolated `openai_compatible` provider, strict URL validation, non-secret profile, `keyring` store with a safe allowlist, and resolution environment/configuration > store > none.

Full details in [`DECISIONS.md`](DECISIONS.md).

## Next steps

1. Remove run `150` of the historical tag `v0.8.1` when Gitea is upgraded or through authorized external intervention (the 1.27.3 API does not allow canceling/deleting queued runs).
2. Decide and authorize a public URL, publishing to PyPI/GitHub Releases, and public visibility.
3. Before making the history public, decide on the authoring email `historical-authoring-address` (do not rewrite it without express authorization).
4. Add Windows/macOS runners on Gitea if validating those systems in the active CI is desired (requires external configuration not authorized here).
5. Verify Reflection Beam with a real account and document retention/quotas.
6. Re-import of exported Markdown and suites; catalog and filters; binary signing if the product requires it.

## OpenCode Sessions

### 2026-12-14 - Phase 8: Project Knowledge

`OpenCode historical session`

### 2026-12-14 - Phase 9: Hardening and release preparation

Active OpenCode session; local commits without push.

### 2026-12-15 - Phase 10: Release preparation and remote CI

`OpenCode historical session` (former GitHub remote, tag `v0.8.1` and remote CI green; later archived due to spending limit).

### 2026-12-15 - Phase 11: Migration to Gitea and version 0.8.2

`OpenCode historical session` (Gitea CI, version 0.8.2, no public URL; history not rewritten).

### 2026-12-16 - Phase 12: `pse context` and documented CLI (0.9.0)

Active OpenCode session; `pse context` command, `docs/CLI.md`, ADR-049, version 0.9.0, and tag `v0.9.0` after CI turned green.

### 2026-12-17 - Phase 13: generic provider and secure key (0.10.0)

Active OpenCode session; `openai_compatible` provider, `keyring` store, `pse provider` commands, ADR-050, `docs/PROVIDERS.md`, version 0.10.0, and tag `v0.10.0` after CI turned green.

## Related documentation

- [`USAGE_GUIDE.md`](USAGE_GUIDE.md): practical guide for daily use on Windows, real examples, shortcuts, configuration, backups, and troubleshooting.
- [`PROVIDERS.md`](PROVIDERS.md): providers, `openai_compatible`, URL validation, `pse provider` commands, credentials store, and verification.
- [`CLI.md`](CLI.md): global installation, commands, options, exit codes, and `pse context`.
- [`USER_GUIDE.md`](USER_GUIDE.md): TUI workflows and CLI usage.
- [`SKILL_SUITE.md`](SKILL_SUITE.md): domain, validation, impact, change sets,
  export, and suites TUI.
- [`ARCHITECTURE.md`](ARCHITECTURE.md): layers, startup, and persistence.
- [`ROADMAP.md`](ROADMAP.md): phases and mapping to the contract.
- [`QUALITY_GATES.md`](QUALITY_GATES.md): gates and validation results.
- [`PENDING.md`](PENDING.md): explicit pending items and technical debt.
