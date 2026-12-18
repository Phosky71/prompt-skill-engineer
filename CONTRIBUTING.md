# Contributing to Prompt & Skill Engineer (PSE)

Thanks for helping improve PSE. This project is a local-first prompt orchestrator
for the terminal. Contributions should keep it deterministic, private by default,
and easy to run locally.

## Development environment

PSE requires Python 3.11–3.14 and uses [uv](https://docs.astral.sh/uv/) for the
development environment and tooling.

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe --help
```

On Linux or macOS, run `.venv/bin/pse --help` instead.

## Tests and quality checks

Run the full suite before opening a pull request:

```powershell
uv run pytest -q -n auto
uv run pytest --cov=pse --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv lock --check
```

The tests use no network and no real credentials. Please do not add `skip`,
`xfail`, hidden retries, or tests that depend on a user's local machine or home
directory.

## Continuous integration

Automatic CI runs outside GitHub on push and pull requests. The GitHub Actions
workflow (`.github/workflows/ci.yml`) is manual-only; start it from
`Actions → CI → Run workflow`.

For package changes, also build and check the artifacts:

```powershell
uv build
uv tool run twine check dist/*
```

## Making changes

1. Open an issue first for substantial behavior changes, new dependencies, or
   changes to persisted data or export formats.
2. Discuss the user-visible behavior before implementation when the product
   scope is genuinely ambiguous.
3. Keep changes focused and preserve unrelated user settings, data, and
   artifacts. PSE must stay local-first and must not execute imported content.
4. Add or update tests for behavior changes and bug fixes. Keep global coverage at
   or above 96 %.
5. Update the relevant documentation. English is the primary language in
   `README.md` and `docs/`; keep the Spanish counterparts in `README.es.md` and
   `docs/es/` in sync. Add a language link at the top of new documentation.
6. Use clear commit messages in English and avoid force-pushing shared branches.

## Code style

- Follow the existing layered structure: `domain`, `application`,
  `infrastructure`, and `interface`.
- Keep domain and application logic independent of Textual and provider
  implementations.
- Use strict typing (`mypy src` must pass) and Pydantic models for validated
  boundaries.
- Never log or embed secrets, tokens, credentials, or local user paths.
  User-facing text belongs in the packaged locale catalogs, not in source
  literals.
- Keep file output deterministic and use UTF-8 with LF line endings.

## Reporting bugs and security issues

- Use the GitHub issue templates for reproducible bugs and feature requests.
- Do **not** report vulnerabilities in a public issue. Follow
  [`SECURITY.md`](SECURITY.md) and contact
  [contacto@operiasystems.com](mailto:contacto@operiasystems.com) privately.
- Never attach real credentials, private keys, imported proprietary skills, or
  sensitive project data. Redact paths and tokens from logs before sharing.

## Community expectations

All participants are expected to follow [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
Be respectful, assume good intent, and help keep discussions constructive.

## License

By contributing, you agree that your contributions are licensed under the MIT
License included in [`LICENSE`](LICENSE).
