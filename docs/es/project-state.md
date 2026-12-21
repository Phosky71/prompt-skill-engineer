# Estado del proyecto

[English](../project-state.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

## Identidad

**Prompt & Skill Engineer (PSE)** es una aplicación local de terminal (TUI)
para ingeniería de prompts, creación de skills y composición de suites de
skills. El estado vive en SQLite y los artefactos son archivos normales y
editables. No es un servicio web ni depende de un agente externo para arrancar.

- Repositorio: público en GitHub en
  `https://github.com/Phosky71/prompt-skill-engineer`; la CI automática se
  ejecuta en Gitea y el workflow de GitHub Actions es solo manual
- Versión: **0.12.0** (sin tag `v0.12.0` creado); tag **v0.11.0** en
  `1cef122` creado tras la CI en verde; tags `v0.9.0` en `97858f9`, `v0.8.2` en `5ceed7e` y `v0.8.1` en
  `2554dc7` (historial no reescrito)
- Licencia: **MIT** (Antonio Juan González-Conde Abril, 2026)
- Proveedores: `fake` (por defecto), `reflection` y `openai_compatible`;
  credenciales en `PSE_AI_API_KEY` o almacén seguro `keyring` (servicio `pse`)
- Textual: **8.2.8** (`>=8.2.8,<9.0`)
- Esquema SQLite vigente: **9**
- Lenguaje: Python **3.11-3.14**
- Comando: `pse` (`src/pse/interface/app.py:main`)
- CI remota: automática en **Gitea Actions** (`.gitea/workflows/ci.yml`) con un
  runner Linux; el workflow de GitHub Actions (`.github/workflows/ci.yml`) es
  solo manual (`workflow_dispatch`, Actions → CI → Run workflow) y cubre Linux,
  Windows y macOS alojados

## Estado actual

La **Fase 15 - Paquetes de contexto de escaneo de proyecto y versión 0.12.0**
está completada: los paquetes de contexto de escaneo reutilizan el escáner
determinista sin fecha y de solo lectura `pse context` con presupuestos
estrictos de caracteres/tokens, etiqueta de origen, SHA-256 del escaneo y hash
del paquete; la migración de esquema 9 añade metadatos de origen tras un
respaldo previo verificado; los paquetes aprobados llegan a entrevistas,
generación y revisión de prompts/skills y optimización de skills mediante una
puerta de contexto validada con registros de envío solo de metadatos. La **Fase
14 - Interfaz con inglés principal y español seleccionable** está completada en
la versión 0.11.0, y la **Fase 13 - Proveedor `openai_compatible` y almacén de
credenciales** está completada en la versión 0.10.0 con soporte genérico solo
Chat Completions, validación estricta de URL, comandos `pse provider
set|show|clear`, almacén seguro `keyring` y `doctor --verify-provider` sin
exponer la clave. Las fases anteriores permanecen completadas según se recoge
más abajo.

El repositorio de GitHub es público en
`https://github.com/Phosky71/prompt-skill-engineer`. Los pendientes actuales se
limitan a ajustes manuales de GitHub solo del propietario (aplicar los 20
topics, proteger `main` con un ruleset que bloquee force-push y borrado sin
checks de estado obligatorios y activar el reporte privado de vulnerabilidades)
y a la verificación real de Reflection con una clave real. La publicación en
PyPI/GitHub Releases, los tags/releases nuevos y la CI automática en GitHub
siguen deliberadamente aplazados; la configuración de Dependabot se ha
eliminado, por lo que las dependencias y los pins de acciones se revisan
manualmente con `uv` y la auditoría de dependencias de la CI. Sobre las fases
anteriores, la aplicación cubre:

1. Prompt Architect: entrevista, generación, linter, revisión IA, propuestas,
   aplicación atómica y exportación.
2. Skill Architect: creación de skills portables con recursos y exportación
   OpenCode.
3. Skill Optimizer: importación segura, análisis determinista + IA, propuestas,
   versionado, comparación y exportación.
4. Skill Suite Architect: suites versionadas con dependencias, contratos,
   interfaces, convenciones, validación conjunta, análisis de impacto y cambios
   coordinados todo-o-nada.
5. Project Knowledge: entradas versionadas por proyecto, enlaces, relaciones, búsqueda FTS5/alternativa, paquetes de contexto aprobados, registro de envíos, importación, obsolescencia, análisis, propuestas y exportación.
6. History & Versions: consulta de artefactos, versiones, contenido y diff.

Todas las secciones del menú principal están disponibles.

## Cambios recientes

- Limpieza documental (2026-12-21): el estado del proyecto, los pendientes, el
  roadmap y los metadatos de GitHub reflejan ya el repositorio público de GitHub
  (`https://github.com/Phosky71/prompt-skill-engineer`), el run histórico 150
  de Gitea como completado/cancelado, el consentimiento de contexto
  implementado, la Fase 15 (0.12.0), la revisión manual de dependencias y pins
  de acciones tras eliminar `.github/dependabot.yml`, y los ajustes manuales de
  GitHub que quedan solo al propietario.
- Versión 0.12.0 (sin tag ni release nuevos): paquetes de contexto de escaneo de proyecto desde el escáner determinista sin fecha y de solo lectura `pse context`, con presupuestos estrictos de caracteres/tokens, etiqueta de origen y hashes de escaneo/paquete; la migración de esquema 9 añade metadatos de origen y migra bases existentes del esquema 8 tras un respaldo previo verificado; el contexto aprobado llega a entrevistas (incluido el primer turno), generación y revisión de prompts/skills y análisis de optimización de skills mediante la puerta de contexto validada con registros de envío solo con metadatos; se estabilizaron tests de respaldo e integración de UI; la CI automática sigue en Gitea y el workflow de GitHub Actions es solo manual.
- Fase 13 (proveedor genérico, clave segura y versión 0.10.0): `openai_compatible` (Chat Completions sin streaming y `GET /models` opcional para verificación) con URL base validada (`https`, `http` solo loopback/red privada con aviso, sin credenciales/consultas/fragmentos/endpoints, barra final normalizada), TLS siempre verificado, sin redirecciones, timeout y respuesta acotados a 2 MiB y errores 401/403/404/429/5xx traducidos sin cuerpos ni cabeceras; perfil no secreto `<data_dir>/provider.json` bajo la precedencia actual; `keyring>=25.7,<26.0` con servicio `pse`, usuario `proveedor@host`, solo backends seguros, rechazo de `keyrings.alt`/fail/nulo/desconocidos y orden `PSE_AI_API_KEY` > almacén > ninguna; comandos `pse provider set|show|clear` con entrada oculta/`--key-stdin` y confirmación textual de host nuevo; `doctor`/`--verify-provider` muestran host, modelo, origen y backend; `docs/PROVIDERS.md`, ADR-050 y tests sin red con keyring en memoria; `fake`, `reflection` y `pse context` conservan su comportamiento; verificación manual Windows con servidor simulado y entrada temporal del Administrador de credenciales limpiada.
- Fase 12 (`pse context`, CLI y versión 0.9.0): nuevo comando de solo lectura `pse context [RUTA]` con `--output`/`--force`, límites `--max-files` (100), `--max-bytes` (2.000.000), `--max-file-bytes` (200.000), `--max-depth` (6), `--include`/`--exclude` repetibles, `--tree-only`, `--no-tree` y `--no-date`; salida Markdown determinista con cabecera, árbol, omitidos con motivo, secretos enmascarados y contenidos con lenguaje/vallas seguras; priorización README/metadatos/docs/entrypoints y truncado explícito; secretos excluidos siempre y enmascarados con `redact_knowledge` ampliado a bloques PEM; `.gitignore` de raíz con subconjunto seguro informado; symlinks/junctions no seguidos; binarios omitidos; UTF-8 inválido sustituido; códigos 0/2/3/4/5/6/7; `docs/CLI.md` con ayuda real y guía de instalación global; ADR-049; versión 0.9.0, `uv.lock` verificado y tag `v0.9.0` tras CI en verde.
- Guía de uso diario [`USAGE_GUIDE.md`](USAGE_GUIDE.md) en español para Windows (CMD y PowerShell): instalación global, uso desde cualquier directorio, ejemplos reales de todos los comandos, `pse context` en profundidad, configuración, backups, solución de problemas y límites conocidos; enlazada desde README y `CLI.md`, con test determinista de sincronización con la ayuda real y verificación del sdist.
- Fase 11 (migración a Gitea y versión 0.8.2): bundle de seguridad verificado; remotos Git conservados en la configuración local sin guardar URLs de remotos en archivos versionados; CI movida a `.gitea/workflows/ci.yml` con un runner Linux online, acciones fijadas por SHA, audit, build y clean-install; workflow duplicado anterior eliminado; versión 0.8.2 en `src/pse/__init__.py` y `uv.lock`; notas renombradas a `docs/RELEASE_NOTES_0.8.2.md`; historial no reescrito.
- Fase 10 (remoto completado, después archivado): commits `dcc267d` (CI con acciones Node 24 fijadas por SHA, job `audit` con `pip-audit==2.10.1`, instalación limpia de wheel/sdist, tests de regresión, ADR-047/048 y corrección de doble carga de pantallas), `c2d3497` (`.gitattributes` LF para Windows) y `2554dc7` (esperas deterministas a workers en el test de Knowledge UI); remoto anterior archivado localmente por bloqueo de CI por límite de gasto; sin publicación ni cambio de visibilidad en ese momento.
- Fase 9.1 (commits locales de la sesión): licencia MIT, respaldos completos ZIP con manifiesto y restauración recuperable, compatibilidad legacy/--db-only, cobertura ≥96 %, Textual 8.2.8 y versión 0.8.1.
- Fase 9 (commits `7f2619e`, `faf835e`, `7dddaad`, `0289e01`, `9259c72`, `ada592e`, `0306e08`): `pse doctor`, backups de base, recursos empaquetados, instalación limpia, estabilidad de tests, CI endurecida y documentación de usuario.
- Corrección de una carrera real en Project Knowledge: recargas concurrentes dejaban el listado sin selección y Archivar/Eliminar inertes.
- La suite pasa de 167-191 s seriales a 38-70 s con 4 workers y orden aleatorio.
- El conocimiento solo llega al proveedor mediante un paquete aprobado, con vista previa, hash, enmascarado y registro de envíos.
- Proyectos y entradas usan borrado lógico; los artefactos compartidos no se eliminan.

## Validación registrada

- **Fase 13 (0.10.0):** **781 tests** pasados en Python 3.11.18, 3.12.16, 3.13.18 y 3.14.10; 0 fallos y 0 omitidos; cobertura global **96,40 %** (15.817 statements; 569/570 missing según versión; `--cov-fail-under=96`). `ruff check`, `ruff format --check`, `mypy src` (171 archivos), `uv lock --check` (proyecto 0.10.0, `keyring` 25.7.0), `actionlint` y `pip-audit` (sin vulnerabilidades conocidas; proyecto no publicado en PyPI y omitido) en verde. `uv build` con wheel y sdist 0.10.0, `twine check` efímero superado e instalación limpia 8/8 de wheel/sdist en 3.11–3.14 con smoke de `pse provider show` y `pse context` desde otro directorio. Verificación manual Windows con servidor loopback simulado: host nuevo confirmado con `CONFIRMAR`, clave en el Administrador de credenciales (`pse`, usuario único `openai_compatible@127.0.0.1:<puerto>`), `provider show` sin clave, `doctor --verify-provider` con `GET /models` + 3 Chat Completions y códigos 0, `provider clear` borró la entrada temporal y sandbox limpio; estado previo de herramienta restaurado. Reflection en vivo: no verificado (sin claves en entorno).
- **Fase 12 (0.9.0):** **611 tests** pasados en Python 3.11.18, 3.12.16, 3.13.18 y 3.14.10; 0 fallos y 0 omitidos.
- Cobertura global: **96,30 %** (14963 statements, 554 missing; medida con 3.14); `pse/application/context.py` y `pse/interface/cli_context.py` al 100 %.
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check` (proyecto 0.9.0, Textual 8.2.8) y `actionlint` en verde.
- `pse context`: 40 tests nuevos (unitarios, integración, arquitectura y coincidencia de `docs/CLI.md` con `--help` real); `docs/USAGE_GUIDE.md` enlazada desde README y `CLI.md`, con test de sincronización frente a la ayuda real (`tests/unit/test_usage_docs.py`) y verificación del sdist; instalación limpia de wheel y sdist en 3.11–3.14 con smoke de `pse context` ejecutado desde otro directorio; CI de Gitea en verde cuatro veces en `main` y en el tag `v0.9.0`.
- Estabilidad de Fase 10: 19 ejecuciones con orden aleatorio y 4 workers, 0 fallos (567 tests por ejecución).
- Migraciones desde cada esquema 1-9 con integridad y claves foráneas; rechazo de esquema futuro y corrupción.
- Wheel y sdist (con `LICENSE` en `.dist-info/licenses/LICENSE` y sdist) instalados limpiamente en 3.11-3.14, con smoke headless y `pse doctor`; `twine check` efímero superado.
- Respaldos completos: ida y vuelta con datos de todas las fases, 40 tests de respaldo (ida y vuelta y adversariales), volumen de 1.000 artefactos, concurrencia, zip-slip/zip bombs, esquema futuro y recuperación de interrupción.
- `pip-audit` (2.10.1) sin vulnerabilidades conocidas; `actionlint 1.7.12` sin errores sobre el workflow Gitea.
- Workflow Gitea con acciones fijadas por SHA, runner `ubuntu-latest`, job de auditoría y smoke de wheel/sdist; `tests/test_ci_workflow.py` y empaquetado en verde.
- Inventario de runners (2026-12-15): había un runner Linux online en Gitea para la CI automática (sin runners de repositorio/organización ni Windows/macOS); GitHub no tenía runners autoalojados. No se instaló ningún runner adicional.
- La CI histórica del remoto anterior quedó bloqueada por límite de gasto y no es la CI activa.

## Trabajo activo y pendientes

- Ajustes manuales de GitHub para el repositorio público:
  - aplicar los 20 topics de `docs/github-metadata.md` (actualmente no hay ninguno configurado);
  - proteger `main` con un ruleset que bloquee force-push y borrado, sin checks de estado obligatorios porque el workflow de GitHub es solo manual;
  - activar el reporte privado de vulnerabilidades (actualmente desactivado).
- Verificación real de Reflection Beam con una clave real: no hay
  `PSE_AI_API_KEY` ni `REFLECTION_API_KEY` en el entorno.
- Decisiones deliberadamente aplazadas: sin publicación en PyPI ni GitHub
  Releases, sin tags/releases nuevos (incluido `v0.12.0`) y sin CI automática en
  GitHub; la CI automática se ejecuta en Gitea y GitHub Actions sigue siendo
  solo manual.
- Configuración de Dependabot eliminada; las versiones de dependencias y los
  pins de commit de GitHub Actions se revisan y actualizan manualmente con `uv`
  y la auditoría de dependencias de la CI.
- Alcance de proveedores: `openai_compatible` no implementa streaming, API
  Responses, tool calling ni structured outputs nativos; `/models` es opcional
  y degrada con mensaje claro. En Linux sin sesión gráfica/D-Bus no hay backend
  de credenciales y se usa `PSE_AI_API_KEY`; no se guarda la clave en claro.
- Limitaciones deliberadas de `pse context`: no se ofrece salida JSON/XML y solo
  se interpreta el subconjunto seguro del `.gitignore` de la raíz (ver `CLI.md`
  y ADR-049).

## Problemas conocidos y deuda técnica

- `apply_change_set` concentra preparación, escritura y compensación; está
  cubierto por tests de fallo, pero es el punto más delicado del dominio.
- La CI automática en Gitea se ejecuta solo en Linux (un único runner Linux
  online); Windows se prueba localmente y el workflow manual de GitHub cubre
  Linux, Windows y macOS. La caché de `setup-uv` está desactivada para evitar
  dependencias no verificadas.
- `pse context` interpreta solo el subconjunto seguro del `.gitignore` de la
  raíz; si contiene negaciones, `**`, clases, escapes o no es válido lo marca
  como `no interpretado` sin simularlo.
- Migraciones sin checksum; una migración aplicada y editada no se detecta.
- El cifrado de respaldos y el salvamento de un estado actual ya inconsistente quedan fuera de alcance (documentados en `PENDING.md`).

## Decisiones recientes

- **ADR-031 a ADR-034:** suites versionadas, verificación determinista, rollback compensado y exportación con manifiesto.
- **ADR-035:** entradas de conocimiento como Markdown versionado en `ArtifactStore`.
- **ADR-036:** búsqueda FTS5 opcional con alternativa determinista y sin embeddings.
- **ADR-037:** paquete de contexto aprobado como única vía al proveedor.
- **ADR-038:** borrado lógico de proyectos y artefactos compartidos.
- **ADR-039:** IA de conocimiento solo con paquete aprobado.
- **ADR-040:** backup consistente con la API de SQLite antes de migrar.
- **ADR-041:** versión única y recursos empaquetados con Hatchling.
- **ADR-042:** estabilidad por causa raíz, orden aleatorio y paralelización.
- **ADR-043:** diagnóstico de solo lectura y reparación explícita.
- **ADR-044:** licencia MIT.
- **ADR-045:** respaldo completo ZIP con manifiesto y restauración recuperable.
- **ADR-046:** actualización a Textual 8.2.8 con shim de tests.
- **ADR-047:** acciones de CI fijadas por SHA, runners explícitos y auditoría en CI.
- **ADR-048:** evitar la doble carga inicial al reanudar pantallas en Textual 8.
- **ADR-049:** `pse context` de solo lectura con Markdown determinista, reutilización de límites/redacción/rutas y secretos no incluibles.
- **ADR-050:** proveedor `openai_compatible` aislado, validación estricta de URL, perfil no secreto, almacén `keyring` con allowlist segura y resolución entorno/configuración > almacén > ninguna.
- **ADR-051:** interfaz con inglés principal y español seleccionable con catálogos de idioma empaquetados.
- **ADR-052:** paquetes de contexto de escaneo de proyecto y contexto del orquestador con puerta.

Detalle completo en [`DECISIONS.md`](DECISIONS.md).

## Próximos pasos

1. Completar los ajustes manuales de GitHub solo del propietario: aplicar los 20 topics, proteger `main` con un ruleset que bloquee force-push y borrado (sin checks de estado obligatorios) y activar el reporte privado de vulnerabilidades.
2. Verificar Reflection Beam con una cuenta/clave real y documentar retención y cuotas.
3. Mantener aplazadas la publicación en PyPI/GitHub Releases y los tags/releases nuevos hasta autorización expresa; mantener GitHub Actions solo manual con la CI automática en Gitea.

## OpenCode Sessions

### 2026-12-14 - Fase 8: Project Knowledge

`OpenCode historical session`

### 2026-12-14 - Fase 9: Endurecimiento y preparación de lanzamiento

Sesión activa de OpenCode; commits locales sin push.

### 2026-12-15 - Fase 10: Preparación de lanzamiento y CI remota

`OpenCode historical session` (remoto GitHub histórico, tag `v0.8.1` y CI remota en verde; después archivado por límite de gasto).

### 2026-12-15 - Fase 11: Migración a Gitea y versión 0.8.2

`OpenCode historical session` (CI Gitea, versión 0.8.2; historial no reescrito).

### 2026-12-16 - Fase 12: `pse context` y CLI documentada (0.9.0)

Sesión activa de OpenCode; comando `pse context`, `docs/CLI.md`, ADR-049, versión 0.9.0 y tag `v0.9.0` tras CI en verde.

### 2026-12-17 - Fase 13: proveedor genérico y clave segura (0.10.0)

Sesión activa de OpenCode; proveedor `openai_compatible`, almacén `keyring`, comandos `pse provider`, ADR-050, `docs/PROVIDERS.md`, versión 0.10.0 y tag `v0.10.0` tras CI en verde.

### 2026-12-21 - Limpieza documental tras la publicación pública (0.12.0)

Sesión activa de OpenCode; repositorio público de GitHub reflejado en estado del proyecto, pendientes, roadmap y metadatos de GitHub; run histórico 150 cancelado; consentimiento de contexto implementado; Fase 15 (0.12.0); configuración de Dependabot eliminada con revisión manual de dependencias con `uv`/auditoría de CI; identificados los ajustes manuales de GitHub y la verificación real de Reflection.

## Documentación relacionada

- [`USAGE_GUIDE.md`](USAGE_GUIDE.md): guía práctica de uso diario en Windows, ejemplos reales, atajos, configuración, copias y solución de problemas.
- [`PROVIDERS.md`](PROVIDERS.md): proveedores, `openai_compatible`, validación de URL, comandos `pse provider`, almacén de credenciales y verificación.
- [`CLI.md`](CLI.md): instalación global, comandos, opciones, códigos de salida y `pse context`.
- [`USER_GUIDE.md`](USER_GUIDE.md): flujos de la TUI y uso de la CLI.
- [`SKILL_SUITE.md`](SKILL_SUITE.md): dominio, validación, impacto, change sets,
  exportación y TUI de suites.
- [`ARCHITECTURE.md`](ARCHITECTURE.md): capas, arranque y persistencia.
- [`ROADMAP.md`](ROADMAP.md): fases y correspondencia con el contrato.
- [`QUALITY_GATES.md`](QUALITY_GATES.md): puertas y resultados de validación.
- [`PENDING.md`](PENDING.md): pendientes explícitos y deuda técnica.
