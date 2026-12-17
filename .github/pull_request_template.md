## Summary

Describe the change and why it is needed.

## Related issue

Closes #

## Type of change

- [ ] Bug fix
- [ ] Feature or enhancement
- [ ] Documentation update
- [ ] Tests or tooling
- [ ] Other

## What changed

- 

## Testing

Describe the commands you ran and their results. Use the local commands documented in `CONTRIBUTING.md`.

**Windows:**

```powershell
uv run pytest -q -n auto
uv run pytest --cov=pse --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv lock --check
```

**Linux / macOS:**

```sh
uv run pytest -q -n auto
uv run pytest --cov=pse --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv lock --check
```

## Checklist

- [ ] The change is focused and preserves unrelated user work and settings.
- [ ] Tests were added or updated for behavior changes and bug fixes.
- [ ] Global test coverage remains at or above 96 %.
- [ ] Documentation is updated in English and, where applicable, the Spanish counterpart in `docs/es/` is kept in sync.
- [ ] No secrets, real credentials, private keys, or local machine paths were added.
- [ ] User-facing text uses the packaged locale catalogs and local-first, privacy-by-default behavior is preserved.
- [ ] Imported prompt, skill, or knowledge content is still treated as inert data and never executed.
- [ ] `pyproject.toml` version was not changed and no tags or releases were created.
