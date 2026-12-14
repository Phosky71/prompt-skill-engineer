# Dependencias y licencias

Generado el 2026-12-14 desde el entorno `.venv` sincronizado con `uv.lock` (Python 3.14).

| Paquete | Versión | Tipo | Licencia |
|---|---|---|---|
| `hatchling` | 1.33.0 | desarrollo directa | MIT |
| `mypy` | 1.20.2 | desarrollo directa | MIT |
| `pytest` | 9.2.0 | desarrollo directa | MIT |
| `pytest-asyncio` | 1.5.0 | desarrollo directa | Apache-2.0 |
| `pytest-cov` | 6.3.0 | desarrollo directa | MIT |
| `pytest-randomly` | 3.16.0 | desarrollo directa | MIT License |
| `pytest-xdist` | 3.9.0 | desarrollo directa | MIT |
| `ruff` | 0.17.7 | desarrollo directa | MIT |
| `aiosqlite` | 0.22.1 | runtime directa | MIT License |
| `httpx` | 0.29.0 | runtime directa | BSD-3-Clause |
| `platformdirs` | 4.14.10 | runtime directa | MIT |
| `pydantic` | 2.14.4 | runtime directa | MIT |
| `pydantic-settings` | 2.16.4 | runtime directa | MIT |
| `rich` | 14.3.4 | runtime directa | MIT |
| `textual` | 1.0.0 | runtime directa | MIT |
| `annotated-types` | 0.8.0 | transitiva | MIT |
| `anyio` | 4.16.0 | transitiva | MIT |
| `certifi` | 2026.11.20 | transitiva | MPL-2.0 |
| `colorama` | 0.4.6 | transitiva | BSD License |
| `coverage` | 7.18.0 | transitiva | Apache-2.0 |
| `execnet` | 2.1.2 | transitiva | MIT |
| `h11` | 0.16.0 | transitiva | MIT |
| `httpcore` | 1.0.9 | transitiva | BSD-3-Clause |
| `idna` | 3.22 | transitiva | BSD-3-Clause |
| `iniconfig` | 2.3.1 | transitiva | MIT |
| `librt` | 0.17.0 | transitiva | MIT |
| `linkify-it-py` | 2.2.0 | transitiva | MIT |
| `markdown-it-py` | 4.3.0 | transitiva | MIT License |
| `mdit-py-plugins` | 0.7.0 | transitiva | MIT License |
| `mdurl` | 0.1.2 | transitiva | MIT License |
| `mypy_extensions` | 1.2.0 | transitiva | MIT |
| `packaging` | 26.4 | transitiva | Apache-2.0 OR BSD-2-Clause |
| `pathspec` | 1.1.1 | transitiva | Mozilla Public License 2.0 (MPL 2.0) |
| `pluggy` | 1.7.0 | transitiva | MIT |
| `prompt-skill-engineer` | 0.8.0 | transitiva | no declarada |
| `pydantic_core` | 2.50.5 | transitiva | MIT |
| `Pygments` | 2.21.0 | transitiva | BSD-2-Clause |
| `python-dotenv` | 1.2.4 | transitiva | BSD-3-Clause |
| `tomlkit` | 0.15.3 | transitiva | MIT |
| `trove-classifiers` | 2026.9.21.13 | transitiva | Apache Software License |
| `typing-inspection` | 0.4.5 | transitiva | MIT |
| `typing_extensions` | 4.16.0 | transitiva | PSF-2.0 |

## Auditoría

```powershell
uv tool run pip-audit --path .venv\Lib\site-packages
```

Resultado: **sin vulnerabilidades conocidas** (pip-audit 2.10.1). La única
detección inicial fue `PYSEC-2026-1845` en pytest 8.4.2; se actualizó a pytest
9.2.0 y se reejecutó la auditoría.

Todas las licencias listadas son permisivas (MIT, BSD, Apache-2.0, MPL-2.0 o
PSF-2.0). La licencia del propio proyecto sigue pendiente de decisión.

`pip-audit` y `actionlint` son herramientas de verificación, no dependencias
del paquete.
