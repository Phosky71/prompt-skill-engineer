# Configuration

**English** | [Español](es/CONFIGURATION.md)


All configuration is validated with Pydantic Settings at startup. An invalid configuration produces a `ConfigurationError`; in the CLI a message is shown and it exits with code 2, without leaving the application in a half-finished state.

## Precedence

From highest to lowest priority:

1. Explicit values passed to the `Settings` constructor (internal use/tests).
2. Environment variables with the `PSE_` prefix.
3. `.env` file in the current directory.
4. TOML file specified by `PSE_CONFIG_FILE`; if not specified, `./pse.toml` is used when it exists.
5. Non-secret provider profile saved in `<data_dir>/provider.json` by `pse provider set` (`provider`, `base_url`, `model` and `approved_hosts`; never the key).
6. Default values.

`PSE_CONFIG_FILE` must point to an existing file; otherwise, startup fails with a clear error. The absence of the default `pse.toml` is valid. `pse context` does not load this configuration file; it only reads `PSE_LANGUAGE` and the persisted language from `provider.json` under `PSE_DATA_DIR`/`--data-dir` to localize output. Its options are in [`CLI.md`](CLI.md#pse-context). Empty environment variable values are ignored (`env_ignore_empty`); whitespace in fields that do not allow it produces a validation error.

The `.env` file is in `.gitignore`. Do not store real secrets in `pse.toml` or `.env`; use the session environment or the secure store via `pse provider set`. `pse provider set` also does not write secrets to `.env`: it only saves non-secret configuration in `<data_dir>/provider.json` and the key in the system store.

## Environment variables

| Variable | Field | Default | Description |
|---|---|---|---|
| `PSE_DATA_DIR` | `data_dir` | `platformdirs` user data directory | Root of local data |
| `PSE_DATABASE_PATH` | `database_path` | `<data_dir>/pse.sqlite3` | SQLite metadata file |
| `PSE_ARTIFACTS_DIR` | `artifacts_dir` | `<data_dir>/artifacts` | Artifact files |
| `PSE_LOGS_DIR` | `logs_dir` | `<data_dir>/logs` | Rotated logs |
| `PSE_LANGUAGE` | `language` | `en` | Active language (`en` or `es`); `--language` overrides it |
| `PSE_LOG_LEVEL` | `log_level` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `PSE_LOG_CONSOLE` | `log_console` | `false` | Debug log to `stderr` (opt-in) |
| `PSE_AI_PROVIDER` | `ai_provider` | `fake` | `fake`, `reflection`, or `openai_compatible` |
| `PSE_AI_BASE_URL` | `ai_base_url` | `https://api.reflection.ai/openai/v1` | Validated base URL; required with `openai_compatible` |
| `PSE_AI_API_KEY` | `ai_api_key` | empty | Secret; resolution `PSE_AI_API_KEY` (environment/config) > credential store > none; never logged or persisted to files |
| `PSE_AI_MODEL` | `ai_model` | `Beam-1.0-501B-A23B` | Model identifier; required with `openai_compatible` |
| `PSE_AI_TIMEOUT_SECONDS` | `ai_timeout_seconds` | `60` | Request timeout (1–600 s) |
| `PSE_AI_MAX_COMPLETION_TOKENS` | `ai_max_completion_tokens` | empty | Optional output token limit |
| `PSE_INTERVIEW_LANGUAGE` | `interview_language` | `es` | Template language (`es`, `en`, etc.) |
| `PSE_INTERVIEW_HISTORY_LIMIT` | `interview_history_limit` | `8` | Previous turns included in context (2–50) |
| `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` | `interview_max_repair_attempts` | `1` | Repair retries per turn (0–3) |
| `PSE_INTERVIEW_MAX_CRITICAL_PENDING` | `interview_max_critical_pending` | `0` | Critical pending items tolerated to close (0-20) |
| `PSE_PROMPT_MAX_CHARS` | `prompt_max_chars` | `60000` | Maximum prompt length (1,000-200,000) |
| `PSE_PROMPT_MAX_SECTION_CHARS` | `prompt_max_section_chars` | `8000` | Maximum length per section (200-50,000) |
| `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` | `prompt_max_repair_attempts` | `1` | Prompt output repairs (0-3) |
| `PSE_PROMPT_MAX_OPTIMIZATION_ITERATIONS` | `prompt_max_optimization_iterations` | `5` | Optimization iterations per generation (1-20) |
| `PSE_SKILL_MAX_CHARS` | `skill_max_chars` | `80000` | Maximum length of `SKILL.md` (1,000-300,000) |
| `PSE_SKILL_MAX_SECTION_CHARS` | `skill_max_section_chars` | `10000` | Maximum length per skill section (200-60,000) |
| `PSE_SKILL_MAX_DESCRIPTION_CHARS` | `skill_max_description_chars` | `1024` | Maximum length of `description` (20-4,000) |
| `PSE_SKILL_MAX_REPAIR_ATTEMPTS` | `skill_max_repair_attempts` | `1` | Skill output repairs (0-3) |
| `PSE_SKILL_MAX_OPTIMIZATION_ITERATIONS` | `skill_max_optimization_iterations` | `5` | Optimization iterations per skill (1-20) |
| `PSE_SKILL_IMPORT_MAX_FILES` | `skill_import_max_files` | `100` | Maximum files per import (1-1,000) |
| `PSE_SKILL_IMPORT_MAX_FILE_BYTES` | `skill_import_max_file_bytes` | `200000` | Maximum bytes per file (1,000-2,000,000) |
| `PSE_SKILL_IMPORT_MAX_TOTAL_BYTES` | `skill_import_max_total_bytes` | `2000000` | Total bytes accepted (1,000-20,000,000) |
| `PSE_SKILL_IMPORT_MAX_DEPTH` | `skill_import_max_depth` | `6` | Maximum directory depth (1-12) |
| `PSE_SKILL_REDUNDANCY_THRESHOLD` | `skill_redundancy_threshold` | `0.9` | Minimum similarity for redundancy (0.5-1.0) |
| `PSE_SKILL_ANALYSIS_MAX_CONTEXT_CHARS` | `skill_analysis_max_context_chars` | `60000` | Maximum context sent to the analyzer (1,000-200,000) |
| `PSE_SUITE_MAX_MEMBERS` | `suite_max_members` | `200` | Maximum members per suite (1-2,000) |
| `PSE_SUITE_MAX_DEPENDENCIES` | `suite_max_dependencies` | `1000` | Maximum dependencies per suite (1-10,000) |
| `PSE_SUITE_HIGH_IN_DEGREE` | `suite_high_in_degree` | `4` | In-degree that flags a single point of failure (1-100) |
| `PSE_SUITE_RESPONSIBILITY_THRESHOLD` | `suite_responsibility_threshold` | `0.82` | Minimum similarity for overlapping responsibilities (0.5-1.0) |
| `PSE_SUITE_ANALYSIS_MAX_CONTEXT_CHARS` | `suite_analysis_max_context_chars` | `60000` | Maximum context sent to suite analysis (1,000-200,000) |
| `PSE_KNOWLEDGE_MAX_ENTRIES` | `knowledge_max_entries` | `5000` | Maximum entries per project (1-50,000) |
| `PSE_KNOWLEDGE_ENTRY_MAX_CHARS` | `knowledge_entry_max_chars` | `200000` | Maximum length of an entry (1,000-1,000,000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILES` | `knowledge_import_max_files` | `50` | Files scanned per import (1-1,000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILE_BYTES` | `knowledge_import_max_file_bytes` | `1000000` | Bytes per document (1,000-20,000,000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_TOTAL_BYTES` | `knowledge_import_max_total_bytes` | `10000000` | Total bytes imported (1,000-100,000,000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_DEPTH` | `knowledge_import_max_depth` | `4` | Document depth (1-12) |
| `PSE_KNOWLEDGE_CONTEXT_MAX_CHARS` | `knowledge_context_max_chars` | `12000` | Default package budget (500-200,000) |
| `PSE_KNOWLEDGE_CONTEXT_MAX_TOKENS` | `knowledge_context_max_tokens` | `3000` | Default estimated tokens (100-50,000) |
| `PSE_KNOWLEDGE_CONTEXT_MAX_ENTRIES` | `knowledge_context_max_entries` | `50` | Maximum entries per package (1-500) |
| `PSE_KNOWLEDGE_CONTEXT_ITEM_MAX_CHARS` | `knowledge_context_item_max_chars` | `4000` | Characters per entry in the package (200-100,000) |
| `PSE_KNOWLEDGE_SEARCH_MAX_CANDIDATES` | `knowledge_search_max_candidates` | `5000` | Maximum search candidates (100-20,000) |
| `PSE_KNOWLEDGE_DUPLICATE_SIMILARITY` | `knowledge_duplicate_similarity` | `0.9` | Similarity for duplicates (0.5-1.0) |
| `PSE_KNOWLEDGE_USE_FTS` | `knowledge_use_fts` | `true` | Use FTS5 if available; otherwise deterministic fallback |
| `PSE_BACKUP_BEFORE_MIGRATION` | `backup_before_migration` | `true` | Verified backup before migrating an existing database |
| `PSE_BACKUP_KEEP` | `backup_keep` | `5` | Backups kept by rotation (1-100) |
| `PSE_CONFIG_FILE` | — | `./pse.toml` if it exists | Selects the configuration TOML |

Relative paths are resolved against the working directory. `~` is expanded. The default data directory depends on the system (`platformdirs`), for example `%LOCALAPPDATA%\Operia\pse` on Windows or `~/.local/share/pse` on Linux; no specific absolute path is assumed in the code.

## TOML example

Copy `config/pse.toml.example` to `pse.toml` (ignored by Git) or point `PSE_CONFIG_FILE` to your file:

```toml
data_dir = "C:/ruta/a/mis/datos"   # example; use a valid path on your machine
log_level = "INFO"
log_console = false

ai_provider = "fake"
ai_model = "Beam-1.0-501B-A23B"
# For openai_compatible also define ai_base_url (validated base URL).
# pse provider set saves provider, base_url and model in <data_dir>/provider.json
# (non-secret) and the key in the system secure store.
ai_timeout_seconds = 60
interview_language = "es"
interview_history_limit = 8
interview_max_repair_attempts = 1
interview_max_critical_pending = 0
prompt_max_chars = 60000
prompt_max_section_chars = 8000
prompt_max_repair_attempts = 1
prompt_max_optimization_iterations = 5
skill_max_chars = 80000
skill_max_section_chars = 10000
skill_max_description_chars = 1024
skill_max_repair_attempts = 1
skill_max_optimization_iterations = 5
skill_import_max_files = 100
skill_import_max_file_bytes = 200000
skill_import_max_total_bytes = 2000000
skill_import_max_depth = 6
skill_redundancy_threshold = 0.9
skill_analysis_max_context_chars = 60000
suite_max_members = 200
suite_max_dependencies = 1000
suite_high_in_degree = 4
suite_responsibility_threshold = 0.82
suite_analysis_max_context_chars = 60000
knowledge_max_entries = 5000
knowledge_entry_max_chars = 200000
knowledge_import_max_files = 50
knowledge_import_max_file_bytes = 1000000
knowledge_import_max_total_bytes = 10000000
knowledge_import_max_depth = 4
knowledge_context_max_chars = 12000
knowledge_context_max_tokens = 3000
knowledge_context_max_entries = 50
knowledge_context_item_max_chars = 4000
knowledge_search_max_candidates = 5000
knowledge_duplicate_similarity = 0.9
knowledge_use_fts = true
# Do not put ai_api_key here. Use PSE_AI_API_KEY in the environment or `pse provider set`.
```

The TOML uses the model's flat keys, not a `[pse]` section.

## Logging

- File: `<logs_dir>/pse.log`.
- Rotation: 1 MB per file, 5 copies.
- Format: date, level, logger and message.
- The console (`stderr`) is only enabled with `PSE_LOG_CONSOLE=true` or `log_console = true`; it is intended for debugging and is kept separate from the TUI.
- `RedactingFormatter` masks the value of `PSE_AI_API_KEY`, the resolved key from the credential store and patterns such as `Bearer ...`, `api_key=...` and `sk-...`, including tracebacks.
- The error screen shows a comprehensible message and the log path, not the technical content.

## AI Provider

`fake` is the default value so that startup and tests are local and deterministic. It performs no network access and does not read the key.

To enable Reflection Beam explicitly:

```powershell
$env:PSE_AI_PROVIDER = "reflection"
$env:PSE_AI_API_KEY = "<clave>"
pse
```

To use any OpenAI Chat Completions-compatible service:

```powershell
$env:PSE_AI_PROVIDER = "openai_compatible"
$env:PSE_AI_BASE_URL = "https://proveedor.example/v1"
$env:PSE_AI_MODEL = "mi-modelo"
# PSE_AI_API_KEY in the environment or key saved with `pse provider set`
pse provider show
pse doctor --verify-provider
```

You can also run `pse provider set` (interactive with hidden input or
`--key-stdin`), `pse provider show` and `pse provider clear` (with `--yes` to
skip confirmation). The first time a host other than Reflection is configured,
the target is shown and you must type `CONFIRMAR`; authorized hosts are saved in
`provider.json` (not secret). The key is **never** accepted as a command-line
argument.

The base URL must be `https` (or `http` only on loopback/private network, with an
explicit warning), cannot include embedded credentials, queries or fragments,
and cannot end in `/chat/completions`, `/responses` or `/models`, and it
normalizes the trailing slash. TLS is always verified, redirects are not
followed, and timeout and response size are bounded. The generic provider only
uses Chat Completions without streaming and an optional `GET /models` for
verification (it degrades with a clear message if it does not exist).

The provider is built at startup for the interview and the prompt, but **no
request is sent** until the user starts an interview or generates/reviews a
prompt. If `PSE_AI_PROVIDER=reflection` or `openai_compatible` and the key is
missing, TUI startup still works and the interview/prompt screens show that the
provider is unavailable. Full details on providers, validation, errors and the
credential store are in [`PROVIDERS.md`](PROVIDERS.md) and [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Interview

`PSE_INTERVIEW_LANGUAGE` is substituted into the versioned templates in
`application/interview/prompts/`. `PSE_INTERVIEW_HISTORY_LIMIT` bounds the
previous turns sent to the provider; the full specification is always included
so that the context is coherent. Repair retries only cover invalid JSON or
proposals rejected by the application rules, never network retries.

## Prompt Generation and Optimization

`PSE_PROMPT_MAX_CHARS` and `PSE_PROMPT_MAX_SECTION_CHARS` feed the deterministic
linter. `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` limits retries for invalid JSON or
proposals that violate the rules. `PSE_PROMPT_MAX_OPTIMIZATION_ITERATIONS`
prevents optimization loops per generation. Values are validated at startup.
Details in [`PROMPT_GENERATION.md`](PROMPT_GENERATION.md).

## Skill Architect

The `PSE_SKILL_*` values feed the linter and the Skill Architect limits: composite
artifact length, length per section, exportable description length, structured
JSON repairs and optimization iterations per generation. They are validated at
startup. Details in [`SKILL_ARCHITECT.md`](SKILL_ARCHITECT.md).

## Skill Optimizer

`PSE_SKILL_IMPORT_*` limits import before reading content: number of files, size
per file, total size and depth. Rejected items are recorded in the report with
their reason. `PSE_SKILL_REDUNDANCY_THRESHOLD` controls detection of nearly
identical paragraphs. `PSE_SKILL_ANALYSIS_MAX_CONTEXT_CHARS` bounds what is sent
to the provider; content is trimmed and known secrets are masked. Details in
[`SKILL_OPTIMIZER.md`](SKILL_OPTIMIZER.md).

## Skill Suite

`PSE_SUITE_MAX_MEMBERS` and `PSE_SUITE_MAX_DEPENDENCIES` limit the suite size
before analyzing it. `PSE_SUITE_HIGH_IN_DEGREE` defines when a member is
considered a single point of failure. `PSE_SUITE_RESPONSIBILITY_THRESHOLD`
controls detection of overlapping responsibilities. `PSE_SUITE_ANALYSIS_MAX_CONTEXT_CHARS`
bounds the context sent to the provider; content is trimmed and secrets are
masked. Details in [`SKILL_SUITE.md`](SKILL_SUITE.md).

Closure by sufficiency is decided by the application based on coverage of
mandatory dimensions, open contradictions and critical pending items; the
model's suggestion does not force it. Details in [`INTERVIEW_ENGINE.md`](INTERVIEW_ENGINE.md).

## Project Knowledge

The `PSE_KNOWLEDGE_*` values limit entries, import, search and context packages.
`PSE_KNOWLEDGE_USE_FTS` enables FTS5 when SQLite supports it; otherwise, the
regular table is used with the same contract. Budget and per-project policy are
stored as data and can be adjusted from the UI. Details in [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).

`PSE_BACKUP_BEFORE_MIGRATION` and `PSE_BACKUP_KEEP` control consistent copies in
`data_dir/backups`. `pse backup` creates a full ZIP by default (database +
artifacts + manifest); `pse backup --db-only` and the backup prior to migration
are database-only partial backups. A backup prior to migration is created only if
the database already had a previous schema and data; a backup failure prevents
migration. Backups are not encrypted and contain complete artifacts. Details and
restoration in [`RELEASE.md`](RELEASE.md#6-backup-and-restore).

## Secrets and Privacy

- Do not store keys in the repository, in SQLite, in `pse.toml`, in
  `provider.json` or in logs. `pse provider set` only writes the key to the
  system secure store (`keyring`, service `pse`) and never to files.
- Key resolution: `PSE_AI_API_KEY` in the environment/configuration > system
  credential store for the profile `<proveedor>@<host>` > none. Reports show the
  source and the backend, never the value.
- Only secure system backends are accepted (Windows Credential Manager, macOS
  Keychain, Secret Service/libsecret, KWallet; a chain only if all are secure).
  `keyrings.alt`, `fail`, null and unknown backends are rejected; if no usable
  backend exists, this is reported and `PSE_AI_API_KEY` remains the alternative.
- Configuration summaries show `***` or `(not configured)`.
- The complete project is not sent to a provider. The interview sends the idea,
  specification, open questions/contradictions and bounded history.
- Imported content is treated as data and never executed.

## Where Data Lives

| Data | Location |
|---|---|
| SQLite | `database_path` (default `<data_dir>/pse.sqlite3`) |
| Artifacts | `artifacts_dir` (regular files) |
| Logs | `logs_dir/pse.log` and rotations |
| Default exports | `<data_dir>/exports/prompt-<session_id>.md` if no path is specified |
| Provider profile (not secret) | `<data_dir>/provider.json` (`provider`, `base_url`, `model`, `approved_hosts`) |
| Credentials | `PSE_AI_API_KEY` environment variable or system secure store (`keyring`, service `pse`); never SQLite or files |

The `.sqlite3`, `.db`, `.env`, `workspace/`, `pse.toml` files and `.venv*`
environments are excluded by `.gitignore`.

## Artifacts and Store

`artifacts_dir` contains the canonical file of each artifact and a reserved
internal `.pse/` directory with snapshots, journals, temporaries and quarantine.
Do not edit `.pse/` manually: startup reconciles incomplete journals and detects
altered files. User paths cannot start with `.pse` or escape `artifacts_dir`.

The structure, write protocol and integrity strategy are in [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md).

## Reproducibility

The repository includes `uv.lock`, generated with `uv 0.13.14`. To install
exactly the locked versions:

```powershell
uv sync --frozen --extra dev
```

After changing `pyproject.toml`, regenerate and validate:

```powershell
uv lock
uv lock --check
```

Automatic continuous integration runs the same checks outside GitHub on Ubuntu
Linux with Python 3.11–3.14. The GitHub Actions workflow is manual-only
(`Actions → CI → Run workflow`). The complete CLI reference, global installation
and CMD/PowerShell variables are in [`CLI.md`](CLI.md).
