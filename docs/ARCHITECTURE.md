# Arquitectura

## Estilo

Monolito modular local-first con arquitectura de puertos y adaptadores. UI, casos de uso, dominio, persistencia y proveedores de IA están separados. Las dependencias apuntan hacia el dominio.

## Capas

| Capa | Responsabilidad | Dependencias permitidas |
|---|---|---|
| `domain/` | Entidades, invariantes, enums, errores, rutas puras y redacción | Biblioteca estándar y Pydantic |
| `application/` | Puertos, paginación, `ArtifactStore` y recuperación de sesiones | `domain` |
| `intelligence/` | Contratos neutrales de IA, registro y adaptadores | `domain`, Pydantic, httpx en el adaptador |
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

1. `pse.interface.app.main` parsea `--version`, construye `Settings` y, si la configuración es inválida, imprime un error comprensible en `stderr` y termina con código 2.
2. Se crea `PSEApp(settings)`; el error boundary de Textual se instala en un único módulo (`interface/textual_compat.py`).
3. En `PSEApp.on_mount` se ejecuta `bootstrap.startup(settings)`:
   - crea directorios;
   - configura logging;
   - abre SQLite con `foreign_keys=ON`, WAL, `synchronous=FULL`, `busy_timeout=5000`;
   - aplica migraciones hasta el esquema 2;
   - construye repositorios;
   - crea `ArtifactStore` y ejecuta `reconcile()`;
   - crea `SessionRecoveryService`;
   - devuelve `ApplicationContext`.
4. La pantalla `MainMenuScreen` muestra las siete secciones; History & Versions y Settings son funcionales.
5. `PSEApp.on_unmount` cierra la conexión SQLite y cierra el hilo de `aiosqlite`.

Si la inicialización falla, la TUI muestra `ErrorScreen` con un mensaje seguro y la ruta del log. Nunca se muestra un traceback en pantalla. El hook privado de Textual está encapsulado y tiene un test de contrato que falla explícitamente si cambia la API; si desaparece en runtime, se registra el problema y se usa el cierre por defecto de Textual como degradación.

## Configuración y logging

`Settings` es un `BaseSettings` de Pydantic Settings. Precedencia y variables están en [`CONFIGURATION.md`](CONFIGURATION.md). Rutas derivadas (`database_path`, `artifacts_dir`, `logs_dir`) se calculan desde `data_dir`.

El logger `pse` escribe en `logs_dir/pse.log` con rotación de 1 MB y 5 copias. La consola es opt-in (`stderr`). `RedactingFormatter` enmascara secretos conocidos y patrones habituales, incluidos tracebacks.

## Persistencia

SQLite guarda metadatos y referencias. Los artefactos son archivos normales bajo `artifacts_dir`, con snapshots internos inmutables. Detalle en [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md).

Esquema vigente (migración 2):

| Tabla | Contenido |
|---|---|
| `schema_migrations` | Control de versiones del esquema |
| `projects` | Proyecto: id, nombre, descripción, timestamps |
| `sessions` | Sesión: proyecto, título, estado, timestamps |
| `artifacts` | Proyecto, sesión opcional, tipo, título, ruta canónica, `current_version` |
| `artifact_versions` | Número, ruta de snapshot, SHA-256, tamaño, autor, origen, motivo, fecha |
| `session_specifications` | Sesión, `SpecificationState` en JSON, actualización |

Reglas:

- UUID en texto; timestamps ISO 8601 UTC.
- Claves foráneas activas; cascadas de proyecto a sesiones/artefactos/versiones y de artefacto a versiones.
- `UNIQUE(project_id, relative_path)`, `UNIQUE(artifact_id, version_number)`, PK de especificación por sesión.
- Repositorios con `add`, `get`, `update`, `delete/upsert` y listados paginados.
- Las versiones son **append-only**: no se actualizan ni se borran desde los puertos. Esto protege el historial; el almacén no expone borrado de versiones.
- Paginación con `Page[T]` (`items`, `total`, `limit`, `offset`, `has_more`); límite máximo 200. Listados no paginados no se usan en la UI.

### Migraciones

`infrastructure/database/migrations.py` contiene una tupla ordenada. La migración 1 de Fase 1 **no se modifica**. La migración 2 añade columnas de versión y `session_specifications`. `apply_migrations`:

1. Abre `BEGIN IMMEDIATE`.
2. Crea/lee `schema_migrations`.
3. Comprueba contiguidad y que el esquema no sea más nuevo que el código.
4. Ejecuta cada migración y registra su fila en la misma transacción.
5. Hace commit; cualquier fallo revierte todo.

Tests cubren base vacía, repetición idempotente, rollback, huecos, esquema futuro y migración desde una base con datos de Fase 1.

## Modelo de dominio

Modelos Pydantic inmutables, `extra="forbid"`, timestamps UTC y UUID4. Están en [`DOMAIN_MODEL.md`](DOMAIN_MODEL.md). En Fase 2 se añaden `ArtifactVersion.size_bytes/author/origin` y `SessionSpecification`.

No se modelan todavía mensajes, turnos, preguntas adaptativas, generación de prompts, análisis de skills, suites ni diffs de cambios de skills. El diff de artefactos es de solo lectura.

## Abstracción de proveedores

`intelligence/types.py` define `ChatMessage`, `ChatRequest`, `ChatResponse`, `TokenUsage`; `AIProvider` es un `Protocol`. El registro incluye `fake` (determinista, offline) y `reflection` (HTTP, sin streaming). La Fase 2 no instancia proveedores ni envía datos. Errores y timeouts se normalizan; `CancelledError` se propaga. Detalle en [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Interfaz

`PSEApp` es una `App[None]` de Textual. El menú usa `ListView`; History & Versions encadena listas paginadas de artefactos y versiones, visor de contenido y diff. Las secciones pendientes abren `PendingScreen`. `ErrorScreen` admite volver cuando el error se produce dentro de History.

No hay frontend web ni servidor HTTP.

## Seguridad y privacidad

- El contenido importado se trata como datos y nunca se ejecuta.
- No se envían proyectos a proveedores. En Fase 2 no hay llamadas externas.
- Credenciales solo en entorno/`.env`; nunca en SQLite, logs o pantallas.
- Las rutas de artefactos se resuelven dentro de la raíz y se rechazan symlinks que escapan.
- Los archivos alterados externamente no se sobrescriben: se reportan como error de integridad.
