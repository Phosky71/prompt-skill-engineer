# Puertas de calidad

Cada incremento debe superar estas puertas antes de considerarse terminado. Una autoevaluación del modelo no sustituye a los tests deterministas.

## Comandos de referencia

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest --cov=pse --cov-report=term-missing
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src
```

En Linux/macOS, sustituye `.\.venv\Scripts\python.exe` por `.venv/bin/python`.

## Puertas

1. **Corrección:** tests unitarios y de integración cubren caminos esperados y de fallo. No se aceptan tests en `skip` para ocultar fallos.
2. **Tipos y esquemas:** `mypy src` en modo `strict`, Pydantic validando modelos y configuración, `ruff` sin errores.
3. **Persistencia:** migraciones desde base vacía, repetición idempotente, transacción fallida con rollback, round-trip de repositorios y persistencia tras reconectar.
4. **Seguridad:** secretos enmascarados en logs y pantallas; el contenido importado nunca se ejecuta; no se persisten claves en SQLite; las rutas de artefactos no escapan del directorio.
5. **UX:** la app arranca en headless, muestra las siete secciones, navega con teclado, marca las pendientes y no deja tracebacks opacos; los errores tienen pantalla y log.
6. **Trazabilidad:** las decisiones están en `DECISIONS.md`; los pendientes en `PENDING.md`; los cambios de fase en `CHANGELOG.md`.
7. **Reversibilidad:** los cambios se revisan con `git diff`; no se descartan cambios ajenos; no se hace `push` sin autorización.
8. **Documentación:** README, arquitectura, configuración, Reflection y dominio reflejan el código real.
9. **Sin red en tests:** ningún test requiere credenciales, proveedor real ni servicios externos.
10. **Aislamiento:** los tests usan directorios temporales y limpian variables `PSE_*`, `.env` y logging.

## Resultado registrado de Fase 1

Fecha de validación: 2026-12-11.

- `pytest -q`: **115 passed**.
- Cobertura: **94 %** (configuración `source = ["pse"]`).
- `ruff check .`: **All checks passed**.
- `ruff format --check .`: **All files formatted**.
- `mypy src`: **Success: no issues found in 32 source files**.
- Smoke test de TUI con `App.run_test()`: menú, navegación, pantallas de pendiente, Settings, error y cierre correcto.

Los porcentajes y conteos deben actualizarse cuando cambie la suite.
