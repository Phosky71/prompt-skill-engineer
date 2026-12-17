# Prompt & Skill Engineer (PSE)

**English** | [Español](README.es.md)

PSE is a **local-first prompt orchestrator for the terminal** (TUI). It turns
incomplete ideas into versioned prompts, skills and skill suites, and keeps
persistent project knowledge close to the work. State lives in SQLite and
artifacts are ordinary, editable files. It is not a web service, it does not
require an external agent, and it needs no network access to start.

- Version **0.11.0**, SQLite schema **8**, Python **3.11–3.14**.
- English by default with full Spanish support (`--language en|es`,
  `PSE_LANGUAGE`, `pse language show|set`).
- Providers: `fake` (offline, default), `reflection` and `openai_compatible`
  (any OpenAI Chat Completions compatible server), with the API key read from
  the environment or the system credential store (`keyring`).
- Seven functional menu sections, with no pending modules.
- Imported or stored content is always treated as **data** and is never
  executed.
- Project knowledge reaches a provider only through a **previewed and approved
  context package**.
- Exports skills to the directory layout used by OpenCode; this is an existing
  export feature and does not imply affiliation or endorsement.

## Installation

### From the repository (recommended for development)

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe
```

### From a built wheel or sdist

```powershell
uv build
uv venv .venv-pse --python 3.12
uv pip install --python .venv-pse\Scripts\python.exe dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
.\.venv-pse\Scripts\pse.exe --version
```

It can also be installed as an isolated tool:

```powershell
uv tool install dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
pse --version
pse doctor
pse context --help
```

The sdist installs the same way (`uv pip install dist\prompt_skill_engineer-0.11.0.tar.gz`)
and builds the wheel from source. Full reference for global installation,
upgrades, uninstall, environment variables and options is in
[`docs/CLI.md`](docs/CLI.md).

## License

PSE is distributed under the **MIT** license (see [`LICENSE`](LICENSE)):
Copyright (c) 2026 **Antonio Juan González-Conde Abril**. The package declares
`License-Expression: MIT` and `License-File: LICENSE`; the license ships inside
the wheel (`.dist-info/licenses/LICENSE`) and the sdist. Runtime and development
dependencies are MIT-compatible; details are in
[`docs/DEPENDENCIES.md`](docs/DEPENDENCIES.md).

## First run and language

```powershell
pse
# equivalent: python -m pse
```

Startup creates the data directories, configures logging, opens SQLite, applies
pending migrations (with a backup first when the database already has data) and
reconciles interrupted writes. If something fails, a readable screen is shown
and the details are written to the log.

Data is stored in the user directory reported by `platformdirs` by default
(Windows: `%LOCALAPPDATA%\Operia\pse`; Linux: `~/.local/share/pse`; macOS:
`~/Library/Application Support/pse`). Override it with `PSE_DATA_DIR` or
`--data-dir`:

```powershell
pse --data-dir C:\path\data
pse --data-dir C:\path\data doctor
```

English is the default language. Spanish can be selected per invocation, through
the environment or persistently in the non-secret provider profile:

```powershell
pse --language es
pse --data-dir C:\path\data language set es
pse --data-dir C:\path\data language show
```

Precedence for the language is the same as for the other settings: explicit
`--language` > `PSE_LANGUAGE` > `.env` > `pse.toml` > persisted
`<data_dir>/provider.json` > English default. Invalid values produce a clear
error without changing persisted state. Existing stored content (specifications,
prompts, skills and knowledge) is never rewritten when the language changes.

## Minimal configuration

| Variable | Default | Purpose |
|---|---|---|
| `PSE_DATA_DIR` | user directory | Data, artifacts, logs and backups |
| `PSE_LANGUAGE` | `en` | Interface and generated-content language (`en` or `es`) |
| `PSE_AI_PROVIDER` | `fake` | `fake` (offline), `reflection` or `openai_compatible` |
| `PSE_AI_BASE_URL` | `https://api.reflection.ai/openai/v1` | Validated provider base URL |
| `PSE_AI_API_KEY` | empty | Provider credential; the secure store is preferred |
| `PSE_AI_MODEL` | `Beam-1.0-501B-A23B` | Requested model |
| `PSE_LOG_LEVEL` | `INFO` | Log level |
| `PSE_BACKUP_BEFORE_MIGRATION` | `true` | Backup before migrating existing data |
| `PSE_BACKUP_KEEP` | `5` | Retained backups (1–100) |

Precedence: constructor values > `PSE_*` environment > `.env` > `pse.toml` >
provider profile > defaults. Full details are in
[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

With `fake` everything is deterministic and offline: ideal for trying the
application. With `reflection` or `openai_compatible`, every action that calls
the model must be started explicitly by the user. The API key is resolved in
this order: `PSE_AI_API_KEY` (environment/configuration) > system credential
store (`pse provider set`) > none; it is never written to files or displayed.
Project knowledge adds another barrier: previewed package, hash approval and a
send journal.

```powershell
pse provider set      # provider, base URL, model and key with hidden input
pse provider show     # provider, host, model, key source and backend
pse provider clear    # remove the key from the store (asks for confirmation; --yes)
```

The first time a host other than Reflection is configured, the destination must
be confirmed explicitly. Provider details, URL validation, accepted backends
and key resolution are in [`docs/PROVIDERS.md`](docs/PROVIDERS.md).

## The seven sections

### 1. Prompt Engineering (Prompt Architect)

Adaptive interview → versioned specification → generated prompt → linter → AI
review → accepted/rejected proposals → atomic apply → export. Every finding
keeps its source (deterministic or model) and every prompt section traces back
to the specification.

### 2. Skill Creation (Skill Architect)

Skill interview → `SKILL.md` + resources → linter → review → proposals →
versioning → export to the OpenCode directory layout. Exported scripts are inert:
PSE never executes them.

### 3. Skill Optimization

Safe import of an existing skill as a **versioned copy** (file, byte, depth and
symlink limits), deterministic + AI analysis, proposals with diff, atomic apply,
comparison with the original and export. The original directory is not modified
unless an explicit, confirmed export is requested.

### 4. Skill Suite Management

Composition of skills with version-pinned members, dependencies, contracts,
interfaces and conventions. Joint validation, impact analysis, change sets with
accepted proposals and all-or-nothing application with compensating rollback.
Exports as OpenCode directories plus `pse-suite.json`.

### 5. Project Knowledge

Objectives, requirements, constraints, decisions, documentation, glossary and
risks per project. Versioned Markdown entries, FTS5 search (or deterministic
fallback), freshness, links and relations, document import, analysis, proposals
and export.

The context package is the **only** path to a provider: character/token budget,
full preview, hash approval, `never_send` mode and an auditable record of every
send. Secrets are masked in the UI, logs, index, packages and sent context.

### 6. History & Versions

Read-only browsing of artifacts, versions, verified content and diff against the
previous version. Reverting happens from the corresponding workflow workspace
and creates a new version; it never destroys history.

### 7. Settings

Configuration summary with the API key masked, data paths, log level, active
language, provider and SQLite schema.

## Main shortcuts

| Key | Action |
|---|---|
| `↑` / `↓` | Navigate menus and lists |
| `Enter` | Open the selection |
| `N` / `P` | Next / previous page |
| `Esc` | Back |
| `Q` | Quit |

Workspace-specific shortcuts appear in the bottom bar of the screen and are
described in [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).

## Data, logs and backups

```text
<data_dir>/
├── pse.sqlite3          # metadata, versions and indexed knowledge
├── pse.sqlite3-wal      # SQLite WAL
├── artifacts/           # canonical files and immutable history
├── logs/pse.log         # rotated log (1 MB × 5)
└── backups/             # consistent copies before migrating/restoring
```

Create a verified **full** backup (database + artifacts + manifest with hashes):

```powershell
pse backup
```

The result is a single portable file `backups/pse-<date>-manual.zip` containing
`database/pse.sqlite3`, the files referenced by the database under `artifacts/`
and `manifest.json`. If the database and artifacts do not match at copy time (for
example because of a concurrent write), the command retries in a bounded way and
fails without producing a false backup.

Explicit partial mode (database only, without artifacts):

```powershell
pse backup --db-only
```

Restore (stop any PSE instance first; everything is validated before touching
anything and a full safety backup of the current state is created):

```powershell
pse restore <path>\pse-...zip
```

Legacy `.sqlite3` (database-only) backups remain restorable; PSE warns on
`stderr` that artifacts are not restored and recommends running `pse doctor`
afterwards. A newer schema than the application is rejected without changing
anything and an older schema is migrated with its pre-migration backup. Detailed
procedure in [`docs/RELEASE.md`](docs/RELEASE.md).

> **Backup privacy:** backups contain the database and the full content of
> artifacts, including possible secrets embedded in imported skills. They are not
> encrypted; store them with restrictive permissions (PSE creates 0700/0600 on
> POSIX) and away from shared locations. Encryption is tracked as a pending item,
> not implemented.

## Diagnostics and repair

```powershell
pse doctor                      # read-only
pse doctor --verify-provider    # three minimal provider requests (opt-in)
pse doctor --repair             # asks for confirmation before reconciling
```

`doctor` reports application/Python/schema versions, paths, SQLite integrity,
foreign keys, artifact integrity against their hashes, pending journals, FTS5,
the configured provider and credential presence **without showing its value**,
the latest backup (date, full or database-only and rotation position), any
pending interrupted restore and data size. It does not create directories or
modify the database in its default mode.

## Project context to paste or save (`pse context`)

`pse context` reads a project in **read-only** mode and produces deterministic
Markdown context (tree, omitted files with reasons, masked secrets and text
contents) to paste into a chat or save to a file:

```powershell
pse context                              # current directory, UTF-8 to stdout
pse context "C:\path\project"            # relative or absolute path, with spaces
pse context -o "C:\path\context.md"      # save; does not overwrite without --force
pse context --force -o "C:\path\context.md" --max-files 40 --max-depth 5
pse --language es context --no-date      # Spanish report
```

It excludes `.git`, `node_modules`, `.venv`, caches, logs and sensitive files
(`.env*`, private keys, `*.pem`, `*.key`, `id_rsa*`, credentials) by default;
there is no option to include secrets and secrets detected in text are masked
with `***`. It does not follow symlinks or junctions, does not execute project
code, does not use the network or AI provider and does not load provider/data
`PSE_*` or `pse.toml` configuration (only `PSE_LANGUAGE` or persisted language
for output language). Options, limits, `.gitignore`, exit codes and examples are in
[`docs/CLI.md`](docs/CLI.md).

## Privacy

- Prompt, skill and knowledge content is treated as data and never executed.
- With `fake` there is no network access.
- The interview sends only the idea, specification, open questions/contradictions
  and bounded history.
- Generation sends the specification and template; review sends the
  specification and the prompt.
- Project Knowledge sends nothing without an approved package; `never_send`
  blocks even already approved packages.
- Secrets are detected and masked before leaving for a provider, and are never
  written to logs or the index. `pse context` excludes sensitive files and masks
  secrets in text with no option to include them.
- Artifacts and the database are created with restrictive permissions on POSIX
  systems (0700/0600); Windows inherits the user profile ACLs.

## Troubleshooting

| Symptom | Check |
|---|---|
| Application does not start | `pse doctor`; check `logs/pse.log` |
| Database error | `pse doctor`; restore a backup with `pse restore <file>` if integrity fails |
| Failed migration | The pre-migration backup is in `backups/`; `pse restore <file>` |
| Provider failure | `pse doctor --verify-provider`; check key and model |
| Missing resources after install | Reinstall from a verified wheel; `python scripts/smoke_installation.py --data-dir ...` |
| TUI looks wrong | Use a terminal with color support and at least 100×30 |
| `pse context` returns code 3, 4, 5, 6 or 7 | See [`docs/CLI.md`](docs/CLI.md#exit-codes-for-pse-context); check path, permissions and `--force` |
| Unexpected language | `pse language show`; check `--language`, `PSE_LANGUAGE` and persisted language |

## Development and quality

```powershell
uv run pytest -q -n auto
uv run pytest --cov=pse --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv lock --check
uv build
```

The suite uses no network or credentials. TUI tests use the Textual headless
pilot (tested range `textual>=8.2.8,<9.0`). The local matrix covers Python
3.11–3.14; CI runs the same quality gates, dependency audit (`pip-audit`), build
and clean installation of the wheel and sdist across Python 3.11–3.14.

## Documentation

- [`docs/USAGE_GUIDE.md`](docs/USAGE_GUIDE.md): practical daily usage guide (global install, CMD/PowerShell, real examples and `pse context`).
- [`docs/PROVIDERS.md`](docs/PROVIDERS.md): providers, `openai_compatible`, URL validation, `pse provider` commands and credential store.
- [`docs/CLI.md`](docs/CLI.md): CLI reference, options, exit codes and `pse context`.
- [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md): detailed walkthrough of the workflows.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): layers, startup and persistence.
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): options and secrets.
- [`docs/PROJECT_KNOWLEDGE.md`](docs/PROJECT_KNOWLEDGE.md): knowledge and context.
- [`docs/SKILL_SUITE.md`](docs/SKILL_SUITE.md): suites and coordinated changes.
- [`docs/REFLECTION_BEAM.md`](docs/REFLECTION_BEAM.md): provider and verification.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): architecture decision records (internal).
- [`docs/PENDING.md`](docs/PENDING.md): explicit pending items (internal).
- [`docs/QUALITY_GATES.md`](docs/QUALITY_GATES.md): quality gates and matrix (internal).
- [`docs/RELEASE.md`](docs/RELEASE.md): release process and checklist (internal).
- [`docs/CHANGELOG.md`](docs/CHANGELOG.md): changes by version.
- Spanish documentation: [`README.es.md`](README.es.md) and [`docs/es/`](docs/es/).

## Security principles

- Imported content = inert data; never `eval`, `exec`, subprocess or unsafe
  deserialization.
- `pse context` is read-only, uses no network or provider, does not follow links
  and never writes to the project except with `--output`.
- The original skill is not modified; exporting back to the origin requires
  confirmation.
- Secrets are read from the environment, the system secure store or an ignored
  local `.env`; they are masked in UI, logs and errors and never written to
  SQLite or profile files.
- The generic provider always validates the base URL, verifies TLS, does not
  follow redirects and bounds timeout and response size.
- Artifacts are readable files; SQLite stores metadata and hashes.
- Paths are resolved inside `artifacts_dir`, rejecting traversal, absolute paths,
  reserved names and escaping symlinks.
- User changes are never overwritten without confirmation.
