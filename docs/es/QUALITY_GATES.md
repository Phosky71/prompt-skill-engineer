# Puertas de calidad

[English](../QUALITY_GATES.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

Cada incremento debe superar estas puertas antes de considerarse terminado. Una autoevaluación del modelo no sustituye a los tests deterministas.

## Resultado de la Fase 14 y versión 0.11.0

- Versión **0.11.0** en `src/pse/__init__.py` y lockfile verificado con `uv lock --check`; catálogos inglés/español empaquetados en wheel y sdist; documentación traducida con español conservado en `docs/es/` y `README.es.md`.
- Matriz local completa en Python 3.11–3.14: tests en verde con cobertura ≥ 96 %, ruff check/format, mypy, pip-audit, actionlint, build y twine check; instalación limpia de wheel y sdist 8/8 con `pse --version`, `pse language show`, `pse provider show` y `pse context` bilingüe desde otro directorio.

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

| Versión | Tests | Cobertura | Ruff | Format | Mypy |
|---|---|---|---|---|---|
| 3.11.18 | 826 passed | 96,37 % | OK | OK | OK |
| 3.12.16 | 826 passed | 96,37 % | OK | OK | OK |
| 3.13.18 | 826 passed | 96,38 % | OK | OK | OK |
| 3.14.10 | 826 passed | 96,38 % | OK | OK | OK |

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
19. **Cobertura:** umbral `--cov-fail-under=95` con margen real ≥1 punto (96,30 % en la validación final; `context.py` y `cli_context.py` al 100 %).
20. **Aislamiento:** tests con directorios temporales, sin red, credenciales ni servicios reales; variables `PSE_*` y `.env` aislados.
21. **CLI y contexto (`pse context`):** solo lectura con el único archivo `--output`; sin ejecución de contenido, red, proveedor ni carga de configuración; secretos excluidos por nombre sin opción de inclusión y enmascarados en texto; `.gitignore` de raíz con subconjunto seguro informado; sin seguir symlinks/junctions; rutas, nombres reservados, bucles y límites probados con tests unitarios e integración; códigos 0/2/3/4/5/6/7 documentados; `docs/CLI.md` coincide literalmente con la ayuda real (`tests/unit/test_cli_docs.py`) y smoke de `pse context` instalado desde otro directorio en la matriz y en CI.
22. **Proveedores y credenciales:** `openai_compatible` solo Chat Completions sin streaming y `GET /models` opcional; validación de URL en todos los caminos con rechazo de credenciales/consultas/fragmentos/endpoints y aviso HTTP loopback/red privada; TLS siempre verificado, redirecciones no seguidas, timeout y respuesta máximos; `keyring` solo con backends seguros y rechazo de `keyrings.alt`/fail/nulo/desconocidos; clave nunca en logs, excepciones, `repr`, informes, SQLite, `.env`, archivos ni salida; origen entorno/configuración > almacén > ninguna; `pse provider set|show|clear`, confirmación de host nuevo, `doctor --verify-provider` con tres peticiones mínimas y degradación clara de `/models`; tests sin red con `MockTransport` y backend en memoria, fixture que bloquea el almacén real, y `pse context` sin red ni proveedor.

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
- CI: workflow endurecido y validado localmente en esta fase; la ejecución remota histórica quedó archivada al migrar la CI a Gitea (Fase 11).

Los porcentajes y conteos deben actualizarse cuando cambie la suite.

## Resultado histórico de Fase 10 (remoto anterior archivado)

Fecha de validación: 2026-12-15.

La CI del remoto anterior quedó bloqueada por límite de gasto de la cuenta y su
remoto se conserva localmente como `archived-remote`, sin uso actual. La
validación local de aquella fase está registrada en el historial de Git y en el
CHANGELOG; la CI automática activa es Gitea y el workflow de GitHub Actions es
solo manual (`workflow_dispatch`).

## Resultado de la migración a Gitea y versión 0.8.2

Fecha de validación: 2026-12-15.

- Versión **0.8.2** en la única fuente (`src/pse/__init__.py`) y `uv.lock` regenerado.
- `pytest -q -n 4` (orden aleatorio): **568 passed** en la matriz local 3.11–3.14.
- Cobertura: **96,11 %** (`source = ["pse"]`, 14241 statements, 554 missing; medida con 3.14).
- `ruff check .` **OK**; `ruff format --check .` **OK**; `mypy src` **OK**; `uv lock --check` **OK**.
- Workflow Gitea `.gitea/workflows/ci.yml`: único workflow de CI en esa fase; runner de instancia `instance-runner` online con etiquetas `ubuntu-latest` y `trusted-runner`; Python 3.11–3.14, acciones fijadas por SHA, `actionlint` sin errores; workflow duplicado anterior eliminado.
- Inventario de runners: `gh api` devuelve 0 runners autoalojados en el repositorio y la cuenta no tiene organizaciones accesibles; en Gitea hay 0 runners de repositorio, 0 de organización y 1 de instancia (`instance-runner`, online, etiquetas `ubuntu-latest` y `trusted-runner`); en el equipo local no se encontraron servicios, procesos ni directorios típicos de runner. No había runner autoalojado de GitHub que migrar y `INSTALAR_RUNNER_WINDOWS` es `no`; no se instaló ningún runner nuevo.
- `tests/test_ci_workflow.py` actualizado a `.gitea/workflows/ci.yml`; `tests/test_packaging.py` verifica el workflow en el sdist.
- `[project.urls]` vacío y README con enlaces relativos; wheel/sdist validados con `twine check` efímero; `METADATA` sin `Project-URL`, URLs internas ni correos.
- Instalación limpia de wheel y sdist en 3.11–3.14 (8/8) con `pse --version`, smoke headless y `pse doctor`.
- **Limitaciones:** Gitea solo tiene el runner de instancia Linux (`instance-runner`, etiqueta usada `ubuntu-latest`); Windows se prueba localmente y macOS no queda verificado en la nueva CI. El remoto anterior se conserva localmente como `archived-remote` sin push nuevo. No hay URL pública configurada. Reflection Beam no está verificado en vivo por ausencia de clave. Los respaldos no están cifrados. El historial no se reescribió y conserva el correo de autoría pendiente de decisión.

## Resultado de la Fase 12 y versión 0.9.0

Fecha de validación: 2026-12-16.

- Versión **0.9.0** en `src/pse/__init__.py` y `uv.lock` verificado con `uv lock --check`; tag anotado `v0.9.0` creado tras la CI de Gitea en verde.
- `pytest -q -n 4` (orden aleatorio): **611 passed** en la matriz local Python 3.11.18, 3.12.16, 3.13.18 y 3.14.10; 0 fallos, 0 omitidos. Cobertura **96,30 %** (14963 statements, 554 missing; `pse/application/context.py` y `pse/interface/cli_context.py` al 100 %).
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check`, `actionlint 1.7.12` en verde; `uv build` con wheel y sdist y `twine check` efímero superado.
- Instalación limpia de wheel y sdist en las cuatro versiones desde un directorio externo al repositorio, con `pse --version`, `scripts/smoke_installation.py`, `pse doctor` y smoke real de `pse context` sobre un proyecto de ejemplo ejecutado desde otro directorio.
- `pse context`: 40 tests nuevos (`tests/unit/test_context_unit.py`, `tests/integration/test_context_cli.py`, `tests/unit/test_cli_docs.py` y arquitectura) que cubren proyecto vacío, salida exacta determinista, límites de archivos/bytes/profundidad, truncado, exclusiones por defecto/personalizadas y `.gitignore` seguro/no interpretado, secretos nunca mostrados y enmascarado con bloques PEM, symlink que escapa, rutas con espacios/Unicode, binarios, archivo enorme, UTF-8 inválido, vallas ampliadas, `--output` con/sin `--force`, códigos 3/4/5/6/7 sin trazas, solo lectura del proyecto, ausencia de red/subproceso/proveedor/configuración e idempotencia.
- `docs/CLI.md` verificado literalmente contra `pse --help` y `pse <cmd> --help` (ancho 80); instalación global/actualización/desinstalación/`--editable`, CMD/PowerShell, `set`/`setx`, `doctor`/`backup`/`restore` y `pse context` documentados.
- `docs/USAGE_GUIDE.md` en español para Windows, enlazada desde `README.md` y `CLI.md`; `tests/unit/test_usage_docs.py` comprueba que aparecen todos los subcomandos y opciones reales, que los bloques de comandos usan solo opciones existentes y que el sdist incluye la guía.
- CI de Gitea `.gitea/workflows/ci.yml`: job `clean-install` con smoke de `pse context` desde otro directorio; cuatro ejecuciones en verde en `main` (sin intermitencias) y ejecución del tag `v0.9.0` en verde.
- Pendientes deliberados de `pse context`: salida JSON/XML y `.gitignore` completo/anidado; detalle en `PENDING.md` y ADR-049.

## Resultado de la Fase 13 y versión 0.10.0

Fecha de validación: 2026-12-17.

- Versión **0.10.0** en `src/pse/__init__.py` y `uv.lock` verificado con `uv lock --check`; `keyring==25.7.0` (licencia MIT) y transitivas bloqueadas.
- Matriz local Python 3.11.18, 3.12.16, 3.13.18 y 3.14.10: **781 passed** en cada versión con orden aleatorio y cobertura global **96,40 %** (`--cov-fail-under=96`; 15.817 statements; 569/570 sin cubrir según versión). La matriz final se ejecutó con `-n 2` para evitar fallos de presupuestos temporales bajo carga de la máquina; en ejecuciones previas `-n 4` con carga, tests de presupuesto temporal de respaldo/volumen/UI fallaron de forma transitoria y pasaron aislados; no hay `skip`, `xfail` ni reintentos ocultos.
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check` y `actionlint 1.7.12` en verde en los cuatro entornos; `pip-audit 2.10.1` sin vulnerabilidades conocidas sobre `.venv` (el propio proyecto no está en PyPI y se omite).
- `uv build` con wheel y sdist 0.10.0; `twine check` efímero superado en ambos; instalación limpia 8/8 (wheel y sdist × 3.11–3.14) con `pse --version`, `scripts/smoke_installation.py`, `pse doctor`, `pse provider show` y `pse context` desde un directorio externo.
- Verificación manual Windows desde otro directorio con servidor simulado loopback (Chat Completions y Models): `pse provider set` con confirmación de host y `--key-stdin`, entrada temporal visible en el Administrador de credenciales (`target=pse`, usuario único `openai_compatible@127.0.0.1:<puerto>`) y valor recuperable por `get_password`; `provider show` sin clave; `doctor --verify-provider` con `GET /models` + tres Chat Completions (ping, estructurado, modelo inválido 404) y códigos 0; `provider clear` borró la entrada temporal y el perfil no contiene la clave; sandbox limpiado y estado previo de herramienta restaurado (instalación editable apuntando al repositorio; al inicio `uv tool list` mostraba metadatos 0.9.0 obsoletos con ejecutable editable 0.10.0).
- Reflection Beam en vivo: **no verificado** (sin `PSE_AI_API_KEY` ni `REFLECTION_API_KEY` en el entorno, reverificado el 2026-12-17); documentación oficial reverificada: base `https://api.reflection.ai/openai/v1`, adaptador conservado.
- CI de Gitea: `.gitea/workflows/ci.yml` con smoke de `pse provider show` y `pse context`; se ejecuta en `main` (push y tres `workflow_dispatch`) y el tag anotado `v0.10.0` se crea y sube tras la CI en verde, observando también su CI.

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
- Solo Windows se ejecuta localmente. La CI automática activa de Gitea valida
  Linux (`ubuntu-latest`); Windows y macOS no tienen runner en Gitea y no se
  verifican en la CI automática de Gitea (la ejecución histórica del remoto
  anterior quedó archivada). El workflow de GitHub Actions es solo manual
  (`workflow_dispatch`).
