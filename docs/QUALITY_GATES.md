# Puertas de calidad

Cada incremento debe superar estas puertas antes de considerarse terminado. Una autoevaluación del modelo no sustituye a los tests deterministas.

## Comandos de referencia

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest --cov=pse --cov-report=term-missing
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src
uv lock --check
```

En Linux/macOS, sustituye `.\.venv\Scripts\python.exe` por `.venv/bin/python`.

## Matriz de Python

| Versión | Tests | Ruff | Format | Mypy |
|---|---|---|---|---|
| 3.11.18 | 192 passed | OK | OK | OK |
| 3.12.16 | 192 passed | OK | OK | OK |
| 3.13.18 | 192 passed | OK | OK | OK |
| 3.14.10 | 192 passed | OK | OK | OK |

Entornos usados: `.venv311` (creado por el usuario y preservado), `.venv312`, `.venv313`, `.venv`. Los tres últimos son entornos locales ignorados por Git.

## Puertas

1. **Corrección:** tests unitarios y de integración cubren caminos esperados y de fallo. No se aceptan tests en `skip` para ocultar fallos.
2. **Tipos y esquemas:** `mypy src` en `strict`, Pydantic validando modelos/configuración y `ruff` sin errores.
3. **Persistencia:** migraciones desde vacío y desde el esquema de Fase 1 con datos; repetición idempotente; rollback; paginación; round-trip; reconexión.
4. **Almacén:** ciclo crear/versionar/leer/diff/revertir; fallo simulado antes del commit sin huérfanos; publicación del canónico completada tras un fallo; integridad de snapshot y archivo canónico; journal y cuarentena.
5. **Seguridad:** secretos enmascarados; contenido tratado como datos; rutas dentro de la raíz; rechazo de `..`, nombres reservados, caracteres peligrosos y symlinks que escapan.
6. **UX:** app headless con siete secciones; History lista artefactos/versiones, muestra contenido, diff, estados vacíos y errores; secciones futuras siguen pendientes.
7. **Contrato de Textual:** `validate_textual_hook()` falla explícitamente si el hook privado cambia; el fallback se prueba.
8. **Trazabilidad:** decisiones en `DECISIONS.md`; pendientes en `PENDING.md`; cambios de fase en `CHANGELOG.md`.
9. **Reproducibilidad:** `uv.lock` generado y `uv lock --check` en verde; CI de matriz preparada.
10. **Aislamiento:** tests con directorios temporales, sin red, credenciales ni servicios reales; variables `PSE_*` y `.env` aislados.

## Resultado registrado de Fase 2

Fecha de validación: 2026-12-11.

- `pytest -q`: **192 passed** (0 failed, 0 skipped) en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura: **94 %** (`source = ["pse"]`, 1965 statements, 111 missing; medida con 3.14).
- `ruff check .`: **All checks passed** en las cuatro versiones.
- `ruff format --check .`: **74 files already formatted**.
- `mypy src`: **Success: no issues found in 39 source files**.
- `uv lock --check`: **verde**.
- Script demo: ejecutado manualmente, crea datos y termina correctamente.
- CI: workflow `ci.yml` creado; **no ejecutado ni publicado** en este entorno.

Los porcentajes y conteos deben actualizarse cuando cambie la suite.
