# PSE 0.9.0 - Release Notes

**English** | [Español](es/RELEASE_NOTES_0.9.0.md)


**Status:** version 0.9.0 was prepared and tagged after CI passed. It is not
published on PyPI. This document summarizes behavior verified in the repository.

## What PSE Is

**Prompt & Skill Engineer (PSE)** is a local terminal application (TUI) for
turning incomplete ideas into prompts, skills and skill suites, and for keeping
persistent knowledge per project. State lives in SQLite and artifacts are
ordinary, readable and portable files. It is not a web service and does not
need an external agent to start; with the `fake` provider it works without a
network.

- **Version:** 0.9.0
- **SQLite schema:** 8
- **Language:** Python 3.11-3.14
- **Interface:** Textual 8.2.8 (`>=8.2.8,<9.0`)
- **License:** MIT

## What's New in 0.9.0

### `pse context`: read-only project context

New command to open a terminal in any project directory and generate Markdown
context in UTF-8, intended for pasting into a chat or saving to a file:

```powershell
pse context
pse context "C:\ruta\proyecto" -o "C:\ruta\contexto.md"
pse context --force -o contexto.md --max-files 40 --max-depth 5
pse context --include "*.py" --exclude "tests/*" --tree-only --no-date
```

It includes:

- Header with the project's relative path, UTC date (omissible with
  `--no-date`), counts of included/omitted/truncated/masked items and applied
  limits.
- Directory tree of the included files.
- List of omitted files and directories with their reason (`binario`,
  `demasiado grande`, `excluido`, `secreto`, `límite alcanzado`, `symlink`,
  read errors or unsafe names).
- Masked secrets section (paths only, never values) and contents in code blocks
  with relative path, language by extension and longer fences if the content
  contains a triple backtick.
- Deterministic order and priority for README, project metadata, main
  documentation and entrypoints when the budget is limited.
- Configurable limits: `--max-files` (100), `--max-bytes` (2.000.000),
  `--max-file-bytes` (200.000) and `--max-depth` (6); repeatable
  `--include`/`--exclude`, `--output`/`-o`, `--force`, `--tree-only`,
  `--no-tree` and `--no-date`.
- Explicit truncation when the byte budget runs out and clear omission of the
  rest due to the limit being reached.

### `pse context` Security

- **Read-only:** writes nothing to the project; the only file it can create or
  overwrite is `--output`.
- **No execution:** does not use `eval`, `exec`, `subprocess` or import project
  modules; the content is inert text.
- **No network or provider:** does not load `PSE_*`/`pse.toml`, does not build
  AI providers and does not open network connections.
- **Secrets:** always excludes `.env*`, `.envrc`, private keys, `*.pem`,
  `*.key`, `id_rsa*`, known credentials and sensitive directories; there is no
  option to include them. In text it masks detected secrets with `***`
  (including complete PEM blocks) using the existing redaction utility.
- **Default exclusions:** `.git`, `node_modules`, `.venv*`, caches, `dist`,
  `build`, logs and binaries; the root `.gitignore` is interpreted only if it
  uses the documented safe subset, and otherwise it is marked as
  `no interpretado`.
- **Paths and links:** does not follow symlinks or junctions; rejects
  traversal, Windows reserved names, forbidden characters and long paths; stops
  on loops and continues reporting if something cannot be read.
- **Binaries and large files:** detects binaries by null/control bytes and
  omits them; files larger than the per-file limit are not read; reading is
  bounded and invalid UTF-8 is replaced without failing.
- **Exit codes:** 0 success; 2 arguments; 3 nonexistent path; 4 not a
  directory; 5 permissions; 6 output already exists without `--force`; 7 other
  I/O error, always without a Python traceback.

### CLI Documentation

New [`docs/CLI.md`](CLI.md) in Spanish with the real help from `pse --help` and
each subcommand, global installation with `uv tool install` from the wheel,
`uv tool update-shell`, check with `where pse`/`where.exe pse`, update,
uninstall, `--editable`, use from CMD and PowerShell, `--data-dir`, `PSE_*`
variables (`set` vs. `setx`), `doctor`/`backup`/`restore` with exit codes,
examples of `pse context` and troubleshooting.

## Other Improvements

- `resolve_inside_root` is shared between `ArtifactPathResolver` and the
  `pse context` scanner.
- `redact_knowledge` masks the complete PEM private key block.
- CI runs a smoke test of `pse context` installed from another directory in the
  `clean-install` job.

## Installation

While there is no authorized publication on an index, installation is done from
locally built artifacts:

```powershell
uv build
uv tool install .\dist\prompt_skill_engineer-0.9.0-py3-none-any.whl
uv tool update-shell
where.exe pse
pse --version
pse context --help
```

The sdist (`dist\prompt_skill_engineer-0.9.0.tar.gz`) is installed the same way.
The complete guide (CMD/PowerShell, `--editable`, update and uninstall) is in
[`CLI.md`](CLI.md).

## Validation

- Local matrix on Python 3.11.18, 3.12.16, 3.13.18 and 3.14.10: **608 tests
  passed** on each version, 0 failures, 0 skipped; overall coverage **96.30 %**
  (`pse/application/context.py` and `pse/interface/cli_context.py` at 100 %).
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check` and
  `actionlint` green; wheel and sdist built, ephemeral `twine check` passed and
  clean installation of both on all four versions with a `pse context` smoke
  test from another directory.
- CI green on `main` and on tag `v0.9.0`, with no flakiness.

## Known Pending Items

- Publication on PyPI: pending.
- Live verification of Reflection Beam: no key in the environment.
- macOS is not verified in CI; Windows is tested locally.
- `pse context`: JSON/XML output and full/nested `.gitignore` remain as future
  improvements; the current safe subset is documented in `CLI.md`.
