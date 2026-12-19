# Arquitectura

[English](../ARCHITECTURE.md) | **Español**


## Estilo

Monolito modular local-first con arquitectura de puertos y adaptadores. UI, casos de uso, dominio, persistencia y proveedores de IA están separados. Las dependencias apuntan hacia el dominio.

## Capas

| Capa | Responsabilidad | Dependencias permitidas |
|---|---|---|
| `domain/` | Entidades, invariantes, enums, errores, rutas puras, redacción, dimensiones y reglas de suficiencia | Biblioteca estándar y Pydantic |
| `application/` | Puertos, paginación, `ArtifactStore`, recuperación de sesiones, entrevista, prompts, skills y optimización de skills importadas | `domain` |
| `intelligence/` | Contratos neutrales de IA, registro, adaptadores y puentes `InterviewModel`/`PromptModel` | `domain`, Pydantic, httpx en el adaptador |
| `infrastructure/` | Configuración, logging, SQLite, migraciones y repositorios | `domain`, `application`, `intelligence` cuando corresponda |
| `interface/` | Textual, pantallas, CLI y contenedor del hook de errores | Textual, `bootstrap`, dominio |
| `bootstrap.py` | Raíz de composición: configuración, logging, BD, store, sesiones y UI | Todas las capas |

Reglas verificadas en `tests/test_architecture.py`:

- `domain` no importa Textual, SQLite, `aiosqlite`, httpx, `pydantic-settings` ni capas externas.
- `application` no importa infraestructura, UI, inteligencia ni SDKs.
- `intelligence` no importa infraestructura ni UI.
- La UI no contiene reglas de negocio ni acceso directo a SQLite.

`ArtifactStore` usa `pathlib`, `hashlib`, `difflib`, `tempfile`, `os.replace` y JSON; no importa infraestructura. Recibe un `TransactionManager` implementado estructuralmente por `Database`.

## Flujo de arranque

1. `pse.interface.app.main` parsea `--version`, `--data-dir` y los subcomandos `doctor`, `backup`, `restore` y `context`. `context` se despacha antes de cargar `Settings` (no lee `PSE_*`, no usa proveedores ni red y no toca la base); el resto construye `Settings` y, si la configuración es inválida, imprime un error comprensible en `stderr` y termina con código 2.
2. Se crea `PSEApp(settings)`; el error boundary de Textual se instala en un único módulo (`interface/textual_compat.py`).
3. En `PSEApp.on_mount` se ejecuta `bootstrap.startup(settings)`:
   - crea directorios;
   - configura logging;
   - abre SQLite con `foreign_keys=ON`, WAL, `synchronous=FULL`, `busy_timeout=5000` y `quick_check(1)`;
   - si la base existente tiene un esquema anterior, crea un backup verificado antes de migrar;
   - aplica migraciones hasta el esquema 9;
   - construye repositorios;
   - crea `ArtifactStore` y ejecuta `reconcile()`;
   - crea `SessionRecoveryService`;
   - construye los modelos de entrevista y prompt sobre el proveedor configurado (sin hacer peticiones);
   - crea `InterviewService`, `PromptService`, `SkillArchitectService`, `SkillOptimizerService`, `SuiteArchitectService` y `ProjectKnowledgeService`, y ejecuta la reconciliación de prompts, skills, importaciones, suites y conocimiento;
   - devuelve `ApplicationContext`.
4. La pantalla `MainMenuScreen` muestra las siete secciones; todas son funcionales.
5. `PSEApp.on_unmount` cierra la conexión SQLite y los modelos de proveedor.

Si la inicialización falla, la TUI muestra `ErrorScreen` con un mensaje seguro y la ruta del log. Nunca se muestra un traceback en pantalla. El hook privado de Textual está encapsulado y tiene un test de contrato que falla explícitamente si cambia la API; si desaparece en runtime, se registra el problema y se usa el cierre por defecto de Textual como degradación.

## Configuración y logging

`Settings` es un `BaseSettings` de Pydantic Settings. Precedencia y variables están en [`CONFIGURATION.md`](CONFIGURATION.md). Rutas derivadas (`database_path`, `artifacts_dir`, `logs_dir`) se calculan desde `data_dir`.

El logger `pse` escribe en `logs_dir/pse.log` con rotación de 1 MB y 5 copias. La consola es opt-in (`stderr`). `RedactingFormatter` enmascara secretos conocidos y patrones habituales, incluidos tracebacks.

## Persistencia

SQLite guarda metadatos y referencias. Los artefactos son archivos normales bajo `artifacts_dir`, con snapshots internos inmutables. Detalle en [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md).

Esquema vigente (migración 9):

| Tabla | Contenido |
|---|---|
| `schema_migrations` | Control de versiones del esquema |
| `projects` | Proyecto: id, nombre, descripción, timestamps |
| `sessions` | Sesión: proyecto, título, `kind`, `role`, estado, timestamps |
| `artifacts` | Proyecto, sesión opcional, tipo, título, ruta canónica, `current_version` |
| `artifact_versions` | Número, ruta de snapshot, SHA-256, tamaño, autor, origen, motivo, fecha |
| `session_specifications` | Sesión, `SpecificationState` en JSON, actualización |
| `interview_sessions` | Idea inicial, último turno, cierre y artefacto de especificación |
| `interview_turns` | Turnos user/assistant, acción, estado, cambios y trazabilidad |
| `interview_questions` | Preguntas por dimensión, prioridad y estado |
| `interview_contradictions` | Ítems implicados, descripción, estado y resolución |
| `prompt_generations` | Sesión, artefacto/versión, plantilla, proveedor, secciones, trazas y hashes |
| `prompt_reviews` | Informe combinado determinista/IA en JSON |
| `prompt_proposals` | Cambio propuesto, justificación, hallazgos y estado |
| `prompt_iterations` | Iteración de optimización, propuestas aplicadas y hash esperado |
| `skill_imports` | Importación: sesión, generación, artefacto, origen, hash e informe |
| `skill_analyses` | Ejecución de análisis, proveedor/modelo, tokens e informe |
| `skill_suites` | Definición de suite en JSON, versión, estado y fechas |
| `skill_suite_versions` | Versiones inmutables de la definición completa |
| `skill_suite_reviews` | Validaciones conjuntas, veredicto y hallazgos |
| `skill_suite_impacts` | Informes de impacto y clasificación |
| `skill_suite_changes` | Change sets coordinados, estado y error de rollback |
| `knowledge_profiles` | Estado del proyecto y política de contexto |
| `knowledge_types` | Tipos de conocimiento configurables |
| `knowledge_entries` | Entradas, estado, vigencia, hashes y artefacto versionado |
| `knowledge_entry_versions` | Metadatos históricos de cada edición |
| `knowledge_links`, `knowledge_relations` | Enlaces validados y relaciones tipadas |
| `knowledge_imports` | Trabajos de importación, informe y recuperación |
| `knowledge_context_packages` | Paquetes, tipo/etiqueta/hash de escaneo de origen, presupuesto, texto enmascarado y hashes |
| `knowledge_sends`, `knowledge_usages` | Auditoría de envíos (incluido hash de escaneo) y trazabilidad de uso |
| `knowledge_session_contexts` | Paquete adjunto a una sesión |
| `knowledge_proposals`, `knowledge_analyses` | Propuestas y análisis revisables |
| `knowledge_search` | Índice normal; FTS5 opcional |

Reglas:

- UUID en texto; timestamps ISO 8601 UTC.
- Claves foráneas activas; cascadas de proyecto a sesiones/artefactos/versiones y de sesión a entrevista, turnos, preguntas y contradicciones; de generación a informes, propuestas e iteraciones.
- `UNIQUE(project_id, relative_path)`, `UNIQUE(artifact_id, version_number)`, PK de especificación por sesión y `UNIQUE(session_id, sequence)` en turnos.
- Repositorios con `add`, `get`, `update`, `delete/upsert` y listados paginados.
- Las versiones son **append-only**: no se actualizan ni se borran desde los puertos. Esto protege el historial; el almacén no expone borrado de versiones.
- Paginación con `Page[T]` (`items`, `total`, `limit`, `offset`, `has_more`); límite máximo 200. Listados no paginados no se usan en la UI.

### Migraciones

`infrastructure/database/migrations.py` contiene una tupla ordenada. Las migraciones 1, 2 y 3 **no se modifican**. La migración 4 añade las tablas de generación, informes, propuestas e iteraciones; la 5 las de Skill Architect y `sessions.kind`; la 6 `sessions.role`, importaciones, análisis y columnas de preservación en propuestas. `apply_migrations`:

1. Abre `BEGIN IMMEDIATE`.
2. Crea/lee `schema_migrations`.
3. Comprueba contiguidad y que el esquema no sea más nuevo que el código.
4. Ejecuta cada migración y registra su fila en la misma transacción.
5. Hace commit; cualquier fallo revierte todo.

Tests cubren base vacía, repetición idempotente, rollback, huecos, esquema futuro, migración desde cada esquema 1-9 con datos, `integrity_check` y `foreign_key_check`, rechazo de bases más nuevas sin modificarlas y restauración tras un fallo de migración.


## Mantenimiento y empaquetado

`infrastructure/backups.py` usa la API online de SQLite para crear copias
consistentes. Por defecto crea un ZIP portable con la base, los archivos
actuales y snapshots de artefactos referenciados por la instantánea y un
manifiesto con versión de formato/app/esquema, fecha, tamaños, SHA-256 y hashes
registrados. La consistencia se comprueba archivo a archivo contra la base; si
una escritura concurrente los separa, se reintenta de forma acotada y se falla
sin publicar el respaldo. Los respaldos `--db-only` y los previos a migración
son solo de base de datos (las migraciones no modifican archivos) y usan el
formato `.sqlite3` heredado.

La restauración valida manifiesto, rutas, límites, hashes, integridad SQLite y
coherencia base/artefactos antes de tocar nada; rechaza esquemas futuros; crea
un `pre-restore` completo; sustituye con journal de recuperación
(`.restore-journal.json`) que el arranque revierte si el proceso muere a mitad;
migra esquemas anteriores con su copia previa y reconcilia `ArtifactStore`. Los
ZIP se validan contra zip-slip, rutas absolutas, `..`, enlaces simbólicos,
nombres reservados de Windows, entradas inesperadas y límites de tamaño/número
de entradas.

`infrastructure/doctor.py` abre la base con `mode=ro`, `query_only=ON` e `immutable=1` cuando no hay WAL pendiente, de modo que no crea `-wal`/`-shm`; comprueba
integridad, claves foráneas, artefactos frente a sus hashes, journals pendientes,
FTS5, proveedor, credenciales presentes (sin valor), logs, último backup (fecha,
tipo completo/parcial y rotación), journal de restauración pendiente y tamaño de
datos. `--repair` es la única acción de escritura y exige confirmación.

El paquete se construye con Hatchling. La versión se lee de
`src/pse/__init__.py`; las plantillas, `app.tcss` y `py.typed` viajan dentro del
wheel y se cargan con `importlib.resources`. La licencia MIT se declara con
PEP 639 (`license`/`license-files`) y viaja en `.dist-info/licenses/LICENSE` y
en el sdist. `tests/test_packaging.py` construye wheel y
sdist y verifica recursos, versión, entry point y ausencia de basura. La
instalación limpia se prueba fuera del repositorio en Python 3.11–3.14 desde
ambos artefactos con `scripts/smoke_installation.py`.

## Contexto de proyecto (`pse context`)

`application/context.py` implementa un escáner de solo lectura que recorre el
proyecto sin seguir symlinks ni junctions, valida rutas y nombres (reutilizando
`RESERVED_SEGMENTS` y `FORBIDDEN_CHARACTERS` de `domain.paths`), aplica límites
de `ImportLimits`, excluye archivos sensibles, enmascara secretos con
`redact_knowledge` y renderiza Markdown determinista con árbol, omitidos y
contenidos priorizados. `interface/cli_context.py` traduce opciones, escribe
UTF-8 por `stdout` o `--output` y mapea errores a los códigos 0/2/3/4/5/6/7. No
importa inteligencia, infraestructura ni red; `resolve_inside_root` en
`application/paths.py` se comparte con `ArtifactPathResolver`. Detalle de
producto y opciones en [`CLI.md`](CLI.md) y ADR-049 en [`DECISIONS.md`](DECISIONS.md).

## Modelo de dominio

Modelos Pydantic inmutables, `extra="forbid"`, timestamps UTC y UUID4. Están en [`DOMAIN_MODEL.md`](DOMAIN_MODEL.md). El modelo incluye `ArtifactVersion.size_bytes/author/origin` y `SessionSpecification`, entidades de entrevista, entidades de generación, informe, propuesta e iteración (`domain/prompt.py`), `SessionKind` y entidades de skill (`domain/skill.py`), `SessionRole`, importaciones, análisis y comparación (`domain/skill_optimizer.py`), entidades de suite e impacto (`domain/suite.py`) y entidades de conocimiento, contexto y auditoría (`domain/knowledge.py`).

El motor de entrevista se documenta en [`INTERVIEW_ENGINE.md`](INTERVIEW_ENGINE.md), el flujo de prompt en [`PROMPT_GENERATION.md`](PROMPT_GENERATION.md), el flujo de skill en [`SKILL_ARCHITECT.md`](SKILL_ARCHITECT.md), la optimización de skills importadas en [`SKILL_OPTIMIZER.md`](SKILL_OPTIMIZER.md) la composición de suites en [`SKILL_SUITE.md`](SKILL_SUITE.md) y el conocimiento persistente en [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).

## Abstracción de proveedores

`intelligence/types.py` define `ChatMessage`, `ChatRequest`, `ChatResponse`, `TokenUsage`; `AIProvider` es un `Protocol`. El registro incluye `fake` (determinista, offline) y `reflection` (HTTP, sin streaming). `ProviderInterviewModel` y `ProviderPromptModel` adaptan un `AIProvider` a los puertos de aplicación y normalizan contenido, proveedor, modelo, `request_id` y tokens.

Los modelos se construyen al arrancar, pero **no se realiza ninguna petición** hasta que el usuario inicia una entrevista o el flujo de prompt. Si falta la clave de Reflection, el arranque sigue funcionando y la UI indica que el proveedor no está disponible. Errores y timeouts se normalizan; `CancelledError` se propaga. Detalle en [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Interfaz

`PSEApp` es una `App[None]` de Textual. El menú usa `ListView`; Prompt Engineering encadena lista de entrevistas, creación, conversación, panel de especificación y workspace de prompt (generación, revisión, propuestas, diff, exportación e historial). History & Versions encadena listas paginadas de artefactos y versiones, visor de contenido y diff. No quedan secciones pendientes; `PendingScreen` solo se conserva como salvaguarda interna. `ErrorScreen` admite volver cuando el error se produce dentro de un flujo con estado.

No hay frontend web ni servidor HTTP.

## Seguridad y privacidad

- El contenido importado se trata como datos y nunca se ejecuta.
- No se envía el proyecto completo a proveedores. La entrevista limita el contexto a idea, especificación, preguntas/contradicciones abiertas e historial acotado; la generación envía especificación y plantilla; la revisión envía especificación y prompt; el optimizador envía solo la skill importada, recortada y con secretos enmascarados.
- Credenciales solo en entorno/`.env`; nunca en SQLite, logs o pantallas.
- Los secretos se enmascaran en logs, UI y contexto enviado al proveedor; la copia importada local conserva el original para no perder identidad.
- Las rutas de artefactos se resuelven dentro de la raíz y se rechazan symlinks que escapan.
- Los archivos alterados externamente no se sobrescriben: se reportan como error de integridad.
