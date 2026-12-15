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
| 3.11.18 | 568 passed | OK | OK | OK |
| 3.12.16 | 568 passed | OK | OK | OK |
| 3.13.18 | 568 passed | OK | OK | OK |
| 3.14.10 | 568 passed | OK | OK | OK |

Ejecución paralela con 4 workers, orden aleatorio y criterio de estabilidad de
19 ejecuciones. Textual probado: `8.2.8` en toda la matriz (`>=8.2.8,<9.0`).
La evaluación aislada de 8.2.8 frente a 1.0.0 está en `docs/DECISIONS.md`
(ADR-046).

Entornos usados: `.venv311` (creado por el usuario y preservado), `.venv312`, `.venv313`, `.venv`. Los tres últimos son entornos locales ignorados por Git.

## Puertas

1. **Corrección:** tests unitarios y de integración cubren caminos esperados y de fallo. No se aceptan tests en `skip` para ocultar fallos.
2. **Tipos y esquemas:** `mypy src` en `strict`, Pydantic validando modelos/configuración y `ruff` sin errores.
3. **Persistencia y respaldos:** migraciones desde vacío y desde cada esquema 1–8 con datos; `integrity_check` y `foreign_key_check`; repetición idempotente; rollback; rechazo de bases futuras sin modificarlas; respaldo completo ZIP con base, artefactos y manifiesto; detección de inconsistencia concurrente; restauración validada antes de tocar nada, respaldo `pre-restore` completo, journal de recuperación, compatibilidad legacy/`--db-only`, rotación y permisos; paginación; round-trip; reconexión.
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
17. **Seguridad de cadena de suministro:** `pip-audit` sin vulnerabilidades conocidas; reglas `S` de Ruff; acciones de CI fijadas por SHA, runner Gitea `ubuntu-latest`, `persist-credentials: false` y permisos de solo lectura; permisos restrictivos; logs sin secretos ni contenido sensible; `LICENSE` MIT incluido en wheel/sdist y declarado con PEP 639; archivos de respaldo validados contra zip-slip, enlaces, rutas absolutas, nombres reservados y zip bombs.
18. **Volumen:** 5.000 artefactos con versión, 2.000 entradas de conocimiento y una suite de 500 miembros; inserción <15 s, consultas paginadas/búsqueda <2 s y análisis de suite <2 s; respaldo completo de 1.000 artefactos <30 s, con umbrales documentados en `tests/integration/test_volume.py` y `tests/integration/test_backup_artifacts.py`.
19. **Cobertura:** umbral `--cov-fail-under=95` con margen real ≥1 punto (96,11 % en la validación final).
20. **Aislamiento:** tests con directorios temporales, sin red, credenciales ni servicios reales; variables `PSE_*` y `.env` aislados.

## Resultado registrado de Fase 9.1

Fecha de validación: 2026-12-15.

- `pytest -q -n 4` (orden aleatorio): **564 passed** (0 failed, 0 skipped) en la matriz 3.11–3.14.
- Cobertura: **96,10 %** (`source = ["pse"]`, 14212 statements, 554 missing; medida con 3.14 y `--cov-fail-under=95`, margen +1,10 puntos).
- Estabilidad: **19 ejecuciones** (10 en 3.14 y 3 en cada una de 3.11, 3.12 y 3.13), 0 fallos, con orden aleatorio y `-n 4`.
- Duración: **38–70 s** con 4 workers en 3.14 (línea base serial de Fase 9: 167–191 s).
- `ruff check .`: **All checks passed**; `ruff format --check .`: **294 files already formatted**; `mypy src`: **Success** (163 source files).
- `uv lock --check`: **verde** (proyecto 0.8.1, Textual 8.2.8).
- Licencia MIT: `LICENSE` en `.dist-info/licenses/LICENSE` del wheel y raíz del sdist; `License-Expression: MIT` y `License-File: LICENSE` en metadatos; test de empaquetado en verde.
- Respaldos completos: ida y vuelta con proyectos, sesiones, artefactos versionados, suites, conocimiento y paquetes; 27 tests adversariales/extra; restauración desde esquema 7 con migración; volumen de 1.000 artefactos.
- Migraciones 1–8, integridad, claves foráneas, esquema futuro y corrupción probados.
- Wheel y sdist instalados limpiamente en 3.11–3.14, con `pse --version`, smoke headless (plantillas, estilos, esquema 8) y `pse doctor`.
- `pip-audit` (2.10.1): **sin vulnerabilidades conocidas**. `actionlint 1.7.12`: **sin errores**.
- Textual 8.2.8 en toda la matriz; evaluación aislada 1.0.0 vs 8.2.8 documentada en ADR-046.
- Verificación real de Reflection Beam: **no realizada** por ausencia de `PSE_AI_API_KEY`/`REFLECTION_API_KEY`; comando listo y probado con dobles.
- CI: workflow endurecido y validado localmente en esta fase; la primera ejecución remota se completó en verde en Fase 10 (`49540576898` y `49541230024`).

Los porcentajes y conteos deben actualizarse cuando cambie la suite.

## Resultado histórico de Fase 10 (CI de GitHub, archivada)

Fecha de validación: 2026-12-15.

Nota: el remoto GitHub quedó archivado localmente como `github-archive` y su CI fue bloqueada por límite de gasto; la CI activa es Gitea (ver sección siguiente).

- `pytest -q -n 4` (orden aleatorio): **567 passed** (0 failed, 0 skipped) en la matriz 3.11–3.14.
- Cobertura: **96,11 %** (`source = ["pse"]`, 14241 statements, 554 missing; medida con 3.14 y `--cov-fail-under=95`, margen +1,11 puntos).
- Estabilidad: **19 ejecuciones** (10 en 3.14 y 3 en cada una de 3.11, 3.12 y 3.13), 0 fallos, con orden aleatorio y `-n 4`.
- `ruff check .`: **All checks passed**; `ruff format --check .`: **296 files already formatted**; `mypy src`: **Success** (164 source files).
- `uv lock --check`: **verde** (proyecto 0.8.1, Textual 8.2.8).
- `tests/test_ci_workflow.py`: acciones fijadas por SHA completo, runner Gitea permitido, permisos de solo lectura y `persist-credentials: false`; `tests/test_packaging.py` verifica que el sdist incluye `.gitea/workflows/ci.yml` y no `.github/workflows/ci.yml`.
- Wheel y sdist finales instalados limpiamente en 3.11–3.14 (8/8) con `pse --version`, smoke headless y `pse doctor`; `uv tool install` verificado en un entorno aislado.
- CI: acciones `checkout` v7.0.1, `setup-uv` v10.4.2, `upload-artifact` v7.0.2 y `download-artifact` v8.0.2 fijadas por SHA completo; job `audit` con `pip-audit==2.10.1`; instalación limpia de wheel y sdist en la matriz; `actionlint 1.7.12` sin errores.
- `pip-audit` (2.10.1): **sin vulnerabilidades conocidas**.
- Primeras ejecuciones remotas en el repositorio privado `Phosky71/prompt-skill-engineer`: **verdes** en `main` (run `49540576898`) y en el tag anotado `v0.8.1` (run `49541230024`, commit `2554dc7`); matriz 12/12, audit, build y clean-install 12/12; `reflection` omitido por ser opt-in.
- Correcciones descubiertas en la CI remota: `.gitattributes` con `* text=auto eol=lf` para evitar CRLF en Windows (commit `c2d3497`) y esperas deterministas a workers en el test de Knowledge UI para evitar la cancelación intermitente observada en Ubuntu 3.11 (commit `2554dc7`).
- Publicación en PyPI/GitHub Releases, cambio a visibilidad pública, verificación real de Reflection Beam y decisión sobre el correo de autoría en el historial: **pendientes** de autorización, claves o decisión del usuario.

## Resultado de la migración a Gitea y versión 0.8.2

Fecha de validación: 2026-12-15.

- Versión **0.8.2** en la única fuente (`src/pse/__init__.py`) y `uv.lock` regenerado.
- `pytest -q -n 4` (orden aleatorio): **568 passed** en la matriz local 3.11–3.14.
- Cobertura: **96,11 %** (`source = ["pse"]`, 14241 statements, 554 missing; medida con 3.14).
- `ruff check .` **OK**; `ruff format --check .` **OK**; `mypy src` **OK**; `uv lock --check` **OK**.
- Workflow Gitea `.gitea/workflows/ci.yml`: único workflow; runner `ubuntu-latest` (etiquetas descubiertas `ubuntu-latest` y `operia-trusted`), Python 3.11–3.14, acciones fijadas por SHA, `actionlint` sin errores; `.github/workflows/ci.yml` eliminado.
- `tests/test_ci_workflow.py` actualizado a `.gitea/workflows/ci.yml`; `tests/test_packaging.py` verifica el workflow en el sdist.
- `[project.urls]` vacío y README con enlaces relativos; wheel/sdist validados con `twine check` efímero; `METADATA` sin `Project-URL`, URLs internas ni correos.
- Instalación limpia de wheel y sdist en 3.11–3.14 (8/8) con `pse --version`, smoke headless y `pse doctor`.
- **Limitaciones:** Gitea solo tiene runner Linux (`ubuntu-latest`); Windows se prueba localmente y macOS no queda verificado en la nueva CI. El remoto GitHub anterior se conserva localmente como `github-archive` sin push nuevo. No hay URL pública configurada. Reflection Beam no está verificado en vivo por ausencia de clave. Los respaldos no están cifrados. El historial no se reescribió y conserva el correo de autoría pendiente de decisión.

## Supuestos de plataforma

- Rutas construidas con `pathlib`; no se concatenan separadores.
- SQLite usa URI `file://` para lectura y cierra conexiones antes de `os.replace`;
  sin ello, Windows bloquea el reemplazo del backup.
- Los permisos 0700/0600 se aplican en POSIX; en Windows se heredan las ACL del
  perfil y `chmod` es un no-op deliberado.
- Los tests de enlaces simbólicos inyectan el escenario; crear symlinks reales en
  Windows requiere privilegios que la CI no garantiza.
- `.gitattributes` fija `* text=auto eol=lf` para que los fixtures y el código se
  mantengan idénticos en Windows, Linux y macOS.
- Solo Windows se ejecuta localmente. La CI activa de Gitea valida Linux
  (`ubuntu-latest`); Windows y macOS no tienen runner en Gitea y no se verifican
  en la nueva CI (la ejecución histórica de GitHub quedó archivada).
