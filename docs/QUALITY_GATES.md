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
| 3.11.18 | 305 passed | OK | OK | OK |
| 3.12.16 | 305 passed | OK | OK | OK |
| 3.13.18 | 305 passed | OK | OK | OK |
| 3.14.10 | 305 passed | OK | OK | OK |

Entornos usados: `.venv311` (creado por el usuario y preservado), `.venv312`, `.venv313`, `.venv`. Los tres últimos son entornos locales ignorados por Git.

## Puertas

1. **Corrección:** tests unitarios y de integración cubren caminos esperados y de fallo. No se aceptan tests en `skip` para ocultar fallos.
2. **Tipos y esquemas:** `mypy src` en `strict`, Pydantic validando modelos/configuración y `ruff` sin errores.
3. **Persistencia:** migraciones desde vacío, desde el esquema de Fase 1, desde el esquema 2 y desde el esquema 3 con datos; repetición idempotente; rollback; paginación; round-trip; reconexión.
4. **Almacén:** ciclo crear/versionar/leer/diff/revertir; fallo simulado antes del commit sin huérfanos; publicación del canónico completada tras un fallo; integridad de snapshot y archivo canónico; journal y cuarentena; adopción de edición externa.
5. **Entrevista:** JSON válido e inválido con reparación acotada; referencias inexistentes; intentos de degradar ítems confirmados; preguntas repetidas; inyección de instrucciones; cancelación; reanudación; cierre forzado; artefacto versionado.
6. **Prompt:** generación con cobertura y trazabilidad; JSON malformado/campos extra; pendientes como hechos; linter determinista; revisión IA con ubicaciones inválidas; propuestas obsoletas/solapadas; aplicación atómica; exportación segura; edición manual; reconciliación; escenarios de referencia.
7. **Skill:** entrevista propia y suficiencia; generación con secciones/recursos validados; scripts inertes; linter de estructura/cobertura/riesgos; revisión IA con descartes; propuestas obsoletas/solapadas; aplicación atómica; exportación con hashes y sin sobrescritura silenciosa; reconciliación; escenarios de referencia y pruebas adversarias.
8. **Seguridad:** secretos enmascarados; contenido tratado como datos; rutas dentro de la raíz; rechazo de `..`, nombres reservados, caracteres peligrosos y symlinks que escapan; contexto de entrevista/prompt/skill acotado.
9. **UX:** app headless con siete secciones; Prompt Engineering lista sesiones, crea entrevista, envía turnos, muestra especificación/progreso, confirma/rechaza, guarda, cierra, reanuda y abre el workspace de prompt; el workspace genera, revisa, propone, acepta/rechaza, aplica, exporta, muestra historial y cancela; Skill Creation lista sesiones, crea entrevista, genera, revisa, propone, aplica, exporta y cancela; History lista artefactos/versiones, muestra contenido, diff, estados vacíos y errores; secciones futuras siguen pendientes.
10. **Contrato de Textual:** `validate_textual_hook()` falla explícitamente si el hook privado cambia; el fallback se prueba.
11. **Trazabilidad:** decisiones en `DECISIONS.md`; pendientes en `PENDING.md`; cambios de fase en `CHANGELOG.md`.
12. **Reproducibilidad:** `uv.lock` generado y `uv lock --check` en verde; CI de matriz preparada.
13. **Aislamiento:** tests con directorios temporales, sin red, credenciales ni servicios reales; variables `PSE_*` y `.env` aislados.

## Resultado registrado de Fase 5

Fecha de validación: 2026-12-12.

- `pytest -q`: **305 passed** (0 failed, 0 skipped) en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura: **95 %** (`source = ["pse"]`, 6094 statements, 297 missing; medida con 3.14).
- `ruff check .`: **All checks passed**.
- `ruff format --check .`: **160 files already formatted**.
- `mypy src`: **Success: no issues found in 91 source files**.
- `uv lock --check`: **verde** (proyecto 0.5.0).
- Escenarios de referencia de skill: tres dominios generan secciones esperadas sin errores del linter.
- Smoke UI de skill: entrevista → generar → revisar → proponer → aceptar/rechazar → aplicar → exportar → historial.
- Verificación real de Reflection Beam: **no realizada** por ausencia de `PSE_AI_API_KEY`/`REFLECTION_API_KEY`.
- CI: workflow `ci.yml` creado; **no ejecutado ni publicado** en este entorno.

Los porcentajes y conteos deben actualizarse cuando cambie la suite.
