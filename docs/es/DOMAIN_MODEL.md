# Modelo de dominio implementado

[English](../DOMAIN_MODEL.md) | **Español**


Los modelos viven en `src/pse/domain/models.py`, son Pydantic inmutables (`frozen=True`), rechazan campos desconocidos (`extra="forbid"`) y no dependen de Textual, SQLite, HTTP ni SDKs. Las rutas puras están en `domain/paths.py`.

## Invariantes comunes

- UUID4 por defecto.
- Timestamps con zona horaria obligatoria; se normalizan a UTC. Un timestamp sin zona es inválido.
- `updated_at` no puede ser anterior a `created_at`.
- Textos cortos recortados, no vacíos y máximo 200 caracteres.
- Descripciones/notas recortadas, máximo 20.000 caracteres.
- Las filas corruptas al leer SQLite se traducen a `PersistenceError`.

## Project

`id`, `name`, `description`, `created_at`, `updated_at`. Un proyecto es la frontera de conocimiento, sesiones y artefactos.

## Session

`id`, `project_id`, `title`, `kind` (`prompt`/`skill`), `role` (`interview`/`skill_optimization`), `status` (`active`, `paused`, `completed`, `archived`), `created_at`, `updated_at`.

La sesión es reanudable mediante `SessionRecoveryService`, que recupera su `SessionSpecification`. Una sesión con entrevista añade turnos, preguntas y contradicciones; el motor se describe en [`INTERVIEW_ENGINE.md`](INTERVIEW_ENGINE.md).

## Artifact

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID | |
| `project_id` | UUID | |
| `session_id` | UUID opcional | |
| `kind` | `ArtifactKind` | `prompt`, `skill`, `skill_suite`, `knowledge_note`, `other` |
| `title` | texto corto | |
| `relative_path` | `ArtifactPath` | Ruta canónica POSIX de usuario |
| `current_version` | entero ≥ 0 | Actualizada por `ArtifactStore` en la misma transacción que la versión |
| `created_at` / `updated_at` | datetime UTC | |

`ArtifactPath` rechaza rutas absolutas, `..`, barras invertidas, prefijos de unidad, `.pse` como primer segmento, caracteres de control, `< > : " | ? *`, segmentos que terminan en punto/espacio, nombres reservados de Windows y segmentos de más de 255 caracteres.

## ArtifactVersion

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID | |
| `artifact_id` | UUID | |
| `version_number` | entero > 0 | Único por artefacto |
| `relative_path` | ruta relativa | Snapshot interno en `.pse/history` |
| `content_hash` | SHA-256 hexadecimal | 64 caracteres; minúsculas |
| `size_bytes` | entero ≥ 0 | Tamaño UTF-8 real |
| `author` | texto ≤ 200 | Por defecto vacío en datos legacy |
| `origin` | `Provenance` | `user`, `imported`, `model`, `system` |
| `note` | texto | Motivo del cambio |
| `created_at` | datetime UTC | |

Las versiones son **append-only**: no se actualizan ni se eliminan desde los puertos. La reversión crea una nueva versión con el contenido anterior y una nota que registra la versión de origen.

## Estado de especificación

### SpecificationItem

`id`, `dimension`, `statement`, `status` (`confirmed`, `inferred`, `pending`), `provenance` (`initial_idea`, `user`, `imported`, `model`, `system`), `confidence` opcional (0–1), `source_turn_id` opcional, `rationale` opcional y timestamps. El estado no promociona inferencias a hechos confirmados: solo una confirmación explícita del usuario puede hacerlo.

La dimensión es un identificador de dato (`objective`, `audience`, `inputs`, etc.) definido en `domain/specification.py`; el motor no contiene una lista de temas codificada en la lógica.

### SpecificationState

Tupla inmutable de ítems con identificadores únicos y propiedades `confirmed`, `inferred`, `pending`.

### SessionSpecification

`session_id`, `state: SpecificationState`, `updated_at`. Se persiste en `session_specifications` (JSON de estado + metadatos) y se recupera por sesión.

### Dimensiones y suficiencia

`DimensionDefinition` describe clave, etiqueta, descripción, pregunta sugerida, obligatoriedad, criticidad y orden. `evaluate_sufficiency` decide de forma determinista si la especificación está completa: cobertura confirmada de dimensiones obligatorias, cero contradicciones abiertas y pendientes críticos dentro del umbral.

### Entidades de entrevista

- `InterviewSession`: `session_id`, `initial_idea`, `last_turn_sequence`, `closure_reason`, `specification_artifact_id` y timestamps.
- `InterviewTurn`: `session_id`, `sequence`, `role`, `action`, `status`, `content`, `changes`, `provider`, `model`, `request_id`, tokens y `related_user_turn_id`.
- `InterviewQuestion`: `dimension`, `text`, `rationale`, `priority`, `status`, `source_turn_id`, `answered_turn_id` y timestamps.
- `Contradiction`: `dimension`, `item_ids`, `description`, `status`, `resolution`, `source_turn_id` y timestamps.
- `SpecificationChange`: `item_id`, `kind`, `dimension`, `from_status` y `to_status`.

### Entidades de prompt

- `PromptSection`: clave, título, contenido y UUID de especificación que sustentan la sección.
- `PromptVariable`: nombre y descripción de una variable `{{nombre}}`.
- `PromptGeneration`: sesión, proyecto, artefacto/versión, estado, plantilla, proveedor/modelo/request id/tokens, hash de especificación, secciones, variables y hashes de contenido/esperado.
- `PromptFinding`: informe, origen (`deterministic`/`ai`), categoría, severidad, sección, fragmento, justificación y cambio propuesto opcional.
- `PromptReview`: generación y tupla de hallazgos.
- `PromptProposal`: generación, informe, hallazgos motivadores, sección, texto original/propuesto, justificación y estado (`proposed`, `accepted`, `rejected`, `obsolete`, `applied`).
- `PromptIteration`: número, estado, propuestas aplicadas, versión resultante y hash esperado para reconciliación.

### Entidades de skill

- `SkillFile`: ruta relativa validada, contenido, SHA-256 y tipo (`document`, `reference`, `template`, `script`).
- `SkillSection`: clave, título, contenido y UUID de especificación que la sustentan.
- `SkillGeneration`: sesión, proyecto, artefacto/versión, estado, plantilla, `skill_id`, nombre, descripción, secciones, archivos, hashes de especificación/contenido y trazabilidad del proveedor.
- `SkillExportResult`: skill, destino, número de archivos y hash del manifiesto.
- Reutiliza `PromptReview`, `PromptFinding`, `PromptProposal` y `PromptIteration` para informes, propuestas e iteraciones de skill.
- `PromptFinding` añade `file_path`, líneas, impacto, riesgo y `behavior_change`.
- `PromptProposal` añade categoría, impacto, riesgo, confirmación explícita, cambio de comportamiento y hash base.

### Entidades de Skill Optimizer

- `SkillImportReport`: formato, skill ID, nombre, descripción, archivos aceptados/omitidos, motivos, avisos, totales y detección de duplicado/cambio.
- `SkillImport`: vínculo persistido entre sesión, generación, artefacto, ruta de origen, hash y estado.
- `SkillImportResult`: resultado de importación con sesión, generación, artefacto y versión.
- `SkillAnalysis`: ejecución de análisis, informe, hash de entrada, proveedor/modelo/tokens y estado.
- `SkillOptimizationPreview`: archivos/secciones resultantes, hallazgos y puntuación antes/después.
- `SkillVersionComparison`: versión original/actual, diff y propuestas aplicadas.

### Entidades de Skill Suite

- `SuiteDefinition`: composición completa de una suite con estado y versión; representable aunque sea inválida para que el analizador pueda reportar colisiones.
- `SuiteMember`: skill con generación, artefacto, ID, directorio, rol, responsabilidades y `pinned_version` opcional.
- `SuiteDependency`, `SuiteContract`, `SuiteInterface` y `SuiteConvention`: declaraciones de composición que se validan conjuntamente.
- `SuiteVersion`: snapshot inmutable de una definición de suite.
- `SuiteReview` y `SuiteFinding`: veredicto determinista y hallazgos con categoría, severidad y origen.
- `SuiteImpactReport`: clasificación de compatibilidad, dependientes directos/indirectos, contratos/convenciones tocados y veredictos antes/después.
- `SuiteChangeSet`: cambios coordinados con estado, versiones antes/después y error de rollback.
- `SuiteWorkspace` y `SuiteExportResult`: vista de trabajo y resultado de exportación verificable.

### Entidades de Project Knowledge

- `KnowledgeTypeDefinition`: tipo de conocimiento configurable como dato; los tipos iniciales incluyen objetivo, requisito, restricción, decisión arquitectónica, documentación, glosario, riesgo y pregunta abierta.
- `KnowledgeEntry`: entrada de un proyecto con clave estable, tipo, título, etiquetas, estado (`confirmed`/`inferred`/`pending`), estado de ciclo de vida, origen, fuente, hash, artefacto y versión.
- `KnowledgeEntryVersion`: snapshot de metadatos por edición; el contenido permanece en el `ArtifactStore`.
- `KnowledgeLink` y `KnowledgeRelation`: enlaces validados a prompts, skills, suites, sesiones, artefactos o entradas, y relaciones `supersedes`, `contradicts`, `depends_on` o `derived_from`.
- `KnowledgeProjectProfile` y `KnowledgeContextPolicy`: estado del proyecto, tipos permitidos, inclusión de inferidas/secretos, presupuesto y `never_send`.
- `KnowledgeContextPackage`, `KnowledgeContextItem` y `KnowledgeSendLog`: metadatos de origen curado o escaneo de proyecto, paquete aprobado, texto enmascarado, hashes y auditoría de envíos con `source_scan_hash`.
- `KnowledgeImportJob`, `KnowledgeProposal`, `KnowledgeAnalysis` y `KnowledgeUsage`: importación, retroalimentación revisable, análisis y trazabilidad de uso.

`SpecificationItem` acepta `knowledge_entry_id` y `Contradiction` acepta `knowledge_entry_id` para trazar la precarga y las contradicciones entre especificación y conocimiento.

## Almacén de artefactos

El contenido canónico y los snapshots son archivos UTF-8 normales. SQLite solo guarda rutas, hashes, tamaños, autor/origen, motivo y fechas. La estrategia de escritura, journal, reconciliación, integridad, diff y reversión está en [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md). Las skills se guardan como manifiesto compuesto en `skills/<session_id>/manifest.json`; el detalle está en [`SKILL_FORMAT.md`](SKILL_FORMAT.md).

## Lo que no se modela todavía

- ChangeSets de prompts/skills integrados con Git.
- Edición libre del prompt o de la skill desde la TUI (solo se adopta una edición externa).
- Importación de ZIP, URL, PDF u otros binarios de conocimiento.
