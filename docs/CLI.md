# Command-line interface (CLI)

**English** | [Español](es/CLI.md)


PSE is installed as a local tool and exposes the `pse` command. With no arguments
it opens the TUI; with subcommands it runs terminal operations. This guide describes
global installation, usage from any directory on Windows (CMD and
PowerShell), environment variables, all commands with their options and actual
exit codes, the new `pse context`, and troubleshooting.
For a practical guide to daily use with use cases and real examples, see
[`docs/USAGE_GUIDE.md`](USAGE_GUIDE.md).

## Installation

### Build the artifacts

From the repository root (requires `uv` 0.13.14 or compatible):

```powershell
uv build
```

It generates the wheel and sdist in `dist\`. For the current version:

- `dist\prompt_skill_engineer-0.12.0-py3-none-any.whl`
- `dist\prompt_skill_engineer-0.12.0.tar.gz`

### Global installation with `uv tool install`

`uv tool install` creates an isolated environment for the tool and leaves the
`pse` executable in `uv`'s tool binaries directory:

```powershell
uv tool install .\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

The sdist can also be installed (it builds the wheel at install time):

```powershell
uv tool install .\dist\prompt_skill_engineer-0.12.0.tar.gz
```

If `uv`'s tool binaries directory is not yet on `PATH`, add it to the
shell configuration:

```powershell
uv tool update-shell
```

Close and reopen the terminal after `uv tool update-shell` for the updated
`PATH` to take effect.

### Check the installation with `where pse`

In CMD:

```bat
where pse
pse --version
pse --help
```

In PowerShell, `where` is an alias for `Where-Object`; use `where.exe`:

```powershell
where.exe pse
pse --version
pse --help
```

The expected version is `pse 0.12.0` and the help must list the commands
`doctor`, `backup`, `restore`, `context`, and `provider`.

### Update and uninstall

To update from a new local wheel (for example after `uv build`):

```powershell
uv tool install --force .\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

When the package is available on a configured index,
`uv tool upgrade prompt-skill-engineer` updates the installed tool. If
the repository is still private and not published on an index, install the
local wheel or sdist with `--force`.

To uninstall the tool:

```powershell
uv tool uninstall prompt-skill-engineer
```

### Development with `--editable`

To develop the repository and test the TUI or CLI with local code:

```powershell
uv sync --frozen --extra dev
uv tool install --editable .
```

`--editable` installs the tool pointing to the repository source code;
changes take effect without reinstalling. You can also run the development
environment binary directly:

```powershell
.\.venv\Scripts\pse.exe context --help
uv run pse context --help
```

To stop using the editable installation: `uv tool uninstall prompt-skill-engineer`.

### Usage from any directory (CMD and PowerShell)

Once installed as a global tool, `pse` works from any project
directory without depending on the repository:

In CMD:

```bat
cd /d C:\ruta\proyecto
pse context --output C:\ruta\contexto.md
```

In PowerShell:

```powershell
Set-Location "C:\ruta\proyecto"
pse context -o "C:\ruta\contexto.md"
```

Paths with spaces or Unicode characters must be enclosed in quotes:

```powershell
pse context "C:\ruta\mi proyecto con espacios" -o "C:\ruta\salida del proyecto.md"
```

If the project path is relative, it is resolved relative to the current directory.
The project does not need to be the PSE repository.

## Global options

Global options go before the subcommand:

| Option | Effect |
|---|---|
| `--version` | Prints `pse 0.12.0` and exits with code 0. |
| `-h`, `--help` | Shows help and exits with code 0. |
| `--data-dir DIR` | Alternative data directory for the TUI, `doctor`, `backup`, `restore`, `provider`, and `language`. `pse context` neither reads nor writes PSE data; it only reads the persisted language from this directory. |
| `--language {en,es}` | Selects the active language for this invocation (also accepted after a subcommand). Overrides `PSE_LANGUAGE` and persisted configuration. |

## Environment variables

TUI and data-using command configuration is controlled with
`PSE_*` variables, `.env`, or `pse.toml`. The complete list, precedence, and
default values are in [`CONFIGURATION.md`](CONFIGURATION.md). Common
variables:

| Variable | Use |
|---|---|
| `PSE_DATA_DIR` | Root of local data (SQLite, artifacts, logs, backups). |
| `PSE_LANGUAGE` | Active language (`en` default or `es`). |
| `PSE_AI_PROVIDER` | `fake` (default, no network), `reflection`, or `openai_compatible`. |
| `PSE_AI_BASE_URL` | Provider base URL (validated; defaults to Reflection's). |
| `PSE_AI_MODEL` | Requested model (default `Beam-1.0-501B-A23B`). |
| `PSE_AI_API_KEY` | Provider credential; the system secure store is preferred and it is never displayed or logged. |
| `PSE_LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. |
| `PSE_BACKUP_KEEP` | Number of backups retained (1–100). |

In CMD, `set` affects only the current window; `setx` saves the value for
new terminals (it does not change the current window):

```bat
:: Only for this CMD window
set PSE_DATA_DIR=C:\ruta\datos

:: Persistent for the user (open a new terminal afterwards)
setx PSE_DATA_DIR "C:\ruta\datos"
```

In PowerShell:

```powershell
# Only for this PowerShell window
$env:PSE_DATA_DIR = "C:\ruta\datos"

# Persistent for the user (open a new terminal afterwards)
[Environment]::SetEnvironmentVariable("PSE_DATA_DIR", "C:\ruta\datos", "User")
```

Avoid saving secrets such as `PSE_AI_API_KEY` with `setx` or in a versioned
`pse.toml`; use a session variable, an unversioned local `.env`, or
save the key with `pse provider set` in the system secure store. The
key from `PSE_AI_API_KEY` (environment/configuration) always takes priority
over the store. `pse context` does not use an AI provider; the only
environment input it reads is `PSE_LANGUAGE` (and the persisted language under
`--data-dir`/`PSE_DATA_DIR`).

## Actual CLI help

The following outputs correspond literally to `pse --help` and each
`pse <comando> --help` (80-column width).

### `pse --help`

```text
usage: pse [-h] [--version] [--language {en,es}] [--data-dir DATA_DIR]
           {doctor,backup,restore,context,provider,language} ...

Prompt & Skill Engineer, local terminal application.

positional arguments:
  {doctor,backup,restore,context,provider,language}
    doctor              Read-only diagnostics; does not modify data.
    backup              Create a verified backup.
    restore             Restore a backup.
    context             Generate read-only Markdown context for a project.
    provider            Configure provider, base URL, model, and key in the
                        secure store.
    language            Show or change the language.

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  --language {en,es}    Interface language (en or es).
  --data-dir DATA_DIR   Alternative data directory for this process.
```

### `pse doctor --help`

```text
usage: pse doctor [-h] [--language {en,es}] [--repair] [--verify-provider]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
  --repair            Reconcile pending artifacts (asks for confirmation).
  --verify-provider   Make three minimal requests to the configured provider.
```

### `pse backup --help`

```text
usage: pse backup [-h] [--language {en,es}] [--db-only]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
  --db-only           Partial backup: database only, no artifacts.
```

### `pse restore --help`

```text
usage: pse restore [-h] [--language {en,es}] [--yes] backup

positional arguments:
  backup

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
  --yes               Do not ask for interactive confirmation.
```

### `pse context --help`

```text
usage: pse context [-h] [--language {en,es}] [-o FILE] [--force]
                   [--max-files N] [--max-bytes N] [--max-file-bytes N]
                   [--max-depth N] [--include PATTERN] [--exclude PATTERN]
                   [--tree-only | --no-tree] [--no-date]
                   [PATH]

Reads a project in read-only mode and writes a Markdown context in UTF-8
(tree, omitted files, masked secrets, and contents). Does not execute project
code, does not use the network, and does not call AI providers.

positional arguments:
  PATH                Project directory (default: current directory).

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
  -o, --output FILE   Write the output to FILE (UTF-8); by default it is
                      printed to stdout.
  --force             Overwrites FILE if it already exists.
  --max-files N       Maximum number of included files (default: 100).
  --max-bytes N       Total content byte budget (default: 2000000).
  --max-file-bytes N  Maximum size per file (default: 200000).
  --max-depth N       Maximum directory depth explored (default: 6).
  --include PATTERN   Include only files matching PATTERN (repeatable).
  --exclude PATTERN   Exclude files or directories matching PATTERN
                      (repeatable).
  --tree-only         Shows only the header, tree, and omitted files (no
                      contents).
  --no-tree           Omit the directory tree section.
  --no-date           Omit the header date for deterministic output.
```

### `pse provider --help`

```text
usage: pse provider [-h] {set,show,clear} ...

positional arguments:
  {set,show,clear}
    set             Configure provider, base URL, model, and key (hidden input
                    or --key-stdin).
    show            Shows provider, target host, model, key source, and
                    backend.
    clear           Deletes the key from the credentials store (asks for
                    confirmation).

options:
  -h, --help        show this help message and exit
```

### `pse provider set --help`

```text
usage: pse provider set [-h] [--language {en,es}] [--provider NAME]
                        [--base-url URL] [--model MODEL] [--key-stdin]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
  --provider NAME     Provider (fake, reflection or openai_compatible); if
                      omitted, you will be asked.
  --base-url URL      Provider base URL; if omitted, you will be prompted.
  --model MODEL       Provider model; if omitted, you will be prompted.
  --key-stdin         Read the API key from stdin instead of hidden input.
```

### `pse provider show --help`

```text
usage: pse provider show [-h] [--language {en,es}]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
```

### `pse provider clear --help`

```text
usage: pse provider clear [-h] [--language {en,es}] [--yes]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
  --yes               Do not ask for interactive confirmation.
```

### `pse language --help`

```text
usage: pse language [-h] {show,set} ...

positional arguments:
  {show,set}
    show      Shows the active language.
    set       Save the default language.

options:
  -h, --help  show this help message and exit
```

### `pse language show --help`

```text
usage: pse language show [-h] [--language {en,es}]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
```

### `pse language set --help`

```text
usage: pse language set [-h] [--language {en,es}] {en,es}

positional arguments:
  {en,es}             Language code (en or es).

options:
  -h, --help          show this help message and exit
  --language {en,es}  Interface language (en or es).
```

## Existing commands

### `pse`

With no subcommand, it opens the Textual interface and uses available configuration.
TUI flows are in [`USER_GUIDE.md`](USER_GUIDE.md). Startup uses the
`fake` provider by default and does not access the network.

### `pse doctor`

Read-only diagnostic of local state. It reports application/Python/schema
versions, paths, SQLite integrity, foreign keys,
artifacts against their hashes, pending journals, FTS5, provider, destination
host, model, presence and **source** of the key (environment/configuration,
credential store, or none), credential backend, base URL (with
a warning if using HTTP on loopback/private network), last backup, and data size.
It does not display the key value, does not create directories, and does not modify the database in
its default mode.

Examples:

```powershell
pse doctor
pse --data-dir C:\ruta\datos doctor
pse doctor --repair
pse doctor --verify-provider
```

- `--repair`: reconciles pending artifacts and requires typing `REPARAR` at
  the console.
- `--verify-provider`: makes three minimal Chat Completions requests to the
  configured provider (`fake` is informational; without a credential it warns and does not go
  to the network); with `openai_compatible` it optionally also queries `GET /models`
  and degrades with a clear message if it does not exist. It shows host, model, and key
  source, translates 401/403/404/429/5xx without repeating bodies or headers, and is
  opt-in (not run in the test suite).

### `pse backup`

Creates a verified backup in `backups/` inside the data directory.
By default it is a full ZIP (SQLite snapshot, artifacts, and
manifest with sizes and SHA-256). `--db-only` creates a partial database-only backup
and states so explicitly.

```powershell
pse backup
pse backup --db-only
pse --data-dir C:\ruta\datos backup
```

Full backups contain the entire content of artifacts,
including possible secrets, and are not encrypted; store them with
restrictive permissions.

### `pse restore`

Restores a `.zip` or `.sqlite3` backup. It validates format, manifest, paths,
limits, hashes, SQLite integrity, and database/artifact consistency before touching
anything; it creates a full `pre-restore` copy and uses a recovery journal.
Stop PSE instances before restoring.

```powershell
pse restore "C:\ruta\datos\backups\pse-2026-...-manual.zip"
pse restore "C:\ruta\respaldo.zip" --yes
```

Without `--yes`, it asks you to type `RESTAURAR` to confirm. Old
`.sqlite3` or `--db-only` backups restore only the database and warn that
artifacts are not restored.

### Exit codes for `doctor`, `backup`, and `restore`

| Code | Meaning |
|---|---|
| `0` | Successful operation (or `--help` / `--version`). |
| `1` | Diagnostic, repair, provider verification, backup, or restore failure. |
| `2` | Argument or configuration error, or cancelled/untyped confirmation (`REPARAR` / `RESTAURAR`). |

## `pse provider`

Configures the provider, base URL, and model in a non-secret local profile
(`<data_dir>/provider.json`) and saves or deletes the key in the system secure
credential store (`keyring`, service `pse`, stable user
`<proveedor>@<host>[:<puerto>]`). The full reference for URL validation,
key resolution, accepted/rejected backends, and verification is in
[`PROVIDERS.md`](PROVIDERS.md).

```text
pse provider set [--provider NOMBRE] [--base-url URL] [--model MODELO] [--key-stdin]
pse provider show
pse provider clear [--yes]
```

### `pse provider set`

Interactive if `--provider`, `--base-url`, or `--model` is missing: it asks for
non-secret values and the key with hidden input. The key is **never** accepted
as a command-line argument; alternatives: hidden input or
`--key-stdin` (reads one line from `stdin`). There is no `--key`/`--api-key` and its
use is rejected without echoing the value.

- Providers: `fake`, `reflection`, `openai_compatible`. `fake` does not ask for a URL or
  key.
- Base URL validation: only `https`; `http` only on loopback (`localhost`,
  `127.0.0.0/8`, `::1`) and private networks with an explicit warning; rejects
  embedded credentials, queries, fragments, and URLs ending in
  `/chat/completions`, `/responses`, or `/models`; normalizes the trailing slash.
- First time on a host other than Reflection (`api.reflection.ai`): shows
  the destination host, warns that approved content will be sent to that
  service, and requires typing `CONFIRMAR`. The host is authorized in the non-secret
  profile; a new host asks for confirmation again.
- If the store is unavailable or insecure (for example `keyrings.alt`,
  null backend, or no backend), it exits with code 1, shows the reason, and suggests
  `PSE_AI_API_KEY`; it does not save the key to files.
- The key is written only to the store; `provider.json` contains no secrets.
- Codes: `0` success; `1` store/write failure; `2` invalid arguments or
  configuration, or cancelled confirmation.

### `pse provider show`

Shows provider, base URL, destination host, model, key source
(`PSE_AI_API_KEY (environment/configuration)`, `system credential store`,
or `none`), credential backend, and store profile. It never
displays the key or uses the network.

### `pse provider clear`

Deletes the key from the store for the configured profile. Without `--yes` it asks you
to type `BORRAR`; if cancelled (or `EOF`), it exits with code 2 without deleting anything. If
there is no saved key, it reports so and exits with `0`. It does not modify the non-secret
profile or `PSE_AI_API_KEY`. Codes: `0` success, `1` store failure, `2`
cancelled confirmation.

### Key resolution

Documented and tested order: `PSE_AI_API_KEY` (environment or loaded configuration)
> system credential store > none. Only secure system backends are accepted
(Windows Credential Manager, macOS Keychain, Secret
Service/libsecret, KWallet; chain only if all are secure) and
`keyrings.alt`, `fail`, null, and unknown backends are rejected. Reads always use
explicit `get_password` with service/user. Reports state the source and
backend, never the value.
## `pse language`

```text
pse language show
pse language set {en,es}
```

`show` prints the active language (`Language: en` / `Idioma: es`) after applying
the normal precedence: `--language` > `PSE_LANGUAGE` > `.env` > `pse.toml` >
persisted `<data_dir>/provider.json` > English default. `set` validates and saves
the default language in the non-secret provider profile without changing other
provider fields. An unsupported language exits with code 2 and leaves persisted
state unchanged.

## `pse context`

Reads a project in **read-only** mode and generates a Markdown context with
a directory tree, omitted files with their reason, masked secrets, and text
file contents. It is meant to be pasted into a chat or saved to a file.

`pse context` itself writes no PSE data, creates no context package, and never
calls a provider. To use a project snapshot in PSE's orchestrator, open
**Project Knowledge -> context package (`P`)** in the TUI, enter the local
project folder in the optional project path field, press `B` to build a
date-free deterministic preview with its character/token budget, scan SHA-256,
and package hash, press `A` to approve that exact hash, and then attach the
approved package ID to a new Prompt Engineering or Skill Creation interview, the
Skill Optimization import screen, or a workspace. Every provider call that
includes approved package content is gated by approval, hash, active project,
and `never_send`, and appears in the metadata-only submission log.

```text
pse context [PATH] [opciones]
```

- `PATH`: project directory; defaults to the current directory. Accepts
  relative and absolute paths, with spaces and Unicode.
- Default output: UTF-8 Markdown to `stdout`.
- `-o`, `--output FILE`: writes to `FILE` (UTF-8, LF line endings) instead
  of `stdout`. Does not overwrite an existing file without `--force`.
- `--force`: allows overwriting `FILE` with `--output`.
- `--no-date`: omits the header date to get deterministic output
  (useful in tests and comparisons).
- `--tree-only`: shows header, tree, omitted files, and masked secrets,
  without the contents section.
- `--no-tree`: omits the directory tree section.
- `--include PATTERN` and `--exclude PATTERN`: repeatable filters with `fnmatch`
  wildcards (`*`, `?`, `[secuencia]`) evaluated against the POSIX relative path
  and against the name when the pattern contains no `/`. `\` separators are
  normalized to `/`. Patterns are case-sensitive.

### Limits and defaults

| Option | Default | Description |
|---|---:|---|
| `--max-files N` | `100` | Maximum number of included files. |
| `--max-bytes N` | `2000000` | Total byte budget of content read. |
| `--max-file-bytes N` | `200000` | Maximum size per file; larger files are omitted without reading them. |
| `--max-depth N` | `6` | Maximum directory depth explored (root = 0; minimum 1). |

All limits must be positive integers; an invalid value exits with code 2. The
applied limits are always shown in the header.

### Output content and order

The output has these sections:

1. **Header** with the project's relative path (`.`, `proyecto`, or the directory
   name if a path outside the current directory is passed), UTC date in
   ISO 8601 unless `--no-date`, number of included/omitted files, number of
   omitted directories, truncated files, files with masked secrets, limits,
   patterns, `.gitignore` status, and tree and contents modes.
2. **Directory tree** of the included files (omitted with `--no-tree`).
3. **Omitted files**, each with its reason: `binary`, `too large`,
   `excluded`, `secret`, `limit reached`, `symlink`, unsafe names,
   read errors, etc.
4. **Masked secrets**, with the path of each file where values were replaced
   by `***`, without showing the original value.
5. **Contents**, with one code block per file, its relative path, and the
   language inferred from the extension or name. If the content contains
   triple-backtick fences (```` ``` ````), a longer fence is used. Empty files
   are also included.

The order is deterministic: tree and lists sorted by path, and contents sorted
by context priority:

1. `README*` at the root.
2. Main metadata at the root (`pyproject.toml`, `package.json`, `Cargo.toml`,
   `go.mod`, `Makefile`, `Dockerfile`, etc.).
3. Main documentation (`docs/**` and root `.md`/`.rst` files).
4. Entrypoints (`main`, `app`, `cli`, `__main__`, `index`, `server`, etc.).
5. Remaining files.

When `--max-files` is reached, lower-priority files are marked as
`limit reached (file limit: N)`. When the byte budget is not enough for a
complete file, that file is included **truncated** with the note
`(truncated: X of Y bytes)` and subsequent ones are omitted with
`limit reached (byte budget: N)`. A file larger than `--max-file-bytes` is
omitted as `too large` without loading it into memory.

### Default exclusions and `.gitignore`

Excluded by default:

- Directories: `.git`, `.hg`, `.svn`, `node_modules`, `.venv*`, `venv`,
  `__pycache__`, `dist`, `build`, `target`, `coverage`, `htmlcov`,
  `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.nox`, `.cache`,
  `.next`, `.nuxt`, `.eggs`, `.gradle`, `.terraform`, `bin`, `obj`, and
  `*.egg-info`.
- Files: `.coverage`, `Thumbs.db`, `.DS_Store`, `coverage.xml`, and extensions
  `.log`, `.pyc`, `.pyo`, `.pyd`, `.tmp`, `.swp`, `.swo`, `.sqlite`,
  `.sqlite3`, `.sqlite3-wal`, `.sqlite3-shm`, `.db`.

Only a safe subset of the **root** `.gitignore` is interpreted: empty lines,
`#` comments, patterns with `*` and `?`, directory patterns ending in `/`,
anchored patterns with a leading `/`, and patterns with `/` relative to the
root. If the file contains `!` (negation), `**`, classes `[...]`, escapes `\`,
NUL, exceeds 64 KiB, is not UTF-8, is a directory, or is a symlink, the whole
file is considered **not interpreted** and the header indicates so; that
support is not simulated. Nested `.gitignore` files are not read; use
`--exclude` for additional cases.

### Secrets

Never included by name (there is no option to force it, not even with
`--include`):

- `.env`, `.env.*`, `.envrc` (including `.env.example` due to the `.env*` rule).
- Directories `.ssh`, `.aws`, `.gnupg`.
- `.netrc`, `_netrc`, `.npmrc`, `.pypirc`, `.git-credentials`, `.htpasswd`,
  `credentials`, `credentials.*`, `secrets.json`, `secrets.yaml`,
  `secrets.yml`, `secrets.toml`.
- `id_rsa*`, `id_dsa*`, `id_ecdsa*`, `id_ed25519*`, `id_xmss*`.
- Extensions `.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.keystore`, `.kdbx`,
  `.ppk`, `.gpg`.

In text files, the existing redaction utility is reused: `sk-...`,
`AKIA...` keys, `Bearer ...`, `api_key`/`secret`/`token`/`password`
assignments, and full PEM private key blocks are replaced with `***`. Every
exclusion and every masked file is reported in the output without revealing
the value.

### Security and read behavior

- **Read-only:** writes nothing to the project being read. The only file it can
  create or overwrite is the one specified with `--output`.
- **No execution:** does not use `eval`, `exec`, `subprocess`, or import
  modules from the project. All content is inert text.
- **No network and no provider:** does not initialize AI providers, does not
  load provider/configuration `PSE_*` or `pse.toml` settings (it only reads
  `PSE_LANGUAGE` and the persisted language to localize output), and does not
  open network connections.
  `--data-dir` has no effect on this command.
- **Links and paths:** does not follow symlinks or junctions; a linked entry is
  omitted as `symlink (not followed)`. Windows reserved names (`CON`, `NUL`,
  `COM1`...), forbidden characters, control characters, path separators,
  traversal, names or paths that are too long, and directory loops are
  rejected. If a file or directory cannot be read, it is omitted with a reason
  and processing continues.
- **Binaries and encodings:** a file with null bytes or more than 30% control
  bytes in the first 8 KiB is omitted as `binary`. Reading is bounded by
  `--max-file-bytes` and the remaining budget; invalid UTF-8 is decoded by
  replacing invalid bytes with `\ufffd`.

### `pse context` examples

To screen from the current directory:

```powershell
pse context
```

Save to a file (without overwriting if it exists):

```powershell
pse context "C:\ruta\mi proyecto" --output "C:\ruta\contexto.md"
```

Overwrite explicitly:

```powershell
pse context "C:\ruta\mi proyecto" -o "C:\ruta\contexto.md" --force
```

Exclude folders and limit size and depth:

```powershell
pse context -o contexto.md --max-files 40 --max-bytes 500000 --max-file-bytes 100000 --max-depth 5
```

Include only certain patterns and exclude others (repeatable):

```powershell
pse context --include "*.py" --include "*.md" --exclude "tests/*" --exclude "docs/legacy/*" --tree-only
```

Tree only, no contents:

```powershell
pse context --tree-only
```

Without a date to compare outputs deterministically:

```powershell
pse context --no-date
```

### Exit codes for `pse context`

| Code | Meaning |
|---|---|
| `0` | Context generated successfully (or `--help` / `--version`). |
| `2` | Invalid arguments or incompatible options (argparse error). |
| `3` | The specified path does not exist. |
| `4` | The specified path exists but is not a directory. |
| `5` | Insufficient permissions to read the project or write the output. |
| `6` | The `--output` file already exists and `--force` was not passed. |
| `7` | Other I/O error while writing the output (for example, missing parent directory or write error). |

Errors are shown on `stderr` with a clear message and no Python traceback. The
output file is not modified if generation fails.

### UTF-8 on Windows

`pse context` reconfigures `stdout` to UTF-8 when possible and writes files
with `--output` in UTF-8 with LF line endings. If an old Windows console
displays the tree characters or accents incorrectly:

- In CMD: run `chcp 65001` before `pse context`, or redirect to a UTF-8 file
  and open it with a UTF-8 editor.
- In PowerShell: `[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()`.
- For programmatic use, use `--output` and read the file as UTF-8.

## Troubleshooting

| Symptom | Check and solution |
|---|---|
| `'pse' is not recognized as a command` | Run `uv tool update-shell`, open a new terminal, or check `where.exe pse`. In development, use `.\.venv\Scripts\pse.exe` or `uv run pse`. |
| `pse context` exits with code 6 | The `--output` file already exists; use another name or `--force`. |
| `pse context` exits with code 3 or 4 | Check the path: it must exist and be a directory; quote paths with spaces. |
| `pse context` exits with code 5 | Check read permissions on the project and write permissions on the output directory. |
| `pse context` exits with code 7 | Check that the parent directory of `--output` exists and that the path is not a directory or a symlink. |
| Unreadable accents or tree in the console | Use `chcp 65001` in CMD, adjust `[Console]::OutputEncoding` in PowerShell, or save with `--output`. |
| `.gitignore` appears as `not interpreted` | It contains syntax outside the safe subset (negations, `**`, classes, or escapes); use `--exclude` or simplify the file. |
| `.env.example` does not appear | It is excluded by the `.env*` secrets rule; there is no option to include it. Keep a template with another name if you need to document it. |
| Files are missing due to limits or size | Check the omitted section; adjust `--max-files`, `--max-bytes`, `--max-file-bytes` or `--max-depth`. |
| The provider or configuration fails | It does not affect `pse context`: it does not load provider configuration or `pse.toml` (only language selection). For the TUI, use `pse doctor`, `pse provider show`, and review [`CONFIGURATION.md`](CONFIGURATION.md) and [`PROVIDERS.md`](PROVIDERS.md). |
| `pse provider set` does not save the key | The backend is unavailable or insecure (`keyrings.alt`, null, or no graphical session). Check the message; use `PSE_AI_API_KEY` in the environment without saving the key to files. |
| The TUI does not start or the database fails | Run `pse doctor`; check `logs/pse.log` and restore a backup if necessary (`pse restore`). |

## Related documentation

- [`USAGE_GUIDE.md`](USAGE_GUIDE.md): practical guide to daily use on Windows, with examples and use cases.
- [`PROVIDERS.md`](PROVIDERS.md): providers, `openai_compatible`, URL validation, `pse provider` commands, and credential store.
- [`USER_GUIDE.md`](USER_GUIDE.md): TUI flows and CLI usage.
- [`CONFIGURATION.md`](CONFIGURATION.md): `PSE_*` variables, `.env`, `pse.toml`, and precedence.
- [`RELEASE.md`](RELEASE.md): build, verification, and release.
- [`DECISIONS.md`](DECISIONS.md): architecture, ADR-049 for `pse context`, and ADR-050 for the generic provider and credentials.
- [`PROVIDERS.md`](PROVIDERS.md): providers, URL validation, and secure store.
- [`QUALITY_GATES.md`](QUALITY_GATES.md): quality gates and validation.
