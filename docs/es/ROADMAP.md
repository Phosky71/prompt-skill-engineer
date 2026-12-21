# Roadmap

[English](../ROADMAP.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

## Correspondencia de numeración

El contrato de ejecución denomina **Fase 1 — cimentación técnica** a la base ejecutable. El roadmap histórico del repositorio llamaba a ese mismo trabajo **Phase 0 — Repository foundation** y reservaba **Phase 1** para el motor de entrevista. Para no reescribir la historia del proyecto:

- **Phase 0** = Fase 1 del contrato = cimentación técnica. **Completada.**
- **Fase 2 del contrato** = "Phase 0.5 — Artifact store and consolidation". **Completada.**
- **Fase 3 del contrato** = "Phase 1 - Persistent interview engine". **Completada.**
- **Fase 4 del contrato** = generación, revisión y optimización de prompts. **Completada.**
- **Fase 5 del contrato** = "Phase 3 - Skill Architect". **Completada.**
- **Fase 6 del contrato** = "Phase 4 - Import and Skill Optimizer". **Completada.**
- **Fase 7 del contrato** = "Phase 5 - Skill Suite Architect". **Completada.**
- **Fase 8 del contrato** = "Phase 6 - Knowledge and lifecycle". **Completada en su alcance de conocimiento por proyecto.**
- **Fase 9 y 9.1 del contrato** = endurecimiento, empaquetado, respaldos completos, licencia MIT y actualización de Textual. **Completadas**; la CI remota se completó en Fase 10.
- **Fase 10 del contrato** = preparación de lanzamiento y primera CI remota. **Completada históricamente**; el remoto anterior se archivó y su CI quedó bloqueada por límite de gasto. La CI automática activa se ejecuta en Gitea (Fases 11, 12 y 15); el workflow de GitHub Actions es solo manual (`workflow_dispatch`).

## Phase 0 — Repository foundation — COMPLETADA

- [x] Paquete `src/pse` con capas `domain`, `application`, `infrastructure`, `intelligence`, `interface`.
- [x] Configuración Pydantic con precedencia documentada y secretos enmascarados.
- [x] Logging con rotación, consola opt-in y redacción de secretos.
- [x] Jerarquía de errores y pantalla de error global en la TUI.
- [x] Modelos de dominio iniciales y puertos de repositorio.
- [x] SQLite con claves foráneas, WAL, transacciones y migraciones versionadas idempotentes.
- [x] Repositorios SQLite para proyectos, sesiones, artefactos y versiones.
- [x] Contrato neutral de IA, registro de proveedores, `fake` y adaptador Reflection Beam sin streaming.
- [x] Shell Textual con menú de siete secciones, navegación por teclado y pantallas de pendiente.
- [x] Tests unitarios, de integración SQLite y de TUI con pilot.
- [x] Documentación de arquitectura, configuración, Reflection, dominio y pendientes.

Criterios de aceptación verificados en `docs/QUALITY_GATES.md` y en el informe de la fase.

## Fase 2 del contrato — Consolidación y almacén versionado — COMPLETADA

- [x] Matriz de Python 3.11, 3.12, 3.13 y 3.14 con tests, ruff, format y mypy.
- [x] `uv.lock` reproducible y workflow de CI por matriz (solo configuración; sin push).
- [x] Hook privado de Textual encapsulado en `interface/textual_compat.py`, con test de contrato y fallback.
- [x] Puertos con `update`, `delete`, paginación `Page`, versiones append-only y recuperación de sesiones.
- [x] `ArtifactStore` con archivos normales, snapshots, SHA-256, tamaño, autor, origen y motivo.
- [x] Escritura atómica con temporales, `os.replace`, journal y reconciliación; tests de fallo simulado.
- [x] Integridad de snapshots y archivo canónico; detección de alteraciones externas.
- [x] Protección de rutas, nombres reservados y symlinks fuera de la raíz.
- [x] Diff de solo lectura y reversión como versión nueva.
- [x] `SpecificationState` persistido por sesión y `SessionRecoveryService`.
- [x] Migración 2 desde el esquema de Fase 1 con datos, sin tocar la migración 1.
- [x] History & Versions funcional en la TUI (solo lectura: artefactos, versiones, contenido y diff).
- [x] Script manual de datos de demostración.
- [x] Documentación de almacén, arquitectura, dominio, configuración, pendientes y changelog.

## Fase 3 del contrato — Motor de entrevista adaptativa — COMPLETADA

- [x] Proyectos y sesiones de entrevista persistentes.
- [x] Turnos de usuario y assistant con historial, reanudación y trazabilidad (`provider`, `model`, `request_id`, tokens).
- [x] Especificación viva con dimensiones configurables como datos, confianza y procedencia.
- [x] Preguntas adaptativas, contradicciones y cambios como entidades persistidas.
- [x] Contrato JSON Pydantic, reparación acotada y validación semántica en la aplicación.
- [x] Suficiencia determinista y cierre forzado como "cerrada con pendientes".
- [x] Contexto mínimo: idea, especificación, preguntas/contradicciones abiertas e historial acotado.
- [x] Plantillas versionadas como recursos del paquete y idioma configurable.
- [x] Persistencia atómica por turno, reanudación y turnos fallidos recuperables.
- [x] Especificación guardada como Markdown versionado mediante `ArtifactStore`; sin prompt final.
- [x] Migración 3 desde el esquema 2 con datos, sin tocar migraciones anteriores.
- [x] Prompt Engineering funcional en la TUI: lista, nueva entrevista, panel en vivo, actividad/cancelación y cierre.
- [x] Tests de dominio, repositorios, motor, adversarios, cancelación, reanudación y smoke de TUI.
- [x] Documentación del motor, arquitectura, dominio, configuración, decisiones y calidad.

## Fase 4 del contrato — Generación, revisión y optimización de prompts — COMPLETADA

- [x] Refactor del motor de entrevista en módulos cohesivos (<400 líneas por módulo) sin cambiar la API pública.
- [x] Generación desde especificación cerrada con plantilla versionada, validación Pydantic y reparación acotada.
- [x] Trazabilidad sección → elementos de especificación; advertencias por inferidos y pendientes.
- [x] Linter determinista de estructura, longitud, marcadores, variables, duplicación, contradicciones y seguridad.
- [x] Revisión IA con ubicaciones validadas y combinación en un informe con origen por hallazgo.
- [x] Propuestas revisables con diff, detección de propuestas obsoletas/ambiguas y solapamientos.
- [x] Aplicación atómica como nueva versión, revalidación determinista y límite de iteraciones.
- [x] Edición manual detectada y adoptada como versión nueva; exportación explícita sin sobrescritura silenciosa.
- [x] Migración 4 desde el esquema 3 con datos y reconciliación de generaciones/iteraciones interrumpidas.
- [x] Workspace de prompt en la TUI: generar, revisar, proponer, aceptar/rechazar, aplicar, exportar, historial y cancelar.
- [x] `fake` determinista para generación/revisión y guiones por escenario; tests adversarios y escenarios de referencia.
- [x] Documentación de generación, arquitectura, dominio, configuración, decisiones, pendientes y calidad.

## Phase 2 — Prompt Architect — COMPLETADA

- [x] Motor de entrevista y especificación viva (Fase 3 del contrato).
- [x] Generación y revisión del prompt final a partir de la especificación.
- [x] Optimización revisable con diff y versionado.
- [x] Exportación Markdown e historial de versiones.

## Fase 5 del contrato - Skill Architect - COMPLETADA

- [x] Entrevista de skill con dimensiones y secciones propias, suficiencia determinista y cierre con pendientes.
- [x] Generación estructurada validada, reparación acotada y trazabilidad a la especificación.
- [x] Artefacto compuesto versionado atómicamente en un manifiesto JSON canónico con hash por archivo.
- [x] Linter determinista de estructura, cobertura, trazabilidad, duplicación, placeholders y riesgos en scripts.
- [x] Revisión combinada, propuestas con diff, obsolescencia/solapamiento, aplicación atómica y revalidación.
- [x] Exportación a `SKILL.md` y recursos relativos, con rutas seguras y confirmación de sobrescritura.
- [x] Migración 5 desde el esquema 4 con datos y recuperación de generaciones/iteraciones interrumpidas.
- [x] `SkillCreationScreen` y `SkillWorkspaceScreen` en la TUI, con generar, revisar, proponer, aplicar, exportar e historial.
- [x] `fake` determinista para entrevista/generación/revisión de skills y escenarios de referencia.
- [x] Documentación de formato, arquitectura de skill, configuración, decisiones, pendientes y calidad.

## Fase 6 del contrato - Skill Optimizer - COMPLETADA

- [x] Importación segura de directorios y `SKILL.md` suelto, con informe, límites, hashes y sin seguir symlinks.
- [x] Copia compuesta versionada, inmutable en v1, con detección de duplicados y reimportación sin sobrescritura.
- [x] Sesiones `role=skill_optimization` y migración 6 desde el esquema 5 con datos.
- [x] Análisis determinista ampliado: estructura, ambigüedad, contradicción, redundancia, responsabilidades, dependencias y seguridad.
- [x] Análisis IA validado, reparación acotada, descarte de ubicaciones falsas, deduplicación y defensa contra inyección.
- [x] Propuestas con diff, categoría, impacto, riesgo, obsolescencia, solapamiento y garantías de preservación.
- [x] Aplicación atómica como versión nueva, revalidación con confirmación de regresión y comparación con el original.
- [x] Exportación segura con confirmación reforzada para el directorio original y verificación de ida y vuelta.
- [x] Recuperación de importaciones, análisis e iteraciones interrumpidas.
- [x] TUI completa de Skill Optimization, filtros y smoke headless; Project Knowledge quedó pendiente y se completó en la Fase 8.
- [x] Corpus de cinco skills defectuosas, pruebas adversarias y documentación.

## Phase 3 — Skill Architect

- [x] Perfil de formato de skill y salida portable.
- [x] Metadatos, instrucciones, ejemplos y validación.
- [x] Entrevista de creación y revisión.

## Phase 4 — Import and Skill Optimizer

- [x] Importación individual de directorio y de `SKILL.md` suelto.
- [x] Análisis estructural estático y asistido por IA.
- [x] Hallazgos con evidencia, severidad y ubicación.
- [x] Propuesta de parche/diff, aprobación, aplicación atómica y comparación.
- [ ] Importación de ZIP/URL (fuera de alcance de la Fase 6).

## Phase 5 — Skill Suite Architect

- [x] Manifiesto de suite y grafo de dependencias.
- [x] Contratos y convenciones compartidas.
- [x] Análisis de impacto y compatibilidad.
- [x] Validación conjunta y change sets.
- [x] Exportación a directorios OpenCode + manifiesto PSE y TUI de gestión.

## Fase 7 del contrato - Skill Suite Architect - COMPLETADA

- [x] Dominio de suite: miembros con pin, dependencias, contratos, interfaces, convenciones, versiones, revisiones, impacto y change sets.
- [x] Migración 7 con `skill_suites`, `skill_suite_versions`, `skill_suite_reviews`, `skill_suite_impacts` y `skill_suite_changes`.
- [x] Grafo determinista con ciclos canónicos, orden topológico, dependencias directas/indirectas y detección de puntos únicos de fallo.
- [x] Validación conjunta: IDs, pins, colisiones, contratos, interfaces, convenciones, responsabilidades, dependencias en texto, linter individual y propagación de seguridad.
- [x] Impacto determinista sobre propuestas aceptadas, con clasificación `compatible` / `potentially_incompatible` / `incompatible` y confirmaciones.
- [x] Cambios coordinados todo-o-nada con versión nueva de suite, rollback compensado y reconciliación de estados `applying`.
- [x] Exportación segura con `pse-suite.json`, backup/restauración y verificación SHA-256.
- [x] TUI de Skill Suite Management con lista, creación, workspace, editor JSON, validación, impacto, change sets, exportación, reversión e historial.
- [x] Corpus de suites defectuosas y sanas, adversariales de IA, escenarios de impacto, recuperación y smoke headless.
- [x] Documentación de suite, configuración, dominio, decisiones, changelog y calidad.

## Phase 6 — Knowledge and lifecycle — COMPLETADA EN SU ALCANCE POR PROYECTO

- [x] Base de conocimiento por proyecto con entradas versionadas, búsqueda, paquetes de contexto aprobados, registro de envíos, importación, análisis, propuestas y exportación.
- [x] Trazabilidad entre artefactos y uso de contexto aprobado.
- [x] Snapshots y comparaciones mediante el almacén de artefactos e History & Versions.
- [x] La integración directa con repositorios Git es un no-objetivo deliberado del alcance de conocimiento por proyecto (aplazada por decisión).

## Fase 9 - Endurecimiento y preparación de lanzamiento - COMPLETADA

- [x] Estabilidad de la suite: orden aleatorio, paralelización y corrección de carreras.
- [x] Recursos empaquetados, versión única, wheel/sdist e instalación limpia 3.11–3.14.
- [x] Migraciones desde los esquemas 1–8 con integridad, rechazo de bases futuras y backups.
- [x] `pse doctor` de solo lectura, `pse backup` y `pse restore`.
- [x] Seguridad: reglas `S`, auditoría de dependencias, permisos, logs y arquitectura.
- [x] CI endurecida con matriz de SO, build, instalación limpia y job opt-in de Reflection.
- [x] README de usuario, guía de usuario, proceso de lanzamiento y ADRs.

## Fase 9.1 - Licencia MIT, respaldos completos, cobertura y Textual - COMPLETADA

- [x] Licencia MIT con titular y año, declarada con PEP 639 y verificada en wheel/sdist.
- [x] Respaldo completo ZIP con base, artefactos y manifiesto; detección de inconsistencia concurrente y rotación.
- [x] Restauración validada antes de tocar nada, `pre-restore` completo, journal de recuperación, reconciliación y migración de esquemas anteriores.
- [x] Compatibilidad con respaldos `.sqlite3`/`--db-only` con avisos; `doctor` informa tipo y fecha del último respaldo.
- [x] Cobertura 96,10 % (margen +1,10 sobre el umbral de 95 %), tests adversariales de respaldo y volumen.
- [x] Evaluación aislada de Textual 8.2.8 en 3.11–3.14 y actualización de rango con shim de tests.
- [x] Versión 0.8.1, documentación y `uv.lock` coherentes.
- [x] Ejecución real inicial de CI y tag `v0.8.1` (Fase 10).
- [x] Repositorio público en GitHub en `https://github.com/Phosky71/prompt-skill-engineer`; la publicación en PyPI/GitHub Releases y los tags nuevos están deliberadamente aplazados por decisión del propietario.

## Fase 10 - Preparación de lanzamiento y primera ejecución de CI remota - REMOTO COMPLETADO

- [x] Acciones de CI actualizadas a versiones Node 24 y fijadas por SHA completo verificado contra etiquetas oficiales.
- [x] Workflow inicial con acciones fijadas por SHA, `persist-credentials: false` y permisos de solo lectura (histórico; sustituido por la CI Gitea en Fase 11).
- [x] Job de auditoría con `pip-audit==2.10.1` e instalación limpia de wheel y sdist en la matriz.
- [x] Test de regresión del workflow, sdist con el workflow de CI y documentación de lanzamiento actualizada.
- [x] Remoto original y tag anotado `v0.8.1` (commit `2554dc7`); posteriormente archivado localmente sin push nuevo y con CI bloqueada por límite de gasto.
- [x] Primera CI remota histórica en verde; correcciones de CRLF y de esperas de workers documentadas en el historial de Git.
- [x] Repositorio público en GitHub en `https://github.com/Phosky71/prompt-skill-engineer`; publicación en PyPI/GitHub Releases y tags nuevos deliberadamente aplazados.
- [x] Historial público conservado sin reescribir metadatos de autoría; la verificación real de Reflection y los ajustes manuales de GitHub siguen en los pendientes actuales.

## Fase 11 - Migración a Gitea y versión 0.8.2 - COMPLETADA

- [x] Copia de seguridad previa en bundle verificado fuera del árbol de trabajo; historial no reescrito y remoto GitHub anterior archivado sin push.
- [x] Gitea 1.27.3 configurado como remoto de CI automática sin guardar URLs de remotos en archivos versionados; `main` y tag `v0.8.1` (commit `2554dc7`; sin reescritura de historial).
- [x] CI migrada a `.gitea/workflows/ci.yml`; workflow duplicado anterior eliminado; matriz Linux × Python 3.11-3.14, acciones fijadas por SHA, audit, build y clean-install; Reflexión opt-in por `workflow_dispatch`.
- [x] Inventario de runners (2026-12-15): un runner Linux online en Gitea; sin runners de repositorio/organización ni Windows/macOS; GitHub no tenía runners autoalojados; no se instaló ningún runner adicional.
- [x] Referencias obsoletas de runners y del remoto anterior retiradas de workflows, docs y tests (el historial y CHANGELOG se conservan).
- [x] Versión 0.8.2 en la única fuente y `uv.lock`; README con enlaces públicos y `[project.urls]` configurado; notas de versión en `docs/RELEASE_NOTES_0.8.2.md`.
- [x] Validación local completa 3.11-3.14, cobertura, ruff, format, mypy, `uv lock --check`, build, `twine check` e instalación limpia 8/8.
- [x] El run histórico 150 del tag `v0.8.1` terminó `cancelled`; está cerrado y no requiere más acciones.
- [x] La CI automática en Gitea sigue siendo solo Linux; el workflow manual de GitHub cubre Linux, Windows y macOS alojados.
- [x] Repositorio público de GitHub, URLs públicas del proyecto y publicación en PyPI/GitHub Releases/tags nuevos deliberadamente aplazados; los ajustes manuales de GitHub y la verificación real de Reflection siguen en los pendientes actuales.

## Fase 12 - `pse context` y CLI documentada (0.9.0) - COMPLETADA

- [x] Comando `pse context [RUTA]` de solo lectura con salida Markdown UTF-8 por `stdout` o `--output`/`--force`.
- [x] Opciones `--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`, `--include`/`--exclude` repetibles, `--tree-only`, `--no-tree` y `--no-date`, con valores por defecto reutilizados de `ImportLimits`.
- [x] Cabecera, árbol, omitidos con motivo, secretos enmascarados y contenidos con lenguaje y vallas seguras; prioridad de contexto y truncado explícito.
- [x] Garantías de seguridad con tests: solo lectura, sin ejecución, sin red ni proveedor/configuración, secretos no incluibles y enmascarados, `.gitignore` de raíz con subconjunto seguro, symlinks/junctions no seguidos, rutas seguras, binarios y lectura acotada, UTF-8 tolerante y códigos de salida 0/2/3/4/5/6/7.
- [x] `docs/CLI.md` en español con ayuda real de todos los comandos, instalación global/actualización/desinstalación/`--editable`, CMD/PowerShell, `PSE_*` (`set`/`setx`), `doctor`/`backup`/`restore`, `pse context` y solución de problemas; enlazado desde README y `USER_GUIDE.md`.
- [x] README, `USER_GUIDE.md`, `CHANGELOG.md`, ADR-049, `PENDING.md`, `ROADMAP.md`, `project-state.md`, `ARCHITECTURE.md`, `CONFIGURATION.md`, `RELEASE.md`, `QUALITY_GATES.md` y `RELEASE_NOTES_0.9.0.md` actualizados.
- [x] Versión 0.9.0, lockfile verificado, matriz local 3.11–3.14, cobertura ≥96 %, build/twine, instalación limpia de wheel y sdist en las cuatro versiones con smoke de `pse context` desde otro directorio.
- [x] CI de Gitea en `main` en verde cuatro veces y tag anotado `v0.9.0` creado y subido tras la CI en verde.
- [x] Decisión de alcance deliberada: la salida JSON/XML y el `.gitignore` completo/anidado en `pse context` quedan fuera de alcance del contrato actual (ver `PENDING.md`).

## Fase 13 - Proveedor `openai_compatible` y almacén de credenciales (0.10.0) - COMPLETADA

- [x] Proveedor `openai_compatible` solo Chat Completions sin streaming y `GET /models` opcional para verificación; `fake` y `reflection` intactos.
- [x] Configuración no secreta `PSE_AI_PROVIDER`, `PSE_AI_BASE_URL`, `PSE_AI_MODEL` con perfil `provider.json` bajo la precedencia actual; validación estricta de URL, TLS siempre verificado, sin redirecciones, timeout y respuesta acotados.
- [x] Almacén `keyring` con servicio `pse`, usuario estable por perfil, solo backends seguros, resolución entorno/configuración > almacén > ninguna y ausencia de la clave en logs, excepciones, `repr`, informes, SQLite, archivos y salida.
- [x] Comandos `pse provider set|show|clear` con entrada oculta/`--key-stdin`, confirmación textual de host nuevo y `--yes`; `doctor` y `doctor --verify-provider` con host, modelo, origen, backend, tres peticiones mínimas y degradación de `/models`.
- [x] Tests sin red con `httpx.MockTransport` y keyring en memoria, cobertura ≥96 %, smoke de `pse provider show` y `pse context` en instalación limpia, documentación `docs/PROVIDERS.md` y ADR-050, versión 0.10.0, CI en verde y tag anotado `v0.10.0` tras la verificación.
- [x] Decisiones de alcance deliberadas: la verificación real de Reflection sigue como pendiente actual; streaming/Responses/tools nativos, publicación en PyPI/GitHub Releases, tags nuevos y runners automáticos Windows/macOS quedan fuera de alcance o aplazados.

## Fase 14 - Interfaz con inglés principal y español seleccionable (0.11.0) - COMPLETADA

- [x] Inglés por defecto con español seleccionable mediante `--language {en,es}`, `PSE_LANGUAGE`, `.env`/`pse.toml`, idioma persistido en `provider.json` y `pse language show|set {en,es}`.
- [x] Catálogos JSON empaquetados en `pse/locales/` con claves estables, marcadores con nombre, fallback a inglés y logging seguro; ADR-051.
- [x] Plantillas, preguntas de entrevista, linters, boilerplate de exportación, `pse context` y Settings siguen el idioma activo; el contenido guardado no se reescribe; sin migración de esquema.
- [x] Documentación bilingüe, renombrado `docs/USAGE_GUIDE.md`, español en `docs/es/` y `README.es.md`, separación público/interno y posicionamiento del repositorio.
- [x] Tests de paridad, claves huérfanas, literales de interfaz estáticos, CLI/TUI/contexto bilingües, sincronización de docs y enlaces; matriz local 3.11–3.14 e instalación limpia de wheel/sdist con smoke bilingüe.

## Fase 15 - Paquetes de contexto de escaneo de proyecto y versión 0.12.0 - COMPLETADA

- [x] Paquetes de contexto de escaneo de proyecto construidos con el escáner determinista sin fecha y de solo lectura `pse context`, con presupuestos estrictos de caracteres/tokens, etiqueta de origen, SHA-256 del escaneo y hash del paquete; la pantalla de paquete de contexto de Project Knowledge acepta una carpeta local opcional del proyecto.
- [x] La migración de esquema 9 añade columnas de metadatos de origen sin modificar migraciones anteriores y migra bases de esquema 8 tras un respaldo previo verificado.
- [x] El contexto aprobado llega a entrevistas (incluido el primer turno), generación y revisión de prompts/skills y análisis de optimización de skills mediante la puerta de contexto validada; los registros de envío siguen siendo solo de metadatos.
- [x] Documentación y tests bilingües; versión 0.12.0, esquema SQLite 9 y Python 3.11-3.14.
- [x] Limpieza documental del repositorio público de GitHub; configuración de Dependabot eliminada con revisión manual de dependencias con `uv` y auditoría de CI.
- [x] La CI automática sigue en Gitea; el workflow de GitHub Actions es solo manual con jobs alojados para Linux, Windows y macOS.
- [ ] Los pendientes actuales se limitan a ajustes manuales de GitHub solo del propietario (topics, protección de `main`, reporte privado de vulnerabilidades) y a la verificación real de Reflection con una clave real.

## Política

No se implementan todas las fases a la vez. Cada fase debe tener criterios de aceptación, tests, documentación y un commit revisable. Nunca se hace `push` a un remoto sin autorización explícita del usuario.
