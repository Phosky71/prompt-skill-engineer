# Proceso de lanzamiento

[English](../RELEASE.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

Este documento describe cómo construir, verificar e instalar PSE sin publicar
nada. El repositorio remoto privado en Gitea está configurado localmente como
`origin` y no tiene URL pública versionada; el remoto anterior se conserva
localmente como `archived-remote`, sin push nuevo y con su CI bloqueada por límite
de gasto. Los tags anotados `v0.8.1` (`2554dc7`), `v0.8.2` (`5ceed7e`),
`v0.9.0` (`97858f9`) y `v0.10.0` existen en el historial no reescrito; cada
release se etiqueta tras la CI de Gitea en verde.
La publicación en PyPI o GitHub Releases sigue requiriendo **autorización
expresa del usuario**; no hay credenciales de publicación ni workflow de
publicación configurados.

## 1. Verificaciones previas

```powershell
git status --short
uv lock --check
uv run pytest -q -n auto
uv run pytest -q -n auto --cov=pse --cov-report=term-missing --cov-fail-under=95
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv tool run pip-audit==2.10.1 --path .venv\Lib\site-packages --progress-spinner off
```

Criterio de estabilidad: **10 ejecuciones consecutivas en Python 3.14 y 3 en
cada una de 3.11, 3.12 y 3.13**, con orden aleatorio (`pytest-randomly`) y
paralelización (`-n 4`), sin fallos. Resultado de la Fase 9.1: 0 fallos en 19 ejecuciones. Ver
`docs/QUALITY_GATES.md`.

## 2. Versión y licencia

- La versión se define solo en `src/pse/__init__.py`. Hatchling la lee con
  `[tool.hatch.version]`; `pyproject.toml` no la repite.
- `pse --version`, los metadatos del wheel y la documentación deben coincidir.
- **Licencia:** MIT. El titular es **Antonio Juan González-Conde Abril** (2026);
  puede cambiarse editando `LICENSE` y, si procede, el copyright. `pyproject.toml`
  declara `license = "MIT"` y `license-files = ["LICENSE"]` (PEP 639, soportado
  por Hatchling 1.33.0); no se añade clasificador de licencia para no entrar en
  conflicto con la expresión SPDX.

## 3. Construcción

```powershell
uv build
```

Genera en `dist/`:

- `prompt_skill_engineer-0.11.0-py3-none-any.whl`
- `prompt_skill_engineer-0.11.0.tar.gz`

Verificación automática de contenido:

```powershell
uv run pytest -q tests/test_packaging.py
```

El test construye ambos artefactos con Hatchling y comprueba que estén todas las
plantillas `.md`, `app.tcss` y `py.typed`, que `LICENSE` esté en
`.dist-info/licenses/LICENSE` del wheel y en la raíz del sdist, que los metadatos
declaren `License-Expression: MIT` y `License-File: LICENSE`, que no haya
`__pycache__`, `.pyc`, bases de datos ni logs, que la versión y el entry point
coincidan y que el sdist incluya el workflow de CI. `tests/test_ci_workflow.py`
protege que las acciones sigan fijadas por SHA completo y que los runners sean
explícitos. Inspección manual
recomendada:

```powershell
python -m zipfile -l dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
tar -tf dist\prompt_skill_engineer-0.11.0.tar.gz
```

El sdist incluye `docs/CLI.md` y ambos workflows (`.gitea/workflows/ci.yml` y
`.github/workflows/ci.yml`); el test de empaquetado los comprueba.

## 4. Instalación limpia

La verificación completa se ejecuta fuera del repositorio, con un entorno nuevo
por cada Python de la matriz, desde wheel y desde sdist:

```powershell
$root = Join-Path $env:TEMP "pse-release"
New-Item -ItemType Directory -Force $root | Out-Null
Push-Location $root
foreach ($v in "3.11","3.12","3.13","3.14") {
  uv venv "wheel-$v" --python $v
  uv pip install --python "wheel-$v\Scripts\python.exe" (Resolve-Path "<repo>\dist\*.whl")
  "wheel-$v\Scripts\pse.exe" --version
  "wheel-$v\Scripts\python.exe" "<repo>\scripts\smoke_installation.py" --data-dir "data-wheel-$v"
  "wheel-$v\Scripts\pse.exe" context --no-date --output "context-wheel-$v.md" "<repo>"
}
Pop-Location
```

Repite con el `.tar.gz` para el sdist. El smoke comprueba versión, plantillas,
`app.tcss`, migraciones desde vacío, arranque headless real de `PSEApp` y cierre
ordenado, y `pse context` se ejecuta como binario instalado desde un directorio
fuera del repositorio sobre un proyecto de ejemplo. Resultado esperado:

```text
pse 0.11.0
SMOKE OK version=0.11.0 python=3.11.18 schema=8 templates=6 css_chars=3569
```

Instalación aislada recomendada (referencia completa en [`CLI.md`](CLI.md)):

```powershell
uv tool install dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
pse --version
pse doctor
pse provider show
pse context --help
```

Para desinstalar: `uv tool uninstall prompt-skill-engineer`.

## 5. CI

`.gitea/workflows/ci.yml` es el workflow de CI automática; se ejecuta en push y
pull requests y tiene una entrada `workflow_dispatch` opt-in para Reflection. El
workflow independiente `.github/workflows/ci.yml` es solo manual
(`workflow_dispatch`, Actions → CI → Run workflow). Gitea 1.27.3 lee
`.gitea/workflows/`; ambos archivos de workflow están incluidos en el sdist. El
workflow de Gitea incluye:

- runner real `ubuntu-latest` (etiquetas descubiertas en Gitea: `ubuntu-latest`
  y `trusted-runner`, pertenecientes al único runner online) y matriz Python
  3.11-3.14; cobertura ≥95 % en Python 3.14;
- job `audit` con `pip-audit==2.10.1` sobre el entorno bloqueado;
- build de sdist/wheel, inspección de recursos y artefacto descargable;
- instalación limpia del wheel **y del sdist** en la matriz Linux, con versión,
  smoke headless, `pse doctor` y smoke de `pse context` ejecutado desde otro
  directorio sobre un proyecto de ejemplo;
- job `reflection` solo por `workflow_dispatch` con `verify_provider=true` y el
  secreto `PSE_AI_API_KEY`, nunca por defecto.

Gitea 1.27.3 documenta soporte para `permissions` (subconjunto compatible),
`workflow_dispatch` y `timeout-minutes`; no soporta `jobs.<id>.environment` ni
`runs-on` complejo. El workflow usa `runs-on: ubuntu-latest` simple, conserva
`permissions: contents: read`, retira `concurrency` y desactiva la caché de
`setup-uv` (`enable-cache: false`) para no depender de servicios de caché
externos. Las acciones se mantienen fijadas por SHA completo verificado contra
las etiquetas oficiales:

| Acción | Versión | SHA |
|---|---|---|
| `actions/checkout` | `v7.0.1` | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `astral-sh/setup-uv` | `v10.4.2` | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` |
| `actions/upload-artifact` | `v7.0.2` | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| `actions/download-artifact` | `v8.0.2` | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |

Todas las acciones usan Node 24; `checkout` no persiste credenciales
(`persist-credentials: false`), `setup-uv` usa `version` fijada y caché
desactivada, y `uv` está fijado a `0.13.14`. Gitea descarga las acciones no
cualificadas desde GitHub por defecto según la documentación de 1.27.3; el
runner debe tener acceso a esa descarga. El workflow se valida localmente con
`actionlint` y `tests/test_ci_workflow.py`.

**Inventario de runners:** en GitHub no hay runners autoalojados (`gh api`
devolvió 0 en el repositorio y la cuenta no tiene organizaciones accesibles); en
el equipo local no se encontraron servicios, procesos ni directorios típicos de
runner; en Gitea hay 0 runners de repositorio, 0 de organización y 1 de
instancia (`instance-runner`, online, etiquetas `ubuntu-latest` y
`trusted-runner`). No había runner autoalojado que migrar y no se instaló ningún
runner nuevo.

**Limitaciones por sistema operativo:** solo existe runner Linux de instancia en
Gitea. Windows y macOS no están en la matriz de Gitea; Windows se prueba
localmente y macOS no queda verificado en la CI de Gitea. La CI histórica del
remoto anterior quedó bloqueada por límite de gasto y su remoto se conserva
localmente como `archived-remote`, sin uso actual.

## 6. Respaldo y restauración

### Respaldo

1. `pse backup` crea `backups/pse-<timestamp>-manual.zip` con la instantánea
   online de SQLite (`database/pse.sqlite3`), los archivos actuales y los
   snapshots de versiones referenciados (`artifacts/...`) y un manifiesto
   (`manifest.json`) con versión de formato, versión de app/esquema, fecha,
   tamaños, SHA-256 y hashes registrados en la base. Verifica el archivo antes de
   publicarlo y aplica rotación `PSE_BACKUP_KEEP` (5 por defecto).
2. Si la base y los artefactos no coinciden (escritura concurrente), el comando
   reintenta de forma acotada y finalmente falla sin crear un respaldo marcado
   como íntegro.
3. `pse backup --db-only` crea un respaldo **parcial** (`pse-...sqlite3`) solo de
   base de datos; los respaldos automáticos previos a migración usan este modo
   porque las migraciones no modifican archivos de artefactos (`pre-migration-vN`).
4. Los respaldos contienen el contenido completo de los artefactos, incluidos
   posibles secretos de skills importadas, y **no están cifrados**. PSE aplica
   permisos 0700/0600 en POSIX; guárdalos fuera de ubicaciones compartidas.

### Restauración

1. Detén todas las instancias de PSE.
2. Ejecuta `pse restore <archivo>`. Antes de tocar nada se validan formato,
   manifiesto, rutas (sin traversal, enlaces simbólicos, nombres reservados ni
   entradas inesperadas), límites de tamaño/entradas, hashes, integridad SQLite,
   claves foráneas y coherencia base/artefactos. Un esquema futuro se rechaza sin
   cambios.
3. Se crea un respaldo previo completo (`pre-restore`) del estado actual; si no
   se puede crear, no se sustituye nada. La sustitución usa un journal de
   recuperación: si el proceso muere a mitad, el siguiente arranque restaura el
   estado anterior.
4. Los respaldos antiguos `.sqlite3` o `--db-only` se restauran solo para la base
   con un aviso visible de que los artefactos no se restauran; ejecuta después
   `pse doctor`.
5. Si el esquema restaurado es anterior, se migra con su propio backup previo a
   migrar y se reconcilia el `ArtifactStore`. Arranca con `pse doctor` y luego
   `pse`.

## 7. Checklist de lanzamiento

- **Fase 13:** [x] `uv lock --check` en verde (proyecto 0.10.0, `keyring` 25.7.0).
- [x] Matriz local 3.11-3.14 en verde (781 tests por versión, cobertura 96,40 %).
- [x] Criterio de estabilidad histórico cumplido (19 ejecuciones, 0 fallos) y CI de Gitea en verde cuatro veces en `main` sin intermitencias.
- [x] Cobertura ≥96 % (96,40 %; 15.817 statements, 569/570 missing según versión).
- [x] ruff, format y mypy en verde.
- [x] `tests/test_packaging.py`, `tests/test_ci_workflow.py`, `tests/unit/test_cli_docs.py` y tests de `pse context` en verde.
- [x] Wheel y sdist instalados en las cuatro versiones, smoke headless, `pse doctor` y `pse context` desde otro directorio OK.
- [x] `uv tool install` y `uv tool update-shell` documentados y sintaxis verificada; instalación aislada con `uv tool install` comprobada en entorno temporal.
- [x] Acciones de CI fijadas por SHA y workflow Gitea validado localmente con `actionlint` y test de regresión.
- [x] CI migrada a `.gitea/workflows/ci.yml`; workflow duplicado anterior eliminado y retirado del sdist.
- [x] Remoto Gitea privado configurado localmente como `origin`; remoto anterior conservado como `archived-remote` sin push nuevo.
- [x] Inventario de runners verificado: 0 runners autoalojados en GitHub; 1 runner de instancia en Gitea (`ubuntu-latest`/`trusted-runner`); sin migración ni instalación (`INSTALAR_RUNNER_WINDOWS=no`); referencias obsoletas retiradas de docs y tests.
- [x] Versión 0.10.0 en la única fuente y `uv.lock` verificado; notas de versión en `docs/RELEASE_NOTES_0.10.0.md`; notas históricas de 0.9.0 y 0.8.2 conservadas.
- [x] `[project.urls]` retirado y README con enlaces relativos; sin URL interna ni URL pública en archivos versionados.
- [x] Job de auditoría `pip-audit` y smoke de wheel/sdist configurados en el workflow Gitea.
- [x] `pse doctor` sin secretos y en modo lectura.
- [x] Backups, rotación y restauración probados.
- [x] Licencia MIT decidida, añadida y verificada en wheel/sdist.
- [x] CI de Gitea en verde en `main` y tag anotado `v0.10.0` creado tras esa verificación (y CI del tag en verde); `v0.9.0` se mantiene como tag histórico.
- [x] `pse context` documentado en `docs/CLI.md` con opciones, límites, seguridad, `.gitignore` y códigos de salida; ayuda real verificada por test.
- [ ] URL pública accesible para completar `[project.urls]` y enlaces públicos.
- [ ] Autorización explícita para publicar en PyPI/GitHub Releases o cambiar la visibilidad a pública.
- [ ] Runners Windows/macOS en Gitea para validar esos sistemas en CI (no disponibles en esta fase).

## 8. Qué no hace este proceso

No publica en PyPI ni GitHub Releases, no cambia la visibilidad del repositorio
de Gitea, no registra runners ni modifica su configuración, no firma binarios, no
crea instaladores nativos, no escribe la URL interna de Gitea ni el hostname de
Tailscale en archivos versionados y no ejecuta la verificación real de Reflection
sin clave y consentimiento explícito.
