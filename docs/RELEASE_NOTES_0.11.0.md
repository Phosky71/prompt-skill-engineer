# PSE 0.11.0 - Release notes

**English** | [Español](es/RELEASE_NOTES_0.11.0.md)

**Version:** 0.11.0

PSE 0.11.0 makes English the primary language of the application, CLI, generated
content, templates and documentation while keeping a complete selectable Spanish
experience.

## Highlights

- Packaged JSON catalogs (`en`/`es`) with stable keys, named placeholders and a
  safe English fallback that logs only the key, never parameter values.
- Language selection through `--language {en,es}`, `PSE_LANGUAGE`, `.env`,
  `pse.toml`, the persisted non-secret provider profile and the new
  `pse language show|set {en,es}` commands. Invalid values fail clearly without
  changing state.
- Interview prompts, generated content, linters, export boilerplate and
  `pse context` follow the active language; Settings shows the active language.
- No SQLite schema change: existing stored content is never rewritten and keeps
  its original language (documented limitation; see ADR-051).
- English-first documentation with Spanish preserved under `docs/es/`,
  `README.es.md`, and renamed `docs/USAGE_GUIDE.md`.
- Documentation is positioned as a local-first prompt orchestrator for the
  terminal, with factual capabilities and neutral export to the OpenCode
  directory format; internal repository notes are clearly marked internal.

## Validation

- Bilingual catalog parity, placeholder parity and orphan-key tests; static
  interface literal checks; bilingual CLI, headless TUI and deterministic
  `pse context` tests; bilingual documentation and link checks.
- Full local matrix on Python 3.11-3.14: tests with coverage >= 96 %, ruff,
  format, mypy, `uv lock --check`, pip-audit, actionlint, build and twine check,
  wheel/sdist resource checks and clean installation smoke tests.
