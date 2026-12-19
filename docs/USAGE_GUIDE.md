# Daily usage guide for PSE on Windows

**English** | [Español](es/USAGE_GUIDE.md)


This guide is intended for someone who wants to use **Prompt & Skill Engineer**
from Windows (CMD or PowerShell), in any folder and without opening the
repository code. It explains how to install the `pse` command, how to use it
from any directory, what each command does, and how to get the most out of
`pse context`.

The complete technical reference —all options, default values, exhaustive
exclusion lists, literal help output, and exit codes— is in
[`docs/CLI.md`](CLI.md). This guide does not replace it: it summarizes it with
use cases and links to it when detail is needed.

The examples use generic paths such as `C:\ruta\a\mi-proyecto` or
`C:\ruta\a\datos`; replace them with your own. The output snippets are real
execution examples (paths, dates, and sizes will vary on your machine).

## 1. Global installation on Windows

### 1.1. Requirements

- Windows 10/11 with CMD or PowerShell.
- `uv` installed and available on the `PATH` (the version used to prepare this
  guide was `uv 0.13.14`). Node.js is not needed to use PSE.
- The PSE wheel or sdist built locally, or a checkout of the repository for
  `uv tool install`; installation is done from the repository or from the
  generated artifact.

### 1.2. Build the wheel and install it with `uv tool install`

In a terminal, go to the root of the PSE repository and build the artifacts:

```powershell
uv build
```

This creates the wheel and the sdist in `dist\`. For the current version:

- `dist\prompt_skill_engineer-0.12.0-py3-none-any.whl`
- `dist\prompt_skill_engineer-0.12.0.tar.gz`

Install the wheel as an isolated user tool:

```powershell
uv tool install C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

`uv tool install` creates a dedicated environment for `pse` and places the
executable in the `uv` tool binaries directory. If you were already inside the
repository root, the equivalent relative path is:

```powershell
uv tool install .\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

You can also install the sdist (uv builds the wheel during installation):

```powershell
uv tool install C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0.tar.gz
```

### 1.3. Add `pse` to `PATH` with `uv tool update-shell`

If the `uv` binaries directory is not on your `PATH`, add it:

```powershell
uv tool update-shell
```

Close and **reopen** the terminal after `uv tool update-shell` so the new
`PATH` is applied.

### 1.4. Verify the installation with `where pse`

In **CMD**:

```bat
where pse
pse --version
```

In **PowerShell**, `where` is an alias for `Where-Object`; use `where.exe`:

```powershell
where.exe pse
pse --version
```

Expected output of `pse --version`:

```text
pse 0.12.0
```

If `where pse` or `where.exe pse` shows the path to the executable and `pse
--version` returns `pse 0.12.0`, the tool is ready to use from any directory.

### 1.5. Install from the repository with `--editable`

To develop or test local repository changes without reinstalling the tool each
time, from the repository root:

```powershell
uv tool install --editable C:\ruta\a\pse
```

You can also use the relative path from the repository root:

```powershell
uv tool install --editable .
```

With `--editable`, `pse` points to the repository source code and changes are
reflected without reinstalling. To return to a normal wheel installation,
uninstall and reinstall:

```powershell
uv tool uninstall prompt-skill-engineer
uv tool install C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

### 1.6. Update with `--force` and uninstall

If you rebuild a new wheel (for example after `uv build`), update the installed
tool with `--force`:

```powershell
uv tool install --force C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

`uv tool upgrade prompt-skill-engineer` only works when the package is
available in a configured index; while PSE is installed from a local wheel, use
`uv tool install --force` with the path to the new wheel.

To uninstall the tool:

```powershell
uv tool uninstall prompt-skill-engineer
```

### 1.7. If `pse` is not recognized

If typing `pse --version` shows a message like `'pse' is not recognized as an
internal or external command, operable program or batch file`, try the
following in order:

1. Run `uv tool update-shell`, close the terminal, and open a new one.
2. Check `uv tool list`: `prompt-skill-engineer` should appear with the
   `pse` executable.
3. Check the binaries path with `uv tool dir --bin` and, in CMD, `where pse`;
   in PowerShell, `where.exe pse`.
4. If the terminal was opened before installing the tool, open it again.
5. As a temporary check in the current PowerShell window, you can add the
   directory shown by `uv tool dir --bin` to the session `PATH`, or run
   `pse.exe` using its full path; for a permanent fix, use
   `uv tool update-shell` and a new terminal.

### 1.8. `python -m pse` alternative and its limits

If PSE is installed in the active Python environment (for example, in a
development virtual environment or a Python where you installed the wheel with
`uv pip install`), you can invoke it as a module:

```powershell
python -m pse --version
```

or, in a repository development virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pse --version
```

Expected output when the package is available in that Python:

```text
pse 0.12.0
```

**Important:** `uv tool install` isolates PSE in its own environment; it does
not install the package into the global Python. That is why `python -m pse`
**does not work** from any terminal unless that specific Python has PSE
installed. In addition, `python -m pse` uses the dependencies and version of
that environment, not the isolated `uv tool` tool; if the `python` on `PATH` is
another interpreter, you will see `No module named pse`. For daily use,
prefer `pse`; reserve `python -m pse` for environments where you explicitly
control the active Python.

## 2. Using it from any directory

Once the tool is installed globally, `pse` works from any folder: you do not
need to be in the PSE repository or change environment variables.

### 2.1. Relative and absolute paths

From `C:\ruta\a` you can read a project with a relative path:

```bat
pse context --no-date mi-proyecto
```

Or with an absolute path:

```bat
pse context --no-date "C:\ruta\a\mi-proyecto"
```

### 2.2. CMD

```bat
cd /d "C:\ruta\a\mi-proyecto"
pse context --no-date
pse --version
```

`cd /d` also changes drive (for example, from `C:` to `D:`). In CMD, paths
with spaces or special characters are enclosed in double quotes:

```bat
cd /d "C:\ruta\a\mi proyecto con espacios"
pse context --no-date -o "C:\ruta\a\salida del proyecto.md"
```

### 2.3. PowerShell

```powershell
Set-Location -LiteralPath 'C:\ruta\a\mi-proyecto'
pse context --no-date
pse --version
```

In PowerShell you can use single or double quotes for paths with spaces:

```powershell
Set-Location -LiteralPath 'C:\ruta\a\mi proyecto con espacios'
pse context --no-date -o 'C:\ruta\a\salida del proyecto.md'
```

### 2.4. Quote differences between CMD and PowerShell

- In CMD, variables are written `%PSE_DATA_DIR%` and paths with spaces are
  protected with double quotes `"..."`.
- In PowerShell, process environment variables are written
  `$env:PSE_DATA_DIR`; single quotes `'...'` do not interpolate variables, and
  double quotes `"..."` do. For literal paths with spaces, single quotes are
  usually more convenient.
- Do not use typographic quotes (`“ ”`); always write normal `"` or `'`.
- If a folder name starts with `-` or contains special characters, pass the
  path quoted at the end and run the commands from the parent folder or with
  `--` where appropriate; in the usual examples, paths do not start with a
  hyphen.

## 3. Every command with real output and exit code

Unless otherwise noted, the examples are run in **CMD**. The exit code is
shown by running `echo %ERRORLEVEL%` on the next line (in CMD do not put
`%ERRORLEVEL%` on the same line as the command, because CMD expands the
variable before running it). In PowerShell you can get the equivalent with
`$LASTEXITCODE` after the command.

### 3.1. `pse` — interactive TUI

Without a subcommand, the terminal user interface (TUI) opens. It is an
interactive application: use the arrow keys and `Enter` to move around and
open sections, `Esc` to go back, and `Q` to quit. A terminal of at least
**100×30** characters with color support is recommended.

```bat
pse
```

Actual content of the initial screen from a PSE 0.12.0 run (summary of texts;
borders, colors, and the subtitle may vary depending on the terminal):

```text
Prompt & Skill Engineer
Prompt Engineering · available
Skill Creation · available
Skill Optimization · available
Skill Suite Management · available
Project Knowledge · available
History & Versions · available
Settings · available
↑/↓ Navigate · Enter Open · Esc Back · Q Quit
```

When you quit with `Q`, the application closes cleanly with code `0`.
Screen-specific shortcuts are shown in the bottom bar and detailed in
[`docs/USER_GUIDE.md`](USER_GUIDE.md). The first time the TUI starts, the data
directory, the SQLite database, and the artifact, log, and backup directories
are created; migrations are applied with a prior backup if data already
existed.

### 3.2. `--version` and global help

```bat
pse --version
echo %ERRORLEVEL%
```

```text
pse 0.12.0
0
```

`--version` shows the version and exits with code `0`. `-h` and `--help` (the
long form `--help` and the short form `-h`) show the help and exit with `0`;
each subcommand's help is queried with `pse <comando> --help`. The literal
help for all commands is also in [`docs/CLI.md`](CLI.md#actual-cli-help).

### 3.3. `--data-dir` — use another data directory

`--data-dir` is a global option and goes **before** the subcommand. It lets you
use a data directory other than the default one; it is useful for testing
without touching your real data or for separating projects:

```bat
pse --data-dir C:\ruta\a\datos doctor
echo %ERRORLEVEL%
```

Example output (trimmed; paths are shown as passed by `pse`):

```text
PSE doctor
Application: 0.12.0
Python: 3.14.10
Schema: 9 (latest: 9)
Data: C:\ruta\a\datos
Database: C:\ruta\a\datos\pse.sqlite3
Artifacts: C:\ruta\a\datos\artifacts
Logs: C:\ruta\a\datos\logs
...
0
```

`pse context` **does not** use `--data-dir` or PSE's data directory: it reads
only the project you specify. If you use `--data-dir` with `doctor`,
`backup`, `restore`, or the TUI, it applies to that command. The directory is
created when the TUI starts or when you run operations that write; `doctor` in
its default mode is read-only and creates nothing.

### 3.4. `pse doctor` — read-only diagnosis

Checks the version, Python, SQLite schema, paths, database integrity, foreign
keys, artifacts against their hashes, pending journals, FTS5, the configured
provider, presence of credentials (without showing their value), logs,
backups, and data size. It does not modify the database or create directories
in its default mode.

```bat
pse --data-dir C:\ruta\a\datos doctor
echo %ERRORLEVEL%
```

Sample output from an already initialized data directory (trimmed in the
checks area; the path and sizes will vary on your machine):

```text
PSE doctor
Application: 0.12.0
Python: 3.14.10
Schema: 9 (latest: 9)
Data: C:\ruta\a\datos
Database: C:\ruta\a\datos\pse.sqlite3
Artifacts: C:\ruta\a\datos\artifacts
Logs: C:\ruta\a\datos\logs
Provider: fake / Beam-1.0-501B-A23B (credential missing)
Data size: 583168 bytes

Checks:
[OK] SQLite schema: 9 (latest: 9)
[OK] SQLite integrity: ok
[OK] Foreign keys: no violations
[OK] Artifacts: 0 verified
[OK] Pending reconciliation: nothing pending
[OK] FTS5: available
[OK] Provider: fake (registered; credential missing)
[OK] Log: pse.log 1536 bytes; 0 rotated
[INFO] Backups: none yet (created before migrating)
[INFO] Content: 0 projects, 0 sessions, 0 artifacts, 0 versions, 0 knowledge entries

Read-only diagnosis. Nothing has been modified.
To repair pending reconciliations: pse doctor --repair
0
```

#### `pse doctor --verify-provider`

Makes three minimal requests to the configured provider. It is an opt-in
option; with the `fake` provider there is no network access and it responds
that there is no remote service to verify:

```bat
pse --data-dir C:\ruta\a\datos doctor --verify-provider
echo %ERRORLEVEL%
```

Sample output (trimmed; the rest of the report is like `pse doctor`):

```text
PSE doctor
...
Provider verification: [INFO] fake provider: no remote service to verify

Read-only diagnosis. Nothing has been modified.
To repair pending reconciliations: pse doctor --repair
0
```

With a real provider (`reflection`), this option requires a configured key and
makes real requests; it does not run automatically in the test suite. If there
is no credential, it reports that live verification has not been performed.

#### `pse doctor --repair`

Reconciles pending artifacts. It requires typing `REPARAR` in the console; if
you type anything else or close input, the repair is cancelled and exits with
code `2`.

```bat
pse --data-dir C:\ruta\a\datos doctor --repair
echo %ERRORLEVEL%
```

Sample output (after typing `REPARAR` and pressing Enter; the final report is
trimmed, as it is like the one from `pse doctor`):

```text
Pending artifacts will be reconciled. Type REPARAR to continue: reconciliation completed: 0 published, 0 discarded, 0 quarantined, 0 temporary files cleaned up
PSE doctor
...
Read-only diagnosis. Nothing has been modified.
To repair pending reconciliations: pse doctor --repair
0
```

### 3.5. `pse backup` — full backup

Creates a verifiable ZIP with the database, the artifacts, and a manifest (with
sizes, SHA-256, and recorded hashes) inside `backups\` in the data directory.
It rotates according to `PSE_BACKUP_KEEP` (by default 5 copies are kept).

```bat
pse --data-dir C:\ruta\a\datos backup
echo %ERRORLEVEL%
```

Sample output (the file name includes the UTC date and will vary on each
run):

```text
Full backup created and verified: C:\ruta\a\datos\backups\pse-20261216T165901584983Z-manual.zip
0
```

#### `pse backup --db-only`

Creates a partial backup **of the database only** (does not include artifacts)
and states so explicitly:

```bat
pse --data-dir C:\ruta\a\datos backup --db-only
echo %ERRORLEVEL%
```

```text
PARTIAL backup created (database only, no artifacts). For a full backup do not use --db-only: C:\ruta\a\datos\backups\pse-20261216T165903009848Z-manual.sqlite3
0
```

### 3.6. `pse restore` — restore a backup

Restores a `.zip` or `.sqlite3` backup. Before modifying anything, it validates
the manifest, paths, limits, hashes, SQLite integrity, and consistency between
database and artifacts; it creates a prior `pre-restore` backup and uses a
recovery journal. **Stop the TUI and any process using that data before
restoring.**

With `--yes` it does not ask for interactive confirmation:

```bat
pse --data-dir C:\ruta\a\datos restore "C:\ruta\a\datos\backups\pse-20261216T165901584983Z-manual.zip" --yes
echo %ERRORLEVEL%
```

Sample output (backup names vary; use the one that exists in your `backups\`
folder):

```text
Data restored: C:\ruta\a\datos\pse.sqlite3
Full backup: database and artifacts restored.
Previous backup kept: C:\ruta\a\datos\backups\pse-20261216T165904457030Z-pre-restore.zip
0
```

Without `--yes`, PSE asks you to type `RESTAURAR` to confirm. If you cancel, it
exits with code `2`. Old `.sqlite3` backups or backups created with `--db-only`
restore only the database and warn that artifacts are not restored (see the
data and backups section).

### 3.7. `pse context` — read a project and generate context

Reads a project in **read-only** mode and generates Markdown with a tree,
omitted files and their reason, masked secrets, and text contents. By default
it writes to `stdout` in UTF-8; with `-o`/`--output` it saves to a file.

`pse context` itself never writes PSE data, never creates a context package,
and never calls a provider. To feed the same scanned project context to PSE's
orchestrator, open **Project Knowledge**, press `P`, enter the local project
folder in the optional project path field, press `B` to build the date-free
preview with its budget, scan SHA-256, and package hash, press `A` to approve
that hash, and attach the package ID to a new interview, the Skill Optimization
import screen, or a workspace. All provider calls using the package stay gated
by approval, hash, `never_send`, and the metadata-only send log.

```bat
pse context --no-date mi-proyecto
echo %ERRORLEVEL%
```

First actual lines of output (the full output is in the example in section 4):

```text
# Project context

- **Project:** `mi-proyecto`
- **Included files:** 5
- **Omitted files:** 1
- **Omitted directories:** 0
- **Truncated files:** 0
- **Files with masked secrets:** 1
...
0
```

Section 4 explains all options, defaults, exclusions, priorities, and full
examples.

### 3.8. `pse provider` — OpenAI-compatible provider and secure key

`pse provider` configures the provider, base URL, model, and API key. The key
is stored in the **system's secure credential store** (Windows Credential
Manager, macOS Keychain, or Secret Service/KWallet on Linux) and never in
files, SQLite, logs, or command-line arguments. The resolution order is
`PSE_AI_API_KEY` in the environment/config > credential store > none. Full
details are in [`docs/PROVIDERS.md`](PROVIDERS.md).

```powershell
pse provider set
pse provider set --provider openai_compatible --base-url https://proveedor.example/v1 --model mi-modelo
pse provider show
pse provider clear
pse provider clear --yes
```

- `pse provider set` asks for the provider, base URL, and model if
  `--provider`, `--base-url`, and `--model` are not passed; it prompts for the
  key with hidden input (or reads it from `stdin` with `--key-stdin`). There is
  no option to pass the key as an argument.
- The first time a host other than Reflection (`api.reflection.ai`) is
  configured, it shows the destination host and requires typing `CONFIRMAR`;
  the host is then authorized for future configurations.
- `pse provider show` displays the provider, base URL, destination host, model,
  key source, and backend, never the key, and makes no network requests.
- `pse provider clear` asks you to type `BORRAR` unless `--yes` is used and
  deletes only the key from the store for the configured profile.
- Exit codes: `0` success, `1` store/write failure, `2` invalid arguments or
  configuration, or cancelled confirmation.

The base URL must be `https`; `http` is only allowed on loopback (`localhost`,
`127.0.0.0/8`, `::1`) or a private network, with an explicit warning. Embedded
credentials, queries, fragments, and URLs ending in `/chat/completions`,
`/responses`, or `/models` are rejected; the base URL is indicated (for
example, one ending in `/v1`). With `openai_compatible`, `pse doctor
--verify-provider` makes the three minimal Chat Completions requests, optionally
queries `GET /models` (degrades with a clear message if the server does not
implement it), and shows the host, model, and key source.

## 4. `pse context` in depth

### 4.1. What it does and what it guarantees

`pse context` reads a project directory without modifying it. It does not
execute project code, does not call AI providers, does not access the network,
and does not load the provider/data `PSE_*` configuration or `pse.toml`; for
the output language it only reads `PSE_LANGUAGE` and the persisted language
under `--data-dir` (or `PSE_DATA_DIR`). The only file it can create or overwrite
is the one specified with `--output`. The standalone command also does not
create packages; packaging a scan for the orchestrator is an explicit TUI
action in the Project Knowledge context package screen.

The Markdown output contains:

1. **Header:** project relative path, ISO 8601 UTC date (unless `--no-date`),
   number of included and omitted files, omitted directories, truncated files,
   files with masked secrets, applied limits, patterns, `.gitignore` status, and
   whether tree and contents are included.
2. **Directory tree** of the included files (omitted with `--no-tree`).
3. **Omitted files** with their reason: `secret`, `excluded`, `binary`,
   `too large`, `symlink (not followed)`, `limit reached`, unsafe names,
   read errors, etc.
4. **Masked secrets:** paths of the files where values were replaced with
   `***`, never the original value.
5. **Contents:** one code block per file with its relative path, the language
   inferred from the extension or name, and longer fences if the content
   contains a triple backtick. Empty files are included as well.

### 4.2. All options and actual default values

| Option | Default value | What it is for |
|---|---|---|
| `PATH` (positional) | `.` (current directory) | Project directory to be read. Accepts relative and absolute paths, with spaces and Unicode. |
| `-o FILE`, `--output FILE` | `stdout` | Saves the Markdown to `FILE` in UTF-8 with LF line endings. Without this option it is printed to the screen. |
| `--force` | Off | Allows overwriting the file specified by `--output`. Without `--force`, an existing file produces an error and exit code 6. |
| `--no-date` | Off | Omits the header date line to produce byte-for-byte reproducible output. |
| `--tree-only` | Off | Shows the header, tree, skipped files and masked secrets, but not the contents. |
| `--no-tree` | Off | Omits the directory tree section and keeps the contents. Cannot be combined with `--tree-only`. |
| `--max-files N` | `100` | Maximum number of files included. When exceeded, lower-priority files are skipped with reason `limit reached (max files: N)`. |
| `--max-bytes N` | `2000000` | Total budget of content bytes read. If a file does not fit entirely, it is included truncated; subsequent files are skipped due to budget. |
| `--max-file-bytes N` | `200000` | Maximum size per file. Larger files are skipped as `too large` without being loaded into memory. |
| `--max-depth N` | `6` | Maximum directory depth explored (root = 0; minimum 1). Deeper directories are skipped due to depth limit. |
| `--include PATTERN` | No filter | Includes only files matching the pattern; repeatable. Accepts `fnmatch` wildcards (`*`, `?`, `[sequence]`). |
| `--exclude PATTERN` | No filter | Excludes files or directories matching the pattern; repeatable. |

Notes on limits and filters:

- All numeric limits must be positive integers; a value such as `0` or
  text produces an argument error and code `2`.
- Patterns are matched against the relative path in POSIX format and against the name
  when the pattern contains no `/`; `\` separators are normalized to `/` and
  patterns are case-sensitive.
- `--tree-only` and `--no-tree` are mutually exclusive.
- The default value of `PATH` is checked at runtime when omitted and uses
  the current directory.

### 4.3. What it excludes and masks by default

`pse context` applies conservative exclusions even if you use `--include`:

- **Default directories:** `.git`, `.hg`, `.svn`, `node_modules`, `.venv*`,
  `venv`, `__pycache__`, `dist`, `build`, `target`, `coverage`, `htmlcov`,
  `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.nox`, `.cache`,
  `.next`, `.nuxt`, `.eggs`, `.gradle`, `.terraform`, `bin`, `obj` and
  `*.egg-info`. They are reported as `excluded (default pattern)`.
- **Default files:** `.coverage`, `Thumbs.db`, `.DS_Store`,
  `coverage.xml` and extensions `.log`, `.pyc`, `.pyo`, `.pyd`, `.tmp`, `.swp`,
  `.swo`, `.sqlite`, `.sqlite3`, `.sqlite3-wal`, `.sqlite3-shm` and `.db`.
- **Sensitive files and directories:** `.env`, `.env.*` and
  `.envrc` are never included (including `.env.example` due to the `.env*` rule),
  `.ssh`, `.aws` and `.gnupg` directories, `.netrc`, `_netrc`, `.npmrc`, `.pypirc`,
  `.git-credentials`, `.htpasswd`, `credentials`, `credentials.*`,
  `secrets.json`/`.yaml`/`.yml`/`.toml`, `id_rsa*`, `id_dsa*`, `id_ecdsa*`,
  `id_ed25519*`, `id_xmss*` and extensions `.pem`, `.key`, `.p12`, `.pfx`,
  `.jks`, `.keystore`, `.kdbx`, `.ppk` and `.gpg`. There is no option to
  include these files; not even `--include` forces them. They are reported as
  `secret (sensitive filename)` or `secret (sensitive directory)`.
- **Secrets inside text:** patterns such as `sk-...`,
  `AKIA...`, `Bearer ...`, assignments to `api_key`, `secret`, `token`,
  `password`/`passwd` and complete PEM private key blocks are replaced with `***`.
  The file appears as `(secrets masked)` and its path is listed in the
  `Masked secrets` section; the original value is not shown.
- **Root `.gitignore`:** only a safe subset is interpreted
  (comments, patterns with `*`/`?`, leading `/`, trailing `/` for directories and
  relative patterns with `/`). If it contains `!`, `**`, `[...]` classes, `\` escapes,
  more than 64 KiB, non-UTF-8 encoding, NUL, or is a symlink/directory, it is
  marked `not interpreted (...)` and not simulated. Nested `.gitignore` files are not
  read; use `--exclude` for additional cases.
- **Other skip reasons:** a file with null bytes or more than 30% control
  bytes in the first 8 KiB is skipped as `binary`; invalid UTF-8
  is decoded by substituting `\ufffd` instead of failing; symlinks and
  junctions are not followed and are reported as `symlink (not followed)`; reserved Windows names,
  traversal, control characters or overly long paths are
  skipped with a reason; an unreadable entry is skipped and the rest continues.

The exhaustive list and exact behavior are in
[`docs/CLI.md`](CLI.md#default-exclusions-and-gitignore) and
[`docs/CLI.md`](CLI.md#secrets).

### 4.4. Order, priority and truncation when limits are hit

The tree and lists are sorted by path deterministically. **Contents** are sorted
by priority so that, if the budget is not enough for everything, the most useful
appears first:

1. `README*` at the root.
2. Main metadata at the root (`pyproject.toml`, `package.json`,
   `Cargo.toml`, `go.mod`, `Makefile`, `Dockerfile`, etc.).
3. Main documentation (`docs/**` and root `.md`/`.rst` files).
4. Entrypoints (`main`, `app`, `cli`, `__main__`, `index`, `server`, etc.).
5. Remaining files.

When `--max-files` is reached, lower-priority files are marked as
`limit reached (max files: N)`. When the `--max-bytes` budget is not enough
for a complete file, that file is included **truncated** with the note
`(truncated: X of Y bytes)` and subsequent files are skipped with
`limit reached (byte budget: N)`. A file larger than
`--max-file-bytes` is skipped as `too large (...)` without reading it in full.
Directories beyond `--max-depth` are reported as
`limit reached (max depth: N)`.

Real example of truncation and byte limit (`--max-bytes 100` on the example project
from section 4.5; the output is trimmed):

```bat
pse context --no-date --max-bytes 100 mi-proyecto
echo %ERRORLEVEL%
```

````text
# Project context

- **Project:** `mi-proyecto`
- **Files included:** 2
- **Files skipped:** 4
- **Files truncated:** 1
- **Limits:** max-files=100, max-bytes=100, max-file-bytes=200000, max-depth=6
...
## Directory tree

```text
mi-proyecto/
├── pyproject.toml
└── README.md
```

## Skipped files

- `.env` — secret (sensitive filename)
- `config.py` — limit reached (byte budget: 100)
- `docs/guia.md` — limit reached (byte budget: 100)
- `src/main.py` — limit reached (byte budget: 100)
...
### `pyproject.toml` (truncated: 32 of 53 bytes)

```toml
[project]
name = "proyecto-ejemp
```
0
````

### 4.5. Complete example on a small project

Suppose we have this example project structure in `C:\ruta\a\mi-proyecto`:

```text
mi-proyecto/
├── .env
├── config.py
├── docs/guia.md
├── pyproject.toml
├── README.md
└── src/main.py
```

The `.env` contains fake values that must not appear in the output;
`config.py` contains a fake key that must remain masked. From
`C:\ruta\a`, run:

```bat
pse context --no-date mi-proyecto
echo %ERRORLEVEL%
```

Actual complete output:

````text
# Project context

- **Project:** `mi-proyecto`
- **Files included:** 5
- **Files skipped:** 1
- **Directories skipped:** 0
- **Files truncated:** 0
- **Files with masked secrets:** 1
- **Limits:** max-files=100, max-bytes=2000000, max-file-bytes=200000, max-depth=6
- **Include:** (none)
- **Exclude:** (none)
- **.gitignore:** not present
- **Tree:** included
- **Contents:** included

## Directory tree

```text
mi-proyecto/
├── docs/
│   └── guia.md
├── src/
│   └── main.py
├── config.py
├── pyproject.toml
└── README.md
```

## Skipped files

- `.env` — secret (sensitive filename)

## Masked secrets

- `config.py`

## Contents

### `README.md`

```markdown
# Example project

Small application to test pse context.
```

### `pyproject.toml`

```toml
[project]
name = "proyecto-ejemplo"
version = "0.1.0"
```

### `docs/guia.md`

```markdown
# Quick guide

Run the program with python src/main.py.
```

### `src/main.py`

```python
def main() -> str:
    return "hello"
```

### `config.py` (secrets masked)

```python
***
***
```
0
````

Note that `.env` has not been included (it appears only under skipped with reason
`secret`), `config.py` is linked under `Masked secrets` and its
sensitive content has been replaced with `***`. The fake values from `.env`
and `config.py` do not appear in the output.

### 4.6. Concrete use cases

#### View only the tree

Useful for inspecting the structure without dumping contents:

```bat
pse context --no-date --tree-only mi-proyecto
echo %ERRORLEVEL%
```

Actual trimmed output (header and tree; also shows skipped and masked secrets):

````text
# Project context

- **Project:** `mi-proyecto`
- **Files included:** 5
- **Files skipped:** 1
- **Contents:** skipped (--tree-only)
...
## Directory tree

```text
mi-proyecto/
├── docs/
│   └── guia.md
├── src/
│   └── main.py
├── config.py
├── pyproject.toml
└── README.md
```

- `.env` — secret (sensitive filename)
...
0
````

If you want the tree but also the contents, use `--no-tree` to omit the tree.
For example, to view only the README:

```bat
pse context --no-date --no-tree --include "README.md" mi-proyecto
echo %ERRORLEVEL%
```

#### Save to a file

```bat
pse context --no-date -o C:\ruta\a\contexto.md C:\ruta\a\mi-proyecto
echo %ERRORLEVEL%
```

If the file did not exist, the command prints nothing to `stdout` and exits with
code `0`. The file is written in UTF-8 with LF line endings. To check the first
lines:

```powershell
Get-Content -TotalCount 12 -Encoding utf8 C:\ruta\a\contexto.md
```

```text
# Project context

- **Project:** `mi-proyecto`
- **Files included:** 5
- **Files skipped:** 1
...
```

If `C:\ruta\a\contexto.md` already exists, PSE does not overwrite it and returns the error
`The output file already exists. Use --force to overwrite it.` with code
`6`. To overwrite explicitly:

```bat
pse context --no-date --output C:\ruta\a\contexto.md --force C:\ruta\a\mi-proyecto
echo %ERRORLEVEL%
```

`-o` and `--output` are equivalent.
#### Limit size, number of files, or depth

```bat
pse context --no-date --max-files 4 --max-bytes 100000 --max-file-bytes 50000 --max-depth 2 mi-proyecto
echo %ERRORLEVEL%
```

In a real run on the sample project with `--max-files 4`, `config.py` was
omitted with `limit reached (maximum files: 4)`; check the `Limits:` header for
the values applied and always review the omitted section to know what was left
out. If you need a large file to appear in full, increase `--max-file-bytes`
or `--max-bytes`; if it exceeds `--max-file-bytes`, it is omitted as `too large`
instead of being truncated.

#### Include or exclude folders and files

The `--include` and `--exclude` filters can be repeated. For example, to
include only Python files and exclude tests:

```bat
pse context --no-date --include "*.py" --exclude "tests/*" mi-proyecto
echo %ERRORLEVEL%
```

Real output, trimmed:

````text
# Project context

- **Project:** `mi-proyecto`
- **Included files:** 2
- **Omitted files:** 4
- **Limits:** max-files=100, max-bytes=2000000, max-file-bytes=200000, max-depth=6
- **Include:** `*.py`
- **Exclude:** `tests/*`
...
## Directory tree

```text
mi-proyecto/
├── src/
│   └── main.py
└── config.py
```

## Omitted files

- `.env` — secret (sensitive filename)
- `docs/guia.md` — excluded (does not match --include)
- `pyproject.toml` — excluded (does not match --include)
- `README.md` — excluded (does not match --include)
...
0
````

Patterns are evaluated against the relative path and the filename; `tests/*`
excludes files under `tests/` and `*.py` includes the project's `.py` files.
Remember that filters can never include secret files excluded by name.

#### Reproducible output with `--no-date`

Without `--no-date`, the header includes a line with the current UTC date, for
example `- **Date:** 2026-12-16T12:00:00Z`. With `--no-date` that line
disappears and, if the project does not change, two runs produce exactly the
same Markdown:

```bat
pse context --no-date -o contexto-a.md mi-proyecto
pse context --no-date -o contexto-b.md mi-proyecto
fc /b contexto-a.md contexto-b.md
```

Comparing both files with `fc /b` shows no differences; this is useful for
tests, reviews, and for verifying that a change in the project really modifies
the context.

#### Use the generated file as conversation context

1. Generate the file outside the project or in an ignored folder, for example
   `C:\ruta\a\contexto.md`:
   ```bat
   pse context --no-date -o C:\ruta\a\contexto.md C:\ruta\a\mi-proyecto
   ```
2. Open `contexto.md` and review the header, the `Omitted files` section, and
   the `Masked secrets` section to know what was included, what was omitted,
   and what was masked.
3. Attach the file or paste its content into the conversation with a specific
   request; for example: "I'm attaching `contexto.md` for my project generated
   with `pse context`; it is in Markdown and known secrets are masked. Help me
   review the structure and propose improvements without inventing files that
   do not appear in the context."
4. If you modify the project, regenerate the context with `--force`:
   ```bat
   pse context --no-date --force -o C:\ruta\a\contexto.md C:\ruta\a\mi-proyecto
   ```
5. Do not publish the generated file if it contains internal data: PSE masks
   known secrets and excludes sensitive files, but the rest of the project
   content is still your information. Store `contexto.md` with restrictive
   permissions and do not add it to the repository unless you have reviewed
   its content. PSE does not upload or send anything to any service when
   generating the context: how to share it is up to you.

### 4.7. Exit codes for `pse context`

| Code | Meaning |
|---|---|
| `0` | Context generated successfully (or `--help`/`--version`). |
| `2` | Invalid arguments or incompatible options (for example `--max-files 0`). |
| `3` | The specified path does not exist. |
| `4` | The specified path exists but is not a directory. |
| `5` | Insufficient permissions to read the project or write the output. |
| `6` | The `--output` file already exists and `--force` was not passed. |
| `7` | Another I/O error while writing the output (for example, missing parent directory). |

Errors are shown on `stderr` with a clear message and no Python traceback.
Detailed codes for the remaining commands are in
[`docs/CLI.md`](CLI.md#exit-codes-for-doctor-backup-and-restore).

## 5. Configuration

### 5.1. `PSE_*` variables

PSE is configured with `PSE_*` environment variables, a local `.env` file, or
`pse.toml`. The complete list is in [`docs/CONFIGURATION.md`](CONFIGURATION.md).
Practical variables:

| Variable | Default value | Use |
|---|---|---|
| `PSE_DATA_DIR` | user directory | Root of local data (SQLite, artifacts, logs, and backups). On Windows, the default value is `%LOCALAPPDATA%\Operia\pse`. |
| `PSE_AI_PROVIDER` | `fake` | `fake` (offline, deterministic), `reflection`, or `openai_compatible` (any service compatible with OpenAI Chat Completions). |
| `PSE_AI_BASE_URL` | `https://api.reflection.ai/openai/v1` | Validated provider base URL (required with `openai_compatible`). |
| `PSE_AI_API_KEY` | empty | Provider credential; never shown or logged. `pse provider set` is preferred over `.env`/`setx`. |
| `PSE_AI_MODEL` | `Beam-1.0-501B-A23B` | Requested model when using a real provider (required with `openai_compatible`). |
| `PSE_LOG_LEVEL` | `INFO` | Log level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). An invalid value prevents startup with a configuration error. |
| `PSE_BACKUP_BEFORE_MIGRATION` | `true` | Creates a copy before migrating an existing database. |
| `PSE_BACKUP_KEEP` | `5` | Number of backups kept by rotation (1–100). |
| `PSE_CONFIG_FILE` | `./pse.toml` if it exists | Path to a specific configuration TOML. |

### 5.2. `set` vs. `setx` in CMD and PowerShell equivalents

In **CMD**, `set` changes the variable only in the current window; `setx` saves
it for new terminals but does **not** modify the current window:

```bat
set PSE_DATA_DIR=C:\ruta\a\datos
setx PSE_DATA_DIR "C:\ruta\a\datos"
```

In **PowerShell**:

```powershell
# Only for this PowerShell window
$env:PSE_DATA_DIR = 'C:\ruta\a\datos'

# Persistent for the user; affects new terminals
[Environment]::SetEnvironmentVariable('PSE_DATA_DIR', 'C:\ruta\a\datos', 'User')
```

After a persistent change (`setx` or `SetEnvironmentVariable`), close and open
a new terminal. Avoid storing secrets such as `PSE_AI_API_KEY` with `setx` or
in a versioned `pse.toml`; for secrets, use session variables, an unversioned
local `.env`, or preferably the secure store with `pse provider set` (the key
is still never written to files).

### 5.3. Verified precedence

The order of precedence, from highest to lowest, is:

1. Explicit option/CLI (`--data-dir` for the commands that accept it).
2. Process environment variable (`PSE_*`).
3. `.env` file in the current directory.
4. TOML file (`PSE_CONFIG_FILE` or `./pse.toml` if it exists).
5. Non-secret provider profile (`<data_dir>/provider.json`, written by `pse provider set`; it never contains the key).
6. Default values.

This was verified by running `pse doctor` in temporary directories with `.env`,
`pse.toml`, and a process variable set at the same time: with `PSE_DATA_DIR`
in the process, `datos_proceso` was used; without that variable but with
`.env`, `datos_env` was used; with only `pse.toml`, `datos_toml` was used; with
`--data-dir`, `datos_cli` was used; and in an empty directory the default value
`%LOCALAPPDATA%\Operia\pse` was used. `pse context` does not load provider/data configuration (only
`PSE_LANGUAGE` and the persisted language for output); it does not read any of these
settings.

### 5.4. Test with the `fake` provider without a network

The default provider is `fake`: it needs no key, makes no network requests,
and produces deterministic results. You can set it explicitly in a terminal
and verify that the diagnostic recognizes it:

```bat
set PSE_AI_PROVIDER=fake
pse --data-dir C:\ruta\a\datos doctor --verify-provider
echo %ERRORLEVEL%
```

The actual verification line is:

```text
Provider verification: [INFO] fake provider: no remote service to verify
0
```

To use Reflection Beam or an `openai_compatible` provider in a real environment,
you must configure the provider, the base URL, and the model (for example with
`pse provider set`) and a credential: `PSE_AI_API_KEY` in the environment or
the key stored in the secure store. Live verification is not run automatically,
and the configuration file must not contain the key in plain text. Details are
in [`docs/PROVIDERS.md`](PROVIDERS.md),
[`docs/REFLECTION_BEAM.md`](REFLECTION_BEAM.md), and
[`docs/CONFIGURATION.md`](CONFIGURATION.md).

## 6. Data and backups

### 6.1. Data directory structure

By default, on Windows PSE uses `%LOCALAPPDATA%\Operia\pse` as its data
directory. You can change it with `PSE_DATA_DIR` or `--data-dir` (in the
commands that accept it; `pse context` does not use this directory). Typical
content after the first startup and a backup is:

```text
<data-directory>\
├── pse.sqlite3
├── pse.sqlite3-wal        (may appear while the database is open)
├── artifacts\
│   └── .pse\
│       ├── history\
│       ├── orphans\
│       ├── pending\
│       └── tmp\
├── logs\
│   └── pse.log
└── backups\
    ├── pse-<date>-manual.zip
    ├── pse-<date>-manual.sqlite3
    └── pse-<date>-pre-restore.zip
```

- **Artifacts** are normal, editable files in `artifacts\`; inside `.pse\` are
  the immutable internal snapshots and the journals that PSE reconciles on
  startup. Do not edit `.pse\` by hand.
- **Logs** are rotated in `logs\pse.log` (1 MB × 5 copies). The logs console is
  opt-in (`PSE_LOG_CONSOLE`).
- **Backups** are stored in `backups\` and rotated according to
  `PSE_BACKUP_KEEP` (5 by default).

### 6.2. Full and partial backups

- `pse backup` creates a **full ZIP** with the online SQLite snapshot, current
  files and artifact snapshots, and a manifest with format version, date,
  sizes, SHA-256, and recorded hashes. It verifies the ZIP before publishing it
  and applies rotation. The command returns the name of the created file and
  exit code `0`.
- `pse backup --db-only` creates a **partial** `.sqlite3` backup of the database only
  data; the message starts with `PARTIAL Copy` and reminds you that it does not
  include artifacts. Use it only when you know you do not need the artifacts.

### 6.3. Restoration

1. Stop the TUI and any process using the data directory.
2. Run `pse --data-dir <directorio> restore <ruta-al-respaldo> --yes` (or without
   `--yes` and type `RESTAURAR` when prompted). PSE validates format,
   manifest, paths, limits, hashes, SQLite integrity, and consistency between
   the database and artifacts before touching anything.
3. If the backup is a full ZIP, the database and artifacts are restored; a full
   `pre-restore` previous copy is kept. If it is a legacy `.sqlite3` or
   `--db-only`, only the database is restored and warnings state that artifacts
   are not restored; afterwards you should run `pse doctor`.
4. If the restored schema is older, it is migrated with its own previous copy
   and the store is reconciled. Then start with `pse doctor` and afterwards `pse`.

Actual output of a restoration from a partial backup (warnings go to
`stderr` and are also shown on the console):

```text
WARNING: The backup only contains the database: current artifacts have not been restored. Run pse doctor to check integrity against files.
Restored data: C:\ruta\a\datos\pse.sqlite3
Old database-only backup: artifacts have not been restored.
Previous backup copy kept: C:\ruta\a\datos\backups\pse-20261216T165905923518Z-pre-restore.zip
0
```

### 6.4. Backup privacy

> **Important:** full backups contain the database and the entire content of
> the artifacts, including possible secrets from imported skills, and
> **they are not encrypted**. Store them with restrictive permissions (PSE applies
> 0700/0600 on POSIX systems; on Windows it inherits the user profile ACLs) and
> outside shared locations. Do not upload them to public services without
> reviewing them, and protect the data directory as you would your credentials.

## 7. Troubleshooting

The following messages were reproduced with the installed binary and are shown
as they appear on the console. In CMD, get the code with
`echo %ERRORLEVEL%` on the line after the command.

| Symptom | Cause and check |
|---|---|
| `'pse' is not recognized as an internal or external command, operable program or batch file` | The tool is not installed or its binaries directory is not on `PATH`. Run `uv tool list`, `uv tool update-shell`, open a new terminal, and check with `where pse` (CMD) or `where.exe pse` (PowerShell). If you use `python -m pse`, that Python must have PSE installed; the isolated `uv tool install` does not install it into the global Python. |
| `pse context` with a nonexistent path | Output: `Error: The specified path does not exist.` Code `3`. Check the path and the quotes if it contains spaces. |
| `pse context` with a file instead of a directory | Output: `Error: The specified path is not a directory.` Code `4`. Pass the project folder, not a standalone file. |
| `pse context -o contexto.md` when the file already exists | Output: `Error: The output file already exists. Use --force to overwrite it.` Code `6`. Choose another name or add `--force`. |
| `pse context -o carpeta-inexistente\contexto.md` | Output: `Error: Could not write the output file.` Code `7`. Create the parent directory or choose an existing path. |
| `pse context --max-files 0 proyecto` | Argument error: `pse context: error: argument --max-files: must be a positive integer` (and the `pse context` usage). Code `2`. Numeric limits must be positive integers. |
| `pse backup` without an initialized database | Output: `Could not create the backup: Could not access PSE local data.` Code `1`. Check the `--data-dir` or open the TUI once to create the database. |
| `PSE_LOG_LEVEL=INVALIDO pse doctor` | Output: `Configuration error: Invalid PSE configuration: : Value error, log_level must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL`. Code `2`. Use one of the valid levels. |
| `pse doctor --repair` without typing `REPARAR` | Output: `Repair cancelled.` (to `stderr`) and code `2`. Run it again and type `REPARAR` exactly when prompted. |
| Garbled accents or tree in an old console | Use `chcp 65001` in CMD, set `[Console]::OutputEncoding` in PowerShell, or save with `pse context --output archivo.md` and open the file as UTF-8. In PowerShell: `[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()`. |
| `.gitignore` appears as `not interpreted` | It contains syntax outside the safe subset (negations, `**`, character classes, or escapes) or is not a valid UTF-8 file. Use `--exclude` or simplify `.gitignore`; details are in `docs/CLI.md`. |
| `.env.example` does not appear in the context | It is excluded by the `.env*` secret rule and there is no option to include it. Keep templates under another name if you need to document them. |
| Files missing due to a limit or size | Check the `Omitted files` section and adjust `--max-files`, `--max-bytes`, `--max-file-bytes`, or `--max-depth`. Files larger than `--max-file-bytes` are omitted as `too large`. |
| The provider or configuration fails | `pse context` uses no provider and does not load `PSE_*` configuration (only language selection): if it fails, the problem is not the AI configuration. For the TUI use `pse doctor`, `pse provider show`, and see [`docs/PROVIDERS.md`](PROVIDERS.md). |
| `pse provider set` does not save the key | The system backend is unavailable or insecure (`keyrings.alt`, null, or no graphical session). Check the message; use `PSE_AI_API_KEY` in the environment as an alternative without saving the key to files. |
| `pse provider show` does not show the key | This is deliberate: it only shows the source and the backend. The key is never printed. |
| The TUI does not start or the database fails | Run `pse doctor`; check `logs\pse.log` and restore a backup with `pse restore` if integrity fails. |

## 8. Known limitations

- **`pse context` is not a substitute for an AI assistant:** it only reads and
  packages project text; it does not summarize, does not call providers, does not
  access the network, and does not load `.env`, `pse.toml` or provider
  configuration (only `PSE_LANGUAGE`/persisted language for output).
- **`.gitignore`:** only the safe subset of the root `.gitignore` described in
  section 4.3 is interpreted; it does not support `!` negations, `**`, character
  classes, escapes, or nested `.gitignore` files. If the file does not meet the
  subset, it is marked `not interpreted` and its contents are not simulated. Use
  `--exclude`.
- **Links and paths:** it does not follow symlinks or junctions (even inside the
  root); it skips them as `symlink (not followed)`. It rejects reserved Windows
  names, traversal, control characters, and overly long paths, and stops on
  loops. An unreadable entry is skipped and reported without aborting the rest.
- **Content and size:** it does not include secrets by name and there is no
  option to force them; secrets detected in text are masked with `***`. Binaries
  (NUL or more than 30% control characters in the 8 KiB sample) are omitted;
  files larger than `--max-file-bytes` are omitted without loading them in full.
  When `--max-bytes` is exhausted, the file that does not fit is truncated and
  marked; the rest are omitted due to the limit. Invalid UTF-8 is decoded with
  `\ufffd` substitution. There is no JSON/XML output or output compression.
- **Format and platform:** `stdout` is reconfigured to UTF-8 when possible and
  `--output` writes UTF-8 with LF; an old console may need `chcp 65001` or saving
  to a file. On Windows, permission behavior inherits profile ACLs; no code from
  the read project is executed.
- **Installation and distribution:** PSE is installed from the repository with
  `uv tool install`, or from a locally built wheel/sdist. `uv tool update-shell`
  affects `PATH` for new terminals; if you do not want to modify your persistent
  configuration, add the directory from `uv tool dir --bin` only to the session
  or run `pse.exe` with its full path. `python -m pse` depends on the active
  Python and is not an alternative if that interpreter does not have PSE
  installed.
- **TUI:** it is interactive and intended for a terminal with color and a
  comfortable size (100×30 recommended); specific shortcuts are on the screen and
  in [`docs/USER_GUIDE.md`](USER_GUIDE.md).
- **Backups:** full ZIPs are not encrypted and may contain secrets from imported
  artifacts; protect them with restrictive permissions. Backup encryption and
  other features from future phases are not implemented in this version.
- **Generic provider:** `openai_compatible` only uses Chat Completions without
  streaming and optional `GET /models` for verification; it does not implement
  Responses, SSE streaming, tool calling, or extensions. With `http` on
  loopback/private network, a warning is shown explicitly; TLS is always verified
  and redirects are not followed. On systems without a usable secure store, the
  key must go in `PSE_AI_API_KEY`; it is never stored in plaintext.
- **Version:** this guide corresponds to PSE **0.12.0** (no release tag is
  created for this version); it is not a PyPI publishing guide.

## Related documentation

- [`docs/CLI.md`](CLI.md): complete technical reference, literal help for all
  commands, exhaustive lists of exclusions and exit codes.
- [`docs/PROVIDERS.md`](PROVIDERS.md): providers, `openai_compatible`,
  URL validation, `pse provider` commands, credential store, and
  verification.
- [`docs/USER_GUIDE.md`](USER_GUIDE.md): walkthrough of TUI flows and
  shortcuts per screen.
- [`docs/CONFIGURATION.md`](CONFIGURATION.md): all `PSE_*` variables,
  `.env`, `pse.toml`, and precedence.
- [`docs/REFLECTION_BEAM.md`](REFLECTION_BEAM.md): Reflection Beam provider and
  verification.
- [`docs/RELEASE.md`](RELEASE.md): building, verification, and release.
- [`docs/CHANGELOG.md`](CHANGELOG.md): changes per version.
- [`docs/QUALITY_GATES.md`](QUALITY_GATES.md): quality gates and validation.


## Language selection

PSE is in English by default and offers a complete Spanish interface and output.
The active language can be chosen in any of these ways (highest precedence first):

```powershell
pse --language es
$env:PSE_LANGUAGE = "es"
pse --data-dir C:\ruta\datos language set es
pse --data-dir C:\ruta\datos language show
pse language show
pse language set es
```

`pse language set {en,es}` saves the choice in the non-secret provider profile
(`<data_dir>/provider.json`) and preserves the other provider settings. Invalid
values exit with code 2 without changing persisted state. `pse context` is
deterministic in both languages and follows `--language`, `PSE_LANGUAGE` or the
persisted language; existing stored specifications, prompts, skills and knowledge
are never rewritten when the language changes.
