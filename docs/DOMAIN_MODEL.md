# Modelo de dominio implementado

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

`id`, `project_id`, `title`, `status` (`active`, `paused`, `completed`, `archived`), `created_at`, `updated_at`.

La sesión es reanudable mediante `SessionRecoveryService`, que recupera su `SessionSpecification`. No se modelan mensajes, turnos ni preguntas adaptativas.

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

`id`, `statement`, `status` (`confirmed`, `inferred`, `pending`), `provenance` (`user`, `imported`, `model`, `system`) y `rationale` opcional. El estado no promociona inferencias a hechos confirmados.

### SpecificationState

Tupla inmutable de ítems con identificadores únicos y propiedades `confirmed`, `inferred`, `pending`.

### SessionSpecification

`session_id`, `state: SpecificationState`, `updated_at`. Se persiste en `session_specifications` (JSON de estado + metadatos) y se recupera por sesión. No contiene lógica de entrevista ni llamadas a IA.

## Almacén de artefactos

El contenido canónico y los snapshots son archivos UTF-8 normales. SQLite solo guarda rutas, hashes, tamaños, autor/origen, motivo y fechas. La estrategia de escritura, journal, reconciliación, integridad, diff y reversión está en [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md).

## Lo que no se modela todavía

- Mensajes, turnos y preguntas adaptativas.
- Generación/revisión de prompts o skills con IA.
- Suites, dependencias y análisis de impacto.
- ChangeSets de skills, aprobación y rollback de propuestas.
- Importación/exportación funcional de skills.
- Recuperación visual de sesiones en la UI.
