# Dependencies and licenses

**English** | [Español](es/DEPENDENCIES.md)


Generated on 2026-12-17 from the `.venv` environment synchronized with `uv.lock`
(Python 3.14, Textual 8.2.8). Includes the locked dependencies for all
platforms; those marked Linux or Python < 3.12 are not installed on Windows with
Python 3.14 but are part of `uv.lock` and the Linux CI.

| Package | Version | Type | License |
|---|---|---|---|
| `hatchling` | 1.33.0 | direct development | MIT |
| `mypy` | 1.20.2 | direct development | MIT |
| `pytest` | 9.2.0 | direct development | MIT |
| `pytest-asyncio` | 1.5.0 | direct development | Apache-2.0 |
| `pytest-cov` | 6.3.0 | direct development | MIT |
| `pytest-randomly` | 3.16.0 | direct development | MIT License |
| `pytest-xdist` | 3.9.0 | direct development | MIT |
| `ruff` | 0.17.7 | direct development | MIT |
| `prompt-skill-engineer` | 0.12.0 | project | MIT |
| `aiosqlite` | 0.22.1 | direct runtime | MIT License |
| `httpx` | 0.29.0 | direct runtime | BSD-3-Clause |
| `keyring` | 25.7.0 | direct runtime | MIT |
| `platformdirs` | 4.14.10 | direct runtime | MIT |
| `pydantic` | 2.14.4 | direct runtime | MIT |
| `pydantic-settings` | 2.16.4 | direct runtime | MIT |
| `rich` | 14.3.4 | direct runtime | MIT |
| `textual` | 8.2.8 | direct runtime | MIT |
| `annotated-types` | 0.8.0 | transitive | MIT |
| `anyio` | 4.16.0 | transitive | MIT |
| `backports-tarfile` | 1.2.0 | transitive (Python < 3.12) | MIT |
| `certifi` | 2026.11.20 | transitive | MPL-2.0 |
| `cffi` | 2.1.1 | transitive (Linux) | MIT-0 |
| `colorama` | 0.4.6 | transitive | BSD License |
| `coverage` | 7.18.0 | transitive | Apache-2.0 |
| `cryptography` | 51.0.1 | transitive (Linux) | Apache-2.0 OR BSD-3-Clause |
| `execnet` | 2.1.2 | transitive | MIT |
| `h11` | 0.16.0 | transitive | MIT |
| `httpcore` | 1.0.9 | transitive | BSD-3-Clause |
| `idna` | 3.22 | transitive | BSD-3-Clause |
| `importlib-metadata` | 10.2.0 | transitive (Python < 3.12) | Apache-2.0 |
| `iniconfig` | 2.3.1 | transitive | MIT |
| `jaraco-classes` | 3.4.0 | transitive | MIT |
| `jaraco-context` | 6.1.2 | transitive | MIT |
| `jaraco-functools` | 4.6.0 | transitive | MIT |
| `jeepney` | 0.9.0 | transitive (Linux) | MIT |
| `librt` | 0.17.0 | transitive | MIT |
| `linkify-it-py` | 2.2.0 | transitive | MIT |
| `markdown-it-py` | 4.3.0 | transitive | MIT License |
| `mdit-py-plugins` | 0.7.0 | transitive | MIT License |
| `mdurl` | 0.1.2 | transitive | MIT License |
| `more-itertools` | 11.2.1 | transitive | MIT |
| `mypy_extensions` | 1.2.0 | transitive | MIT |
| `packaging` | 26.4 | transitive | Apache-2.0 OR BSD-2-Clause |
| `pathspec` | 1.1.1 | transitive | Mozilla Public License 2.0 (MPL 2.0) |
| `pluggy` | 1.7.0 | transitive | MIT |
| `pycparser` | 3.12 | transitive (Linux) | BSD-3-Clause |
| `pydantic_core` | 2.50.5 | transitive | MIT |
| `Pygments` | 2.21.0 | transitive | BSD-2-Clause |
| `python-dotenv` | 1.2.4 | transitive | BSD-3-Clause |
| `pywin32-ctypes` | 0.2.3 | transitive (Windows) | BSD-3-Clause |
| `secretstorage` | 3.5.0 | transitive (Linux) | BSD-3-Clause |
| `tomlkit` | 0.15.3 | transitive | MIT |
| `trove-classifiers` | 2026.9.21.13 | transitive | Apache Software License |
| `typing-inspection` | 0.4.5 | transitive | MIT |
| `typing_extensions` | 4.16.0 | transitive | PSF-2.0 |
| `zipp` | 4.1.2 | transitive | MIT |

## MIT compatibility

PSE is distributed under MIT. All locked direct and transitive dependencies
use permissive or compatible weak copyleft licenses:

- **MIT / MIT-0 / BSD / Apache-2.0 / PSF-2.0:** no relevant obligations for distributing PSE (`cffi` uses MIT-0; `cryptography` is Apache-2.0 OR BSD-3-Clause; `pywin32-ctypes` and `secretstorage` are BSD-3-Clause).
- **MPL-2.0 (certifi, transitive):** file-level weak copyleft. PSE does not modify
  or redistribute certifi within its wheel; it is installed as a separate dependency.
  If it were redistributed, it would be enough to preserve its notices and the MPL text.
- **There are no GPL, AGPL, or strong copyleft licenses** in runtime or development.
- The PSE wheel does not include third-party dependencies (only its own code, resources, and
  `LICENSE`), so it does not require a third-party notices file; the licenses
  travel with each package installed by pip/uv.
- `keyring` (MIT) and its platform transitives (`jaraco-*`, `more-itertools`,
  `pywin32-ctypes` on Windows; `secretstorage`, `jeepney`, `cryptography`, `cffi`,
  `pycparser` on Linux) are compatible with MIT.

## Audit

```powershell
uv tool run pip-audit --path .venv\Lib\site-packages
```

Result for 0.11.0: **no known vulnerabilities** (pip-audit 2.10.1
over `.venv\Lib\site-packages`; `prompt-skill-engineer` is not published on
PyPI and the tool omits it for that reason). Previously,
`PYSEC-2026-1845` was fixed by updating pytest to 9.2.0.
`keyring==25.7.0` was added with a bounded range `>=25.7,<26.0`, MIT license
verified in its PyPI metadata, and `uv.lock` regenerated and checked.

`pip-audit` and `actionlint` are verification tools, not package dependencies.

## Dependency and action-pin updates

The repository no longer uses a Dependabot configuration (`.github/dependabot.yml`
was removed). Dependency versions and GitHub Actions commit pins are reviewed
and updated manually with `uv` (`uv lock --check`, `uv sync --frozen --extra dev`)
and the CI dependency audit (`pip-audit` job); no automatic dependency or
action-update pull requests are generated.
