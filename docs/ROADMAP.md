# Roadmap

## Correspondencia de numeración

El contrato de ejecución denomina **Fase 1 — cimentación técnica** a la base ejecutable. El roadmap histórico del repositorio llamaba a ese mismo trabajo **Phase 0 — Repository foundation** y reservaba **Phase 1** para el motor de entrevista. Para no reescribir la historia del proyecto:

- **Phase 0** = Fase 1 del contrato = cimentación técnica. **Completada.**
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

## Phase 1 — Persistent interview engine

- [ ] Proyectos y sesiones de entrevista.
- [ ] Historial de mensajes y reanudación.
- [ ] Especificación viva con ítems confirmados, inferidos y pendientes.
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
