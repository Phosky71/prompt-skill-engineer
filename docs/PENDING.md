# Pending items and technical debt

**English** | [Español](es/PENDING.md)


> **Internal document:** repository development notes; not required to use PSE.

## Current pending items

Everything in this section requires explicit owner action; nothing else is a
current pending task for the 0.12.0 documentation baseline. See `ROADMAP.md`.

- **Manual GitHub settings for the public repository:**
  - apply the 20 topics from [`github-metadata.md`](github-metadata.md) in
    **About → Topics** (currently none are configured);
  - protect `main` with a ruleset that blocks force-push and deletion, without
    required status checks because the GitHub workflow is manual-only;
  - enable private vulnerability reporting in **Settings → Code security**
    (currently disabled).
- **Real Reflection verification with a real key:** there is no
  `PSE_AI_API_KEY` or `REFLECTION_API_KEY` in the environment; live requests and
  an interview with an approved context package remain to be verified with a
  real account.

## Deferred decisions and out-of-scope work

- Publication on PyPI and GitHub Releases, and creation of new tags (including
  `v0.12.0`), are deliberately deferred; there is no publishing workflow.
- Automatic CI runs on Gitea; the GitHub Actions workflow remains manual-only
  (`workflow_dispatch`) and must not be changed to `push` or `pull_request`.
- The Dependabot configuration (`.github/dependabot.yml`) has been removed.
  Dependency versions and GitHub Actions commit pins are reviewed and updated
  manually with `uv` and the CI dependency audit; no automatic dependency or
  action-update PRs are generated.
- SSE streaming, Responses API, tool calling, and native structured outputs in
  `openai_compatible` are out of scope.
- Knowledge import from ZIP, URL, PDF, or other binaries is out of scope.
- Embeddings, vector retrieval, and multiuser synchronization are out of scope.

## Phase 15 / project scan context packages and version 0.12.0

- Completed: project scan context packages built from the deterministic
  date-free read-only `pse context` scanner with strict character/token budgets,
  source label, scan SHA-256, and package hash; the **Project Knowledge**
  context package screen accepts an optional local project folder.
- Completed: schema migration **9** adds source metadata columns without
  modifying earlier migrations and migrates existing schema 8 databases after a
  verified pre-migration backup.
- Completed: approved context reaches interviews (including the first turn),
  prompt/skill generation and review, and skill optimization analysis through a
  validated context gate that revalidates approval, hashes, project state, and
  `never_send`; send logs remain metadata-only.
- Completed: bilingual documentation and tests for project scan packages,
  schema 9, and the context gate; version **0.12.0** in
  `src/pse/__init__.py`, SQLite schema 9, and Python 3.11–3.14 support.
- Completed: documentation cleanup for the public GitHub repository, cancelled
  historical run 150, implemented context consent, and removal of the
  Dependabot configuration in favor of manual `uv` dependency review and the CI
  audit.
- Completed: automatic CI remains on Gitea and the GitHub Actions workflow is
  manual-only (`workflow_dispatch`) with hosted Linux, Windows, and macOS jobs.

## Phase 13 / generic provider and credential store (0.10.0)

- Completed: `openai_compatible` provider, Chat Completions only without streaming and optional `GET /models`, reusing `AIProvider`, registry, limits, and redaction; `fake` and `reflection` with no regressions.
- Completed: base URL validation on all paths (`https`; `http` only loopback/private network with warning), trailing-slash normalization, rejection of credentials/queries/fragments/endpoints, TLS always verified, no redirects, bounded timeout and response.
- Completed: `keyring>=25.7,<26.0` with service `pse`, stable per-profile user `provider@host`, `get_password` read, allowlist of secure backends, and rejection of `keyrings.alt`/fail/null/unknown; resolution environment/configuration > store > none; origin and backend reports without the value.
- Completed: `pse provider set|show|clear` commands, hidden input or `--key-stdin`, rejection of key as argument, textual confirmation of a new host other than Reflection persisted per host, non-secret profile `provider.json` under the current precedence.
- Completed: `pse doctor` and `pse doctor --verify-provider` with host, model, origin, backend, three minimal generic requests, and clear degradation of `/models`; 401/403/404/429/5xx errors translated without bodies or headers.
- Completed: offline tests with `httpx.MockTransport` and in-memory keyring, fixture blocking the real store, coverage of URL/key/CLI/doctor/redirects/errors/timeout/size/masking and absence of markers in outputs, logs, and files.
- Completed: `docs/PROVIDERS.md`, ADR-050, version 0.10.0 in `src/pse/__init__.py` and `uv.lock`, updated documentation, and CI with smoke tests for `pse provider show` and `pse context`; manual Windows verification with a simulated server and temporary Credential Manager entry, cleaned up at the end.
- Limitation: Linux backends without D-Bus/graphical session are unavailable in CI and the `PSE_AI_API_KEY` fallback is used; streaming/Responses/native tools and provider data consent/retention policies remain out of scope. Real Reflection verification is listed under current pending items.
- Deferred: publication on PyPI/GitHub Releases and new tags/releases are deliberately deferred; the historical run 150 finished cancelled and needs no further action; Windows/macOS automatic Gitea runners remain unavailable, while the manual GitHub workflow covers Linux, Windows, and macOS.

## Phase 12 / CLI and `pse context` (0.9.0)

- Completed: read-only `pse context [RUTA]` with UTF-8 Markdown output via `stdout` or `--output`/`--force`, configurable limits (`--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`), repeatable `--include`/`--exclude`, `--tree-only`, `--no-tree`, and `--no-date`; prioritizes README/metadata/docs/entrypoints and marks truncation and omissions with their reason.
- Completed: security guarantees with tests: read-only, no content execution, no network/provider/PSE configuration, secrets excluded by name with no inclusion option and masked in text, root `.gitignore` with a safe subset, symlinks/junctions not followed, safe paths, bounded binaries/reads, tolerant UTF-8, and exit codes 0/2/3/4/5/6/7 without stack traces.
- Completed: `docs/CLI.md` with real help for all commands, global installation (`uv tool install`, `uv tool update-shell`, `where pse`/`where.exe pse`, update, uninstall, `--editable`), CMD/PowerShell, `PSE_*` (`set`/`setx`), `doctor`/`backup`/`restore`, and `pse context`; linked from README and `USER_GUIDE.md`; ADR-049.
- Completed: version 0.9.0, verified lockfile, local 3.11–3.14 matrix, wheel/sdist with `twine check`, clean install, and `pse context` smoke test from another directory; Gitea CI green four times and on tag `v0.9.0`.
- Deliberate limitation: `pse context` does not interpret full or nested `.gitignore` files (only the root safe subset; negations, `**`, classes, escapes, or invalid files are marked as `no interpretado`), does not follow internal symlinks or junctions (omitted as `symlink (no seguido)`), does not offer JSON/XML output, does not compress output, and omits files larger than `--max-file-bytes` without truncating them.
- Completed: daily usage guide [`USAGE_GUIDE.md`](USAGE_GUIDE.md) for Windows (CMD/PowerShell), linked from README and `CLI.md`, with examples verified using the installed binary and a synchronization test against the real help.
- Deferred product decision: additional output formats or a more complete `.gitignore` parser are not required by the current contract.

## Phase 10 / migration to Gitea (0.8.2)

- Completed: Gitea 1.27.3 configured as the automatic CI remote without storing remote URLs in versioned files; `main` and tag `v0.8.1` (commit `2554dc7`; no history rewrite). The former GitHub remote was archived and is not pushed to.
- Completed: CI migrated to `.gitea/workflows/ci.yml`; previous duplicate workflow removed; Linux × Python 3.11-3.14 matrix, SHA-pinned actions, audit, build, and clean-install; Reflection opt-in via `workflow_dispatch`.
- Runner inventory (2026-12-15): one online Linux runner was available on Gitea (no repository or organization runners, no Windows or macOS runners), and GitHub had no self-hosted runners. No additional runner was installed.
- Limitation: automatic CI on Gitea is Linux-only; the manual GitHub workflow covers Linux, Windows, and macOS.
- Completed: historical run `150` for tag `v0.8.1` (previous workflow) finished `cancelled`; it is closed and needs no further action.
- Completed: `[project.urls]` declares the public GitHub repository URLs and README uses public GitHub links; the repository is public at `https://github.com/Phosky71/prompt-skill-engineer`.
- Deferred decision: publication on PyPI/GitHub Releases and new tags are not authorized; no credentials or publishing workflow are configured.
- Pending: real verification with Reflection Beam; no `PSE_AI_API_KEY` or `REFLECTION_API_KEY` in the environment.
- Resolved by publication: the history was not rewritten and retains its original authoring metadata; the GitHub repository is public.

## Phase 9.1: infrastructure pending items

- Backup encryption and incremental/cloud backup: out of scope; full ZIPs contain artifacts and possible secrets and are not encrypted.
- Replacement of the previous backup when the current state is already inconsistent: `restore` requires being able to create a complete `pre-restore` and aborts otherwise; there is no broken-state salvage mode.
- The test shim for `Static.renderable`/`Label.renderable` maintains compatibility with Textual 8.2.8; it can be removed by migrating UI assertions to `.content`.
- Migrations prior to Phase 9.1 are not modified; no new migration was added.

## Phase 9: infrastructure pending items

- Quarantine of secrets embedded in imported skills still requires a product policy.
- Migrations without content checksum: an already-applied and edited migration is not detected.
- Binary signing, native installers, and automatic updates remain out of scope.

## Phase 8: product/UI pending items

- Re-import of the exported Markdown format (`knowledge-manifest.json` + entries).
- Bulk editing and navigable visual relationships; the current editor is per entry.
- Semantic search/embeddings; ranking is deterministic and explainable.
- Scheduling of staleness review reminders; the mark is manual or set during scanning.
- Modal confirmation dialog; destructive actions use double press/explicit keys.
- Real Reflection Beam verification: no key in the environment, so AI knowledge analysis is **not verified live**.

## Phase 7: product/UI pending items

- Re-import an exported suite (`pse-suite.json` + directories) to reconstruct the definition; export verification already exists.
- Remove members from the TUI; the application layer exposes `remove_member` with tests, but the workspace does not yet have a shortcut.
- Structured editing of members, dependencies, and contracts with forms; the current editor uses validated JSON.
- Automatic pin synchronization when applying skill changes outside a change set.
- Suite catalog, search, and filters; the current list is paginated at 50.
- Modal confirmation dialog; impact and regression confirmations use explicit keys in the application layer.
- Real Reflection Beam verification: no key in the environment, so AI suite analysis is **not verified live**.

## Phase 6: product/UI pending items

- Import of plain Markdown files other than `SKILL.md` (OpenCode allows them at the root of a source; PSE does not yet).
- Import of ZIP, URL, or HTTP catalogs; requires specific defenses.
- Free editing of skill files from the TUI; only an external edit is adopted.
- Modal confirmation dialog; reinforced confirmations use explicit keys.
- Real verification with Reflection Beam: there is no key in the environment, so AI analysis remains **not verified live**.
- Embedded secrets are preserved in the local immutable copy to avoid breaking the original; they are masked in the UI, logs, and provider. The import report shows an explicit warning. A quarantine/deletion policy requires a product decision.

## Phase 4: product/UI pending items

- Free editing of the prompt from the TUI; only an external edit is adopted as a new version.
- Interactive overwrite confirmation dialog on export; the API requires `overwrite=True` and the UI reports the conflict.
- Deeper semantic review than deterministic rules and provider findings.
- Selective batch proposal management; currently all proposals or a selected one are accepted/rejected.
- Real verification with Reflection Beam: there is no key in the environment, so generation and review remain **not verified live**.

## Phase 3: product/UI pending items

- Manual editing of items and individual confirmation/rejection from the UI; the application layer already accepts `item_ids` in confirm/reject.
- Interview management and archiving from the UI (rename, delete, duplicate).
- The default script of the `fake` provider for interviews remains fixed; it is a test/demo aid, not a real interviewer.

## Phase 2: product/UI pending items

- Revert button or flow from History & Versions. `ArtifactStore.revert_version` already exists and is tested.
- Arbitrary selection of two versions for diffing. The current UI compares one version with the previous one.
- Artifact deletion/archiving policy from the UI and historical snapshot cleanup. `ArtifactStore` does not delete history.
- Large file viewer and explicit binary support (currently UTF-8 text).
- Exporting a version to a user-chosen path.

## Reflection Beam

Details and sources in `REFLECTION_BEAM.md`.

- Verification with a real account: available model, quotas, retention, and limits.
- SSE streaming.
- Tool calling and structured outputs.
- List/query models.
- Retries with backoff and `Retry-After`.
- Handling of missing `reasoning_content` in assistant histories.
- Prompt caching with `x-session-affinity` / `x-session-id`.
- Show retention (`reflection-data-retention`) to the user.
- Anthropic-compatible endpoint.

## Known technical debt

| Item | Impact | Plan |
|---|---|---|
| Private hook `App._handle_exception`, now encapsulated | Could change in Textual 2.x | The contract is isolated in `textual_compat.py`; test fails explicitly. Review when upgrading. |
| Author email in history | The public GitHub history retains the original authoring metadata; history was not rewritten | No rewrite planned; any rewrite requires explicit authorization. |
| Single Linux automatic CI runner | Automatic CI on Gitea runs on Linux only; Windows is tested locally and the manual GitHub workflow covers Linux, Windows, and macOS | Keep automatic CI on Linux and use the manual GitHub matrix for the other systems. |
| Historical run 150 | Run of tag `v0.8.1` with old runner labels; it finished `cancelled` | Closed; no action pending. |
| Public project metadata | `[project.urls]` and README point to the public GitHub repository | Maintained; no action pending. |
| `.gitignore` of `pse context` | Only a safe subset of the root `.gitignore` is interpreted; the rest is reported as uninterpreted | Documented in `CLI.md` and ADR-049; use `--exclude` or extend with tests if required. |
| Append-only versions, no delete | History cannot be purged via API | Deliberate decision; if needed, design archiving/purging with auditing. |
| Per-process write lock only | Two processes could compete for the same artifact | SQLite/unique detect conflicts; evaluate a system lock or single-instance mode. |
| Canonical file integrity is checked on get/verify/save/UI, not on every listing | An external change is not shown in the listing until opened/verified | Add integrity status to listings if the cost is acceptable. |
| UTF-8 content in memory | Very large files consume memory | Streaming/bounded reading in a later phase. |
| Migrations without checksum | An edited migration already applied is not detected | Evaluate checksums/strict immutability. |
| Listings capped at 200 | They do not cover huge datasets in a single page | The UI paginates; if needed, keyset cursor. |
| Distribution unpublished | Wheel and sdist build and test locally; PyPI/GitHub Releases publication is deliberately deferred by owner decision | Publish only with express authorization and verify installation from the index. |
| No physical terminal tests | The headless pilot does not cover real ANSI/terminfo | Manual smoke testing in target terminals. |
| Context sending consent | Implemented in 0.12.0 through previewed, hash-approved context packages and a validated context gate | Closed; no action pending. |
| Fake provider with fixed interview script | The demo stalls if it runs long | Keep it as a testing tool; generation/review use specification-derived responses and per-scenario scripts. |
| `uv.lock` generated with uv 0.13.14 | Future uv versions could require regenerating it | Keep `uv lock --check` in CI and update dependencies manually with `uv`. |

## Criterion

A pending item is not an authorization to implement a future phase. Each one requires its own scope, tests, and criteria.
