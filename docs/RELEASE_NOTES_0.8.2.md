# PSE 0.8.2 — Release Notes (draft)

**English** | [Español](es/RELEASE_NOTES_0.8.2.md)


**Status:** version 0.8.2 is **not published** on PyPI. This document
summarizes only behavior documented and verified in the repository.

## What PSE Is

**Prompt & Skill Engineer (PSE)** is a local terminal application (TUI) for
turning incomplete ideas into prompts, skills and skill suites, and for keeping
persistent knowledge per project. State lives in SQLite and artifacts are
ordinary, readable and portable files. It is not a web service and does not
need an external agent to start; with the `fake` provider it works without a
network.

- **Version:** 0.8.2
- **SQLite schema:** 8
- **Language:** Python 3.11–3.14
- **Interface:** Textual 8.2.8 (`>=8.2.8,<9.0`)
- **License:** MIT

## Features

- **Prompt Architect:** adaptive interview, living specification with
  confirmed/inferred/pending states, prompt generation, deterministic linter,
  assisted review, proposals with diff, atomic application, adoption of manual
  edits, export and history.
- **Skill Architect:** its own skill interview, generation of `SKILL.md` and
  resources, linter, review, proposals, manifest with hashes and OpenCode
  export. Scripts are treated as inert data and are never executed.
- **Skill Optimizer:** safe import of directories or a standalone `SKILL.md`
  with size, depth and file limits and rejection of traversal, binaries and
  symlinks; immutable versioned copy, deterministic and assisted analysis,
  proposals with diff, regression revalidation, comparison and export.
- **Skill Suite Architect:** versioned suites with members pinned to versions,
  dependency graph, cycle detection, contracts, interfaces and conventions,
  joint validation, impact analysis, all-or-nothing change sets with
  compensated rollback, export with manifest and SHA-256 verification, and
  history.
- **Project Knowledge:** projects, versioned Markdown entries with
  history/diff/revert, links and relationships, FTS5 search with deterministic
  fallback, safe document import, validity, deterministic and assisted analysis,
  proposals, export and context packages.
- **History & Versions:** read-only navigation by artifacts, versions, verified
  content and diff; revert creates a new version.
- **Settings:** summary of effective configuration with the API key masked.
- **Operations CLI:** `pse doctor` (read-only diagnostics; `--repair` and
  `--verify-provider` opt-in), `pse backup` (complete portable ZIP with
  database, artifacts and manifest with SHA-256; explicit partial `--db-only`)
  and `pse restore` (prior validation, `pre-restore` copy, recovery journal and
  reconciliation).

## Requirements

- Python **3.11–3.14**.
- TUI-compatible terminal; Textual 8.2.8 within the declared range.
- Runtime dependencies installed from the package metadata (`textual`,
  `pydantic`, `pydantic-settings`, `httpx`, `aiosqlite`, `platformdirs`,
  `rich`).
- Local data in the default `platformdirs` user directory, configurable with
  `PSE_DATA_DIR`, `--data-dir` or `pse.toml`/environment.
- No network required to start or for flows using the `fake` provider.

## Installation

While there is no authorized publication on an index, installation is done from
locally built artifacts or from the private repository:

```powershell
uv build
uv venv .venv-pse --python 3.12
uv pip install --python .venv-pse\Scripts\python.exe dist\prompt_skill_engineer-0.8.2-py3-none-any.whl
.\.venv-pse\Scripts\pse.exe --version
.\.venv-pse\Scripts\pse.exe doctor
```

The sdist (`dist\prompt_skill_engineer-0.8.2.tar.gz`) is installed the same way.
It can also be installed as an isolated tool with
`uv tool install dist\prompt_skill_engineer-0.8.2-py3-none-any.whl`.
On Linux/macOS the equivalent virtual environment paths are used.

Verification of this version: the local matrix ran **568 tests** on Python
3.11–3.14 with **96.11 %** coverage; wheel and sdist were installed cleanly on
all four versions with a headless smoke test and `pse doctor`. CI runs on Ubuntu Linux for
Python 3.11–3.14, including dependency audit, build and clean installation of
wheel and sdist. Windows is tested locally only and macOS is not verified in CI.

## Privacy and Security

- **Local-first:** data, artifacts, logs and backups remain on the user's
  machine unless explicitly sent to the configured provider.
- **Untrusted content as data:** prompts, skills, scripts, documents and
  imported entries are never executed automatically.
- **Bounded context:** interviews and reviews send only the context defined by
  each flow; Project Knowledge sends knowledge only through a previewed context
  package, approved by hash and subject to the `never_send` policy.
- **Secrets:** credentials are read from the environment or a local
  unversioned `.env`, are never stored in the repository, logs or SQLite in
  plain text, and are masked in the UI, logs, index, packages and sent context.
- **Backups:** `pse backup` creates ZIPs with restrictive permissions where the
  system allows it (0700/0600 on POSIX; Windows inherits the profile ACL).
  Backups contain the complete database and artifacts, including possible
  secrets embedded in imported skills, and **are not encrypted**: store them
  outside shared locations. Restore validates manifest, paths, limits, hashes,
  SQLite integrity and database/artifact consistency before touching anything.
- **Default provider:** `fake`, deterministic and offline. Reflection is only
  activated explicitly with `PSE_AI_PROVIDER=reflection` and an environment
  key.

## License

Project distributed under the **MIT** license:

Copyright (c) 2026 **Antonio Juan González-Conde Abril**.

The `LICENSE` file ships inside the wheel (`.dist-info/licenses/LICENSE`) and
the sdist; the metadata declares `License-Expression: MIT` and
`License-File: LICENSE`. The pinned direct and transitive dependencies are
MIT-compatible (details in `docs/DEPENDENCIES.md`); the wheel does not
redistribute third-party code.

## Known Limitations

- **Reflection Beam not verified live:** there is no `PSE_AI_API_KEY` or
  `REFLECTION_API_KEY` in the preparation environment; the adapter is tested
  with doubles and the `fake` provider, but not against the real API. Live
  verification remains pending with an account and key.
- **Unencrypted backups:** `pse backup` does not encrypt ZIPs and does not offer
  incremental or cloud backup. Encryption is pending. There is also no rescue
  mode if the current state is already inconsistent: `restore` requires being
  able to create a complete `pre-restore`.
- **Platforms:** CI runs on Ubuntu Linux; Windows was tested locally and macOS
  is not verified in CI. There are no physical terminal/terminfo tests beyond
  the headless pilot.
- **Publication status:** 0.8.2 is not published on PyPI.
- **Metadata:** `project.urls` is left empty until a publicly accessible URL is
  available; the README uses relative links to render inside the repository.
- **Other documented limitations:** migrations do not carry a content
  checksum; write locking is per process; there is no binary signing or native
  installers; re-importing exported Markdown and exported suites, and bulk/visual
  editing of knowledge, remain pending.
