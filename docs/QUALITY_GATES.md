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
| 3.11.18 | 502 passed | OK | OK | OK |
| 3.12.16 | 502 passed | OK | OK | OK |
| 3.13.18 | 502 passed | OK | OK | OK |
| 3.14.10 | 502 passed | OK | OK | OK |

Ejecución paralela con 4 workers, orden aleatorio y criterio de estabilidad de
19 ejecuciones. Textual permitido `>=1.0,<2.0`; el mínimo y el máximo publicados
son la misma versión, `1.0.0`, probada en toda la matriz.

Entornos usados: `.venv311` (creado por el usuario y preservado), `.venv312`, `.venv313`, `.venv`. Los tres últimos son entornos locales ignorados por Git.

## Puertas

1. **Corrección:** tests unitarios y de integración cubren caminos esperados y de fallo. No se aceptan tests en `skip` para ocultar fallos.
2. **Tipos y esquemas:** `mypy src` en `strict`, Pydantic validando modelos/configuración y `ruff` sin errores.
3. **Persistencia:** migraciones desde vacío y desde cada esquema 1–8 con datos; `integrity_check` y `foreign_key_check`; repetición idempotente; rollback; rechazo de bases futuras sin modificarlas; backup previo, rotación y restauración; paginación; round-trip; reconexión.
4. **Almacén:** ciclo crear/versionar/leer/diff/revertir; fallo simulado antes del commit sin huérfanos; publicación del canónico completada tras un fallo; integridad de snapshot y archivo canónico; journal y cuarentena; adopción de edición externa.
5. **Entrevista:** JSON válido e inválido con reparación acotada; referencias inexistentes; intentos de degradar ítems confirmados; preguntas repetidas; inyección de instrucciones; cancelación; reanudación; cierre forzado; artefacto versionado.
6. **Prompt:** generación con cobertura y trazabilidad; JSON malformado/campos extra; pendientes como hechos; linter determinista; revisión IA con ubicaciones inválidas; propuestas obsoletas/solapadas; aplicación atómica; exportación segura; edición manual; reconciliación; escenarios de referencia.
7. **Skill:** entrevista propia y suficiencia; generación con secciones/recursos validados; scripts inertes; linter de estructura/cobertura/riesgos; revisión IA con descartes; propuestas obsoletas/solapadas; aplicación atómica; exportación con hashes y sin sobrescritura silenciosa; reconciliación; escenarios de referencia y pruebas adversarias.
8. **Skill Optimizer:** importación con límites, symlinks, binarios, UTF-8, traversal y nombres peligrosos; original inmutable; v1 inmutable; duplicados/cambios; corpus de defectos; análisis IA con ubicaciones falsas e inyección; propuestas con preservación; revalidación; exportación con confirmación del original; recuperación.
9. **Skill Suite:** miembros con pin y colisiones; grafo con ciclos canónicos, huérfanos y puntos únicos de fallo; contratos, interfaces y convenciones; responsabilidades solapadas; linter individual y propagación de seguridad; impacto determinista con propuestas aceptadas; change sets todo-o-nada con rollback y reconciliación; exportación con manifiesto, backup y verificación SHA-256; corpus de suites defectuosas y sanas; adversariales de IA; smoke headless.
10. **Project Knowledge:** proyectos, entradas versionadas con historial/diff/reversión, enlaces y relaciones, tipos/estados/vigencia, importación segura de documentos, búsqueda FTS5 y alternativa, ranking explicable, paquete de contexto con vista previa/hash/aprobación, `never_send`, enmascarado, registro de envíos, precarga inferida, contradicciones, trazabilidad, propuestas, análisis determinista + IA, exportación y smoke headless.
11. **Seguridad:** secretos enmascarados en UI/logs/proveedor; contenido tratado como datos; rutas dentro de la raíz; rechazo de `..`, nombres reservados, caracteres peligrosos y symlinks que escapan; contexto de entrevista/prompt/skill/suite acotado; la IA no introduce referencias inexistentes.
12. **UX:** app headless con siete secciones; Prompt Engineering, Skill Creation, Skill Optimization, Skill Suite Management y Project Knowledge con sus flujos completos; History lista artefactos/versiones, muestra contenido, diff, estados vacíos y errores.
13. **Contrato de Textual:** `validate_textual_hook()` falla explícitamente si el hook privado cambia; el fallback se prueba.
14. **Trazabilidad:** decisiones en `DECISIONS.md`; pendientes en `PENDING.md`; cambios de fase en `CHANGELOG.md`.
15. **Reproducibilidad:** `uv.lock` generado y `uv lock --check` en verde; wheel y sdist verificados; instalación limpia en 3.11–3.14 desde ambos artefactos.
16. **Estabilidad:** 10 ejecuciones consecutivas en la versión principal y 3 en cada una de las demás, con orden aleatorio y 4 workers, 0 fallos; sin `skip`, `xfail` ni reintentos automáticos.
17. **Seguridad de cadena de suministro:** `pip-audit` sin vulnerabilidades conocidas; reglas `S` de Ruff; permisos restrictivos; logs sin secretos ni contenido sensible.
18. **Volumen:** 5.000 artefactos con versión, 2.000 entradas de conocimiento y una suite de 500 miembros; inserción <15 s, consultas paginadas/búsqueda <2 s y análisis de suite <2 s, con umbrales documentados en `tests/integration/test_volume.py`.
19. **Aislamiento:** tests con directorios temporales, sin red, credenciales ni servicios reales; variables `PSE_*` y `.env` aislados.

## Resultado registrado de Fase 9

Fecha de validación: 2026-12-14.

- `pytest -q -n 4` (orden aleatorio): **502 passed** (0 failed, 0 skipped) en la matriz 3.11–3.14.
- Cobertura: **95,10 %** (`source = ["pse"]`, 13522 statements, 663 missing; medida con 3.14 y `--cov-fail-under=95`).
- Duración: **33–67 s** con 4 workers en 3.14 (línea base serial: 167 s en 3.11 y 191 s en 3.14). Reducción aproximada del 60–80 %.
- Estabilidad: **19 ejecuciones** (10 en 3.14 y 3 en cada una de 3.11, 3.12 y 3.13), 0 fallos, con orden aleatorio y `-n 4`.
- `ruff check .`: **All checks passed**; `ruff format --check .`: **288 files already formatted**.
- `mypy src`: **Success: no issues found in 163 source files**.
- `uv lock --check`: **verde** (proyecto 0.8.0).
- Migraciones 1–8 probadas con datos, integridad, claves foráneas y backup/restauración; rechazo de esquema 9 y de archivo corrupto.
- Wheel y sdist construidos; recursos `.md`/`.tcss` presentes; sin cachés, bases, logs ni secretos.
- Instalación limpia desde wheel y sdist en 3.11, 3.12, 3.13 y 3.14, fuera del repositorio, con `pse --version` y smoke headless (plantillas, estilos, esquema 8).
- `pip-audit` (2.10.1) sobre el entorno: **sin vulnerabilidades conocidas** tras actualizar pytest a 9.2.
- `actionlint 1.7.12` sobre el workflow: **sin errores**.
- `pse doctor`: solo lectura real (sin crear `-wal`/`-shm` en bases limpias), sin secretos; reparación y verificación de proveedor opt-in con confirmación.
- Volumen: 5.000 artefactos/versiones, 2.000 entradas y suite de 500 miembros por debajo de los umbrales (test completo <1 s local).
- Textual 1.0.0 en toda la matriz (mínimo y máximo publicados del rango).
- Verificación real de Reflection Beam: **no realizada** por ausencia de `PSE_AI_API_KEY`/`REFLECTION_API_KEY`; comando listo y probado con dobles.
- CI: workflow endurecido y validado localmente; **no ejecutado en remoto**; Linux/macOS sin probar localmente.
- Licencia: **ausente**; decisión pendiente del usuario, no se ha inventado ninguna.

Los porcentajes y conteos deben actualizarse cuando cambie la suite.




## Supuestos de plataforma

- Rutas construidas con `pathlib`; no se concatenan separadores.
- SQLite usa URI `file://` para lectura y cierra conexiones antes de `os.replace`;
  sin ello, Windows bloquea el reemplazo del backup.
- Los permisos 0700/0600 se aplican en POSIX; en Windows se heredan las ACL del
  perfil y `chmod` es un no-op deliberado.
- Los tests de enlaces simbólicos inyectan el escenario; crear symlinks reales en
  Windows requiere privilegios que la CI no garantiza.
- Git normaliza finales de línea; el código y los tests no dependen de CRLF/LF.
- Solo Windows se ha ejecutado localmente. Linux y macOS quedan pendientes de la
  primera ejecución remota de la CI.
