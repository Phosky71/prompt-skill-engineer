# PSE user guide

**English** | [Español](es/USER_GUIDE.md)

This guide is the practical, task-oriented reference for Prompt & Skill Engineer
(PSE) 0.12.0. It is written for developers, technical writers, and prompt or
skill authors who want reproducible, reviewable AI instruction artifacts while
keeping data on their own machine. PSE is local-first: the default `fake`
provider works offline, state lives in SQLite and ordinary files, and no hosted
service is required.

Commands below are shown for PowerShell on Windows. On Linux or macOS, use
`pse` when it is installed on `PATH`, or `.venv/bin/pse` from a checkout. For a
Windows-focused daily-use walkthrough with CMD examples, see
[`USAGE_GUIDE.md`](USAGE_GUIDE.md). The literal help of every command, defaults,
limits, and exit codes are in [`CLI.md`](CLI.md); configuration precedence is in
[`CONFIGURATION.md`](CONFIGURATION.md); providers and credentials are in
[`PROVIDERS.md`](PROVIDERS.md) and [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## 1. Requirements and clean installation

- **Python 3.11–3.14**.
- [`uv`](https://docs.astral.sh/uv/) (the lockfile was generated with `uv
  0.13.14`).
- A terminal with UTF-8 support. A comfortable TUI size is at least 100×30
  cells.
- No Node.js, browser, database server, account, or API key is required for
  the offline `fake` provider.

PSE is not published on PyPI. Install it from a checkout or from a locally built
wheel or sdist.

### From a checkout

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe --version
.\.venv\Scripts\pse.exe --help
```

On Linux or macOS, run `.venv/bin/pse --version` instead. `uv run pse --help` is
an alternative when you are inside the checkout.

### From a local wheel or sdist, or a Git checkout

Build the artifacts from a checkout:

```powershell
uv build
```

This writes `dist\prompt_skill_engineer-0.12.0-py3-none-any.whl` and
`dist\prompt_skill_engineer-0.12.0.tar.gz`. Install either artifact as an
isolated user tool:

```powershell
uv tool install .\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
uv tool install .\dist\prompt_skill_engineer-0.12.0.tar.gz
```

If the tool directory is not on `PATH`, add it to the shell configuration and
open a new terminal:

```powershell
uv tool update-shell
where.exe pse
pse --version
```

The expected version output is `pse 0.12.0`. A Git checkout can also be
installed directly when the repository is reachable:

```powershell
uv tool install "git+https://github.com/Phosky71/prompt-skill-engineer.git"
```

To update a local installation, reinstall with `--force`; to remove it, run
`uv tool uninstall prompt-skill-engineer`. A developer checkout can also use
`uv tool install --editable .` so source edits take effect without
reinstalling. Never install an unrelated package with a similar name; confirm
that `pse --version` reports `0.12.0`.

## 2. First five minutes

Check the executable and the local state first. These commands do not require a
network connection:

```powershell
pse --version
pse doctor
```

`pse --version` prints `pse 0.12.0`. `pse doctor` prints a read-only report. On
a brand-new data directory it reports that the database does not exist yet and
will be created on startup; this is normal and exits with code `0`. With an
existing installation it verifies the SQLite schema, integrity and foreign keys,
artifact hashes, pending reconciliation, FTS5 availability, provider
registration, base URL validation, logs, backups, and a content summary without
modifying data.

### Choose the language (optional)

English is the default. Spanish can be selected for one invocation, for the
environment, or persistently:

```powershell
pse language show
pse language set es
pse language show
pse --language en language show
pse language set en
```

The output changes to `Idioma: es` after selecting Spanish, then returns to
`Language: en`. `pse context` also follows the active language and localizes its
generated headings. Language changes never rewrite stored specifications,
prompts, skills, or knowledge.

### Try the TUI

Start the interactive terminal application:

```powershell
pse
```

The first start creates the data directory, SQLite database, artifact and log
directories, and applies migrations (creating a verified pre-migration backup
when data already exists). Use `↑/↓` to move, `Enter` to open a section, `Esc`
to go back, and `Q` to quit. The seven available sections are Prompt
Engineering, Skill Creation, Skill Optimization, Skill Suite Management,
Project Knowledge, History & Versions, and Settings.

A five-minute first session with the default offline provider:

1. Open **Prompt Engineering**, press `N`, enter a project name and initial idea,
   and press `Ctrl+S`.
2. Answer the adaptive questions with `Ctrl+S` for each turn. Press `Ctrl+G` to
   confirm inferred items or `Ctrl+R` to reject them. Press `F2` to save the
   specification as a versioned artifact; press `F3` to close explicitly with
   pending items.
3. Once the interview is completed, press `F5` to open the prompt workspace.
   Press `G` to generate a prompt, `V` to review it, `O` to create proposals,
   `A`/`D` to accept or reject the selected proposal, and `Ctrl+S` to apply
   accepted proposals. Press `E` to export.
4. Press `H` in a workspace to inspect History & Versions, `Esc` to return, and
   `Q` to exit.

You can also get a read-only snapshot of a project without opening the TUI:

```powershell
pse context --no-date --tree-only .
```

## 3. Core concepts

### Artifacts and versions

An **artifact** is an ordinary file with a stable identity in SQLite. PSE uses
these artifact kinds: `prompt`, `skill`, `skill_suite`, `knowledge_note`, and
`other`. The canonical current file lives under `artifacts_dir`; immutable
version snapshots, journals, temporary files, and quarantine live in the
reserved internal `.pse/` directory under `artifacts_dir`.

Generating or applying proposals, adopting a manual edit, editing a suite, or
reverting creates a **new version** rather than overwriting history. Artifacts
are plain UTF-8 files that remain editable outside PSE. Do not edit the reserved
`.pse/` directory manually: startup reconciles incomplete journals and detects
altered files.

### History, content, and diff

History is read-only and available from any workspace (`H`) or from the main
menu's **History & Versions** section. Select an artifact with `↑/↓` and
`Enter` to open its version list. Select a version and press `Enter` to read its
verified content, or `D` to compare a version with the previous one. `N` and
`P` page through long lists. Reverting is done from a workspace or history
screen and creates a new version, so earlier versions remain available.

### Knowledge and context packages

**Project Knowledge** stores a project's objectives, requirements, constraints,
architecture decisions, documentation, glossary and conventions, risks, and
open questions as versioned Markdown entries with tags and relations. An entry
has a type, a state (`confirmed`, `inferred`, or `pending`), a lifecycle status
(`active`, `archived`, or `deleted`), an origin (`user`, `session`, `imported`,
`artifact`, or `model`), and optional JSON details and tags. A project itself
is `active`, `archived`, or `deleted`.

The workspace supports full-text search (SQLite FTS5 when available, with a
deterministic fallback), filters by type and state, freshness review, document
import with a preview, deterministic and optional model analysis, reviewable
proposals, and Markdown export. Knowledge reaches a provider only through a
context package: select the task, allowed types, and character budget; press
`B` to build and preview the exact content and hash; press `A` to approve that
exact hash; then press `S` to submit it. The policy (`O`) can set `never_send`,
which blocks all submissions. The submission log (`S` in the workspace) records
provider, model, sizes, and status, never the API key or entry content.

To use a local project snapshot, open the context package screen (`P`) and
enter an optional local project folder in the project path field. Pressing `B`
runs the same read-only `pse context` scanner (date-free) and builds a draft
package with a deterministic scan hash, source label, exact preview, and
character/token budget; press `A` to approve that preview hash, then `S` to
submit it. Project scan packages store the project ID, source label, and scan
hash together with the package and the metadata-only send log (provider,
model, purpose, hashes, sizes, and status; never content, paths, or keys).
`never_send` blocks all sends.

Approved package IDs can be attached to new Prompt Engineering or Skill
Creation interviews (before the first turn), to the Skill Optimization import
screen, and to workspace flows. During provider calls for interviews, prompt
generation/review, skill generation/review, and skill optimization analysis,
PSE appends the exact approved package text as delimited untrusted data; each
call is recorded with its purpose and result. The `pse context` CLI command
itself remains read-only, creates no package, and never calls a provider.

### Workspaces

Each main section is a flow of screens: a list or management screen, optional
editor or import screens, and a **workspace** where work is generated,
reviewed, applied, versioned, and exported. A workspace shows its current
status and available shortcuts in the bottom bar. Long-running operations
report activity in the status line; an error opens the Error screen with a safe
message and the log path. Nothing is sent to a model unless you explicitly
start the corresponding interview, generation, review, analysis, or approved
knowledge submission.

## 4. CLI: commands and options

The general form is `pse [global options] COMMAND [command options]`. Run
`pse --help` or `pse COMMAND --help` for literal help. `--help`/`-h` prints
help and exits with `0`; invalid arguments exit with `2` and show a concise
error, never a Python traceback.

### Global options

| Option | Meaning |
|---|---|
| `-h`, `--help` | Show help and exit with code `0`. |
| `--version` | Print the version, for example `pse 0.12.0`. |
| `--language {en,es}` | Select the interface language for this invocation. It is also accepted after most subcommands. |
| `--data-dir DATA_DIR` | Use an alternative local data directory for this process. Put it before the subcommand, for example `pse --data-dir C:\path\data doctor`. |

`--version` does not create data or read configuration. `pse context` does not
load the application configuration or providers; it only reads `PSE_LANGUAGE`
and the persisted language under `PSE_DATA_DIR`/`--data-dir` to localize its
output.

### `pse language`

```text
pse language show [--language {en,es}]
pse language set {en,es} [--language {en,es}]
```

`show` prints the active language (`Language: en` or `Idioma: es`). `set`
validates `en` or `es`, saves the choice in the non-secret
`<data_dir>/provider.json`, and preserves other provider settings. Precedence
is `--language` > `PSE_LANGUAGE` > `.env` > `pse.toml` > persisted language in
`provider.json` > English default. Example:

```powershell
pse language set es
pse language show
pse --language en language show
```

Observed outputs are `Language set: es`, `Idioma: es`, and `Language: en`.
An unsupported value exits with `2`, for example `pse language set fr`:

```text
usage: pse language set [-h] [--language {en,es}] {en,es}
pse language set: error: argument {en,es}: Unsupported language: fr. Supported values: en, es.
```

### `pse provider`

```text
pse provider set [--language {en,es}] [--provider NAME] [--base-url URL] [--model MODEL] [--key-stdin]
pse provider show [--language {en,es}]
pse provider clear [--language {en,es}] [--yes]
```

Available providers are `fake` (default, offline, no key), `reflection`
(Reflection Beam), and `openai_compatible` (any OpenAI Chat Completions
compatible server).

- `provider set` prompts for missing values. With `--provider fake`, it stores
  only the provider choice and prints `Configured provider: fake (no base URL,
  model or key).` For network providers it validates the base URL, asks for a
  key with hidden input (or reads one line with `--key-stdin`), and stores the
  key in the operating system credential store (`keyring`, service `pse`,
  profile `<provider>@<host>`); it stores only non-secret provider, base URL,
  model, and approved hosts in `<data_dir>/provider.json`. The first time a host
  other than `api.reflection.ai` is configured, it shows the destination and
  requires typing `CONFIRM` to authorize submissions; in Spanish the
  confirmation words are localized.
- Never pass a key as an argument (`--key`, `--api-key`, `--token`, and similar
  options are rejected). Use hidden input or `--key-stdin`; never commit keys or
  put them in `.env`/`pse.toml`.
- Base URLs require `https`; `http` is accepted only for loopback or private
  network addresses with an explicit warning. Embedded credentials, query
  strings, fragments, and URLs ending in `/chat/completions`, `/responses`, or
  `/models` are rejected. TLS is always verified and redirects are not followed.
- `provider show` prints provider, base URL, target host, model, key source,
  credential backend, and store profile; it never prints the key or uses the
  network. With the default fake provider, the observed output is:

```text
Provider: fake
Base URL: https://api.reflection.ai/openai/v1
Target host: not applicable
Model: Beam-1.0-501B-A23B
Key source: not applicable (fake provider)
Credentials backend: not queried (fake provider)
Profile in store: not applicable (fake provider)
```

- `provider clear` deletes the stored key for the configured profile, asking
  for `DELETE` (Spanish: `BORRAR`) unless `--yes` is given. It does not modify
  `provider.json` or `PSE_AI_API_KEY`. With the fake provider it reports `The
  fake provider does not use a key.` Key resolution is `PSE_AI_API_KEY`
  (environment/configuration) > secure system store > none.
- Exit codes: `0` success, `1` credential-store or write failure, `2` invalid
  arguments/configuration or cancelled confirmation. An unknown provider reports
  `Error: Unknown provider 'nope'. Available: fake, openai_compatible,
  reflection`.

### `pse doctor`

```text
pse doctor [--language {en,es}] [--repair] [--verify-provider]
```

By default `pse doctor` is read-only. It checks paths, SQLite schema and
integrity, foreign keys, artifact hashes, pending reconciliation, FTS5,
provider registration, base URL, logs, backup rotation, and content counts. It
exits `0` when the report is healthy, `1` on a failed diagnostic, repair,
verification, backup, or restore operation, and `2` on an argument,
configuration, or confirmation error.

```powershell
pse doctor
pse doctor --repair
pse doctor --verify-provider
```

An existing initialized data directory produced this structure (paths,
Python version, bytes, and counts vary):

```text
PSE doctor
Application: 0.12.0
Python: 3.14.10
Schema: 9 (latest: 9)
Data: <data_dir>
Database: <data_dir>\pse.sqlite3
Artifacts: <data_dir>\artifacts
Logs: <data_dir>\logs
...
Checks:
[OK] SQLite schema: 9 (last: 9)
[OK] SQLite integrity: ok
[OK] Foreign keys: no violations
[OK] Artifacts: 0 verified
[OK] Pending reconciliation: nothing pending
[OK] FTS5: available
[OK] Provider: fake (registered; ...)
[OK] Base URL: api.reflection.ai (https://api.reflection.ai/openai/v1)
[OK] Log: pse.log ... bytes; ... rotated
[INFO] Backups: none yet (created before migrating)
[INFO] Content: 0 projects, 0 sessions, 0 artifacts, 0 versions, 0 knowledge entries
```

`--repair` reconciles pending artifacts after you type `REPAIR` (Spanish:
`REPARAR`). Choosing not to confirm prints `Repair cancelled.` and exits `2`.
Observed successful prompt and result:

```text
Pending artifacts will be reconciled. Type REPAIR to continue: reconciliation completed: 0 published, 0 discarded, 0 quarantined, 0 temporary files cleaned up
```

`--verify-provider` is opt-in and never runs at startup or in the test suite.
With `fake` it reports `Provider verification: [INFO] fake provider: no remote
service to verify` and exits `0`. With a configured remote provider but no
credential it reports a warning and exits `0` without making network requests:
`Provider verification: [WARNING] no credential configured; live verification
not executed (...)`. With a credential it makes three minimal Chat Completions
requests (connectivity/authentication, structured JSON generation, and an
invalid-model request) and, for `openai_compatible`, an optional `GET /models`
query. It reports host, model, key source, latency, tokens, and request IDs,
never the key or response bodies. A real verification failure exits `1`.

### `pse backup`

```text
pse backup [--language {en,es}] [--db-only]
```

Without `--db-only` it creates and verifies a **full** ZIP backup in
`<data_dir>/backups/` containing an online SQLite snapshot, current artifact
files, referenced version snapshots, and a SHA-256 manifest. An actual run
printed (path abbreviated):

```text
Full backup created and verified: <data_dir>\backups\pse-<timestamp>-manual.zip
```

```powershell
pse backup
pse backup --db-only
```

`--db-only` creates a partial `.sqlite3` backup with an explicit warning:

```text
PARTIAL copy created (database only, no artifacts). For a full backup do not use --db-only: <data_dir>\backups\pse-<timestamp>-manual.sqlite3
```

Before publishing a backup PSE verifies its own archive and manifest. If
artifacts do not match the database snapshot (for example during a concurrent
write), it retries a bounded number of times and refuses to create a falsely
complete backup. Rotation keeps `PSE_BACKUP_KEEP` backups (default `5`); a
pre-migration backup is database-only and is created only when an existing
database with a previous schema is migrated. If no usable database exists,
`pse backup` fails with `Could not create the backup: Could not access PSE
local data.` and exits `1`.

> **Privacy:** full backups contain complete artifact content, including
> possible secrets from imported skills, and are not encrypted. Store them with
> restrictive permissions outside shared locations.

### `pse restore`

```text
pse restore BACKUP [--language {en,es}] [--yes]
```

Stop every PSE instance before restoring. PSE validates the archive format,
manifest, paths, limits, hashes, SQLite integrity, and database/artifact
consistency **before** touching current data. It then creates a complete
`pre-restore` backup, swaps state through a recovery journal (recovered on the
next startup if interrupted), migrates older schemas with their own prior
backup, and reconciles artifacts.

Without `--yes`, confirmation is required; in English type `RESTORE` (Spanish:
`RESTAURAR`). The observed prompt and cancellation output are:

```text
<data_dir>\pse.sqlite3 will be replaced with <backup path>. Type RESTORE to continue:
Restore cancelled.
```

Cancellation exits `2`. A successful restore printed (paths abbreviated):

```text
Data restored: <data_dir>\pse.sqlite3
Full backup: database and artifacts restored.
Previous backup kept: <data_dir>\backups\pse-<timestamp>-pre-restore.zip
```

Old `.sqlite3` or `--db-only` backups restore only the database and warn that
artifacts have not been restored; run `pse doctor` afterwards. A backup with a
schema newer than the application is rejected without changes. Use `--yes`
only when you intentionally skip the interactive confirmation.

### `pse context`

```text
pse context [PATH] [-h] [--language {en,es}] [-o FILE] [--force]
            [--max-files N] [--max-bytes N] [--max-file-bytes N]
            [--max-depth N] [--include PATTERN] [--exclude PATTERN]
            [--tree-only | --no-tree] [--no-date]
```

| Option | Default | Meaning |
|---|---|---|
| `PATH` | current directory | Project directory to read. |
| `-o FILE`, `--output FILE` | stdout | Write UTF-8 Markdown to `FILE` instead of stdout. |
| `--force` | off | Allow overwriting the `--output` file. |
| `--max-files N` | `100` | Maximum number of included files. |
| `--max-bytes N` | `2000000` | Total content byte budget. |
| `--max-file-bytes N` | `200000` | Maximum size per file. |
| `--max-depth N` | `6` | Maximum directory depth explored. |
| `--include PATTERN` | none | Include only files matching `PATTERN` (repeatable). |
| `--exclude PATTERN` | none | Exclude files or directories matching `PATTERN` (repeatable). |
| `--tree-only` | off | Show only header, tree, and omitted files; no contents. |
| `--no-tree` | off | Omit the directory tree section. |
| `--no-date` | off | Omit the header date for deterministic output. |

`pse context` reads the project in read-only mode, never executes project code,
never uses the network or an AI provider, and creates no files except the
explicit `--output` target. It does not follow symlinks or junctions. It
generates Markdown with a header (project name, counts, limits, include/exclude
patterns, `.gitignore` status, tree/contents mode), a directory tree, omitted
files with reasons, masked secrets, and code blocks with a language by
extension. `.env*` files, private keys, and credentials are always excluded by
name; there is no option to include them. Detected secrets in text are masked
as `***`. A safe subset of the root `.gitignore` is applied and reported as
interpreted or not interpreted; `--include`/`--exclude` can refine the scan.
Binary files are omitted; invalid UTF-8 is replaced and reported; files over
`--max-file-bytes` are omitted without being fully loaded; when `--max-bytes` is
reached, the file that does not fit is truncated and marked and the rest are
omitted for the budget.

A run against a three-file sample project (`README.md`, `docs/notes.md`,
`config.py`) with `.env` present produced:

```powershell
pse context --no-date --tree-only sample-project
```

```text
# Project context

- **Project:** `sample-project`
- **Included files:** 3
- **Omitted files:** 1
- **Omitted directories:** 0
- **Truncated files:** 0
- **Files with masked secrets:** 1
- **Limits:** max-files=100, max-bytes=2000000, max-file-bytes=200000, max-depth=6
- **Include:** (none)
- **Exclude:** (none)
- **.gitignore:** not present
- **Tree:** included
- **Contents:** skipped (--tree-only)

## Directory tree

sample-project/
├── docs/
│   └── notes.md
├── config.py
└── README.md

## Omitted files

- `.env` — secret (sensitive file name)

## Masked secrets

- `config.py`
```

With `--output` the same content is written to a file; without `--force` an
existing target fails with exit `6` and `Error: The output file already exists.
Use --force to overwrite it.`:

```powershell
pse context --no-date -o context.md sample-project
pse context --no-date --force -o context.md sample-project
pse context --no-date --tree-only --include "*.py" sample-project
```

Observed errors and exit codes:

| Situation | Message on `stderr` | Exit |
|---|---|---:|
| Missing path | `Error: The specified path does not exist.` | `3` |
| Path is a file | `Error: The specified path is not a directory.` | `4` |
| Existing output without `--force` | `Error: The output file already exists. Use --force to overwrite it.` | `6` |
| Non-positive limit | `pse context: error: argument --max-files: must be a positive integer` | `2` |
| `--tree-only` with `--no-tree` | `pse context: error: argument --no-tree: not allowed with argument --tree-only` | `2` |
| `--output` write error or other I/O failure | `Error: ...`/`I/O error: ...` | `7` |

If the console shows garbled tree characters or accents on an old Windows
terminal, run `chcp 65001` in CMD or set `[Console]::OutputEncoding =
[System.Text.UTF8Encoding]::new()` in PowerShell; for programmatic use prefer
`--output` and read the file as UTF-8.

## 5. TUI screens and shortcuts

The TUI is driven by the keyboard. The bottom bar always shows the shortcuts
currently available; `↑/↓` moves through lists, `Enter` opens or selects, `Esc`
goes back when safe, and `Q` exits the application. Text fields use normal
editing keys; `Ctrl+S` saves or submits in editor screens. When an operation
fails, the Error screen shows a readable message and the log path, while
technical detail stays in the redacted log; `Esc` returns when the flow allows
it.

### Main menu and startup

Startup shows a short initialization screen, then the main menu. Every section
is available:

```text
Prompt Engineering       · available
Skill Creation           · available
Skill Optimization       · available
Skill Suite Management   · available
Project Knowledge        · available
History & Versions       · available
Settings                 · available
```

Use `↑/↓`, `Enter`, `Esc`, and `Q`. If startup fails, the Error screen shows the
reason and the log path instead of a traceback.

### Prompt Engineering

- **List screen:** `Enter` opens the selected interview; `N` creates a new
  interview; `Esc` goes back.
- **New interview:** enter the project name, initial idea, and optional
  approved knowledge package ID; `Ctrl+S` starts the interview.
- **Interview screen:** `Ctrl+S` sets/sends the turn, `Ctrl+X` cancels the
  current activity, `Ctrl+G` confirms all inferences, `Ctrl+R` rejects them,
  `Ctrl+T` retries after an error, `F2` saves the specification as a versioned
  artifact, `F3` closes explicitly with pending items, and `F5` opens the prompt
  workspace once the interview is completed. `Esc` goes back.

| Prompt workspace key | Action |
|---|---|
| `G` | Generate the prompt from the specification |
| `V` | Deterministic + AI review |
| `O` | Create proposals from review findings |
| `A` / `D` | Accept / reject the selected proposal |
| `Ctrl+A` / `Ctrl+D` | Accept all / reject all proposals |
| `Ctrl+S` | Apply accepted proposals as a new version and revalidate |
| `E` | Export (empty path = `<data_dir>/exports/prompt-<session_id>.md`) |
| `M` | Adopt a manual edit as a new version |
| `H` | Open History & Versions |
| `Ctrl+X` | Cancel the current activity |
| `Esc` | Go back |

The workspace shows the current generation status, prompt, review findings,
proposals, and export path. If the prompt file is edited externally, PSE
detects it and `M` adopts the edit instead of silently overwriting history.

### Skill Creation

Skill Creation uses the same interview flow as Prompt Engineering with
skill-specific dimensions (purpose, activation, inputs, outputs, constraints,
resources, verification, and security). `N` creates a new skill interview from
the list, `Ctrl+S` submits turns, `F2` saves a specification version, `F3`
closes with pending items, and `F5` opens the skill workspace when completed.

| Skill workspace key | Action |
|---|---|
| `G` | Generate the skill (`SKILL.md` and resources) |
| `V` | Deterministic + AI review |
| `O` | Create proposals from findings |
| `A` / `D` | Accept / reject the selected proposal |
| `Ctrl+A` / `Ctrl+D` | Accept all / reject all |
| `Ctrl+S` | Apply accepted proposals as a new version |
| `E` | Export (empty path = `<data_dir>/exports/<skill_id>/`) |
| `Ctrl+E` | Confirm overwrite when the export destination exists |
| `M` | Adopt a manual manifest edit |
| `H` | Open History & Versions |
| `Ctrl+X` | Cancel the current activity |
| `Esc` | Go back |

Exported skills use the portable directory layout with `SKILL.md` and
supporting resources. Scripts are exported as inert text; PSE never executes
them.

### Skill Optimization

The list screen has `N` to import an existing skill, `R` to refresh, and `Enter`
to open a selected import. The import screen has a path field and an optional
approved context package ID; `Ctrl+I` previews accepted and skipped files and
reasons, and `Ctrl+S` imports a versioned copy (the original is not modified).

| Optimization workspace key | Action |
|---|---|
| `V` | Run deterministic + optional AI analysis |
| `O` | Create proposals from findings |
| `A` / `D` | Accept / reject the selected proposal |
| `Ctrl+A` / `Ctrl+D` | Accept all / reject all |
| `Ctrl+G` | Explicitly confirm a high-impact proposal |
| `Ctrl+S` | Apply accepted proposals as a new version |
| `Ctrl+R` | Apply with explicit regression confirmation |
| `E` | Export to the destination field or default `exports/<skill_id>` |
| `Ctrl+E` | Export and confirm overwrite |
| `Ctrl+O` | Export to the original directory (explicit confirmation required) |
| `M` | Adopt a manual edit |
| `T` | Compare the current version with the original |
| `F` / `C` / `L` | Cycle severity / category / file filters |
| `H` | Open History & Versions |
| `Ctrl+X` | Cancel the current activity |
| `Esc` | Go back |

### Skill Suite Management

The list screen has `N` (new suite), `R` (refresh), and `Enter` (open a suite).
The new-suite screen uses `Ctrl+S` to create the suite. Inside a suite workspace
`A` opens **Add member** (`Enter` or `A` adds, `Esc` backs); `E` opens the JSON
definition editor where `Ctrl+S` saves.

| Suite workspace key | Action |
|---|---|
| `V` | Validate the suite deterministically |
| `A` | Add a pinned skill member |
| `E` | Edit the suite definition as validated JSON |
| `I` | Analyze the impact of accepted member proposals |
| `C` | Prepare a coordinated change set |
| `Ctrl+S` | Apply the change set after required confirmations |
| `X` | Export OpenCode skill directories plus `pse-suite.json` |
| `R` | Revert to the previous suite version as a new version |
| `H` | Open History & Versions |
| `Esc` | Go back |

Applying a change set is all-or-nothing: if one member fails, already applied
changes are compensated and the store is reconciled. The workspace has optional
inputs for an export directory and an approved context package ID.

### Project Knowledge

- **Management screen:** `N` creates a project; `R` refreshes; `A` archives the
  selected project; `D` deletes it logically only after pressing `D` again to
  confirm; `X` exports; `Enter` opens the workspace. The project editor uses
  `Ctrl+S` to create the project.
- **Workspace filters:** the search field filters by text, with optional type
  and state fields; `Ctrl+R` reloads with the current filters. `↑/↓` selects an
  entry and its details appear in the lower pane.

| Knowledge workspace key | Action |
|---|---|
| `N` | New entry editor |
| `E` | Edit the selected entry |
| `D` | Delete the entry logically after pressing `D` again |
| `A` | Archive the selected entry |
| `I` | Import Markdown/text documents (preview first) |
| `H` | Entry history and version diff/revert |
| `P` | Build a context package |
| `Ctrl+A` | Run deterministic analysis |
| `F` | Review validity/freshness |
| `X` | Export the project to Markdown |
| `S` | Show the submission log |
| `O` | Edit the project knowledge policy |
| `G` | Show AI analysis proposals |
| `Ctrl+R` | Reload the workspace |
| `Esc` | Go back |

Related screens use these shortcuts:

| Screen | Keys |
|---|---|
| Entry editor | `Ctrl+S` save; fields: stable key (create only), title, type, state (`confirmed`/`inferred`/`pending`), tags, content, details JSON |
| Entry history | `D` diff against the previous version; `R` revert to the selected version (creates a new version); `Esc` back |
| Import screen | `F8` preview; `F9` import; accepted/skipped files and reasons are previewed before anything is written; interrupted imports are recovered at startup |
| Policy screen | `Ctrl+S` save; `never_send` blocks all submissions, including previously approved packages |
| Proposals screen | `A` accept; `D` reject; `Esc` back |
| Context package screen | `Space` include/exclude the selected entry; project path field scans a local folder read-only; `B` build preview and hash; `A` approve the exact hash; `S` submit and analyze; `Esc` back |

A context package preview shows the task, selected entries, exclusions, exact
character/token budget, and hash. With a project path, the preview instead
shows the source label, scan SHA-256, budgeted scan text, and package hash;
leave the path empty to package selected knowledge entries as before. `A` only
approves the current preview; any change invalidates it. `S` requires approval
first; the submission and result status are reported and logged without the API
key or content. With `never_send`, `S` does not send anything.

### History & Versions

The main menu entry opens a paginated read-only artifact list. `N`/`P` move to
the next/previous page; `Enter` opens a version list. In the version list
`Enter` opens the verified content, `D` shows the diff with the previous
version, and `N`/`P` page; `Esc` returns. Version content and diff screens are
read-only (use `Esc` to go back). Reverting is available from the knowledge
history screen and from workspace flows, and always creates a new version.

### Settings

Settings is a read-only view of the effective configuration: data directory,
database path, artifacts directory, logs directory, log level, console option,
language, provider, base URL, target host, model, timeout, masked API key,
interview/prompt/skill/suite/knowledge/backup settings, configuration file,
SQLite schema version, and log path. The key is shown masked or as not
configured. Secrets cannot be edited from the TUI; use the environment or
`pse provider set` / `pse provider clear`.

## 6. Backups: create, verify, and restore

Backups are stored in `<data_dir>/backups/` and rotated to keep `backup_keep`
(default 5). Names use a UTC timestamp and reason, for example
`pse-<timestamp>-manual.zip`, `pse-<timestamp>-manual.sqlite3`,
`pse-<timestamp>-pre-migration-v<schema>.sqlite3`, or
`pse-<timestamp>-pre-restore.zip`.

1. **Create:** run `pse backup` for a full ZIP (database snapshot, current
   artifacts, referenced version snapshots, and manifest with sizes, SHA-256,
   and registered hashes), or `pse backup --db-only` for an explicit partial
   database-only backup. Source data is never modified.
2. **Verify:** PSE verifies the archive it creates before publishing it. The
   manifest validates the database snapshot schema and integrity, artifact
   paths and sizes, SHA-256 hashes, and database/artifact consistency; zip
   entries reject path traversal, absolute paths, reserved names, symlinks,
   duplicates, unsupported entry types, and size/entry limits.
3. **Restore:** stop PSE, then run `pse restore <backup.zip>` (type `RESTORE`
   unless `--yes`). PSE validates the backup before changing anything, creates
   a complete `pre-restore` backup, swaps state through a recovery journal,
   migrates older schemas with a prior backup, and reconciles artifacts. If the
   process is interrupted, the next startup restores the previous state.
4. **After restoring:** run `pse doctor` to verify the database and artifacts.
   A partial or legacy database-only backup restores only the database and
   warns that artifacts were not restored. A backup from a newer schema is
   rejected without touching anything.

Run `pse backup`/`pse restore` with the same `--data-dir` or `PSE_DATA_DIR` that
the application uses. Full backups are not encrypted; protect them as sensitive
local files.

## 7. Reflection and other providers

The default provider is `fake`: deterministic, offline, and requiring no key.
For real models, configure `reflection` (Reflection Beam) or
`openai_compatible` (any OpenAI Chat Completions compatible server). Both use
non-streaming Chat Completions only. Real API calls are made only when a user
initiates an interview turn, generation, review, analysis, or an approved
knowledge send; `pse context` never uses a provider.

### Configure Reflection with `pse provider set`

Reflection defaults are base URL `https://api.reflection.ai/openai/v1` and
model `Beam-1.0-501B-A23B`. Configure the non-secret profile and store the key
securely with hidden input:

```powershell
pse provider set --provider reflection --base-url https://api.reflection.ai/openai/v1 --model Beam-1.0-501B-A23B
pse provider show
```

Or pipe the key from a secure source with `--key-stdin` (one line only; never
pass a key as an argument and do not save it in `.env`):

```powershell
pse provider set --provider reflection --base-url https://api.reflection.ai/openai/v1 --model Beam-1.0-501B-A23B --key-stdin
```

`provider set` writes provider, base URL, model, and approved hosts to
`<data_dir>/provider.json` and writes the key only to the operating system
credential store (Windows Credential Manager, macOS Keychain, Secret
Service/libsecret, or KWallet; insecure or unknown backends are rejected). If no
secure store is available, use `PSE_AI_API_KEY` in the environment for that
session. `pse provider show` reports the provider, target host, model, key
source, backend, and profile without revealing the key. `pse provider clear`
deletes only the stored key (asks for `DELETE`, or use `--yes`).

You can also configure a session with environment variables:

```powershell
$env:PSE_AI_PROVIDER = "reflection"
$env:PSE_AI_API_KEY = "<key>"
pse doctor --verify-provider
```

For `openai_compatible`, also set `PSE_AI_BASE_URL` (for example
`https://provider.example/v1`) and `PSE_AI_MODEL`; both are required for that
provider. Base URLs require `https` (HTTP is allowed only on loopback/private
networks with a warning) and must not include embedded credentials, queries,
fragments, or an endpoint suffix such as `/chat/completions` or `/models`.

### Verify with `pse doctor --verify-provider`

Run `pse doctor --verify-provider` after configuring a credential. With
`reflection` it makes three minimal requests: a connectivity/authentication
check, a structured JSON generation validated locally, and a request with an
invalid model to verify error translation. With `openai_compatible` it also
optionally calls `GET /models` and degrades gracefully if that endpoint is not
available. It reports the destination host, model, key source, latency, token
usage, and request ID; it never prints the key. It is opt-in and is not run at
startup. Without a configured credential the command reports
`no credential configured; live verification not executed` and exits `0`; a
real verification failure exits `1`. Live Reflection verification has not been
performed in this repository because no real key is available; the request
contract is documented in [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

### What data leaves the machine

- **Interviews:** only the initial idea, current specification, open
  questions/contradictions, and bounded history are sent to the interview
  model. The full project, filesystem, and knowledge base are not sent.
- **Prompt generation/review:** the specification and versioned prompt
  templates, plus the prompt for review, are sent to the prompt model. The
  optimizer sends only the imported skill with secrets masked.
- **Skill suite analysis:** the suite definition and bounded member summaries
  are sent; optional knowledge is included only through an approved package.
- **Project Knowledge:** entries are sent only from an approved context package
  (preview, exact hash approval, optional policy; `never_send` blocks all).
  Secrets are masked before leaving the machine and in logs, UI, index, and
  records. The send log records metadata and status, not the key or content.
- **Local-only commands:** `pse context`, `pse backup`, `pse restore`,
  `pse doctor` (without `--verify-provider`), `pse language`, and `pse provider
  show` do not call an AI provider. The `fake` provider makes no network calls.
- **Storage:** API keys live in the environment or the secure credential store,
  never in `provider.json`, SQLite, logs, backups, or exports. `provider.json`
  holds only provider, base URL, model, language, and approved hosts.

## 8. Configuration and environment variables

Precedence (highest first): explicit values passed to the settings constructor
(internal/tests), `PSE_*` environment variables, `.env` in the current
directory, a TOML file selected by `PSE_CONFIG_FILE` or `./pse.toml` when it
exists, the persisted non-secret `<data_dir>/provider.json`, and built-in
defaults. Empty environment values are ignored. An explicit `PSE_CONFIG_FILE`
that does not exist is an error; a missing default `pse.toml` is valid. Do not
store real API keys in `pse.toml` or `.env`; use the environment or `pse
provider set`.

| Variable | Default | Purpose |
|---|---|---|
| `PSE_DATA_DIR` | platform user data directory | Root of SQLite, artifacts, logs, and backups. |
| `PSE_DATABASE_PATH` | `<data_dir>/pse.sqlite3` | SQLite metadata file. |
| `PSE_ARTIFACTS_DIR` | `<data_dir>/artifacts` | Canonical artifact files and reserved `.pse/` store. |
| `PSE_LOGS_DIR` | `<data_dir>/logs` | Rotated `pse.log` files. |
| `PSE_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. |
| `PSE_LOG_CONSOLE` | `false` | Also log debug output to `stderr`. |
| `PSE_LANGUAGE` | `en` | Active language (`en` or `es`); `--language` overrides it. |
| `PSE_AI_PROVIDER` | `fake` | `fake`, `reflection`, or `openai_compatible`. |
| `PSE_AI_BASE_URL` | `https://api.reflection.ai/openai/v1` | Validated provider base URL; required for `openai_compatible`. |
| `PSE_AI_API_KEY` | empty | Secret key; never logged or stored in files. |
| `PSE_AI_MODEL` | `Beam-1.0-501B-A23B` | Model identifier; required for `openai_compatible`. |
| `PSE_AI_TIMEOUT_SECONDS` | `60` | Request timeout (`1`–`600` seconds). |
| `PSE_AI_MAX_COMPLETION_TOKENS` | empty | Optional output token limit (`> 0`). |
| `PSE_INTERVIEW_LANGUAGE` | `es` | Language used in interview prompt templates. |
| `PSE_INTERVIEW_HISTORY_LIMIT` | `8` | Previous turns included in context (`2`–`50`). |
| `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` | `1` | JSON repair attempts per turn (`0`–`3`). |
| `PSE_INTERVIEW_MAX_CRITICAL_PENDING` | `0` | Critical pending items tolerated to close (`0`–`20`). |
| `PSE_PROMPT_MAX_CHARS` | `60000` | Maximum prompt length (`1000`–`200000`). |
| `PSE_PROMPT_MAX_SECTION_CHARS` | `8000` | Maximum length per prompt section (`200`–`50000`). |
| `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` | `1` | Prompt output repairs (`0`–`3`). |
| `PSE_PROMPT_MAX_OPTIMIZATION_ITERATIONS` | `5` | Optimization iterations per generation (`1`–`20`). |
| `PSE_SKILL_MAX_CHARS` | `80000` | Maximum `SKILL.md` length (`1000`–`300000`). |
| `PSE_SKILL_MAX_SECTION_CHARS` | `10000` | Maximum length per skill section (`200`–`60000`). |
| `PSE_SKILL_MAX_DESCRIPTION_CHARS` | `1024` | Maximum skill description length (`20`–`4000`). |
| `PSE_SKILL_MAX_REPAIR_ATTEMPTS` | `1` | Skill output repairs (`0`–`3`). |
| `PSE_SKILL_MAX_OPTIMIZATION_ITERATIONS` | `5` | Optimization iterations per skill (`1`–`20`). |
| `PSE_SKILL_IMPORT_MAX_FILES` | `100` | Maximum files per skill import (`1`–`1000`). |
| `PSE_SKILL_IMPORT_MAX_FILE_BYTES` | `200000` | Maximum bytes per imported skill file (`1000`–`2000000`). |
| `PSE_SKILL_IMPORT_MAX_TOTAL_BYTES` | `2000000` | Total bytes per skill import (`1000`–`20000000`). |
| `PSE_SKILL_IMPORT_MAX_DEPTH` | `6` | Maximum directory depth for import (`1`–`12`). |
| `PSE_SKILL_REDUNDANCY_THRESHOLD` | `0.9` | Similarity threshold for redundant content (`0.5`–`1.0`). |
| `PSE_SKILL_ANALYSIS_MAX_CONTEXT_CHARS` | `60000` | Maximum context sent for skill analysis (`1000`–`200000`). |
| `PSE_SUITE_MAX_MEMBERS` | `200` | Maximum members per suite (`1`–`2000`). |
| `PSE_SUITE_MAX_DEPENDENCIES` | `1000` | Maximum dependencies per suite (`1`–`10000`). |
| `PSE_SUITE_HIGH_IN_DEGREE` | `4` | In-degree that flags a single point of failure (`1`–`100`). |
| `PSE_SUITE_RESPONSIBILITY_THRESHOLD` | `0.82` | Overlapping-responsibility similarity threshold (`0.5`–`1.0`). |
| `PSE_SUITE_ANALYSIS_MAX_CONTEXT_CHARS` | `60000` | Maximum context sent for suite analysis (`1000`–`200000`). |
| `PSE_KNOWLEDGE_MAX_ENTRIES` | `5000` | Maximum entries per project (`1`–`50000`). |
| `PSE_KNOWLEDGE_ENTRY_MAX_CHARS` | `200000` | Maximum character length of an entry (`1000`–`1000000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILES` | `50` | Files scanned per knowledge import (`1`–`1000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILE_BYTES` | `1000000` | Bytes per imported document (`1000`–`20000000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_TOTAL_BYTES` | `10000000` | Total bytes imported (`1000`–`100000000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_DEPTH` | `4` | Maximum import depth (`1`–`12`). |
| `PSE_KNOWLEDGE_CONTEXT_MAX_CHARS` | `12000` | Default package character budget (`500`–`200000`). |
| `PSE_KNOWLEDGE_CONTEXT_MAX_TOKENS` | `3000` | Default estimated token budget (`100`–`50000`). |
| `PSE_KNOWLEDGE_CONTEXT_MAX_ENTRIES` | `50` | Maximum entries per package (`1`–`500`). |
| `PSE_KNOWLEDGE_CONTEXT_ITEM_MAX_CHARS` | `4000` | Characters per entry in a package (`200`–`100000`). |
| `PSE_KNOWLEDGE_SEARCH_MAX_CANDIDATES` | `5000` | Maximum search candidates (`100`–`20000`). |
| `PSE_KNOWLEDGE_DUPLICATE_SIMILARITY` | `0.9` | Duplicate similarity threshold (`0.5`–`1.0`). |
| `PSE_KNOWLEDGE_USE_FTS` | `true` | Use FTS5 when available; otherwise use deterministic fallback. |
| `PSE_BACKUP_BEFORE_MIGRATION` | `true` | Create a verified pre-migration backup for existing data. |
| `PSE_BACKUP_KEEP` | `5` | Number of backups retained by rotation (`1`–`100`). |
| `PSE_CONFIG_FILE` | `./pse.toml` if present | Select a TOML configuration file; an explicit missing file is an error. |

See [`CONFIGURATION.md`](CONFIGURATION.md) for descriptions and a complete TOML
example. Logs rotate at 1 MB with 5 copies, are written under `logs_dir`, and
redact known secrets and common token patterns; the Error screen shows only a
safe message and the log path.

## 9. Data locations

The default data directory is the platform user data directory (for example
`<user profile>\AppData\Local\Operia\pse` on Windows, or `~/.local/share/pse`
on Linux). Use `PSE_DATA_DIR` or `pse --data-dir <path>` to override it for a
process.

| Item | Location |
|---|---|
| SQLite metadata and migrations | `<data_dir>/pse.sqlite3` |
| Current artifacts and history | `<data_dir>/artifacts/` (canonical files plus reserved `.pse/`) |
| Logs | `<data_dir>/logs/pse.log` and rotations |
| Backups | `<data_dir>/backups/` |
| Non-secret provider profile | `<data_dir>/provider.json` |
| Prompt/skill/optimization exports | `<data_dir>/exports/` when no path is given in the workspace |
| Knowledge exports | `<data_dir>/knowledge-exports/` when no path is given |
| Credentials | Environment variable or secure system store (never SQLite/files) |

`artifacts_dir` holds ordinary editable files; its `.pse/` subdirectory holds
internal snapshots, pending journals, temporary files, orphans, and quarantine.
Do not edit `.pse/` manually. Startup reconciles interrupted operations and
checks artifact coherence against SQLite. Full backups include the current
files and referenced version snapshots, not the reserved internal directories.

## 10. Troubleshooting

| Symptom | What to do |
|---|---|
| `'pse' is not recognized` | Run `uv tool update-shell` and open a new terminal, or check `where.exe pse`; from a checkout use `.\.venv\Scripts\pse.exe` or `uv run pse`. |
| `Configuration error: PSE_CONFIG_FILE does not point to a readable file: <path>` | Fix `PSE_CONFIG_FILE` or remove it so no TOML file is required (`pse.toml` is optional). |
| `Configuration error: Invalid PSE configuration: ... log_level must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL` | Fix `PSE_LOG_LEVEL` (or the TOML key) to a valid level. |
| `Configuration error: Invalid PSE configuration: ... ai_base_url (PSE_AI_BASE_URL) is required when ai_provider is openai_compatible` | Set `PSE_AI_BASE_URL` and `PSE_AI_MODEL` (both required for `openai_compatible`), or use `pse provider set`. |
| `Error: Unknown provider 'nope'. Available: fake, openai_compatible, reflection` | Use one of the three provider names. |
| `Error: the API key is required.` | Provide the key with hidden input or `--key-stdin`; do not pass `--key`/`--api-key`/`--token`. |
| `Error: The base URL must not end in an endpoint (/chat/completions)` | Supply the base URL, for example one ending in `/v1`, not an endpoint URL. |
| `Provider verification: [WARNING] no credential configured; live verification not executed` | No key is available; set `PSE_AI_API_KEY` or store one with `pse provider set`. The command exits `0`. |
| `pse backup` reports `Could not create the backup: Could not access PSE local data.` | No usable database exists at the selected data directory. Start `pse` or check `PSE_DATA_DIR`/`--data-dir`. |
| Backup verification or restore refuses a file | The archive is corrupt, tampered, from a newer schema, or exceeds limits; nothing was changed. Keep a verified backup and check `pse doctor`. |
| `Restore cancelled.` / `Repair cancelled.` | Confirmation was not typed exactly (`RESTORE`/`REPAIR`, Spanish `RESTAURAR`/`REPARAR`) or input ended; run again and type the word, or use `--yes` only for restore when intentional. |
| `Error: The specified path does not exist.` (exit `3`) | Check the `pse context` path; quote paths containing spaces. |
| `Error: The specified path is not a directory.` (exit `4`) | Pass a project directory, not a file. |
| `Error: The output file already exists. Use --force to overwrite it.` (exit `6`) | Choose another `--output` path or pass `--force`. |
| `pse context: error: argument --max-files: must be a positive integer` | Pass a positive integer for limits; `--tree-only` and `--no-tree` are mutually exclusive. |
| Accents or tree characters look wrong in the terminal | Use `chcp 65001` in CMD, set `[Console]::OutputEncoding` in PowerShell, or use `--help`/`--output`; `pse context` writes UTF-8 with LF. |
| `.env.example` is absent from `pse context` output | `.env*` files are always excluded as sensitive; there is no flag to include them. |
| An error screen appears in the TUI | Read the message and the shown log path; press `Esc` if the screen allows back and inspect the redacted log for technical detail. |
| `pse doctor` reports a schema newer than the application | Upgrade PSE; older PSE versions refuse to modify newer data. |

If the problem persists, run `pse doctor`, check the log file shown on the Error
screen or in `pse doctor` output, and include the command, error message, and
redacted log excerpt in a bug report. Never include API keys, tokens, private
keys, or sensitive project content.

## 11. Help, contributing, and security

- Run `pse --help` or `pse <command> --help`; the complete literal help and
  command reference are in [`CLI.md`](CLI.md).
- Daily use, CMD/PowerShell examples, `pse context` use cases, and Windows
  installation details are in [`USAGE_GUIDE.md`](USAGE_GUIDE.md).
- Configuration precedence and all settings are in
  [`CONFIGURATION.md`](CONFIGURATION.md); providers, URL rules, and credential
  stores are in [`PROVIDERS.md`](PROVIDERS.md); Reflection details are in
  [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).
- Architecture and safety boundaries are in
  [`ARCHITECTURE.md`](ARCHITECTURE.md) and [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md);
  Project Knowledge details are in [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).
- To contribute, read [`../CONTRIBUTING.md`](../CONTRIBUTING.md) (development
  environment, `uv`, tests, style, documentation synchronization, and pull
  request expectations) and [`../CODE_OF_CONDUCT.md`](../CODE_OF_CONDUCT.md).
- Report security issues privately as described in
  [`../SECURITY.md`](../SECURITY.md); do not open a public issue for a
  vulnerability. Never attach real credentials, private keys, imported
  proprietary skills, or sensitive project data.
- PSE is distributed under the MIT License; see [`../LICENSE`](../LICENSE).

Known limitations of 0.12.0: the `fake` provider is offline and deterministic;
`reflection` and `openai_compatible` implement non-streaming Chat Completions
only (no streaming, tool calling, Responses API, or native structured outputs);
live Reflection verification requires a real key and explicit opt-in; backups
are not encrypted; there is no multi-user or cloud sync; imported skills and
suites are never executed; and PSE does not publish packages or releases.
