# Prompt & Skill Engineer (PSE)

**English** | [Español](README.es.md)

[![CI](https://github.com/Phosky71/prompt-skill-engineer/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Phosky71/prompt-skill-engineer/actions/workflows/ci.yml)

Automatic CI runs outside GitHub; the GitHub Actions workflow is manual-only (`Actions → CI → Run workflow`).

**PSE is a local-first prompt orchestrator for the terminal**: a keyboard-driven
TUI that turns incomplete ideas into versioned prompts, portable skills, and
coordinated skill suites while keeping persistent project knowledge close to
the work. State lives in SQLite and artifacts are ordinary, editable files on
your machine. No web service, no required external agent, and no network access
to start.

It is aimed at developers, technical writers, and prompt or skill authors who
want reproducible, reviewable AI instruction assets without a hosted service.

- Version **0.12.0**, SQLite schema **9**, Python **3.11–3.14**, MIT license.
- English by default with complete selectable Spanish (`--language en|es`,
  `PSE_LANGUAGE`, and `pse language show|set`).
- Providers: offline `fake` (default), optional `reflection`, and
  `openai_compatible` for any OpenAI Chat Completions compatible server.
- Imported or stored content is treated as **data** and never executed.
- Project knowledge reaches a provider only through a previewed, hash-approved
  context package.

## What PSE does

### Prompt engineering and prompt orchestration

PSE runs an adaptive interview to build a living, traceable specification and
then generates a structured prompt from it. A deterministic linter and optional
model review surface findings and reviewable proposals; accepted changes are
applied atomically and versioned. Every prompt section traces back to
specification items, and every finding keeps its source (deterministic or
model).

### Skills, skill optimization, and skill suites

The same workflow extends beyond prompts:

1. **Skill Creation** builds a portable skill directory with `SKILL.md` and
   supporting resources, validates it, reviews it, and versions each change.
2. **Skill Optimization** imports an existing skill safely as a versioned copy,
   runs deterministic and optional AI analysis, proposes improvements with
   diffs, applies them atomically, and compares the result with the original.
3. **Skill Suite Management** composes skills with version-pinned members,
   dependencies, contracts, interfaces, and conventions; validates the suite as
   a whole; analyzes impact; and applies coordinated change sets with
   compensating rollback.

Exported skills use the directory layout supported by OpenCode-compatible
clients. Export is an existing feature and does not imply affiliation or
endorsement. Exported scripts are inert: PSE never executes them.

### Persistent project knowledge and context export

**Project Knowledge** stores objectives, requirements, constraints,
architecture decisions, documentation, glossary terms, and risks per project as
versioned Markdown entries with tags and relations. It supports import,
full-text search, freshness checks, analysis proposals, and a context package
with a hard character/token budget and an auditable send record. Secrets are
masked in the UI, logs, index, packages, and sent context.

For a faster read-only snapshot of a repository, `pse context` writes
deterministic Markdown with a directory tree, omitted-file reasons, masked
secrets, and file contents. Paste it into a chat, save it with `--output`, or
enter a local project folder in the **Project Knowledge** context package
screen (`P`): `B` scans it read-only with the same scanner and shows a
date-free, budgeted preview and hash; `A` approves that exact hash; `S` sends
it for analysis. Approved package IDs can then be attached to interviews,
prompt/skill generation and review, and skill optimization, where the package
text reaches the provider only as delimited untrusted data and every call is
recorded in the metadata-only send log.

### The seven sections of the terminal UI

| Section | Purpose |
|---|---|
| **Prompt Engineering** | Living specification interview, linting, review, proposals, versioning, export |
| **Skill Creation** | Skill interview, `SKILL.md` and resources, linting, review, proposals, export |
| **Skill Optimization** | Safe import of an existing skill, analysis, proposals, atomic application, comparison |
| **Skill Suite Management** | Suite composition, dependencies and contracts, impact analysis, coordinated changes |
| **Project Knowledge** | Versioned project knowledge, search, approved context packages, sends and export |
| **History & Versions** | Read-only artifact browsing, verified content, diffs, and history |
| **Settings** | Active configuration with masked credentials, paths, language, and schema status |

### Terminal UI, SQLite, and local-first design

PSE is a Textual terminal UI (TUI) backed by SQLite metadata and canonical files
under a local data directory. There is no server daemon, no account, and no
telemetry. Data, logs, and backups stay under `<data_dir>/`; `pse doctor`
reports database integrity, artifact hashes, backups, credentials status, and
local storage details without revealing secret values.

## Installation in one line

PSE is not published on PyPI. Install it from the Git repository, or build a
local wheel/sdist from a checkout and install that artifact as described in
[`docs/CLI.md`](docs/CLI.md).

```powershell
uv tool install "git+https://github.com/Phosky71/prompt-skill-engineer.git"
```

For development from a clone (Python 3.11–3.14 and [uv](https://docs.astral.sh/uv/)):

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe --help
```

On Linux or macOS use `.venv/bin/pse --help`. For wheel/sdist installation from a
local checkout, run `uv build` and install the artifact from `dist/` with
`uv tool install dist\prompt_skill_engineer-0.12.0-py3-none-any.whl`. Full CLI and
installation details are in [`docs/CLI.md`](docs/CLI.md) and
[`docs/USAGE_GUIDE.md`](docs/USAGE_GUIDE.md).

## Quick example

For the complete walkthrough, see [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).

Start the terminal UI:

```powershell
pse
```

Use the arrow keys to move through lists and press `Enter` to open a section. A
typical first session:

1. Open **Prompt Engineering**, create a new interview with `N`, describe the
   prompt you need, and answer the adaptive questions.
2. Confirm or reject inferred items, save the specification, and open the prompt
   workspace with `F5`.
3. Generate the prompt with `G`, review deterministic and AI findings with `V`,
   accept or reject proposals, and export the result.

Or use the CLI directly from any directory:

```powershell
pse --version
pse doctor
pse provider show
pse --language es
pse context --no-date --output context.md .
```

## Screenshots

Generic example screens generated with Textual's SVG screenshot export using
placeholder data and the offline `fake` provider:

![PSE main menu](docs/assets/main-menu.svg)

*Main menu showing the seven terminal workspaces.*

![PSE Project Knowledge screen](docs/assets/project-knowledge.svg)

*Project Knowledge workspace with an example project.*

## Using PSE from the terminal

### CLI quick reference

```powershell
pse                                   # open the TUI
pse --language es                     # run this invocation in Spanish
pse --data-dir C:\path\data           # use an alternate local data directory
pse doctor                            # read-only diagnostics
pse doctor --verify-provider          # opt-in provider verification
pse backup                            # full portable backup (database + artifacts)
pse backup --db-only                  # database-only backup
pse restore <backup.zip>              # restore after validation (asks confirmation)
pse context                           # read-only Markdown context for current directory
pse context --no-date --tree-only .   # deterministic tree-only context
```

The CLI is available in English and Spanish; the active language can also be
set with `PSE_LANGUAGE` or persisted with `pse language set es` and inspected
with `pse language show`. Errors and confirmations use stable exit codes, short
readable messages, and never print API keys or secret values.

### Providers and secure credentials

PSE works offline by default with the deterministic `fake` provider. For real
models, choose `reflection` or `openai_compatible`:

- **`openai_compatible`** talks to any OpenAI Chat Completions compatible
  server over a validated base URL. It implements non-streaming Chat Completions
  and an optional `GET /models` check for diagnostics; it does not follow
  redirects, always verifies TLS, bounds timeouts and responses, and never reads
  response bodies into error messages. It is an independent provider integration
  and does not imply affiliation or endorsement by any vendor.
- **`reflection`** is an optional adapter for the Reflection Beam API with its
  own reasoning/error handling and verified defaults.
- **`fake`** is deterministic, offline, and ideal for trying the workflow and
  running the test suite.

Configure and inspect providers with:

```powershell
pse provider set      # provider, base URL, model, and key with hidden input
pse provider show     # provider, host, model, key source, and credential backend
pse provider clear    # remove the stored key (asks for confirmation; --yes)
```

The API key is resolved from `PSE_AI_API_KEY` in the environment/configuration,
then from the operating system credential store through `keyring` (`pse
provider set`), then treated as absent. The key is never written to SQLite,
profile files, logs, error messages, or reports. A new non-default destination
host requires explicit confirmation and is stored only as an approved host in
the non-secret `provider.json` profile.

### Privacy and security

- **Data, never commands:** prompts, skills, imported documents, and knowledge
  are inert data. PSE never executes imported content, uses `eval`/`exec` on it,
  or launches subprocesses from it.
- **Local-first:** default state, artifacts, logs, and backups stay in your local
  data directory. The `fake` provider makes no network calls.
- **Explicit model actions:** interview, generation, review, analysis, and
  knowledge sending happen only when you initiate them.
- **Approved knowledge context:** Project Knowledge reaches a provider only via
  a previewed context package with budget limits, hash approval, a `never_send`
  policy, and an auditable send record. Project scan packages reuse the
  `pse context` scanner, store a deterministic date-free scan hash with their
  project and label, and can feed interviews, prompt generation/review, skill
  generation/review, and skill optimization only after approval. Secrets are
  masked before leaving the machine and there is no option to include detected
  secrets.
- **Safe `pse context`:** read-only, no project code execution, no network or AI
  provider, no following symlinks/junctions, sensitive files excluded, secrets
  masked, and no writes except the explicit `--output` path. `pse context`
  itself never creates a package or starts a provider.
- **Credentials and backups:** API keys live in the environment or secure system
  credential store, never in profiles or artifacts. Backups are complete local
  archives and are not encrypted; store them with restrictive permissions.

## Documentation

- [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md): complete user guide with clean
  installation, a five-minute tour, core concepts, command and TUI references,
  backups, Reflection setup, configuration, and troubleshooting.
- [`docs/USAGE_GUIDE.md`](docs/USAGE_GUIDE.md): practical Windows daily-usage
  guide with CMD/PowerShell examples and `pse context` walkthroughs.
- [`docs/CLI.md`](docs/CLI.md): CLI reference, options, environment variables,
  actual `--help` output, and exit codes.
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): settings precedence,
  `PSE_*` variables, `.env`, `pse.toml`, and secrets.
- [`docs/PROVIDERS.md`](docs/PROVIDERS.md): provider setup, URL validation,
  `pse provider` commands, credential store backends, and verification.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): layers, startup, persistence,
  and safety boundaries.
- [`docs/PROJECT_KNOWLEDGE.md`](docs/PROJECT_KNOWLEDGE.md) and
  [`docs/SKILL_SUITE.md`](docs/SKILL_SUITE.md): knowledge context and
  coordinated skill suites.
- [`docs/CHANGELOG.md`](docs/CHANGELOG.md) and
  [`docs/RELEASE_NOTES_0.11.0.md`](docs/RELEASE_NOTES_0.11.0.md): version
  history and 0.11.0 highlights.
- Spanish documentation: [`README.es.md`](README.es.md) and
  [`docs/es/`](docs/es/).

## Contributing

Contributions are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) for the
development environment, `uv` workflow, tests, style, documentation sync, and
pull request expectations. All participants must follow
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Please report security issues
privately as described in [`SECURITY.md`](SECURITY.md), never in a public issue.

## License

PSE is distributed under the **MIT License**. Copyright (c) 2026 **Antonio Juan
González-Conde Abril**. See [`LICENSE`](LICENSE) for the full license text; the
license ships inside the wheel metadata and source distributions.
