# Pendientes y deuda técnica

[English](../PENDING.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

## Pendientes actuales

Todo lo incluido en esta sección requiere acción explícita del propietario; no
hay ninguna otra tarea pendiente actual para la base documental de 0.12.0. Ver
`ROADMAP.md`.

- **Ajustes manuales de GitHub para el repositorio público:**
  - aplicar los 20 topics de [`github-metadata.md`](github-metadata.md) en
    **About → Topics** (actualmente no hay ninguno configurado);
  - proteger `main` con un ruleset que bloquee force-push y borrado, sin checks
    de estado obligatorios porque el workflow de GitHub es solo manual;
  - activar el reporte privado de vulnerabilidades en **Settings → Code
    security** (actualmente desactivado).
- **Verificación real de Reflection con una clave real:** no hay
  `PSE_AI_API_KEY` ni `REFLECTION_API_KEY` en el entorno; quedan por verificar
  con una cuenta real las peticiones en vivo y una entrevista con un paquete de
  contexto aprobado.

## Decisiones aplazadas y trabajo fuera de alcance

- La publicación en PyPI y GitHub Releases, y la creación de tags nuevos
  (incluido `v0.12.0`), están deliberadamente aplazadas; no hay workflow de
  publicación.
- La CI automática se ejecuta en Gitea; el workflow de GitHub Actions sigue
  siendo solo manual (`workflow_dispatch`) y no debe cambiarse a `push` ni
  `pull_request`.
- La configuración de Dependabot (`.github/dependabot.yml`) se ha eliminado.
  Las versiones de dependencias y los pins de commit de GitHub Actions se
  revisan y actualizan manualmente con `uv` y la auditoría de dependencias de la
  CI; no se generan PRs automáticos de dependencias ni de actualización de
  acciones.
- Streaming SSE, API Responses, tool calling y structured outputs nativos en
  `openai_compatible` quedan fuera de alcance.
- La importación de conocimiento desde ZIP, URL, PDF u otros binarios queda
  fuera de alcance.
- Embeddings, recuperación vectorial y sincronización multiusuario quedan fuera
  de alcance.

## Fase 15 / paquetes de contexto de escaneo de proyecto y versión 0.12.0

- Completado: paquetes de contexto de escaneo de proyecto construidos con el
  escáner determinista sin fecha y de solo lectura `pse context`, con
  presupuestos estrictos de caracteres/tokens, etiqueta de origen, SHA-256 del
  escaneo y hash del paquete; la pantalla de paquete de contexto de **Project
  Knowledge** acepta una carpeta local opcional del proyecto.
- Completado: la migración de esquema **9** añade columnas de metadatos de
  origen sin modificar migraciones anteriores y migra bases existentes del
  esquema 8 tras un respaldo previo verificado.
- Completado: el contexto aprobado llega a entrevistas (incluido el primer
  turno), generación y revisión de prompts/skills y análisis de optimización de
  skills mediante una puerta de contexto validada que revalida aprobación,
  hashes, estado del proyecto y `never_send`; los registros de envío siguen
  siendo solo de metadatos.
- Completado: documentación y tests bilingües para paquetes de escaneo de
  proyecto, esquema 9 y puerta de contexto; versión **0.12.0** en
  `src/pse/__init__.py`, esquema SQLite 9 y soporte de Python 3.11–3.14.
- Completado: limpieza documental para el repositorio público de GitHub, run
  histórico 150 cancelado, consentimiento de contexto implementado y
  eliminación de la configuración de Dependabot en favor de la revisión manual
  de dependencias con `uv` y la auditoría de CI.
- Completado: la CI automática sigue en Gitea y el workflow de GitHub Actions es
  solo manual (`workflow_dispatch`) con jobs alojados para Linux, Windows y
  macOS.

## Fase 13 / proveedor genérico y almacén de credenciales (0.10.0)

- Completado: proveedor `openai_compatible` solo Chat Completions sin streaming y `GET /models` opcional, reutilizando `AIProvider`, registro, límites y redacción; `fake` y `reflection` sin regresiones.
- Completado: validación de URL base en todos los caminos (`https`; `http` solo loopback/red privada con aviso), normalización de barra final, rechazo de credenciales/consultas/fragmentos/endpoints, TLS siempre verificado, sin redirecciones, timeout y respuesta acotados.
- Completado: `keyring>=25.7,<26.0` con servicio `pse`, usuario estable por perfil `proveedor@host`, lectura `get_password`, allowlist de backends seguros y rechazo de `keyrings.alt`/fail/nulo/desconocidos; resolución entorno/configuración > almacén > ninguna; informes de origen y backend sin valor.
- Completado: comandos `pse provider set|show|clear`, entrada oculta o `--key-stdin`, rechazo de clave como argumento, confirmación textual de host nuevo distinto de Reflection persistida por host, perfil no secreto `provider.json` bajo la precedencia actual.
- Completado: `pse doctor` y `pse doctor --verify-provider` con host, modelo, origen, backend, tres peticiones mínimas genéricas y degradación clara de `/models`; errores 401/403/404/429/5xx traducidos sin cuerpos ni cabeceras.
- Completado: tests sin red con `httpx.MockTransport` y keyring en memoria, fixture que bloquea el almacén real, cobertura de URL/clave/CLI/doctor/redirecciones/errores/timeout/tamaño/enmascarado y ausencia de marcadores en salidas, logs y archivos.
- Completado: `docs/PROVIDERS.md`, ADR-050, versión 0.10.0 en `src/pse/__init__.py` y `uv.lock`, documentación actualizada y CI con smoke de `pse provider show` y `pse context`; verificación manual Windows con servidor simulado y entrada temporal del Administrador de credenciales, limpiada al terminar.
- Limitación: los backends Linux sin D-Bus/sesión gráfica no están disponibles en la CI y se usa la alternativa `PSE_AI_API_KEY`; streaming/Responses/tools nativos y las políticas de consentimiento/retención del proveedor siguen fuera de alcance. La verificación real de Reflection figura en los pendientes actuales.
- Aplazado: la publicación en PyPI/GitHub Releases y los tags/releases nuevos quedan deliberadamente aplazados; el run histórico 150 terminó cancelado y no requiere más acciones; los runners automáticos Windows/macOS en Gitea siguen no disponibles, mientras que el workflow manual de GitHub cubre Linux, Windows y macOS.

## Fase 12 / CLI y `pse context` (0.9.0)

- Completado: `pse context [RUTA]` de solo lectura con salida Markdown UTF-8 por `stdout` o `--output`/`--force`, límites configurables (`--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`), `--include`/`--exclude` repetibles, `--tree-only`, `--no-tree` y `--no-date`; prioriza README/metadatos/docs/entrypoints y marca truncado y omisiones con motivo.
- Completado: garantías de seguridad con tests: solo lectura, sin ejecución de contenido, sin red/proveedor/configuración PSE, secretos excluidos por nombre sin opción de inclusión y enmascarados en texto, `.gitignore` de raíz con subconjunto seguro, symlinks/junctions no seguidos, rutas seguras, binarios/lectura acotada, UTF-8 tolerante y códigos de salida 0/2/3/4/5/6/7 sin trazas.
- Completado: `docs/CLI.md` con ayuda real de todos los comandos, instalación global (`uv tool install`, `uv tool update-shell`, `where pse`/`where.exe pse`, actualización, desinstalación, `--editable`), CMD/PowerShell, `PSE_*` (`set`/`setx`), `doctor`/`backup`/`restore` y `pse context`; enlazado desde README y `USER_GUIDE.md`; ADR-049.
- Completado: versión 0.9.0, lockfile verificado, matriz local 3.11–3.14, wheel/sdist con `twine check`, instalación limpia y smoke de `pse context` desde otro directorio; CI de Gitea en verde cuatro veces y en el tag `v0.9.0`.
- Limitación deliberada: `pse context` no interpreta `.gitignore` completos ni anidados (solo subconjunto seguro de la raíz; negaciones, `**`, clases, escapes o archivos inválidos se marcan como `no interpretado`), no sigue symlinks ni junctions internos (se omiten como `symlink (no seguido)`), no ofrece salida JSON/XML, no comprime la salida y omite archivos mayores que `--max-file-bytes` sin truncarlos.
- Completado: guía de uso diario [`USAGE_GUIDE.md`](USAGE_GUIDE.md) para Windows (CMD/PowerShell), enlazada desde README y `CLI.md`, con ejemplos verificados con el binario instalado y test de sincronización frente a la ayuda real.
- Decisión de producto aplazada: formatos adicionales de salida o un parser de `.gitignore` más completo no son necesarios para el contrato actual.

## Fase 10 / migración a Gitea (0.8.2)

- Completado: Gitea 1.27.3 configurado como remoto de CI automática sin guardar URLs de remotos en archivos versionados; `main` y tag `v0.8.1` (commit `2554dc7`; sin reescritura de historial). El remoto GitHub anterior se archivó y no recibe pushes.
- Completado: CI migrada a `.gitea/workflows/ci.yml`; workflow duplicado anterior eliminado; matriz Linux × Python 3.11-3.14, acciones fijadas por SHA, auditoría, build y clean-install; Reflection opt-in por `workflow_dispatch`.
- Inventario de runners (2026-12-15): había un runner Linux online en Gitea (sin runners de repositorio ni de organización, ni runners Windows/macOS), y GitHub no tenía runners autoalojados. No se instaló ningún runner adicional.
- Limitación: la CI automática en Gitea es solo Linux; el workflow manual de GitHub cubre Linux, Windows y macOS.
- Completado: el run histórico `150` del tag `v0.8.1` (workflow anterior) terminó `cancelled`; está cerrado y no requiere más acciones.
- Completado: `[project.urls]` declara las URLs públicas del repositorio de GitHub y el README usa enlaces públicos de GitHub; el repositorio es público en `https://github.com/Phosky71/prompt-skill-engineer`.
- Decisión aplazada: la publicación en PyPI/GitHub Releases y los tags nuevos no están autorizados; no hay credenciales ni workflow de publicación configurados.
- Pendiente: verificación real con Reflection Beam; sin `PSE_AI_API_KEY` ni `REFLECTION_API_KEY` en el entorno.
- Resuelto por publicación: el historial no se reescribió y conserva sus metadatos de autoría originales; el repositorio de GitHub es público.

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
| Correo de autoría en el historial | El historial público de GitHub conserva los metadatos de autoría originales; el historial no se reescribió | No hay reescritura planificada; cualquier reescritura requiere autorización expresa. |
| Runner Linux único para la CI automática | La CI automática en Gitea se ejecuta solo en Linux; Windows se prueba localmente y el workflow manual de GitHub cubre Linux, Windows y macOS | Mantener la CI automática en Linux y usar la matriz manual de GitHub para los otros sistemas. |
| Run histórico 150 | Run del tag `v0.8.1` con etiquetas de runner antiguas; terminó `cancelled` | Cerrado; no hay acción pendiente. |
| Metadatos públicos del proyecto | `[project.urls]` y el README apuntan al repositorio público de GitHub | Mantenido; no hay acción pendiente. |
| `.gitignore` de `pse context` | Solo se interpreta un subconjunto seguro del `.gitignore` de la raíz; el resto se reporta como no interpretado | Documentado en `CLI.md` y ADR-049; usar `--exclude` o ampliar con tests si se requiere. |
| Versiones append-only, sin delete | No se puede purgar historial por API | Decisión deliberada; si se necesita, diseñar archivado/purga con auditoría. |
| Lock de escritura solo por proceso | Dos procesos podrían competir por el mismo artefacto | SQLite/unique detectan conflictos; evaluar lock de sistema o single-instance. |
| La integridad del archivo canónico se comprueba en get/verify/save/UI, no en cada listado | Un cambio externo no se muestra en el listado hasta abrir/verificar | Añadir estado de integridad al listado si el coste se acepta. |
| Contenido UTF-8 en memoria | Archivos muy grandes consumen memoria | Streaming/lectura acotada en una fase posterior. |
| Migraciones sin checksum | Una migración ya aplicada editada no se detecta | Analizar checksums/inmutabilidad estricta. |
| Listados limitados a 200 | No cubren datasets enormes en una sola página | La UI pagina; si hace falta, cursor keyset. |
| Distribución sin publicar | Wheel y sdist se construyen y prueban localmente; la publicación en PyPI/GitHub Releases está deliberadamente aplazada por decisión del propietario | Publicar solo con autorización expresa y verificar instalación desde el índice. |
| Sin tests de terminal físico | El pilot headless no cubre ANSI/terminfo real | Smoke manual en terminales objetivo. |
| Consentimiento de envío de contexto | Implementado en 0.12.0 mediante paquetes de contexto con vista previa, aprobación por hash y puerta de contexto validada | Cerrado; no hay acción pendiente. |
| Proveedor fake con guion fijo para entrevista | La demo se estanca si se alarga | Mantenerlo como herramienta de tests; la generación/revisión usan respuestas derivadas de la especificación y guiones por escenario. |
| `uv.lock` generado con uv 0.13.14 | Versiones futuras de uv podrían requerir regenerarlo | Mantener `uv lock --check` en CI y actualizar dependencias manualmente con `uv`. |

## Criterio

Un pendiente no es una autorización para implementar una fase futura. Cada uno requiere alcance, tests y criterios propios.
