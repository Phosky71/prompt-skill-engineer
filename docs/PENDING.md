# Pendientes y deuda técnica

## Fases funcionales futuras

Todo lo que sigue está fuera de la Fase 10 y no debe implementarse de forma anticipada. Ver `ROADMAP.md`.

- Publicación en PyPI/GitHub, remoto y ejecución real de la CI.
- Verificación real de Reflection: no hay clave en el entorno.
- Importación de conocimiento desde ZIP, URL, PDF u otros binarios.
- Embeddings, recuperación vectorial y sincronización multiusuario (fuera de alcance).

## Fase 10: pendientes de lanzamiento y CI remota

- La preparación local está completa: acciones fijadas por SHA, runners explícitos, auditoría de dependencias en CI y smoke de wheel/sdist. Falta autorización expresa y parámetros del remoto para crear o configurar el repositorio, hacer push y ejecutar la CI real en Linux/macOS.
- Publicación en PyPI/GitHub Releases: sin autorización ni credenciales; no se creó workflow de publicación.
- Verificación real con Reflection Beam: sin `PSE_AI_API_KEY` ni `REFLECTION_API_KEY` en el entorno.

## Fase 9.1: pendientes de infraestructura

- Cifrado de respaldos y respaldo incremental/en la nube: fuera de alcance; los ZIP completos contienen artefactos y posibles secretos y no están cifrados.
- Sustitución de la copia de seguridad previa cuando el estado actual ya es inconsistente: `restore` exige poder crear un `pre-restore` completo y aborta si no; no hay modo de salvamento de estado roto.
- El shim de tests para `Static.renderable`/`Label.renderable` mantiene compatibilidad con Textual 8.2.8; puede eliminarse migrando las aserciones de UI a `.content`.
- Las migraciones previas a la Fase 9.1 no se modifican; no se añadió migración nueva.

## Fase 9: pendientes de infraestructura

- La CI con Linux/macOS sigue sin ejecutarse en remoto; solo Windows está probado localmente.
- La cuarentena de secretos embebidos en skills importadas sigue requiriendo una política de producto.
- Migraciones sin checksum de contenido: una migración ya aplicada y editada no se detecta.
- Firma de binarios, instaladores nativos y actualizaciones automáticas quedan fuera de alcance.

## Fase 8: pendientes de producto/UI

- Reimportación del formato Markdown exportado (`knowledge-manifest.json` + entradas).
- Edición masiva y relaciones visuales navegables; el editor actual es por entrada.
- Búsqueda semántica/embeddings; el ranking es determinista y explicable.
- Programación de recordatorios de revisión de obsolescencia; la marca es manual o al escanear.
- Diálogo modal de confirmación; las acciones destructivas usan doble pulsación/teclas explícitas.
- Verificación real de Reflection Beam: sin clave en el entorno, el análisis IA de conocimiento queda **no verificado en vivo**.

## Fase 7: pendientes de producto/UI

- Reimportar una suite exportada (`pse-suite.json` + directorios) para reconstruir la definición; la verificación de exportación ya existe.
- Eliminar miembros desde la TUI; la capa de aplicación expone `remove_member` con tests, pero el workspace aún no tiene atajo.
- Edición estructurada de miembros, dependencias y contratos con formularios; el editor actual usa JSON validado.
- Sincronización automática de pins al aplicar cambios en skills fuera de un change set.
- Catálogo de suites, búsqueda y filtros; la lista actual está paginada a 50.
- Diálogo modal de confirmación; las confirmaciones de impacto y regresión usan teclas explícitas en la capa de aplicación.
- Verificación real con Reflection Beam: no hay clave en el entorno, por lo que el análisis IA de suites queda **no verificado en vivo**.

## Fase 6: pendientes de producto/UI

- Importación de archivos Markdown planos distintos de `SKILL.md` (OpenCode los admite en la raíz de una fuente; PSE aún no).
- Importación de ZIP, URL o catálogos HTTP; requiere defensas específicas.
- Edición libre de archivos de la skill desde la TUI; solo se adopta una edición externa.
- Diálogo modal de confirmación; las confirmaciones reforzadas usan teclas explícitas.
- Verificación real con Reflection Beam: no hay clave en el entorno, por lo que el análisis IA queda **no verificado en vivo**.
- Los secretos embebidos se conservan en la copia local inmutable para no romper el original; se enmascaran en UI, logs y proveedor. El informe de importación muestra un aviso explícito. Una política de cuarentena/eliminación requiere decisión de producto.

## Fase 4: pendientes de producto/UI

- Edición libre del prompt desde la TUI; solo se adopta una edición externa como versión nueva.
- Diálogo interactivo de confirmación de sobrescritura en exportación; la API exige `overwrite=True` y la UI reporta el conflicto.
- Revisión semántica más profunda que las reglas deterministas y los hallazgos del proveedor.
- Gestión de propuestas por lotes selectivos; actualmente se aceptan/rechazan todas o una seleccionada.
- Verificación real con Reflection Beam: no hay clave en el entorno, por lo que generación y revisión quedan **no verificadas en vivo**.

## Fase 3: pendientes de producto/UI

- Edición manual de ítems y confirmación/rechazo individual desde la UI; la capa de aplicación ya acepta `item_ids` en confirm/reject.
- Gestión y archivado de entrevistas desde la UI (renombrar, borrar, duplicar).
- El guion por defecto del proveedor `fake` para entrevista sigue siendo fijo; es una ayuda de test/demostración, no un entrevistador real.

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
| CI preparada pero no ejecutada en remoto | Acciones fijadas por SHA, runners explícitos, auditoría y `actionlint` en verde; no hay evidencia de GitHub Actions real | Validar en un remoto autorizado; no se hizo push. Linux/macOS sin probar localmente. |
| Cambios de imágenes de runner | Runners fijados a `ubuntu-24.04`, `windows-2025` y `macos-15`; GitHub puede retirarlos con el tiempo | Actualizar las etiquetas y documentar el cambio antes de que caduquen. |
| Versiones append-only, sin delete | No se puede purgar historial por API | Decisión deliberada; si se necesita, diseñar archivado/purga con auditoría. |
| Lock de escritura solo por proceso | Dos procesos podrían competir por el mismo artefacto | SQLite/unique detectan conflictos; evaluar lock de sistema o single-instance. |
| La integridad del archivo canónico se comprueba en get/verify/save/UI, no en cada listado | Un cambio externo no se muestra en el listado hasta abrir/verificar | Añadir estado de integridad al listado si el coste se acepta. |
| Contenido UTF-8 en memoria | Archivos muy grandes consumen memoria | Streaming/lectura acotada en una fase posterior. |
| Migraciones sin checksum | Una migración ya aplicada editada no se detecta | Analizar checksums/inmutabilidad estricta. |
| Listados limitados a 200 | No cubren datasets enormes en una sola página | La UI pagina; si hace falta, cursor keyset. |
| Distribución sin publicar | Wheel y sdist listos y probados localmente; falta publicación autorizada | Publicar con autorización expresa y verificar instalación desde el índice. |
| Sin tests de terminal físico | El pilot headless no cubre ANSI/terminfo real | Smoke manual en terminales objetivo. |
| Sin consentimiento de envío de contexto | La entrevista envía un contexto acotado al proveedor configurado | Añadir visualización del contexto exacto y confirmación explícita antes de conectar proveedores reales. |
| Proveedor fake con guion fijo para entrevista | La demo se estanca si se alarga | Mantenerlo como herramienta de tests; la generación/revisión usan respuestas derivadas de la especificación y guiones por escenario. |
| `uv.lock` generado con uv 0.13.14 | Versiones futuras de uv podrían requerir regenerarlo | Mantener `uv lock --check` en CI. |

## Criterio

Un pendiente no es una autorización para implementar una fase futura. Cada uno requiere alcance, tests y criterios propios.
