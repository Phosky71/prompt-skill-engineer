# Pendientes y deuda técnica

## Fases funcionales futuras

Todo lo que sigue está fuera de la Fase 3 y no debe implementarse de forma anticipada. Ver `ROADMAP.md`.

- Prompt Architect final: brief, análisis de ambigüedades, generación, revisión y exportación del prompt.
- Skill Architect: perfiles de formato, creación y validación.
- Skill Optimizer: importación, análisis estático, hallazgos y propuestas con diff.
- Skill Suite Architect: manifiesto, dependencias, contratos, impacto y validación conjunta.
- Project Knowledge e History avanzado: conocimiento por proyecto, comparación y trazabilidad.
- Secciones de la TUI correspondientes a esos módulos: siguen mostrando `PendingScreen`.

## Fase 3: pendientes de producto/UI

- Generación y revisión del prompt final a partir de la especificación; la Fase 3 termina deliberadamente en la especificación.
- Edición manual de ítems y confirmación/rechazo individual desde la UI; la capa de aplicación ya acepta `item_ids` en confirm/reject.
- Gestión y archivado de entrevistas desde la UI (renombrar, borrar, duplicar).
- Verificación real con Reflection Beam: no hay clave en el entorno, por lo que la integración queda **no verificada en vivo**.
- El guion por defecto del proveedor `fake` tiene tres respuestas y repite la última al agotarse; es una ayuda de test/demostración, no un entrevistador real.
- `list_interviews` filtra sesiones de entrevista después de paginar `sessions`; con sesiones no-entrevista el total mostrado podría incluir sesiones ajenas. La UI actual solo crea sesiones de entrevista.

## Fase 2: pendientes de producto/UI

- Botón o flujo de reversión desde History & Versions. `ArtifactStore.revert_version` ya existe y está testeado.
- Selección arbitraria de dos versiones para diff. La UI actual compara una versión con la anterior.
- Política de borrado/archivado de artefactos desde la UI y de limpieza de snapshots históricos. `ArtifactStore` no borra historial.
- Visor de archivos grandes y soporte explícito de binarios (actualmente texto UTF-8).
- Exportación de una versión a una ruta elegida por el usuario.

## Reflection Beam

Detalle y fuentes en `REFLECTION_BEAM.md`.

- Verificación con una cuenta real: modelo disponible, cuotas, retención y límites.
- Streaming SSE.
- Tool calling y structured outputs.
- Listar/consultar modelos.
- Reintentos con backoff y `Retry-After`.
- Tratamiento de `reasoning_content` ausente en historiales assistant.
- Caché de prompt con `x-session-affinity` / `x-session-id`.
- Mostrar la retención (`reflection-data-retention`) al usuario.
- Endpoint Anthropic-compatible.

## Deuda técnica conocida

| Elemento | Impacto | Plan |
|---|---|---|
| Hook privado `App._handle_exception`, ahora encapsulado | Podría cambiar en Textual 2.x | El contrato está aislado en `textual_compat.py`; test falla explícitamente. Revisar al actualizar. |
| CI creada pero no ejecutada | No hay evidencia de GitHub Actions real | Validar en un remoto autorizado; no se hizo push. |
| Sin lockfile de sistema operativo ni de herramientas | `uv.lock` cubre Python; no fija el runner | Añadir pin de runner/acciones si se publica CI. |
| Versiones append-only, sin delete | No se puede purgar historial por API | Decisión deliberada; si se necesita, diseñar archivado/purga con auditoría. |
| Lock de escritura solo por proceso | Dos procesos podrían competir por el mismo artefacto | SQLite/unique detectan conflictos; evaluar lock de sistema o single-instance. |
| La integridad del archivo canónico se comprueba en get/verify/save/UI, no en cada listado | Un cambio externo no se muestra en el listado hasta abrir/verificar | Añadir estado de integridad al listado si el coste se acepta. |
| Contenido UTF-8 en memoria | Archivos muy grandes consumen memoria | Streaming/lectura acotada en una fase posterior. |
| Migraciones sin checksum | Una migración ya aplicada editada no se detecta | Analizar checksums/inmutabilidad estricta. |
| Listados limitados a 200 | No cubren datasets enormes en una sola página | La UI pagina; si hace falta, cursor keyset. |
| Sin empaquetado/distribución | Solo instalación editable/uv | Decidir pipx/uv/ejecutable. |
| Sin tests de terminal físico | El pilot headless no cubre ANSI/terminfo real | Smoke manual en terminales objetivo. |
| Sin consentimiento de envío de contexto | La entrevista envía un contexto acotado al proveedor configurado | Añadir visualización del contexto exacto y confirmación explícita antes de conectar proveedores reales. |
| Proveedor fake con guion fijo | La demo se estanca si se alarga | Mantenerlo como herramienta de tests; usar un proveedor real para entrevistas largas. |
| `application/interview/engine.py` concentra orquestación, validación y Markdown (~1.100 líneas) | Coste de mantenimiento en la siguiente fase | Extraer validación/prompt/markdown a módulos cuando se añada la generación final del prompt. |
| `uv.lock` generado con uv 0.13.14 | Versiones futuras de uv podrían requerir regenerarlo | Mantener `uv lock --check` en CI. |

## Criterio

Un pendiente no es una autorización para implementar una fase futura. Cada uno requiere alcance, tests y criterios propios.
