# Changelog

Todos los cambios relevantes del proyecto se documentan aquí. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el versionado semántico.

## [Unreleased]

## [0.6.0] - 2026-12-12

### Añadido

- Skill Optimizer: importación segura de directorios y `SKILL.md` suelto, con informe, límites, hashes y sin seguir symlinks.
- Copia compuesta versionada e inmutable en v1, detección de duplicados/cambios y reimportación sin sobrescritura.
- Migración 6: `sessions.role`, `skill_imports`, `skill_analyses` y metadatos de preservación en propuestas.
- Análisis determinista ampliado: estructura, ambigüedad, contradicciones, redundancia, responsabilidades, dependencias y seguridad.
- Análisis IA validado con descarte de ubicaciones falsas, reparación acotada, deduplicación y defensa contra inyección.
- Propuestas con categoría, impacto, riesgo, obsolescencia, solapamiento y confirmación explícita de alto impacto.
- Aplicación atómica como versión nueva, revalidación con confirmación de regresión y comparación con el original.
- Exportación con confirmación reforzada del directorio de origen y verificación de ida y vuelta.
- Recuperación de importaciones y análisis interrumpidos.
- TUI de Skill Optimization: lista, importador con vista previa, workspace, filtros, propuestas, comparación y exportación.
- Corpus de cinco skills defectuosas, pruebas adversarias y escenarios de importación.

### Cambiado

- Versión del proyecto a 0.6.0.
- Skill Optimization deja de ser una sección pendiente.
- El frontmatter de skills se documenta según la verificación de OpenCode: opcional, con ID derivado de la ruta.
- El workspace de Prompt y Skill Creation reutiliza componentes de presentación compartidos.

### Seguridad

- El contenido importado se trata como datos y nunca se ejecuta; test de arquitectura ampliado.
- Los secretos se enmascaran en UI, logs, hallazgos y contexto enviado al proveedor.
- Exportar al directorio original exige confirmación explícita.
- Las propuestas que debilitan seguridad o cambian metadatos protegidos requieren confirmación.

### Pruebas

- 355 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 6 desde el esquema 5 con datos, corpus de skills, adversariales y smoke headless de Skill Optimization.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.5.0] - 2026-12-12

### Añadido

- Skill Architect: entrevista propia con dimensiones y secciones de skill, suficiencia determinista y persistencia por turno.
- Generación estructurada de skills con validación de secciones, cobertura, rutas, recursos y scripts inertes.
- Artefacto compuesto versionado atómicamente en `skills/<session_id>/manifest.json`, con hash por archivo.
- Linter determinista de estructura, cobertura, trazabilidad, duplicación, placeholders, secretos y riesgos en scripts.
- Revisión combinada (linter + IA), propuestas con diff, detección de obsolescencia/solapamiento y revalidación.
- Exportación a archivos editables `SKILL.md` + `references/`, `templates/` y `scripts/`, con confirmación de sobrescritura.
- Migración 5: `sessions.kind` y tablas `skill_generations`, `skill_reviews`, `skill_proposals` y `skill_iterations`.
- Recuperación de generaciones e iteraciones de skill interrumpidas.
- `SkillCreationScreen` y `SkillWorkspaceScreen` en la TUI, con generación, revisión, propuestas, aplicación, exportación e historial.
- Proveedor `fake` determinista para entrevista, generación y revisión de skills.

### Cambiado

- Versión del proyecto a 0.5.0.
- `SessionKind` distingue sesiones de prompt y de skill; las sesiones antiguas siguen siendo `prompt`.
- El menú principal habilita **Skill Creation** y conserva el flujo de Prompt Engineering.

### Seguridad

- Los scripts de skill se tratan como datos y nunca se ejecutan.
- Las rutas de recursos se validan contra traversal y nombres reservados.
- La exportación rechaza archivos, symlinks y sobrescritura sin confirmación explícita.
- La edición manual del manifiesto se adopta como versión nueva; no se sobrescribe silenciosamente.

### Pruebas

- 305 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 5 desde el esquema 4, escenarios de referencia, pruebas adversarias y smoke de la TUI de skill.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.4.0] - 2026-12-12

### Añadido

- Generación de prompts desde una especificación cerrada, con salida JSON validada, reparación acotada y error normalizado.
- Plantilla de secciones versionada como recurso y trazabilidad sección → elementos de especificación.
- Advertencias por elementos inferidos o pendientes y bloqueo de pendientes como hechos.
- Linter determinista de estructura, longitudes, marcadores, variables, duplicación, contradicciones y seguridad.
- Revisión IA con validación de ubicaciones, descarte de hallazgos inválidos e informe combinado con origen.
- Propuestas de optimización con diff, aceptación/rechazo, detección de propuestas obsoletas o ambiguas y solapamientos.
- Aplicación atómica como nueva versión, revalidación determinista y límite configurable de iteraciones.
- Detección de edición externa y adopción explícita como versión nueva.
- Exportación a ruta elegida, con validación de directorio/symlink y sin sobrescritura silenciosa.
- Migración 4 para generaciones, informes, propuestas e iteraciones, probada desde el esquema 3 con datos.
- Reconciliación al arrancar para generaciones e iteraciones interrumpidas.
- Workspace de prompt en la TUI: generar, revisar, proponer, aceptar/rechazar, aplicar, exportar, historial y cancelación.
- `fake` determinista para generación y revisión, con guiones por escenario.
- Refactor del motor de entrevista en módulos cohesivos (`base`, `validation`, `prompting`, `turn_operations`, `state_operations`, `markdown`).

### Cambiado

- Versión del proyecto a 0.4.0.
- Prompt Engineering incluye el flujo completo de Prompt Architect (F5 desde una entrevista cerrada).
- El proveedor de prompt se construye al arrancar sin hacer peticiones; la UI muestra el proveedor activo.

### Seguridad

- El modelo solo propone JSON; la aplicación valida referencias, secciones, cobertura y transiciones.
- Los datos de especificación y prompt se escapan antes de entrar en las plantillas.
- El linter marca secretos, comandos y exfiltración como advertencias; el contenido nunca se ejecuta.
- La exportación rechaza directorios, symlinks y sobrescritura sin confirmación explícita.
- La edición manual no destruye historial: se adopta como versión nueva.

### Pruebas

- 278 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 4 desde el esquema 3, escenarios de referencia, pruebas adversarias y smoke completo de la TUI.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.3.0] - 2026-12-11

### Añadido

- Motor de entrevista adaptativa del Prompt Architect con sesiones, turnos, preguntas, contradicciones y cambios persistidos.
- `SpecificationItem` con dimensión, confianza y turno de origen; dimensiones configurables como datos y reglas de transición.
- Suficiencia determinista por cobertura obligatoria, contradicciones abiertas y pendientes críticos; cierre forzado como "cerrada con pendientes".
- Contrato `InterviewModelOutput` con Pydantic, reparación acotada y validación semántica en la aplicación.
- Puerto `InterviewModel` y adaptador `ProviderInterviewModel` sobre el proveedor de IA existente.
- Plantillas versionadas como recursos del paquete, idioma configurable y contexto mínimo con historial acotado.
- Persistencia atómica por turno, turnos fallidos reintentables, trazabilidad de proveedor/modelo/tokens/request id y reanudación.
- Especificación guardada como Markdown versionado mediante `ArtifactStore`; no se genera el prompt final.
- Migración 3 (`interview_sessions`, `interview_turns`, `interview_questions`, `interview_contradictions`) desde el esquema 2 con datos.
- Pantalla **Prompt Engineering**: lista de sesiones, nueva entrevista con idea multilínea, conversación y panel de especificación en vivo, actividad/cancelación, confirmación/rechazo, reintento, guardado y cierre.
- Configuración `PSE_INTERVIEW_LANGUAGE`, `PSE_INTERVIEW_HISTORY_LIMIT`, `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` y `PSE_INTERVIEW_MAX_CRITICAL_PENDING`.

### Cambiado

- Versión del proyecto a 0.3.0.
- El menú muestra Prompt Engineering como disponible; el resto de módulos funcionales sigue pendiente.
- El proveedor de entrevista se construye al arrancar sin hacer peticiones; si falta la clave, la UI lo indica y permite reintentar la configuración.
- El proveedor fake incorpora un guion determinista de entrevista activado por la marca `PSE_INTERVIEW`.

### Seguridad

- El modelo solo propone JSON; la aplicación valida referencias, dimensiones, transiciones y protege los ítems confirmados.
- El contenido de usuario y modelo se escapa para que no pueda cerrar los delimitadores estructurales del prompt.
- El contexto enviado se limita a idea, especificación, preguntas/contradicciones abiertas e historial acotado.
- Los turnos fallidos conservan el mensaje del usuario sin aplicar propuestas inválidas.
- La UI muestra errores seguros; el detalle queda en el log redactado.

### Pruebas

- 238 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 3 probada desde el esquema 2 con datos; flujo completo de Prompt Engineering en TUI headless.

## [0.2.0] - 2026-12-11

### Añadido

- `ArtifactStore` con archivos canónicos, snapshots inmutables, SHA-256, tamaño, autor, origen y motivo.
- Protocolo de escritura con temporales, `os.replace`, journal y reconciliación al arrancar.
- Detección de archivos ausentes/modificados y protección contra overwrite silencioso.
- Diff textual read-only y reversión como nueva versión con referencia a la versión origen.
- `Page[T]` y paginación en puertos/repositorios; `update`/`delete` de agregados.
- `SpecificationState` persistido por sesión y `SessionRecoveryService`.
- Migración 2 (columnas de versión y `session_specifications`) desde el esquema de Fase 1.
- History & Versions en la TUI: artefactos, versiones, contenido y diff, con estados vacíos y errores de integridad.
- Hook privado de Textual encapsulado en `interface/textual_compat.py`, con test de contrato y fallback.
- `uv.lock`, workflow de CI por matriz Python 3.11–3.14 y documentación de reproducibilidad.
- Script manual `scripts/create_demo_data.py` para datos de demostración aislados.
- Validación completa en Python 3.11, 3.12, 3.13 y 3.14.

### Cambiado

- Versión del proyecto a 0.2.0.
- Listados de repositorios devuelven `Page` en lugar de listas completas.
- `ArtifactVersion` añade `size_bytes`, `author` y `origin`.
- Menú: History & Versions deja de ser pendiente; el resto de módulos sigue pendiente.
- `Settings`/UI de error permiten volver desde errores de History.

### Seguridad

- Rutas de artefactos resueltas y comprobadas contra la raíz; rechazo de symlinks que escapan.
- Journals y snapshots no registrados se eliminan o cuarentenan, nunca se ejecutan.
- La UI muestra mensajes seguros; el detalle queda en el log redactado.
- El historial no se destruye: las versiones son append-only.

### Pruebas

- 192 tests pasados en cada una de las cuatro versiones de Python.
- Cobertura del 94 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- CI preparada, no ejecutada ni publicada.

## [0.1.0] - 2026-12-11

### Añadido

- Arquitectura modular `domain`, `application`, `infrastructure`, `intelligence`, `interface` con `bootstrap` como raíz de composición.
- Configuración Pydantic Settings con precedencia documentada, rutas multiplataforma, `SecretStr` y resumen enmascarado.
- Logging rotado a archivo, consola opt-in en `stderr` y formatter de redacción de secretos.
- Jerarquía de errores PSE, pantalla de error global en Textual y cierre limpio de SQLite.
- Modelos de dominio: `Project`, `Session`, `Artifact`, `ArtifactVersion`, `SpecificationItem` y `SpecificationState`.
- Puertos de repositorio con `Protocol` y adaptadores SQLite para proyectos, sesiones, artefactos y versiones.
- SQLite con claves foráneas, WAL, `synchronous=FULL`, transacciones `BEGIN IMMEDIATE` y migraciones versionadas idempotentes.
- Abstracción de proveedores de IA, registro, proveedor `fake` determinista y adaptador de Reflection Beam sin streaming.
- TUI con menú de siete secciones, navegación por teclado, pantallas de pendiente y Settings con secretos enmascarados.
- Tests unitarios, integración SQLite real y tests de TUI con pilot.
- Documentación de arquitectura, configuración, Reflection Beam, dominio, decisiones, roadmap, calidad y pendientes.

### Seguridad

- El proveedor por defecto es `fake`; no se realizan llamadas externas en Fase 1.
- Las claves se leen de entorno/`.env`, no se guardan en SQLite y se enmascaran en logs y pantallas.
- Las rutas de artefactos se validan para impedir escapes del directorio.
- El contenido importado se trata como datos y nunca se ejecuta.

### Pruebas

- 115 tests pasados.
- Cobertura del 94 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
