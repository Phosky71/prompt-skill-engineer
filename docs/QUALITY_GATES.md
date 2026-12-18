# Quality Gates

**English** | [Español](es/QUALITY_GATES.md)


> **Internal document:** repository development notes; not required to use PSE.

Every increment must pass these gates before being considered complete. A model self-assessment does not replace deterministic tests.

## Phase 14 result and version 0.11.0

- Version **0.11.0** in `src/pse/__init__.py` and lockfile verified with `uv lock --check`; English/Spanish catalogs packaged in wheel and sdist; documentation translated with Spanish preserved under `docs/es/` and `README.es.md`.
- Full local matrix on Python 3.11-3.14: tests pass with >= 96 % coverage, ruff check/format, mypy, pip-audit, actionlint, build and twine check; clean installation of wheel and sdist 8/8 with `pse --version`, `pse language show`, `pse provider show` and bilingual `pse context` from another directory.

## Reference commands

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest --cov=pse --cov-report=term-missing
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src
uv lock --check
```

On Linux/macOS, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

## Python matrix

| Version | Tests | Coverage | Ruff | Format | Mypy |
|---|---|---|---|---|---|
| 3.11.18 | 826 passed | 96.37 % | OK | OK | OK |
| 3.12.16 | 826 passed | 96.37 % | OK | OK | OK |
| 3.13.18 | 826 passed | 96.38 % | OK | OK | OK |
| 3.14.10 | 826 passed | 96.38 % | OK | OK | OK |

Parallel execution with 4 workers, random order, and a stability criterion of
19 runs. Textual tested: `8.2.8` across the entire matrix (`>=8.2.8,<9.0`).
The isolated evaluation of 8.2.8 versus 1.0.0 is in `docs/DECISIONS.md`
(ADR-046).

Environments used: `.venv311` (user-created and preserved), `.venv312`, `.venv313`, `.venv`. The last three are local environments ignored by Git.

## Gates

1. **Correctness:** unit and integration tests cover expected and failure paths. Tests in `skip` are not accepted to hide failures.
2. **Types and schemas:** `mypy src` in `strict`, Pydantic validating models/configuration, and `ruff` with no errors.
3. **Persistence and backups:** migrations from empty and from every schema 1–8 with data; `integrity_check` and `foreign_key_check`; idempotent repetition; rollback; rejection of future databases without modifying them; full ZIP backup with database, artifacts, and manifest; concurrent inconsistency detection; validated restoration before touching anything, full `pre-restore` backup, recovery journal, legacy/`--db-only` compatibility, rotation and permissions; pagination; round-trip; reconnection.
4. **Store:** create/version/read/diff/revert cycle; simulated failure before commit with no orphans; canonical publication completed after a failure; snapshot and canonical file integrity; journal and quarantine; adoption of external edits.
5. **Interview:** valid and invalid JSON with bounded repair; nonexistent references; attempts to downgrade confirmed items; repeated questions; instruction injection; cancellation; resumption; forced closure; versioned artifact.
6. **Prompt:** generation with coverage and traceability; malformed JSON/extra fields; open items as facts; deterministic linter; AI review with invalid locations; stale/overlapping proposals; atomic application; secure export; manual editing; reconciliation; reference scenarios.
7. **Skill:** dedicated interview and sufficiency; generation with validated sections/resources; inert scripts; structure/coverage/risk linter; AI review with rejections; stale/overlapping proposals; atomic application; export with hashes and no silent overwrite; reconciliation; reference scenarios and adversarial tests.
8. **Skill Optimizer:** import with limits, symlinks, binaries, UTF-8, traversal, and dangerous names; immutable original; immutable v1; duplicates/changes; defect corpus; AI analysis with false locations and injection; proposals with preservation; revalidation; export with original confirmation; recovery.
9. **Skill Suite:** pinned members and collisions; graph with canonical cycles, orphans, and single points of failure; contracts, interfaces, and conventions; overlapping responsibilities; individual linter and safety propagation; deterministic impact with accepted proposals; all-or-nothing change sets with rollback and reconciliation; export with manifest, backup, and SHA-256 verification; corpus of defective and healthy suites; AI adversarial tests; headless smoke.
10. **Project Knowledge:** projects, versioned entries with history/diff/revert, links and relationships, types/states/validity, secure document import, FTS5 search and fallback, explainable ranking, context package with preview/hash/approval, `never_send`, masking, send log, inferred preload, contradictions, traceability, proposals, deterministic + AI analysis, export, and headless smoke.
11. **Security:** secrets masked in UI/logs/provider; content treated as data; paths within the root; rejection of `..`, reserved names, dangerous characters, and escaping symlinks; bounded interview/prompt/skill/suite context; AI does not introduce nonexistent references.
12. **UX:** headless app with seven sections; Prompt Engineering, Skill Creation, Skill Optimization, Skill Suite Management, and Project Knowledge with their complete flows; History lists artifacts/versions, shows content, diff, empty states, and errors.
13. **Textual contract:** `validate_textual_hook()` fails explicitly if the private hook changes; the fallback is tested.
14. **Traceability:** decisions in `DECISIONS.md`; open items in `PENDING.md`; phase changes in `CHANGELOG.md`.
15. **Reproducibility:** `uv.lock` generated and `uv lock --check` green; wheel and sdist verified; clean install on 3.11–3.14 from both artifacts.
16. **Stability:** 10 consecutive runs on the main version and 3 on each of the others, with random order and 4 workers, 0 failures; no `skip`, `xfail`, or automatic retries.
17. **Supply chain security:** `pip-audit` with no known vulnerabilities; Ruff `S` rules; CI actions pinned by SHA, Gitea runner `ubuntu-latest`, `persist-credentials: false`, and read-only permissions; restrictive permissions; logs without secrets or sensitive content; MIT `LICENSE` included in wheel/sdist and declared with PEP 639; backup files validated against zip-slip, links, absolute paths, reserved names, and zip bombs.
18. **Volume:** 5,000 versioned artifacts, 2,000 knowledge entries, and a 500-member suite; insertion <15 s, paginated queries/search <2 s, and suite analysis <2 s; full backup of 1,000 artifacts <30 s, with thresholds documented in `tests/integration/test_volume.py` and `tests/integration/test_backup_artifacts.py`.
19. **Coverage:** threshold `--cov-fail-under=95` with a real margin ≥1 point (96.30 % in the final validation; `context.py` and `cli_context.py` at 100 %).
20. **Isolation:** tests with temporary directories, no network, credentials, or real services; `PSE_*` variables and `.env` isolated.
21. **CLI and context (`pse context`):** read-only with the single file `--output`; no content execution, network, provider, or configuration loading; secrets excluded by name with no inclusion option and masked in text; root `.gitignore` with reported safe subset; no following of symlinks/junctions; paths, reserved names, loops, and limits tested with unit and integration tests; codes 0/2/3/4/5/6/7 documented; `docs/CLI.md` matches the actual help literally (`tests/unit/test_cli_docs.py`) and `pse context` smoke installed from another directory in the matrix and in CI.
22. **Providers and credentials:** `openai_compatible` Chat Completions only without streaming and optional `GET /models`; URL validation on all paths rejecting credentials/queries/fragments/endpoints and warning on HTTP loopback/private network; TLS always verified, redirects not followed, maximum timeout and response size; `keyring` only with secure backends and rejection of `keyrings.alt`/fail/null/unknown; key never in logs, exceptions, `repr`, reports, SQLite, `.env`, files, or output; source environment/configuration > store > none; `pse provider set|show|clear`, new host confirmation, `doctor --verify-provider` with three minimal requests and clear `/models` degradation; offline tests with `MockTransport` and in-memory backend, fixture blocking the real store, and `pse context` with no network or provider.

## Recorded result of Phase 9.1

Validation date: 2026-12-15.

- `pytest -q -n 4` (random order): **564 passed** (0 failed, 0 skipped) across the 3.11–3.14 matrix.
- Coverage: **96.10 %** (`source = ["pse"]`, 14212 statements, 554 missing; measured on 3.14 with `--cov-fail-under=95`, margin +1.10 points).
- Stability: **19 runs** (10 on 3.14 and 3 on each of 3.11, 3.12, and 3.13), 0 failures, with random order and `-n 4`.
- Duration: **38–70 s** with 4 workers on 3.14 (serial baseline of Phase 9: 167–191 s).
- `ruff check .`: **All checks passed**; `ruff format --check .`: **294 files already formatted**; `mypy src`: **Success** (163 source files).
- `uv lock --check`: **green** (project 0.8.1, Textual 8.2.8).
- MIT license: `LICENSE` in `.dist-info/licenses/LICENSE` of the wheel and root of the sdist; `License-Expression: MIT` and `License-File: LICENSE` in metadata; packaging test green.
- Full backups: round-trip with projects, sessions, versioned artifacts, suites, knowledge, and packages; 27 adversarial/extra tests; restoration from schema 7 with migration; volume of 1,000 artifacts.
- Migrations 1–8, integrity, foreign keys, future schema, and corruption tested.
- Wheel and sdist cleanly installed on 3.11–3.14, with `pse --version`, headless smoke (templates, styles, schema 8), and `pse doctor`.
- `pip-audit` (2.10.1): **no known vulnerabilities**. `actionlint 1.7.12`: **no errors**.
- Textual 8.2.8 across the entire matrix; isolated 1.0.0 vs 8.2.8 evaluation documented in ADR-046.
- Real Reflection Beam verification: **not performed** due to the absence of `PSE_AI_API_KEY`/`REFLECTION_API_KEY`; command ready and tested with doubles.
- CI: hardened workflow validated locally in this phase; the historical remote run was archived when CI migrated to Gitea (Phase 11).

Percentages and counts must be updated when the suite changes.

## Historical result of Phase 10 (previous remote archived)

Validation date: 2026-12-15.

The CI of the previous remote was blocked by the account's spending limit and its
remote is kept locally as `archived-remote`, currently unused. The local
validation of that phase is recorded in the Git history and in the
CHANGELOG; the active automatic CI is Gitea, and the GitHub Actions workflow is
manual-only (`workflow_dispatch`).

## Result of the Gitea migration and version 0.8.2

Validation date: 2026-12-15.

- Version **0.8.2** in the single source (`src/pse/__init__.py`) and `uv.lock` regenerated.
- `pytest -q -n 4` (random order): **568 passed** on the local matrix 3.11–3.14.
- Coverage: **96.11%** (`source = ["pse"]`, 14241 statements, 554 missing; measured with 3.14).
- `ruff check .` **OK**; `ruff format --check .` **OK**; `mypy src` **OK**; `uv lock --check` **OK**.
- Gitea workflow `.gitea/workflows/ci.yml`: the only CI workflow at that phase; instance runner `instance-runner` online with labels `ubuntu-latest` and `trusted-runner`; Python 3.11–3.14, actions pinned by SHA, `actionlint` with no errors; previous duplicate workflow removed.
- Runner inventory: `gh api` returns 0 self-hosted runners in the repository and the account has no accessible organizations; in Gitea there are 0 repository runners, 0 organization runners, and 1 instance runner (`instance-runner`, online, labels `ubuntu-latest` and `trusted-runner`); on the local machine no typical runner services, processes, or directories were found. There was no self-hosted GitHub runner to migrate and `INSTALAR_RUNNER_WINDOWS` is `no`; no new runner was installed.
- `tests/test_ci_workflow.py` updated to `.gitea/workflows/ci.yml`; `tests/test_packaging.py` verifies the workflow in the sdist.
- `[project.urls]` empty and README with relative links; wheel/sdist validated with ephemeral `twine check`; `METADATA` without `Project-URL`, internal URLs, or emails.
- Clean installation of wheel and sdist on 3.11–3.14 (8/8) with `pse --version`, headless smoke, and `pse doctor`.
- **Limitations:** Gitea only has the Linux instance runner (`instance-runner`, used label `ubuntu-latest`); Windows is tested locally and macOS is not verified in the new CI. The previous remote is kept locally as `archived-remote` without a new push. No public URL is configured. Reflection Beam is not verified live due to the absence of a key. Backups are not encrypted. History was not rewritten and still contains the author email pending a decision.

## Phase 12 result and version 0.9.0

Validation date: 2026-12-16.

- Version **0.9.0** in `src/pse/__init__.py` and `uv.lock` verified with `uv lock --check`; annotated tag `v0.9.0` created after the Gitea CI passed green.
- `pytest -q -n 4` (random order): **611 passed** on the local matrix Python 3.11.18, 3.12.16, 3.13.18, and 3.14.10; 0 failures, 0 skipped. Coverage **96.30%** (14963 statements, 554 missing; `pse/application/context.py` and `pse/interface/cli_context.py` at 100%).
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check`, `actionlint 1.7.12` green; `uv build` with wheel and sdist and ephemeral `twine check` passed.
- Clean installation of wheel and sdist on all four versions from a directory outside the repository, with `pse --version`, `scripts/smoke_installation.py`, `pse doctor`, and a real `pse context` smoke test on a sample project run from another directory.
- `pse context`: 40 new tests (`tests/unit/test_context_unit.py`, `tests/integration/test_context_cli.py`, `tests/unit/test_cli_docs.py`, and architecture) covering empty project, exact deterministic output, file/byte/depth limits, truncation, default/custom exclusions and safe/uninterpreted `.gitignore`, secrets never shown and masking with PEM blocks, escaping symlink, paths with spaces/Unicode, binaries, huge file, invalid UTF-8, widened fences, `--output` with/without `--force`, codes 3/4/5/6/7 without tracebacks, read-only project access, absence of network/subprocess/provider/configuration, and idempotence.
- `docs/CLI.md` verified literally against `pse --help` and `pse <cmd> --help` (width 80); global installation/upgrade/uninstallation/`--editable`, CMD/PowerShell, `set`/`setx`, `doctor`/`backup`/`restore`, and `pse context` documented.
- `docs/USAGE_GUIDE.md` in Spanish for Windows, linked from `README.md` and `CLI.md`; `tests/unit/test_usage_docs.py` checks that all real subcommands and options appear, that command blocks use only existing options, and that the sdist includes the guide.
- Gitea CI `.gitea/workflows/ci.yml`: `clean-install` job with `pse context` smoke from another directory; four green runs on `main` (no flakiness) and a green run for tag `v0.9.0`.
- Deliberate pending items for `pse context`: JSON/XML output and complete/nested `.gitignore`; details in `PENDING.md` and ADR-049.

## Phase 13 result and version 0.10.0

Validation date: 2026-12-17.

- Version **0.10.0** in `src/pse/__init__.py` and `uv.lock` verified with `uv lock --check`; `keyring==25.7.0` (MIT license) and transitive dependencies locked.
- Local Python matrix 3.11.18, 3.12.16, 3.13.18, and 3.14.10: **781 passed** on each version in random order and global coverage **96.40%** (`--cov-fail-under=96`; 15,817 statements; 569/570 uncovered depending on version). The final matrix ran with `-n 2` to avoid temporary budget failures under machine load; in earlier `-n 4` runs under load, backup/volume/UI time-budget tests failed transiently and passed in isolation; there are no hidden `skip`, `xfail`, or retries.
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check`, and `actionlint 1.7.12` green in all four environments; `pip-audit 2.10.1` with no known vulnerabilities on `.venv` (the project itself is not on PyPI and is skipped).
- `uv build` with 0.10.0 wheel and sdist; ephemeral `twine check` passed on both; clean installation 8/8 (wheel and sdist × 3.11–3.14) with `pse --version`, `scripts/smoke_installation.py`, `pse doctor`, `pse provider show`, and `pse context` from an external directory.
- Manual Windows verification from another directory with a simulated loopback server (Chat Completions and Models): `pse provider set` with host confirmation and `--key-stdin`, temporary entry visible in Credential Manager (`target=pse`, single user `openai_compatible@127.0.0.1:<port>`) and value retrievable via `get_password`; `provider show` without the key; `doctor --verify-provider` with `GET /models` + three Chat Completions (ping, structured, invalid model 404) and exit codes 0; `provider clear` deleted the temporary entry and the profile does not contain the key; sandbox cleaned up and previous tool state restored (editable installation pointing to the repository; at the start `uv tool list` showed stale 0.9.0 metadata with a 0.10.0 editable executable).
- Reflection Beam live: **not verified** (no `PSE_AI_API_KEY` or `REFLECTION_API_KEY` in the environment, rechecked on 2026-12-17); official documentation rechecked: base `https://api.reflection.ai/openai/v1`, adapter retained.
- Gitea CI: `.gitea/workflows/ci.yml` with `pse provider show` and `pse context` smoke; it runs on `main` (push and three `workflow_dispatch` runs) and the annotated tag `v0.10.0` is created and pushed after the CI is green, also observing its CI.

## Platform assumptions

- Paths built with `pathlib`; separators are not concatenated.
- SQLite uses `file://` URI for reading and closes connections before `os.replace`;
  otherwise, Windows blocks the backup replacement.
- Permissions 0700/0600 are applied on POSIX; on Windows the profile ACLs are
  inherited and `chmod` is a deliberate no-op.
- Symbolic link tests inject the scenario; creating real symlinks on
  Windows requires privileges that CI does not guarantee.
- `.gitattributes` sets `* text=auto eol=lf` so that fixtures and code remain
  identical on Windows, Linux, and macOS.
- Only Windows runs locally. The active automatic Gitea CI validates Linux
  (`ubuntu-latest`); Windows and macOS have no runner in Gitea and are not
  verified in the automatic Gitea CI (the historical run from the previous remote
  is archived). The GitHub Actions workflow is manual-only (`workflow_dispatch`).
