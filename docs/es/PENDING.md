# Pendientes y deuda técnica

[English](../PENDING.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

## Fases funcionales futuras

Todo lo que sigue está fuera del alcance de 0.11.0 y no debe implementarse de forma anticipada. Ver `ROADMAP.md`.

- Publicación en PyPI/GitHub Releases y URL/visibilidad pública: no autorizadas; no hay URL pública configurada.
- Verificación real de Reflection: no hay clave en el entorno.
- Streaming SSE, API Responses, tool calling y structured outputs nativos en proveedores: fuera de alcance de `openai_compatible`.
- Importación de conocimiento desde ZIP, URL, PDF u otros binarios.
- Embeddings, recuperación vectorial y sincronización multiusuario (fuera de alcance).

## Fase 13 / proveedor genérico y almacén de credenciales (0.10.0)

- Completado: proveedor `openai_compatible` solo Chat Completions sin streaming y `GET /models` opcional, reutilizando `AIProvider`, registro, límites y redacción; `fake` y `reflection` sin regresiones.
- Completado: validación de URL base en todos los caminos (`https`; `http` solo loopback/red privada con aviso), normalización de barra final, rechazo de credenciales/consultas/fragmentos/endpoints, TLS siempre verificado, sin redirecciones, timeout y respuesta acotados.
- Completado: `keyring>=25.7,<26.0` con servicio `pse`, usuario estable por perfil `proveedor@host`, lectura `get_password`, allowlist de backends seguros y rechazo de `keyrings.alt`/fail/nulo/desconocidos; resolución entorno/configuración > almacén > ninguna; informes de origen y backend sin valor.
- Completado: comandos `pse provider set|show|clear`, entrada oculta o `--key-stdin`, rechazo de clave como argumento, confirmación textual de host nuevo distinto de Reflection persistida por host, perfil no secreto `provider.json` bajo la precedencia actual.
- Completado: `pse doctor` y `pse doctor --verify-provider` con host, modelo, origen, backend, tres peticiones mínimas genéricas y degradación clara de `/models`; errores 401/403/404/429/5xx traducidos sin cuerpos ni cabeceras.
- Completado: tests sin red con `httpx.MockTransport` y keyring en memoria, fixture que bloquea el almacén real, cobertura de URL/clave/CLI/doctor/redirecciones/errores/timeout/tamaño/enmascarado y ausencia de marcadores en salidas, logs y archivos.
- Completado: `docs/PROVIDERS.md`, ADR-050, versión 0.10.0 en `src/pse/__init__.py` y `uv.lock`, documentación actualizada y CI con smoke de `pse provider show` y `pse context`; verificación manual Windows con servidor simulado y entrada temporal del Administrador de credenciales, limpiada al terminar.
- Pendiente: verificación real de Reflection sigue sin clave en el entorno; backends Linux sin D-Bus/sesión gráfica no están disponibles en la CI y se usa la alternativa `PSE_AI_API_KEY`; streaming/Responses/tools nativos y políticas de consentimiento/retención siguen fuera de alcance.
- Pendiente: publicación en PyPI/GitHub Releases, URL pública y visibilidad siguen requiriendo autorización expresa; run histórico `150` y runners Windows/macOS sin cambios.

## Fase 12 / CLI y `pse context` (0.9.0)

- Completado: `pse context [RUTA]` de solo lectura con salida Markdown UTF-8 por `stdout` o `--output`/`--force`, límites configurables (`--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`), `--include`/`--exclude` repetibles, `--tree-only`, `--no-tree` y `--no-date`; prioriza README/metadatos/docs/entrypoints y marca truncado y omisiones con motivo.
- Completado: garantías de seguridad con tests: solo lectura, sin ejecución de contenido, sin red/proveedor/configuración PSE, secretos excluidos por nombre sin opción de inclusión y enmascarados en texto, `.gitignore` de raíz con subconjunto seguro, symlinks/junctions no seguidos, rutas seguras, binarios/lectura acotada, UTF-8 tolerante y códigos de salida 0/2/3/4/5/6/7 sin trazas.
- Completado: `docs/CLI.md` con ayuda real de todos los comandos, instalación global (`uv tool install`, `uv tool update-shell`, `where pse`/`where.exe pse`, actualización, desinstalación, `--editable`), CMD/PowerShell, `PSE_*` (`set`/`setx`), `doctor`/`backup`/`restore` y `pse context`; enlazado desde README y `USER_GUIDE.md`; ADR-049.
- Completado: versión 0.9.0, lockfile verificado, matriz local 3.11–3.14, wheel/sdist con `twine check`, instalación limpia y smoke de `pse context` desde otro directorio; CI de Gitea en verde cuatro veces y en el tag `v0.9.0`.
- Pendiente / limitación deliberada: `pse context` no interpreta `.gitignore` completos ni anidados (solo subconjunto seguro de la raíz; negaciones, `**`, clases, escapes o archivos inválidos se marcan como `no interpretado`), no sigue symlinks ni junctions internos (se omiten como `symlink (no seguido)`), no ofrece salida JSON/XML, no comprime la salida y omite archivos mayores que `--max-file-bytes` sin truncarlos.
- Completado: guía de uso diario [`USAGE_GUIDE.md`](USAGE_GUIDE.md) para Windows (CMD/PowerShell), enlazada desde README y `CLI.md`, con ejemplos verificados con el binario instalado y test de sincronización frente a la ayuda real.
- Pendiente: decisión de producto sobre formatos adicionales de salida o un parser de `.gitignore` más completo; no son necesarios para el contrato actual.

## Fase 10 / migración a Gitea (0.8.2)

- Completado: repositorio remoto privado en Gitea 1.27.3 (URL interna solo en la configuración local de Git, no versionada), `origin` local apuntando a Gitea, `main` y tag `v0.8.1` (commit `2554dc7`; sin reescritura de historial). El remoto GitHub anterior se conserva localmente como `github-archive` sin push nuevo; su CI quedó bloqueada por límite de gasto y no se usa.
- Completado: CI migrada a `.gitea/workflows/ci.yml`; runner de instancia `operiasystems-runner` online (etiquetas `ubuntu-latest` y `operia-trusted`), matriz Linux × Python 3.11-3.14, acciones fijadas por SHA, auditoría, build y clean-install; job `reflection` opt-in por `workflow_dispatch`.
- Inventario de runners (2026-12-15): GitHub devuelve 0 runners autoalojados en el repositorio y la cuenta no tiene organizaciones accesibles; el equipo local no tiene servicios, procesos ni directorios típicos de runner; Gitea tiene 0 runners de repositorio, 0 de organización y 1 de instancia (`operiasystems-runner`, online, etiquetas `ubuntu-latest` y `operia-trusted`). No había runner que migrar y `INSTALAR_RUNNER_WINDOWS` es `no`; no se instaló ningún runner.
- Pendiente: no hay runners Windows ni macOS en Gitea; Linux es el único sistema verificado en la CI nueva. Windows se prueba localmente; macOS no queda verificado en la CI de esta fase.
- Pendiente: run `150` del tag histórico `v0.8.1` (workflow anterior con etiquetas de runner no disponibles) sigue en estado `queued`. La API de Gitea 1.27.3 no expone endpoint de cancelación de runs y `DELETE` rechaza el run con `400 this workflow run is not done`; requiere actualización de Gitea o intervención externa para retirarlo.
- Pendiente: `[project.urls]` vacío y README con enlaces relativos; los metadatos de proyecto solo deben completarse cuando exista una URL pública accesible.
- Pendiente: publicación en PyPI/GitHub Releases; sin autorización, credenciales ni workflow de publicación.
- Pendiente: visibilidad pública del repositorio en Gitea; no autorizada, sigue privado.
- Pendiente: verificación real con Reflection Beam; sin `PSE_AI_API_KEY` ni `REFLECTION_API_KEY` en el entorno.
- Pendiente: decidir sobre el correo de autoría `ceo@operiasystems.com` presente en el historial antes de un eventual cambio a visibilidad pública; no se reescribió el historial (el parámetro de reescritura no se estableció como sí).

## Fase 9.1: pendientes de infraestructura

- Cifrado de respaldos y respaldo incremental/en la nube: fuera de alcance; los ZIP completos contienen artefactos y posibles secretos y no están cifrados.
- Sustitución de la copia de seguridad previa cuando el estado actual ya es inconsistente: `restore` exige poder crear un `pre-restore` completo y aborta si no; no hay modo de salvamento de estado roto.
- El shim de tests para `Static.renderable`/`Label.renderable` mantiene compatibilidad con Textual 8.2.8; puede eliminarse migrando las aserciones de UI a `.content`.
- Las migraciones previas a la Fase 9.1 no se modifican; no se añadió migración nueva.

## Fase 9: pendientes de infraestructura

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
| Correo de autoría en el historial | Todos los commits usan `ceo@operiasystems.com`; sería visible si el repositorio pasara a público | Decidir antes de cambiar la visibilidad; no reescribir historial publicado sin autorización expresa. |
| Runner Gitea único | Solo existe el runner de instancia `operiasystems-runner` online con etiquetas `ubuntu-latest` y `operia-trusted`; no hay runners de repositorio/org ni Windows/macOS | La CI cubre solo Linux; registrar runners adicionales es configuración externa no autorizada. |
| Run 150 en cola | Run del tag histórico `v0.8.1` con etiquetas de runner antiguas no disponibles; API Gitea 1.27.3 sin endpoint de cancelación y `DELETE` rechaza runs no terminados | Actualizar Gitea o retirarlo mediante intervención externa autorizada. |
| Metadatos sin URL pública | `[project.urls]` está vacío y el README usa enlaces relativos | Completar cuando exista una URL pública accesible. |
| `.gitignore` de `pse context` | Solo se interpreta un subconjunto seguro del `.gitignore` de la raíz; el resto se reporta como no interpretado | Documentado en `CLI.md` y ADR-049; usar `--exclude` o ampliar con tests si se requiere. |
| Versiones append-only, sin delete | No se puede purgar historial por API | Decisión deliberada; si se necesita, diseñar archivado/purga con auditoría. |
| Lock de escritura solo por proceso | Dos procesos podrían competir por el mismo artefacto | SQLite/unique detectan conflictos; evaluar lock de sistema o single-instance. |
| La integridad del archivo canónico se comprueba en get/verify/save/UI, no en cada listado | Un cambio externo no se muestra en el listado hasta abrir/verificar | Añadir estado de integridad al listado si el coste se acepta. |
| Contenido UTF-8 en memoria | Archivos muy grandes consumen memoria | Streaming/lectura acotada en una fase posterior. |
| Migraciones sin checksum | Una migración ya aplicada editada no se detecta | Analizar checksums/inmutabilidad estricta. |
| Listados limitados a 200 | No cubren datasets enormes en una sola página | La UI pagina; si hace falta, cursor keyset. |
| Distribución sin publicar | Wheel y sdist listos y probados localmente; falta URL pública y publicación autorizada en PyPI/GitHub Releases | Publicar con autorización expresa y verificar instalación desde el índice. |
| Sin tests de terminal físico | El pilot headless no cubre ANSI/terminfo real | Smoke manual en terminales objetivo. |
| Sin consentimiento de envío de contexto | La entrevista envía un contexto acotado al proveedor configurado | Añadir visualización del contexto exacto y confirmación explícita antes de conectar proveedores reales. |
| Proveedor fake con guion fijo para entrevista | La demo se estanca si se alarga | Mantenerlo como herramienta de tests; la generación/revisión usan respuestas derivadas de la especificación y guiones por escenario. |
| `uv.lock` generado con uv 0.13.14 | Versiones futuras de uv podrían requerir regenerarlo | Mantener `uv lock --check` en CI. |

## Criterio

Un pendiente no es una autorización para implementar una fase futura. Cada uno requiere alcance, tests y criterios propios.
