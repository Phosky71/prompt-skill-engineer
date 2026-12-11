# Modelo de dominio implementado

Los modelos viven en `src/pse/domain/models.py`, son Pydantic inmutables (`frozen=True`), rechazan campos desconocidos (`extra="forbid"`) y no dependen de Textual, SQLite, HTTP ni SDKs de proveedor.

## Invariantes comunes

- Identificadores UUID4 (`uuid4`) salvo que se proporcionen explícitamente.
- Timestamps con zona horaria obligatoria; se normalizan a UTC. Un timestamp sin zona horaria es inválido.
- `updated_at` no puede ser anterior a `created_at`.
- Textos cortos (`name`, `title`) se recortan, no admiten vacío y tienen un máximo de 200 caracteres.
- Descripciones y notas se recortan y tienen un máximo de 20.000 caracteres.
- Los modelos se validan también al leerlos desde SQLite; una fila corrupta se traduce a `PersistenceError`.

## Project

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID | Identidad estable |
| `name` | texto corto | Nombre del workspace |
| `description` | texto | Por defecto vacío |
| `created_at` | datetime UTC | |
| `updated_at` | datetime UTC | No anterior a `created_at` |

Un proyecto es la frontera de conocimiento, sesiones y artefactos.

## Session

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID | |
| `project_id` | UUID | Proyecto propietario |
| `title` | texto corto | |
| `status` | `SessionStatus` | `active`, `paused`, `completed`, `archived` |
| `created_at` / `updated_at` | datetime UTC | |

La sesión está preparada para ser reanudable, pero **no** se modelan todavía mensajes, turnos ni estado de entrevista. Eso pertenece a la fase siguiente.

## Artifact

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID | |
| `project_id` | UUID | |
| `session_id` | UUID opcional | Sesión que lo originó |
| `kind` | `ArtifactKind` | `prompt`, `skill`, `skill_suite`, `knowledge_note`, `other` |
| `title` | texto corto | |
| `relative_path` | ruta POSIX relativa | Debe quedar dentro de `artifacts_dir` |
| `current_version` | entero ≥ 0 | Referencia; la lógica de incremento es futura |
| `created_at` / `updated_at` | datetime UTC | |

La ruta rechaza rutas absolutas, `..`, barras invertidas y prefijos de unidad. El contenido vive en el sistema de archivos; SQLite solo guarda la referencia.

## ArtifactVersion

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID | |
| `artifact_id` | UUID | |
| `version_number` | entero > 0 | Único por artefacto en SQLite |
| `relative_path` | ruta relativa | Ruta del archivo en esa versión |
| `content_hash` | SHA-256 hexadecimal | 64 caracteres; se normaliza a minúsculas |
| `note` | texto | Por defecto vacío |
| `created_at` | datetime UTC | |

No se implementa todavía el motor de diff, comparación o reversión. La tabla permite guardar metadatos de versión y el adaptador demuestra el patrón.

## Estado de especificación

### SpecificationItem

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID | Único dentro del estado |
| `statement` | texto no vacío | Afirmación concreta |
| `status` | `SpecificationStatus` | `confirmed`, `inferred`, `pending` |
| `provenance` | `Provenance` | `user`, `imported`, `model`, `system` |
| `rationale` | texto opcional | Justificación o evidencia |

### SpecificationState

Contiene una tupla inmutable de `SpecificationItem` y expone `confirmed`, `inferred` y `pending` como tuplas filtradas. Rechaza identificadores duplicados.

El estado **no** promociona automáticamente información inferida a confirmada. Tampoco se persiste todavía en SQLite: la tabla de especificaciones y la lógica de entrevista se definirán en la fase correspondiente. El modelo existe para fijar el vocabulario y la separación entre hecho, inferencia y pendiente.

## Lo que no se modela en Fase 1

- Mensajes, turnos, preguntas adaptativas y respuestas.
- Especificaciones persistidas y su historial.
- Prompt brief, criterios de validación o prompts generados.
- Skills, suites, dependencias y análisis de impacto.
- ChangeSets, diffs, propuestas y aprobaciones.
- Recuperación de sesiones y trazabilidad completa.

Estos conceptos aparecen en `PRODUCT_BRIEF.md` y `ROADMAP.md`, pero no se han implementado de forma anticipada.
