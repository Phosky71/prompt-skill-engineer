# Pendientes y deuda técnica

## Fases funcionales futuras

Todo lo que sigue está **fuera** de Fase 1 y no debe implementarse de forma anticipada. Ver `ROADMAP.md` para el detalle.

- Motor de entrevista persistente: mensajes, turnos, reanudación y especificación viva persistida.
- Prompt Architect: brief, análisis de ambigüedades, generación, revisión y exportación.
- Skill Architect: perfiles de formato, creación y validación.
- Skill Optimizer: importación, análisis estático, hallazgos y propuestas con diff.
- Skill Suite Architect: manifiesto, dependencias, contratos, impacto y validación conjunta.
- Project Knowledge e History & Versions: conocimiento persistente, comparación, reversión y trazabilidad.
- Secciones de la TUI correspondientes a esos módulos: actualmente muestran `PendingScreen`.

## Reflection Beam

Detalle y fuentes en `REFLECTION_BEAM.md`.

- Verificación con una cuenta real: modelo disponible, cuotas, retención y límites.
- Streaming SSE.
- Tool calling y structured outputs.
- Listar/consultar modelos.
- Reintentos con backoff y `Retry-After`.
- Decidir el tratamiento de `reasoning_content` ausente en historiales assistant (`Reflection-Missing-Reasoning-Strategy`).
- Caché de prompt con `x-session-affinity` / `x-session-id`.
- Mostrar la retención (`reflection-data-retention`) al usuario.
- Endpoint Anthropic-compatible (no usado).

## Deuda técnica conocida

| Elemento | Impacto | Plan |
|---|---|---|
| Hook privado `App._handle_exception` de Textual 1.x | Podría cambiar en 2.x | El rango está fijado en `<2.0`; revisar al actualizar y añadir test de regresión |
| No hay `update`/`delete` en los puertos de repositorio | Las operaciones de edición no existen todavía | Añadir en la fase que las necesite, con tests |
| `Artifact.current_version` no se incrementa automáticamente | Es solo un campo de referencia | La lógica transaccional llegará con versionado funcional |
| Listados de repositorio sin paginación | Crecimiento ilimitado en proyectos/versiones | Añadir límites y consultas paginadas cuando la UI los necesite |
| `SpecificationState` no se persiste | El modelo existe, la tabla no | Fase de entrevista |
| Migraciones sin checksum | No detectan una migración ya aplicada que se editó | Analizar checksum o inmutabilidad estricta antes de crecer |
| Sin CI configurado | Las puertas se ejecutan localmente | Añadir workflow cuando exista remoto/CI autorizado |
| Sin lockfile de dependencias | Menor reproducibilidad | Evaluar `uv.lock` al estabilizar versiones |
| Solo Python 3.14.10 validado | El rango declara ≥3.11 | Probar 3.11–3.13 en CI antes de publicar |
| Sin empaquetado/distribución | Solo instalación editable | Decidir pipx/uv/ejecutable |
| Sin tests de terminal real | El pilot headless cubre lógica de UI, no ANSI/terminal físico | Smoke manual en terminales objetivo |
| Sin consentimiento de envío de contexto | No aplica aún: no hay envíos | Diseñar UI de contexto mínimo y confirmación antes de conectar flujos |

## Criterio

Un pendiente no es una autorización para implementar una fase futura. Cada uno requiere alcance, tests y criterios propios.
