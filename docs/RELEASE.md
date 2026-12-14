# Proceso de lanzamiento

Este documento describe cómo construir, verificar e instalar PSE sin publicar
nada. La publicación en PyPI, GitHub Releases o cualquier servicio remoto
requiere **autorización expresa del usuario**; este repositorio no configura
remotos ni credenciales de publicación.

## 1. Verificaciones previas

```powershell
git status --short
uv lock --check
uv run pytest -q -n auto
uv run pytest -q -n auto --cov=pse --cov-report=term-missing --cov-fail-under=95
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Criterio de estabilidad: **10 ejecuciones consecutivas en Python 3.14 y 3 en
cada una de 3.11, 3.12 y 3.13**, con orden aleatorio (`pytest-randomly`) y
paralelización (`-n 4`), sin fallos. Resultado de la Fase 9: 0 fallos en 19
ejecuciones. Ver `docs/QUALITY_GATES.md`.

## 2. Versión y licencia

- La versión se define solo en `src/pse/__init__.py`. Hatchling la lee con
  `[tool.hatch.version]`; `pyproject.toml` no la repite.
- `pse --version`, los metadatos del wheel y la documentación deben coincidir.
- **Licencia pendiente:** no existe archivo `LICENSE`. No se ha elegido una
  licencia. Antes de publicar, el usuario debe decidirla y añadir el archivo y
  el campo `license` de `pyproject.toml`.

## 3. Construcción

```powershell
uv build
```

Genera en `dist/`:

- `prompt_skill_engineer-0.8.0-py3-none-any.whl`
- `prompt_skill_engineer-0.8.0.tar.gz`

Verificación automática de contenido:

```powershell
uv run pytest -q tests/test_packaging.py
```

El test construye ambos artefactos con Hatchling y comprueba que estén todas las
plantillas `.md` y `app.tcss`, que no haya `__pycache__`, `.pyc`, bases de datos
ni logs, y que la versión y el entry point coincidan. Inspección manual
recomendada:

```powershell
python -m zipfile -l dist\prompt_skill_engineer-0.8.0-py3-none-any.whl
tar -tf dist\prompt_skill_engineer-0.8.0.tar.gz
```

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
}
Pop-Location
```

Repite con el `.tar.gz` para el sdist. El smoke comprueba versión, plantillas,
`app.tcss`, migraciones desde vacío, arranque headless real de `PSEApp` y cierre
ordenado. Resultado esperado:

```text
pse 0.8.0
SMOKE OK version=0.8.0 python=3.11.18 schema=8 templates=6 css_chars=3569
```

Instalación aislada recomendada:

```powershell
uv tool install dist\prompt_skill_engineer-0.8.0-py3-none-any.whl
pse --version
pse doctor
```

Para desinstalar: `uv tool uninstall prompt-skill-engineer`.

## 5. CI

`.github/workflows/ci.yml` incluye:

- matriz Linux/Windows/macOS × Python 3.11–3.14 con lock, tests, ruff, format y
  mypy; cobertura ≥95 % en Ubuntu/3.14;
- build de sdist/wheel, inspección de recursos y artefacto descargable;
- instalación limpia del wheel en la matriz de sistemas operativos y smoke;
- job `reflection` solo por `workflow_dispatch` con `verify_provider=true` y el
  secreto `PSE_AI_API_KEY`, nunca por defecto.

Acciones fijadas por etiqueta mayor (`actions/checkout@v4`,
`astral-sh/setup-uv@v6`, `actions/upload-artifact@v4`,
`actions/download-artifact@v4`) y `uv` fijado a `0.13.14`. Se validó localmente
con `actionlint 1.7.12` y análisis YAML; **no se ha ejecutado en un remoto**. Solo
Windows está probado localmente; Linux y macOS quedan pendientes de la primera
ejecución real.

## 6. Respaldo y restauración

### Respaldo

1. `pse backup` crea `backups/pse-<timestamp>-manual.sqlite3` mediante la API
   online de SQLite y verifica `integrity_check`.
2. Copia el directorio `artifacts/` completo si quieres conservar también los
   archivos canónicos y snapshots.
3. Los backups automáticos previos a migración usan el sufijo
   `pre-migration-vN`; la rotación conserva `PSE_BACKUP_KEEP` (5 por defecto).

### Restauración

1. Detén todas las instancias de PSE.
2. Ejecuta `pse restore <archivo>`; se crea una copia de seguridad del estado
   actual (`pre-restore`) antes de reemplazar.
3. Si también respaldaste `artifacts/`, restaura ese directorio en la misma
   ubicación antes de arrancar.
4. Arranca con `pse doctor` y luego `pse`.

La restauración de solo la base de datos recupera metadatos, versiones e
historial lógico; los archivos de artefactos deben existir para que la
verificación de integridad pase.

## 7. Checklist de lanzamiento

- [ ] `git status` limpio y commits revisados.
- [x] `uv lock --check` en verde.
- [ ] Matriz local 3.11–3.14 en verde.
- [x] Criterio de estabilidad cumplido (19 ejecuciones, 0 fallos).
- [ ] Cobertura ≥95 %.
- [x] ruff, format y mypy en verde.
- [x] `tests/test_packaging.py` en verde.
- [x] Wheel y sdist instalados en las cuatro versiones, smoke OK.
- [x] `uv tool install` verificado.
- [x] `actionlint` y YAML validados; limitaciones de CI documentadas.
- [x] `pse doctor` sin secretos y en modo lectura.
- [x] Backups, rotación y restauración probados.
- [ ] Licencia decidida y añadida (pendiente del usuario).
- [ ] Autorización explícita para publicar o configurar remoto.
- [ ] Tras publicar: verificar instalación desde el índice y anunciar cambios.

## 8. Qué no hace este proceso

No publica, no firma binarios, no crea instaladores nativos, no configura
remotos, no sube artefactos a servicios externos y no ejecuta la verificación
real de Reflection sin clave y consentimiento explícito.
