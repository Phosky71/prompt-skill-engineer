# User guide

**English** | [Español](es/USER_GUIDE.md)


This guide walks through PSE flows as they appear in the TUI. The snippets are
text transcripts of real screens, not image captures.

Conventions: `↑/↓` navigates, `Enter` opens, `Esc` goes back and `Q` exits.
Each screen shows its shortcuts in the bottom bar.

## Startup

```text
┌ Prompt & Skill Engineer ─────────────────────────────────────────────┐
│ Starting configuration, logging and database.                        │
└──────────────────────────────────────────────────────────────────────┘
```

When finished, the main menu appears with seven sections:

```text
Prompt Engineering · available
Skill Creation · available
Skill Optimization · available
Skill Suite Management · available
Project Knowledge · available
History & Versions · available
Settings · available
```

If startup fails, an error screen opens with a clear message and the log path.
`Esc` goes back when it is safe.

## Prompt Engineering

### Interview

1. `Enter` on **Prompt Engineering**.
2. `N` creates an interview; type the project name and the initial idea.
3. `Ctrl+S` submits the turn. The interview asks questions and records answers,
   contradictions and confirmed/inferred/pending items.
4. `Ctrl+G` confirms all inferences; `Ctrl+R` rejects them.
5. `F2` versions the specification; `F3` closes with pending items; `F5` opens
   the prompt workspace.

```text
Project: Proposal review
Initial idea: I want a prompt to review technical proposals.
Question: What output format should the review have?
```

Sufficiency is deterministic: the model may suggest, but code decides. Inferred
items never become facts without confirmation.

### Prompt workspace

| Key | Action |
|---|---|
| `G` | Generate the prompt |
| `V` | Deterministic + AI review |
| `O` | Create proposals from findings |
| `A` / `D` | Accept / reject the selected proposal |
| `Ctrl+A` / `Ctrl+D` | Accept / reject all |
| `Ctrl+S` | Apply accepted proposals |
| `E` | Export (empty = `exports/`) |
| `M` | Adopt a manual edit as a new version |
| `H` | History |
| `Ctrl+X` | Cancel the current activity |

Generation validates JSON, repairs at most the configured number of times and
traces each section to the specification. The linter detects placeholders,
sentences, secrets and destructive commands. Obsolete or overlapping proposals
are rejected on apply.

## Skill Creation

1. `Enter` on **Skill Creation**.
2. `N` starts the skill interview (own dimensions: purpose, activation, inputs,
   outputs, constraints, resources, verification and security).
3. `F5` generates the skill and opens the workspace.
4. `V` reviews, `O` creates proposals, `A/D` decides, `Ctrl+S` applies.
5. `E` exports `SKILL.md` and resources; `Ctrl+E` confirms overwrite.

```text
Skill: proposal-review
Description: Reviews technical proposals with a checklist.
Files: SKILL.md, references/checklist.md
```

A skill's scripts are exported as inert text. PSE never executes them.

## Skill Optimization

1. `N` opens the importer; point to the directory of an existing skill.
2. `Ctrl+I` shows the preview (accepted and skipped files and reasons).
3. `Ctrl+S` imports a versioned copy.
4. `V` analyzes; `O` creates proposals; `A/D` decides; `Ctrl+S` applies.
5. `T` compares with the original; `E` exports the new version.

```text
Accepted: 3 file(s)
Skipped: 1 symlink (outside the directory)
```

Configurable limits: number of files, bytes per file, total bytes and depth.
Export to the original directory requires `Ctrl+O` and confirmation.

## Skill Suite Management

1. `N` creates a suite; `A` adds members (skill + version); `E` edits the
   definition as validated JSON (dependencies, contracts, interfaces,
   conventions).
2. `V` validates the set deterministically.
3. `I` analyzes the impact of a change; `C` prepares the change set with
   accepted proposals.
4. `Ctrl+S` applies the change set after confirming impact and regression.

```text
Suite: safe-delivery · v1 · 3 member(s)
Validation: READY
Members: 3, dependencies: 2, contracts: 1
```

Application is all-or-nothing: if one member fails, already applied changes are
compensated and the store is reconciled. Export creates OpenCode directories
and `pse-suite.json` outside the skills.

## Project Knowledge

### Create and edit

1. `Enter` on **Project Knowledge**; `N` creates a project.
2. Inside the workspace, `N` creates an entry (type, title, status, content).
3. `E` edits; `D` deletes logically (double press); `A` archives.
4. `H` shows history; editing or reverting creates a new version.

Available types: objective, requirement, constraint, architecture decision,
documentation, glossary and risk. Sensitive types are masked in the UI.

### Import documentation

`I` opens the importer. Accepted/skipped files and reasons (size, depth,
symlink, extension) are previewed. Nothing is written until confirmed.
Interrupted imports are recovered on startup.

### Search and analyze

`Ctrl+R` refreshes; the search field filters by text and type/status. `Ctrl+A`
runs deterministic analysis. `G` shows AI proposals, which require an approved
context package and write nothing without acceptance.

### Context package

`P` builds a package:

1. Choose task, purpose, allowed types and budget.
2. Review the full text and the omitted items.
3. Approve the exact hash of the package.
4. Confirm sending. The log (`S`) stores provider, model, hash, sizes and
   status, never the key or the content.

`O` changes the policy. With `never_send` active nothing is sent, not even a
previously approved package. `X` exports the project to Markdown.

## History & Versions

`H` from a workspace or `Enter` from the menu. `↑/↓` selects, `Enter` opens
versions, `D` shows the diff against the previous version, `N/P` pages and `Esc`
goes back. It is a read-only screen; reverting is done from the flow's workspace
and creates a new version.

## Settings

Shows the effective configuration with the key masked (`API key: ***`),
provider, model, paths, limits and SQLite schema. It does not allow editing
secrets from the TUI.

## CLI and `pse context`

PSE is installed as a global tool with `uv tool install` from the wheel or
sdist; full installation, upgrade, uninstall, `--editable`, `PSE_*` variables
and the actual help of each command are in [`CLI.md`](CLI.md).

In addition to the TUI, the CLI offers `doctor`, `backup`, `restore` and the
read-only `context` command:

```powershell
pse context
pse context "C:\path\project" -o "C:\path\context.md"
pse context --force -o context.md --max-files 40 --max-depth 5
pse context --include "*.py" --exclude "tests/*" --tree-only
```

`pse context` reads the project from any directory without modifying it,
executing it or using the network or an AI provider. It generates UTF-8 Markdown
with a header (relative path, date, counters and limits), directory tree, skipped
files with their reason, masked secrets and code blocks with language by
extension. `.env*` files, private keys and credentials are always excluded;
there is no option to include them. `--no-date` makes output deterministic for
comparisons, and `--tree-only`/`--no-tree` control the tree and contents. Exit
codes (0, 2, 3, 4, 5, 6 and 7), defaults (100 files, 2,000,000 total bytes,
200,000 bytes per file and depth 6), the safe `.gitignore` subset and
troubleshooting are documented in [`CLI.md`](CLI.md#pse-context).

## Backup and restore

```powershell
pse backup                 # full: database + artifacts + manifest (ZIP)
pse backup --db-only       # partial: database only (explicit warning)
pse restore <path>\pse-...zip
```

`backup` takes an online SQLite snapshot, includes current files and the version
snapshots referenced by that snapshot, writes a manifest with sizes, SHA-256 and
recorded hashes, validates the archive before publishing it and rotates
according to `PSE_BACKUP_KEEP`. If it detects that artifacts do not match the
database (concurrent write), it retries a bounded number of times and fails
without creating an incomplete backup.

`restore` validates format, manifest, path permissions, size limits, hashes,
SQLite integrity and database/artifact consistency **before** modifying
anything. It then creates a complete previous backup, replaces data with a
recovery journal (if interrupted, the next startup restores the previous
state), migrates old schemas with their previous copy and reconciles artifacts.
Stop PSE before restoring.

Old `.sqlite3` backups (or `--db-only`) contain only the database: PSE warns
that artifacts are not restored and recommends running `pse doctor`. A backup
with a schema newer than the application is rejected without touching anything.

> **Privacy:** full backups contain the complete content of artifacts,
> including possible secrets from imported skills, and are not encrypted. Store
> them with restrictive permissions (PSE uses 0700/0600 on POSIX) and outside
> shared locations.

## Diagnostics

```powershell
pse doctor
pse doctor --verify-provider
pse doctor --repair
pse backup --db-only
pse restore <path>\pse-...zip --yes
```

Common exit codes and those of each command are detailed in
[`CLI.md`](CLI.md#exit-codes-for-doctor-backup-and-restore).

`doctor` is read-only by default and also reports the last backup (date, whether
it is full or database-only and whether it is within rotation) and pending
interrupted restores. Repair asks you to type `REPAIR`. `--verify-provider`
only runs if there is a credential and makes three minimal requests; it is never
part of the test suite.
