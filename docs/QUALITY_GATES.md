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
| 3.11.18 | 355 passed | OK | OK | OK |
| 3.12.16 | 355 passed | OK | OK | OK |
| 3.13.18 | 355 passed | OK | OK | OK |
| 3.14.10 | 355 passed | OK | OK | OK |

Entornos usados: `.venv311` (creado por el usuario y preservado), `.venv312`, `.venv313`, `.venv`. Los tres últimos son entornos locales ignorados por Git.

## Puertas

1. **Corrección:** tests unitarios y de integración cubren caminos esperados y de fallo. No se aceptan tests en `skip` para ocultar fallos.
2. **Tipos y esquemas:** `mypy src` en `strict`, Pydantic validando modelos/configuración y `ruff` sin errores.
3. **Persistencia:** migraciones desde vacío y desde los esquemas de Fases 1–5 con datos; repetición idempotente; rollback; paginación; round-trip; reconexión.
4. **Almacén:** ciclo crear/versionar/leer/diff/revertir; fallo simulado antes del commit sin huérfanos; publicación del canónico completada tras un fallo; integridad de snapshot y archivo canónico; journal y cuarentena; adopción de edición externa.
5. **Entrevista:** JSON válido e inválido con reparación acotada; referencias inexistentes; intentos de degradar ítems confirmados; preguntas repetidas; inyección de instrucciones; cancelación; reanudación; cierre forzado; artefacto versionado.
6. **Prompt:** generación con cobertura y trazabilidad; JSON malformado/campos extra; pendientes como hechos; linter determinista; revisión IA con ubicaciones inválidas; propuestas obsoletas/solapadas; aplicación atómica; exportación segura; edición manual; reconciliación; escenarios de referencia.
7. **Skill:** entrevista propia y suficiencia; generación con secciones/recursos validados; scripts inertes; linter de estructura/cobertura/riesgos; revisión IA con descartes; propuestas obsoletas/solapadas; aplicación atómica; exportación con hashes y sin sobrescritura silenciosa; reconciliación; escenarios de referencia y pruebas adversarias.
8. **Skill Optimizer:** importación con límites, symlinks, binarios, UTF-8, traversal y nombres peligrosos; original inmutable; v1 inmutable; duplicados/cambios; corpus de defectos; análisis IA con ubicaciones falsas e inyección; propuestas con preservación; revalidación; exportación con confirmación del original; recuperación.
9. **Seguridad:** secretos enmascarados en UI/logs/proveedor; contenido tratado como datos; rutas dentro de la raíz; rechazo de `..`, nombres reservados, caracteres peligrosos y symlinks que escapan; contexto de entrevista/prompt/skill acotado.
10. **UX:** app headless con siete secciones; Prompt Engineering, Skill Creation y Skill Optimization con sus flujos completos; History lista artefactos/versiones, muestra contenido, diff, estados vacíos y errores; Suite y Project Knowledge siguen pendientes.
11. **Contrato de Textual:** `validate_textual_hook()` falla explícitamente si el hook privado cambia; el fallback se prueba.
12. **Trazabilidad:** decisiones en `DECISIONS.md`; pendientes en `PENDING.md`; cambios de fase en `CHANGELOG.md`.
13. **Reproducibilidad:** `uv.lock` generado y `uv lock --check` en verde; CI de matriz preparada.
14. **Aislamiento:** tests con directorios temporales, sin red, credenciales ni servicios reales; variables `PSE_*` y `.env` aislados.

## Resultado registrado de Fase 6

Fecha de validación: 2026-12-12.

- `pytest -q`: **355 passed** (0 failed, 0 skipped) en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura: **95 %** (`source = ["pse"]`, 8125 statements, 404 missing; medida con 3.14).
- `ruff check .`: **All checks passed**.
- `ruff format --check .`: **199 files already formatted**.
- `mypy src`: **Success: no issues found in 112 source files**.
- `uv lock --check`: **verde** (proyecto 0.6.0).
- Migración 6 desde el esquema 5 con datos, sin modificar migraciones anteriores.
- Escenarios de referencia de skill: tres dominios generan secciones esperadas sin errores del linter.
- Corpus de cinco skills defectuosas: ambigüedad, contradicción, redundancia, dependencia y responsabilidades detectadas de forma determinista.
- Smoke UI de skill: entrevista → generar → revisar → proponer → aceptar/rechazar → aplicar → exportar → historial.
- Smoke UI de Skill Optimization: importar → informe → analizar → hallazgos → proponer → aceptar/rechazar → aplicar → comparar → exportar con confirmación → reabrir.
- Verificación real de Reflection Beam: **no realizada** por ausencia de `PSE_AI_API_KEY`/`REFLECTION_API_KEY`.
- CI: workflow `ci.yml` creado; **no ejecutado ni publicado** en este entorno.

Los porcentajes y conteos deben actualizarse cuando cambie la suite.
