# Pending items and technical debt

**English** | [Español](es/PENDING.md)


> **Internal document:** repository development notes; not required to use PSE.

## Future functional phases

Everything below is out of scope for 0.11.0 and must not be implemented in advance. See `ROADMAP.md`.

- PyPI/GitHub Releases publishing and public URL/visibility: not authorized; no public URL is configured.
- Real Reflection verification: no key in the environment.
- SSE streaming, Responses API, tool calling, and native structured outputs in providers: out of scope for `openai_compatible`.
- Knowledge import from ZIP, URL, PDF, or other binaries.
- Embeddings, vector retrieval, and multiuser synchronization (out of scope).

## Phase 13 / generic provider and credential store (0.10.0)

- Completed: `openai_compatible` provider, Chat Completions only without streaming and optional `GET /models`, reusing `AIProvider`, registry, limits, and redaction; `fake` and `reflection` with no regressions.
- Completed: base URL validation on all paths (`https`; `http` only loopback/private network with warning), trailing-slash normalization, rejection of credentials/queries/fragments/endpoints, TLS always verified, no redirects, bounded timeout and response.
- Completed: `keyring>=25.7,<26.0` with service `pse`, stable per-profile user `provider@host`, `get_password` read, allowlist of secure backends, and rejection of `keyrings.alt`/fail/null/unknown; resolution environment/configuration > store > none; origin and backend reports without the value.
- Completed: `pse provider set|show|clear` commands, hidden input or `--key-stdin`, rejection of key as argument, textual confirmation of a new host other than Reflection persisted per host, non-secret profile `provider.json` under the current precedence.
- Completed: `pse doctor` and `pse doctor --verify-provider` with host, model, origin, backend, three minimal generic requests, and clear degradation of `/models`; 401/403/404/429/5xx errors translated without bodies or headers.
- Completed: offline tests with `httpx.MockTransport` and in-memory keyring, fixture blocking the real store, coverage of URL/key/CLI/doctor/redirects/errors/timeout/size/masking and absence of markers in outputs, logs, and files.
- Completed: `docs/PROVIDERS.md`, ADR-050, version 0.10.0 in `src/pse/__init__.py` and `uv.lock`, updated documentation, and CI with smoke tests for `pse provider show` and `pse context`; manual Windows verification with a simulated server and temporary Credential Manager entry, cleaned up at the end.
- Pending: real Reflection verification still lacks a key in the environment; Linux backends without D-Bus/graphical session are unavailable in CI and the `PSE_AI_API_KEY` fallback is used; streaming/Responses/native tools and consent/retention policies remain out of scope.
- Pending: PyPI/GitHub Releases publishing, public URL, and visibility still require express authorization; historical run `150` and Windows/macOS runners unchanged.

## Phase 12 / CLI and `pse context` (0.9.0)

- Completed: read-only `pse context [RUTA]` with UTF-8 Markdown output via `stdout` or `--output`/`--force`, configurable limits (`--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`), repeatable `--include`/`--exclude`, `--tree-only`, `--no-tree`, and `--no-date`; prioritizes README/metadata/docs/entrypoints and marks truncation and omissions with their reason.
- Completed: security guarantees with tests: read-only, no content execution, no network/provider/PSE configuration, secrets excluded by name with no inclusion option and masked in text, root `.gitignore` with a safe subset, symlinks/junctions not followed, safe paths, bounded binaries/reads, tolerant UTF-8, and exit codes 0/2/3/4/5/6/7 without stack traces.
- Completed: `docs/CLI.md` with real help for all commands, global installation (`uv tool install`, `uv tool update-shell`, `where pse`/`where.exe pse`, update, uninstall, `--editable`), CMD/PowerShell, `PSE_*` (`set`/`setx`), `doctor`/`backup`/`restore`, and `pse context`; linked from README and `USER_GUIDE.md`; ADR-049.
- Completed: version 0.9.0, verified lockfile, local 3.11–3.14 matrix, wheel/sdist with `twine check`, clean install, and `pse context` smoke test from another directory; Gitea CI green four times and on tag `v0.9.0`.
- Pending / deliberate limitation: `pse context` does not interpret full or nested `.gitignore` files (only the root safe subset; negations, `**`, classes, escapes, or invalid files are marked as `no interpretado`), does not follow internal symlinks or junctions (omitted as `symlink (no seguido)`), does not offer JSON/XML output, does not compress output, and omits files larger than `--max-file-bytes` without truncating them.
- Completed: daily usage guide [`USAGE_GUIDE.md`](USAGE_GUIDE.md) for Windows (CMD/PowerShell), linked from README and `CLI.md`, with examples verified using the installed binary and a synchronization test against the real help.
- Pending: product decision on additional output formats or a more complete `.gitignore` parser; they are not required by the current contract.

## Phase 10 / migration to Gitea (0.8.2)

- Completed: private remote repository on Gitea 1.27.3 (internal URL only in local Git configuration, not versioned), local `origin` pointing to Gitea, `main`, and tag `v0.8.1` (commit `2554dc7`; no history rewrite). The previous GitHub remote is kept locally as `archived-remote` with no new push; its CI was blocked by a spending limit and is not used.
- Completed: CI migrated to `.gitea/workflows/ci.yml`; instance runner `instance-runner` online (labels `ubuntu-latest` and `trusted-runner`), Linux × Python 3.11-3.14 matrix, SHA-pinned actions, audit, build, and clean-install; `reflection` job opt-in via `workflow_dispatch`.
- Runner inventory (2026-12-15): GitHub reports 0 self-hosted runners in the repository and the account has no accessible organizations; the local machine has no typical runner services, processes, or directories; Gitea has 0 repository runners, 0 organization runners, and 1 instance runner (`instance-runner`, online, labels `ubuntu-latest` and `trusted-runner`). There was no runner to migrate and `INSTALAR_RUNNER_WINDOWS` is `no`; no runner was installed.
- Pending: there are no Windows or macOS runners in Gitea; Linux is the only system verified in the new CI. Windows is tested locally; macOS is not verified in this phase's CI.
- Pending: run `150` for the historical tag `v0.8.1` (previous workflow with unavailable runner labels) remains `queued`. The Gitea 1.27.3 API does not expose a run-cancellation endpoint and `DELETE` rejects the run with `400 this workflow run is not done`; removing it requires a Gitea upgrade or external intervention.
- Pending: empty `[project.urls]` and README with relative links; project metadata should only be completed once an accessible public URL exists.
- Pending: PyPI/GitHub Releases publishing; no authorization, credentials, or publishing workflow.
- Pending: public visibility of the repository on Gitea; not authorized, remains private.
- Pending: real verification with Reflection Beam; no `PSE_AI_API_KEY` or `REFLECTION_API_KEY` in the environment.
- Pending: decide on the authorship email `historical-authoring-address` present in the history before any eventual change to public visibility; the history was not rewritten (the rewrite parameter was not set to yes).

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
| Author email in history | All commits use `historical-authoring-address`; it would be visible if the repository became public | Decide before changing visibility; do not rewrite published history without express authorization. |
| Single Gitea runner | Only the instance runner `instance-runner` exists online with `ubuntu-latest` and `trusted-runner` labels; there are no repository/org or Windows/macOS runners | CI covers Linux only; registering additional runners is unauthorized external configuration. |
| Run 150 in queue | Run of historical tag `v0.8.1` with old runner labels that are no longer available; Gitea API 1.27.3 has no cancellation endpoint and `DELETE` rejects unfinished runs | Upgrade Gitea or retire it through authorized external intervention. |
| Metadata without public URL | `[project.urls]` is empty and the README uses relative links | Complete once an accessible public URL exists. |
| `.gitignore` of `pse context` | Only a safe subset of the root `.gitignore` is interpreted; the rest is reported as uninterpreted | Documented in `CLI.md` and ADR-049; use `--exclude` or extend with tests if required. |
| Append-only versions, no delete | History cannot be purged via API | Deliberate decision; if needed, design archiving/purging with auditing. |
| Per-process write lock only | Two processes could compete for the same artifact | SQLite/unique detect conflicts; evaluate a system lock or single-instance mode. |
| Canonical file integrity is checked on get/verify/save/UI, not on every listing | An external change is not shown in the listing until opened/verified | Add integrity status to listings if the cost is acceptable. |
| UTF-8 content in memory | Very large files consume memory | Streaming/bounded reading in a later phase. |
| Migrations without checksum | An edited migration already applied is not detected | Evaluate checksums/strict immutability. |
| Listings capped at 200 | They do not cover huge datasets in a single page | The UI paginates; if needed, keyset cursor. |
| Distribution unpublished | Wheel and sdist are ready and tested locally; public URL and authorized publishing to PyPI/GitHub Releases are pending | Publish with express authorization and verify installation from the index. |
| No physical terminal tests | The headless pilot does not cover real ANSI/terminfo | Manual smoke testing in target terminals. |
| No consent for sending context | The interview sends a bounded context to the configured provider | Add display of the exact context and explicit confirmation before connecting real providers. |
| Fake provider with fixed interview script | The demo stalls if it runs long | Keep it as a testing tool; generation/review use specification-derived responses and per-scenario scripts. |
| `uv.lock` generated with uv 0.13.14 | Future uv versions could require regenerating it | Keep `uv lock --check` in CI. |

## Criterion

A pending item is not an authorization to implement a future phase. Each one requires its own scope, tests, and criteria.
