# Release Process

**English** | [Español](es/RELEASE.md)


> **Internal document:** repository development notes; not required to use PSE.

This document describes how to build, verify, and install PSE without publishing
anything. The private Gitea remote is configured locally as `origin` and has no
versioned public URL; the previous remote is kept locally as `archived-remote`,
with no new push and with its CI blocked by a spending limit. The annotated tags
`v0.8.1` (`2554dc7`), `v0.8.2` (`5ceed7e`), `v0.9.0` (`97858f9`), and `v0.10.0`
exist in the unrewritten history; each release is tagged after Gitea CI passes
green. Publishing to PyPI or GitHub Releases still requires **explicit user
authorization**; there are no publishing credentials or publishing workflows
configured.

## 1. Pre-flight checks

```powershell
git status --short
uv lock --check
uv run pytest -q -n auto
uv run pytest -q -n auto --cov=pse --cov-report=term-missing --cov-fail-under=95
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv tool run pip-audit==2.10.1 --path .venv\Lib\site-packages --progress-spinner off
```

Stability criterion: **10 consecutive runs on Python 3.14 and 3 on each of
3.11, 3.12, and 3.13**, with random order (`pytest-randomly`) and
parallelization (`-n 4`), with no failures. Phase 9.1 result: 0 failures in 19
runs. See `docs/QUALITY_GATES.md`.

## 2. Version and license

- The version is defined only in `src/pse/__init__.py`. Hatchling reads it with
  `[tool.hatch.version]`; `pyproject.toml` does not repeat it.
- `pse --version`, the wheel metadata, and the documentation must match.
- **License:** MIT. The copyright holder is **Antonio Juan González-Conde Abril**
  (2026); it can be changed by editing `LICENSE` and, if applicable, the
  copyright. `pyproject.toml` declares `license = "MIT"` and
  `license-files = ["LICENSE"]` (PEP 639, supported by Hatchling 1.33.0); no
  license classifier is added to avoid conflicting with the SPDX expression.

## 3. Build

```powershell
uv build
```

Generates in `dist/`:

- `prompt_skill_engineer-0.11.0-py3-none-any.whl`
- `prompt_skill_engineer-0.11.0.tar.gz`

Automatic content verification:

```powershell
uv run pytest -q tests/test_packaging.py
```

The test builds both artifacts with Hatchling and checks that all `.md`
templates, `app.tcss`, and `py.typed` are present, that `LICENSE` is in
`.dist-info/licenses/LICENSE` of the wheel and at the root of the sdist, that
the metadata declares `License-Expression: MIT` and `License-File: LICENSE`,
that there is no `__pycache__`, `.pyc`, databases, or logs, that the version and
entry point match, and that the sdist includes the CI workflow.
`tests/test_ci_workflow.py` ensures that actions remain pinned by full SHA and
that runners are explicit. Recommended manual inspection:

```powershell
python -m zipfile -l dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
tar -tf dist\prompt_skill_engineer-0.11.0.tar.gz
```

The sdist includes `docs/CLI.md` and both workflows (`.gitea/workflows/ci.yml`
and `.github/workflows/ci.yml`); the packaging test checks them.

## 4. Clean installation

Full verification is run outside the repository, with a fresh environment for
each Python in the matrix, from the wheel and from the sdist:

```powershell
$root = Join-Path $env:TEMP "pse-release"
New-Item -ItemType Directory -Force $root | Out-Null
Push-Location $root
foreach ($v in "3.11","3.12","3.13","3.14") {
  uv venv "wheel-$v" --python $v
  uv pip install --python "wheel-$v\Scripts\python.exe" (Resolve-Path "<repo>\dist\*.whl")
  "wheel-$v\Scripts\pse.exe" --version
  "wheel-$v\Scripts\python.exe" "<repo>\scripts\smoke_installation.py" --data-dir "data-wheel-$v"
  "wheel-$v\Scripts\pse.exe" context --no-date --output "context-wheel-$v.md" "<repo>"
}
Pop-Location
```

Repeat with the `.tar.gz` for the sdist. The smoke test checks the version,
templates, `app.tcss`, migrations from empty, real headless startup of `PSEApp`
and clean shutdown, and `pse context` runs as an installed binary from a
directory outside the repository against a sample project. Expected result:

```text
pse 0.11.0
SMOKE OK version=0.11.0 python=3.11.18 schema=8 templates=6 css_chars=3569
```

Recommended isolated installation (full reference in [`CLI.md`](CLI.md)):

```powershell
uv tool install dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
pse --version
pse doctor
pse provider show
pse context --help
```

To uninstall: `uv tool uninstall prompt-skill-engineer`.

## 5. CI

`.gitea/workflows/ci.yml` is the automatic CI workflow; it runs on push and
pull requests and has an opt-in `workflow_dispatch` input for Reflection. The
separate `.github/workflows/ci.yml` is manual-only (`workflow_dispatch`, Actions
→ CI → Run workflow). Gitea 1.27.3 reads `.gitea/workflows/`; both workflow
files are included in the sdist. The Gitea workflow includes:

- real `ubuntu-latest` runner (labels discovered in Gitea: `ubuntu-latest` and
  `trusted-runner`, belonging to the single online runner) and Python 3.11-3.14
  matrix; coverage ≥95% on Python 3.14;
- `audit` job with `pip-audit==2.10.1` on the locked environment;
- sdist/wheel build, resource inspection, and downloadable artifact;
- clean installation of the wheel **and the sdist** on the Linux matrix, with
  version, headless smoke, `pse doctor`, and `pse context` smoke run from
  another directory against a sample project;
- `reflection` job only via `workflow_dispatch` with `verify_provider=true` and
  the `PSE_AI_API_KEY` secret, never by default.

Gitea 1.27.3 documents support for `permissions` (compatible subset),
`workflow_dispatch`, and `timeout-minutes`; it does not support
`jobs.<id>.environment` or complex `runs-on`. The workflow uses simple
`runs-on: ubuntu-latest`, keeps `permissions: contents: read`, removes
`concurrency`, and disables the `setup-uv` cache (`enable-cache: false`) to avoid
depending on external cache services. Actions remain pinned by full SHA verified
against official tags:

| Action | Version | SHA |
|---|---|---|
| `actions/checkout` | `v7.0.1` | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `astral-sh/setup-uv` | `v10.4.2` | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` |
| `actions/upload-artifact` | `v7.0.2` | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| `actions/download-artifact` | `v8.0.2` | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |

All actions use Node 24; `checkout` does not persist credentials
(`persist-credentials: false`), `setup-uv` uses a pinned `version` with caching
disabled, and `uv` is pinned to `0.13.14`. Gitea downloads unqualified actions
from GitHub by default according to the 1.27.3 documentation; the runner must
have access to that download. The workflow is validated locally with
`actionlint` and `tests/test_ci_workflow.py`.

**Runner inventory:** on GitHub there are no self-hosted runners (`gh api`
returned 0 on the repository and the account has no accessible organizations);
on the local machine no typical runner services, processes, or directories were
found; on Gitea there are 0 repository runners, 0 organization runners, and 1
instance runner (`instance-runner`, online, labels `ubuntu-latest` and
`trusted-runner`). There was no self-hosted runner to migrate and no new runner
was installed.

**Operating system limitations:** only an instance Linux runner exists on Gitea.
Windows and macOS are not in the Gitea matrix; Windows is tested locally and
macOS is not verified in Gitea CI. The historical CI of the previous remote was
blocked by a spending limit and its remote is kept locally as `archived-remote`,
currently unused.

## 6. Backup and restore

### Backup

1. `pse backup` creates `backups/pse-<timestamp>-manual.zip` with the online
   SQLite snapshot (`database/pse.sqlite3`), the current files and the
   referenced version snapshots (`artifacts/...`), and a manifest
   (`manifest.json`) with format version, app/schema version, date, sizes,
   SHA-256, and hashes recorded in the database. It verifies the archive before
   publishing it and applies `PSE_BACKUP_KEEP` rotation (5 by default).
2. If the database and artifacts do not match (concurrent write), the command
   retries in a bounded way and ultimately fails without creating a backup
   marked as intact.
3. `pse backup --db-only` creates a **partial** backup (`pse-...sqlite3`) of the
   database only; automatic pre-migration backups use this mode because
   migrations do not modify artifact files (`pre-migration-vN`).
4. Backups contain the full content of artifacts, including possible secrets
   from imported skills, and are **not encrypted**. PSE applies 0700/0600
   permissions on POSIX; store them outside shared locations.

### Restore

1. Stop all PSE instances.
2. Run `pse restore <file>`. Before touching anything, format, manifest, paths
   (no traversal, symlinks, reserved names, or unexpected entries), size/entry
   limits, hashes, SQLite integrity, foreign keys, and database/artifact
   coherence are validated. A future schema is rejected without changes.
3. A full pre-restore backup (`pre-restore`) of the current state is created; if
   it cannot be created, nothing is replaced. Replacement uses a recovery
   journal: if the process dies midway, the next startup restores the previous
   state.
4. Old `.sqlite3` or `--db-only` backups are restored for the database only,
   with a visible warning that artifacts are not restored; run `pse doctor`
   afterward.
5. If the restored schema is older, it is migrated with its own pre-migration
   backup and the `ArtifactStore` is reconciled. Start with `pse doctor` and
   then `pse`.

## 7. Release checklist

- **Phase 13:** [x] `uv lock --check` green (project 0.10.0, `keyring` 25.7.0).
- [x] Local 3.11-3.14 matrix green (781 tests per version, coverage 96.40%).
- [x] Historical stability criterion met (19 runs, 0 failures) and Gitea CI
  green four times on `main` without flakiness.
- [x] Coverage ≥96% (96.40%; 15,817 statements, 569/570 missing depending on
  version).
- [x] ruff, format, and mypy green.
- [x] `tests/test_packaging.py`, `tests/test_ci_workflow.py`,
  `tests/unit/test_cli_docs.py`, and `pse context` tests green.
- [x] Wheel and sdist installed on all four versions, headless smoke,
  `pse doctor`, and `pse context` from another directory OK.
- [x] `uv tool install` and `uv tool update-shell` documented and syntax
  verified; isolated installation with `uv tool install` checked in a temporary
  environment.
- [x] CI actions pinned by SHA and Gitea workflow validated locally with
  `actionlint` and regression test.
- [x] CI migrated to `.gitea/workflows/ci.yml`; previous duplicate workflow
  removed and dropped from the sdist.
- [x] Private Gitea remote configured locally as `origin`; previous remote kept
  as `archived-remote` with no new push.
- [x] Runner inventory verified: 0 self-hosted runners on GitHub; 1 instance
  runner on Gitea (`ubuntu-latest`/`trusted-runner`); no migration or
  installation (`INSTALAR_RUNNER_WINDOWS=no`); obsolete references removed from
  docs and tests.
- [x] Version 0.10.0 in the single source and `uv.lock` verified; release notes
  in `docs/RELEASE_NOTES_0.10.0.md`; historical notes for 0.9.0 and 0.8.2 kept.
- [x] `[project.urls]` removed and README with relative links; no internal or
  public URL in versioned files.
- [x] `pip-audit` audit job and wheel/sdist smoke configured in the Gitea
  workflow.
- [x] `pse doctor` secret-free and read-only.
- [x] Backups, rotation, and restore tested.
- [x] MIT license decided, added, and verified in wheel/sdist.
- [x] Gitea CI green on `main` and annotated tag `v0.10.0` created after that
  verification (and CI for the tag green); `v0.9.0` kept as a historical tag.
- [x] `pse context` documented in `docs/CLI.md` with options, limits, security,
  `.gitignore`, and exit codes; real help verified by test.
- [ ] Publicly accessible URL to complete `[project.urls]` and public links.
- [ ] Explicit authorization to publish to PyPI/GitHub Releases or change
  visibility to public.
- [ ] Windows/macOS runners on Gitea to validate those systems in CI (not
  available in this phase).

## 8. What this process does not do

It does not publish to PyPI or GitHub Releases, does not change the visibility
of the Gitea repository, does not register runners or modify their configuration,
does not sign binaries, does not create native installers, does not write the
internal Gitea URL or the Tailscale hostname into versioned files, and does not
run real Reflection verification without a key and explicit consent.
