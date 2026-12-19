# Project Knowledge

[English](../PROJECT_KNOWLEDGE.md) | **Español**


Project Knowledge convierte el proyecto en una memoria persistente de objetivos,
requisitos, restricciones, decisiones, documentación y riesgos. El conocimiento
es **local-first**, versionado y siempre se trata como **datos no confiables**:
nunca se ejecuta y solo puede llegar a un proveedor mediante un paquete de
contexto previsualizado y aprobado por el usuario.

```text
Entradas de conocimiento (Markdown versionado + metadatos SQLite)
  -> búsqueda determinista (FTS5 o alternativa)
  -> selección explicable por tarea
  -> paquete de contexto con vista previa, presupuesto y hash
  -> aprobación explícita
  -> envío al proveedor + registro auditable
  -> propuestas, análisis y exportación revisables
```

## Modelo

| Entidad | Propósito |
|---|---|
| `KnowledgeTypeDefinition` | Tipos configurables como datos: objetivo, requisito, restricción, decisión arquitectónica, documentación, glosario, riesgo y pregunta abierta. |
| `KnowledgeEntry` | Entrada de un proyecto con clave estable, tipo, título, etiquetas, estado, vigencia, origen, fuente, hash, artefacto y versión. |
| `KnowledgeEntryVersion` | Snapshot de metadatos de cada edición; el contenido vive en el `ArtifactStore`. |
| `KnowledgeLink` | Enlace validado de una entrada a un prompt, skill, suite, sesión, artefacto u otra entrada. |
| `KnowledgeRelation` | Relación entre entradas: sustituye, contradice, depende de o deriva de. |
| `KnowledgeProjectProfile` | Estado del proyecto (activo, archivado, eliminado) y política de contexto. |
| `KnowledgeContextPolicy` | Tipos permitidos, inclusión de inferidas/secretos, presupuesto de caracteres/tokens y modo `never_send`. |
| `KnowledgeContextPackage` | Entradas de conocimiento seleccionadas o un escaneo de proyecto de solo lectura con metadatos de origen, versión/hash de escaneo exactos, texto enmascarado, hash del paquete, presupuesto y estado. |
| `KnowledgeSendLog` | Auditoría de cada envío: proveedor, modelo, propósito, hash del paquete, hash de escaneo si existe, tamaño, entradas y resultado. |
| `KnowledgeImportJob` | Importación de documentos con informe, duplicados y recuperación. |
| `KnowledgeProposal` | Propuesta revisable de creación o actualización, con justificación, diff y estado. |
| `KnowledgeAnalysis` | Hallazgos deterministas + IA, severidad, origen y puntuación. |

### Estados y transiciones

- `confirmed`: solo el usuario puede confirmar una entrada.
- `inferred`: conocimiento precargado o propuesto; nunca se convierte en
  confirmado por sí solo.
- `pending`: información incompleta.
- Una entrada confirmada no se degrada automáticamente.
- `current` / `possibly_obsolete` / `obsolete`: la obsolescencia se **marca** al
  cambiar la fuente, pero nunca se archiva ni se reescribe sola.
- `active` / `archived` / `deleted`: el borrado es lógico y conserva historial.
- Una edición crea una versión nueva; revertir crea otra versión, sin destruir
  las anteriores.

## Persistencia y versionado

La migración **8** añade, sin modificar migraciones anteriores:

- `knowledge_profiles`, `knowledge_types`.
- `knowledge_entries`, `knowledge_entry_versions`.
- `knowledge_links`, `knowledge_relations`, `knowledge_entity_links`.
- `knowledge_imports`.
- `knowledge_context_packages`, `knowledge_sends`, `knowledge_usages`,
  `knowledge_session_contexts`.
- `knowledge_proposals`, `knowledge_analyses`, `knowledge_search`.
- `interview_contradictions.knowledge_entry_id` para trazar contradicciones.

La migración **9** añade, sin modificar migraciones anteriores, las columnas de
metadatos de escaneo de proyecto `source_kind`, `source_label` y
`source_scan_hash` en `knowledge_context_packages`, y `source_scan_hash` en
`knowledge_sends`.

Cada entrada se guarda como archivo Markdown normal en el `ArtifactStore`
(`knowledge/<project>/<entry>.md`), con metadatos y hashes en SQLite. Editar,
revertir o aceptar una propuesta crea una versión nueva del artefacto. La
integridad, el diff y la reversión reutilizan la maquinaria de fases anteriores.

Los títulos, etiquetas, detalles, índices y paquetes se guardan **enmascarados**
si contienen secretos. El contenido original permanece en el artefacto local para
no romper la fuente; la UI y el proveedor solo ven la versión redactada.

## Proyectos y entidades

Se pueden crear, listar, renombrar, archivar y eliminar proyectos. El borrado es
lógico: conserva la fila del proyecto y no elimina prompts, skills o suites
compartidos. Las entidades se asocian mediante enlaces validados y una skill
puede pertenecer a varios proyectos. La política de borrado está documentada en
ADR-038.

## Importación de documentación

Solo se aceptan `.md` y `.txt` desde un directorio elegido, con las mismas
defensas que la importación de skills:

- raíz y archivos symlink rechazados/omitidos;
- límites de archivos, bytes por archivo, bytes totales y profundidad;
- UTF-8 estricto, detección de binarios y archivos vacíos;
- sin *path traversal*; el original no se modifica;
- informe con aceptados, omitidos y motivos;
- duplicados por hash SHA-256;
- interrupción compensada: las entradas creadas por un trabajo `applying` se
  archivan al reconciliar y el trabajo queda `failed`.

No se admiten ZIP, URL, PDF ni otros binarios actualmente.

## Búsqueda y selección

La búsqueda usa FTS5 cuando la versión de SQLite lo soporta y una tabla normal
con `LIKE` + ranking determinista cuando no. Ambas rutas comparten el mismo
contrato y pruebas. El índice guarda **texto enmascarado**, no secretos.

El ranking es explicable y determinista: coincidencia en título, etiquetas y
contenido, tipo, estado, vigencia y una razón visible por entrada. No hay
embeddings ni servicios externos. Los resultados están paginados y acotados por
configuración.

## Paquete de contexto y barrera de privacidad

Un paquete contiene:

- tarea, finalidad, presupuesto de caracteres y tokens aproximados
  (`(caracteres + 3) // 4`, con mínimo 1);
- para conocimiento curado: entradas seleccionadas con su versión exacta y razón
  de inclusión;
- para escaneos de proyecto: `source_kind=project_scan`, la etiqueta del
  proyecto, el SHA-256 del escaneo determinista sin fecha de `pse context` y el
  texto exacto del escaneo con presupuesto (no se crean entradas de
  conocimiento);
- contenido enmascarado y hashes;
- resumen de lo omitido por tipo, estado, vigencia, secretos, reglas de escaneo
  o presupuesto.

Los paquetes de escaneo reutilizan `application/context.py`
(`build_project_context` y `render_context`) con los mismos límites,
exclusiones por defecto, subconjunto seguro del `.gitignore` de la raíz,
exclusión de archivos secretos, enmascaramiento, rechazo de symlinks/junctions y
sin ejecución de código del proyecto que `pse context`. El escaneo es siempre
sin fecha, etiqueta el origen de forma determinista con el nombre de la carpeta,
y el paquete renderizado respeta estrictamente `budget_chars` y
`budget_tokens`; el contenido que excede el presupuesto se trunca con un
marcador explícito. La vista previa muestra la etiqueta de origen, el hash de
escaneo, el hash del paquete, el texto exacto y las omisiones.

Flujo obligatorio:

1. Se construye un borrador (`draft`) y se muestra exactamente el texto que se
   aprobaría.
2. La aprobación fija `approved_hash`; si el texto cambia después, se bloquea.
3. El envío exige confirmación explícita, un paquete aprobado, proyecto activo y
   `never_send=False`.
4. Dentro de Project Knowledge solo `service_context` llama al proveedor. El
   texto enviado procede del paquete almacenado, no se reconstruye. Los flujos
   del orquestador (entrevistas, generación y revisión de prompts/skills y
   análisis de optimización de skills) reciben el texto del paquete aprobado
   solo mediante la puerta de contexto, que revalida aprobación, hashes, estado
   del proyecto y `never_send` antes de cada llamada al proveedor.
5. Cada intento se registra en `knowledge_sends` con hash del paquete, tamaño,
   proveedor, modelo, propósito, hash de escaneo si existe y resultado, sin
   guardar contenido sensible, rutas ni claves.
6. La IA de análisis y de propuestas recibe únicamente el paquete aprobado.

El proveedor `fake` se muestra igualmente como proveedor activo local/simulado y
no hace llamadas de red. Un test de arquitectura comprueba que ningún otro
módulo de conocimiento llama al modelo y que no se usan `exec`, `eval` ni
subprocess.

## Integración con flujos

- Entrevistas de Prompt y Skill aceptan un ID de paquete aprobado. Al iniciar una
  entrevista, el paquete se adjunta antes de la primera llamada al proveedor,
  de modo que el primer turno ya incluye su texto aprobado exacto como datos no
  confiables delimitados. Los paquetes de conocimiento curado además precargan
  la especificación como **inferida**, con `knowledge_entry_id` y referencia a
  la entrada; el usuario confirma, edita o rechaza. Los paquetes de escaneo de
  proyecto no tienen entradas y no añaden elementos inferidos.
- Las contradicciones entre la especificación confirmada y el conocimiento
  inferido se registran como contradicciones abiertas de la especificación de la entrevista, con el
  `knowledge_entry_id` trazable.
- La generación y la revisión con IA de prompts y skills incluyen el texto del
  paquete aprobado de la sesión como datos no confiables delimitados; cada
  intento contra el proveedor queda en el registro de envíos solo con
  metadatos, con los hashes de paquete/escaneo y el propósito.
- Los artefactos generados guardan el paquete y las entradas usadas mediante
  `knowledge_usages`; la UI de Prompt y Skill lo registra al generar.
- Las importaciones de Skill Optimization pueden adjuntar un paquete aprobado a
  la sesión de importación (incluido un paquete del proyecto donde vive la skill
  escaneada); su análisis con IA incluye ese texto y registra el envío. Suite y
  Skill Optimization ofrecen un campo visible de paquete aprobado y registran el
  uso al aplicar/importar.
- Al cerrar una sesión se pueden generar propuestas deterministas desde los
  ítems confirmados; aceptar una propuesta crea/actualiza una entrada. La
  variante IA también existe y usa un paquete aprobado.
- Los resultados siguen siendo reproducibles a partir de metadatos: el paquete
  guarda ID de proyecto, tipo de origen, etiqueta, hash de escaneo y hashes
  renderizado/aprobado, y el registro de envíos anota propósito y hashes por
  llamada al proveedor.

## Análisis y propuestas

El análisis determinista detecta contradicciones confirmadas, duplicados por
hash/similitud, entradas vagas, requisitos sin criterios de aceptación,
decisiones sin alternativas/consecuencias, enlaces rotos, obsolescencia y huecos
de tipos esperados. La IA opcional añade hallazgos con Pydantic, descarte de
referencias inexistentes, redacción de secretos y origen `ai`; la puntuación final
la calcula el código.

Las propuestas se guardan como `proposed`, se aceptan/rechazan explícitamente y
no escriben nada hasta la aceptación. Un fallo de aplicación las marca `failed`.

## Exportación

La exportación explícita crea un directorio con:

- un `.md` por entrada con cabecera de metadatos y contenido;
- `INDEX.md`;
- `knowledge-manifest.json` con hashes.

El destino no puede ser symlink ni archivo; si existe exige `overwrite`. La
publicación usa temporal + backup y verificación SHA-256 de ida y vuelta. No se
importa automáticamente este formato actualmente.

## Configuración

Variables principales: `PSE_KNOWLEDGE_MAX_ENTRIES`,
`PSE_KNOWLEDGE_ENTRY_MAX_CHARS`, `PSE_KNOWLEDGE_IMPORT_MAX_FILES`,
`PSE_KNOWLEDGE_IMPORT_MAX_FILE_BYTES`, `PSE_KNOWLEDGE_IMPORT_MAX_TOTAL_BYTES`,
`PSE_KNOWLEDGE_IMPORT_MAX_DEPTH`, `PSE_KNOWLEDGE_CONTEXT_MAX_CHARS`,
`PSE_KNOWLEDGE_CONTEXT_MAX_TOKENS`, `PSE_KNOWLEDGE_CONTEXT_MAX_ENTRIES`,
`PSE_KNOWLEDGE_CONTEXT_ITEM_MAX_CHARS`,
`PSE_KNOWLEDGE_SEARCH_MAX_CANDIDATES`,
`PSE_KNOWLEDGE_DUPLICATE_SIMILARITY` y `PSE_KNOWLEDGE_USE_FTS`.

## Límites

- Sin embeddings, bases vectoriales, sincronización remota ni multiusuario.
- Sin ZIP/PDF/URL ni importación automática de proyectos completos; los paquetes
  de escaneo de proyecto son borradores explícitos con vista previa y no crean
  entradas de conocimiento.
- Sin envío de conocimiento ni contexto de proyecto fuera del paquete aprobado.
- Reflection Beam real sigue sin verificarse si no hay clave.
