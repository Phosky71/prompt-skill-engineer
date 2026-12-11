# Roadmap

## Correspondencia de numeración

El contrato de ejecución denomina **Fase 1 — cimentación técnica** a la base ejecutable. El roadmap histórico del repositorio llamaba a ese mismo trabajo **Phase 0 — Repository foundation** y reservaba **Phase 1** para el motor de entrevista. Para no reescribir la historia del proyecto:

- **Phase 0** = Fase 1 del contrato = cimentación técnica. **Completada.**
- **Fase 2 del contrato** = "Phase 0.5 — Artifact store and consolidation". **Completada.**
- **Phase 1** y siguientes = fases funcionales posteriores. **No implementadas.**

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

## Phase 1 — Persistent interview engine

- [ ] Proyectos y sesiones de entrevista.
- [ ] Historial de mensajes y reanudación.
- [ ] Lógica de especificación viva (el almacenamiento base ya existe desde Fase 2).
- [ ] Flujo adaptativo de preguntas y llamadas al proveedor.
- [ ] Puntos de guardado explícitos y recuperación.

## Phase 2 — Prompt Architect

- [ ] Esquema de brief de prompt.
- [ ] Análisis de huecos y ambigüedades.
- [ ] Generación y revisión de prompts.
- [ ] Exportación Markdown e historial de versiones.

## Phase 3 — Skill Architect

- [ ] Perfil de formato de skill y salida portable.
- [ ] Metadatos, instrucciones, ejemplos y validación.
- [ ] Entrevista de creación y revisión.

## Phase 4 — Import and Skill Optimizer

- [ ] Importación individual y de directorios/ZIP.
- [ ] Análisis estructural estático.
- [ ] Hallazgos con evidencia y severidad.
- [ ] Propuesta de parche/diff, aprobación y rollback.

## Phase 5 — Skill Suite Architect

- [ ] Manifiesto de suite y grafo de dependencias.
- [ ] Contratos y convenciones compartidas.
- [ ] Análisis de impacto y compatibilidad.
- [ ] Validación conjunta y change sets.

## Phase 6 — Knowledge and lifecycle

- [ ] Base de conocimiento por proyecto.
- [ ] Trazabilidad entre artefactos.
- [ ] Integración Git, snapshots y comparaciones avanzadas.

## Política

No se implementan todas las fases a la vez. Cada fase debe tener criterios de aceptación, tests, documentación y un commit revisable. Nunca se hace `push` a un remoto sin autorización explícita del usuario.
