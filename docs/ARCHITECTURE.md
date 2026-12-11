# Arquitectura

## Estilo

Monolito modular local-first con arquitectura de puertos y adaptadores. La UI, los casos de uso, el dominio, la persistencia y los proveedores de IA están separados. Las dependencias apuntan hacia el dominio.

## Capas

| Capa | Responsabilidad | Dependencias permitidas |
|---|---|---|
| `domain/` | Entidades, invariantes, enums, errores, utilidades puras de redacción | Biblioteca estándar y Pydantic |
| `application/` | Puertos de repositorio y futuros casos de uso | `domain` |
| `intelligence/` | Contratos neutrales de IA, registro de proveedores y adaptadores | `domain`, Pydantic, httpx en el adaptador HTTP |
| `infrastructure/` | Configuración, logging, SQLite, migraciones y repositorios | `domain`, `application`, `intelligence` cuando corresponda |
| `interface/` | Aplicación Textual, pantallas, estilos y entrada CLI | Textual, `bootstrap`, errores de dominio |
| `bootstrap.py` | Raíz de composición: une configuración, logging, base de datos, repositorios y UI | Todas las capas |

Reglas verificadas automáticamente en `tests/test_architecture.py`:

- `domain` no importa Textual, SQLite, `aiosqlite`, httpx, `pydantic-settings`, ni capas externas.
- `application` no importa infraestructura, UI, inteligencia ni SDKs.
- `intelligence` no importa infraestructura ni UI.
- La UI no contiene reglas de negocio ni acceso directo a SQLite.

`interface` importa el tipo `ApplicationContext` de `bootstrap` únicamente para recibir los servicios ya compuestos. No construye la base de datos ni los repositorios.

## Flujo de arranque

1. `pse.interface.app.main` parsea `--version`, construye `Settings` y, si la configuración es inválida, imprime un error comprensible en `stderr` y termina con código 2.
2. Se crea `PSEApp(settings)` y Textual inicia el bucle de eventos.
3. En `PSEApp.on_mount` se ejecuta `bootstrap.startup(settings)`:
   - `settings.ensure_directories()` crea el directorio de datos, artefactos, logs y el padre de la base de datos.
   - `configure_logging(settings)` configura el logger `pse` con rotación y redacción.
   - `Database.connect(...)` abre SQLite con `foreign_keys=ON`, WAL, `synchronous=FULL`, `busy_timeout=5000`.
   - `apply_migrations(...)` aplica las migraciones pendientes dentro de una transacción `BEGIN IMMEDIATE`.
   - Se construyen los repositorios SQLite y se devuelve `ApplicationContext`.
4. La pantalla `MainMenuScreen` reemplaza la pantalla de inicio.
5. `PSEApp.on_unmount` cierra la conexión SQLite para terminar limpiamente el hilo de `aiosqlite`.

Si la inicialización falla, la TUI muestra `ErrorScreen` con un mensaje seguro y la ruta del log. Nunca se muestra un traceback en pantalla. Los errores no controlados de handlers de Textual se interceptan en `_handle_exception` para mantener la aplicación abierta; este hook depende de Textual 1.x (el rango permitido está fijado en `<2.0`).

## Configuración y logging

`Settings` es un `BaseSettings` de Pydantic Settings. La precedencia y las variables están en [`CONFIGURATION.md`](CONFIGURATION.md). Las rutas derivadas (`database_path`, `artifacts_dir`, `logs_dir`) se calculan a partir de `data_dir` si no se indican.

El logger `pse` escribe en `logs_dir/pse.log` con `RotatingFileHandler` (1 MB, 5 copias). La consola es opt-in y escribe en `stderr` para no corromper la TUI. `RedactingFormatter` sustituye valores secretos conocidos y patrones habituales (`Bearer`, `api_key`, `sk-...`) después de formatear, de modo que también cubre tracebacks.

## Persistencia

SQLite guarda **metadatos y referencias**. Los artefactos son archivos normales bajo `artifacts_dir`; su ruta se guarda relativa y validada (sin rutas absolutas, `..`, prefijos de unidad ni barras invertidas).

Esquema inicial (migración 1):

| Tabla | Contenido |
|---|---|
| `schema_migrations` | Versión, descripción y fecha de aplicación de cada migración |
| `projects` | Proyecto: id, nombre, descripción, timestamps |
| `sessions` | Sesión reanudable: proyecto, título, estado, timestamps |
| `artifacts` | Metadatos del artefacto: proyecto, sesión opcional, tipo, título, ruta relativa, versión actual |
| `artifact_versions` | Versión del artefacto: número, ruta, hash SHA-256, nota, fecha |

Reglas:

- Claves primarias UUID en texto; timestamps ISO 8601 UTC.
- Claves foráneas activadas por conexión; borrado en cascada de proyecto a sesiones/artefactos/versiones.
- `UNIQUE(project_id, relative_path)` y `UNIQUE(artifact_id, version_number)`.
- Repositorios con `add`, `get` y listados; los errores de unicidad se traducen a `DuplicateEntityError` y el resto a `PersistenceError`.
- Una conexión por proceso, con transacciones explícitas. No se usan transacciones anidadas.
- No se guardan claves de API en SQLite.

### Migraciones

`infrastructure/database/migrations.py` contiene una tupla ordenada de migraciones. `apply_migrations`:

1. Abre `BEGIN IMMEDIATE`.
2. Crea `schema_migrations` si no existe.
3. Comprueba que las versiones aplicadas sean contiguas y no superen la versión del código.
4. Ejecuta cada migración pendiente y registra su fila en la misma transacción.
5. Hace commit; cualquier error revierte todo.

La repetición es idempotente. Los tests cubren base vacía, repetición, versión futura, claves foráneas y rollback de una migración fallida.

## Modelo de dominio

Los modelos son Pydantic inmutables (`frozen`), con `extra="forbid"`, timestamps UTC obligatorios y validación de orden `updated_at >= created_at`. Los identificadores son UUID4. El detalle está en [`DOMAIN_MODEL.md`](DOMAIN_MODEL.md).

No se modelan todavía mensajes de entrevista, lógica adaptativa, generación de prompts, análisis de skills, grafo de suites ni motor de diff. `SpecificationState` solo representa el estado de información (confirmada/inferida/pendiente) y su procedencia.

## Abstracción de proveedores

`intelligence/types.py` define `ChatMessage`, `ChatRequest`, `ChatResponse` y `TokenUsage` sin tipos específicos de proveedor. `providers/base.py` define el `Protocol` `AIProvider` con `complete(...)` y `aclose()`.

`ProviderRegistry` registra fábricas por nombre. Los proveedores incluidos son:

- `fake`: determinista, sin red, usado por defecto y en tests.
- `reflection`: adaptador HTTP para Reflection Beam.

La configuración se mapea a `ProviderConfig` en `bootstrap.provider_config_from_settings`. `create_provider` construye el proveedor **bajo demanda**; el arranque de Fase 1 no lo instancia ni envía datos. Una clave ausente para Reflection no bloquea la aplicación local; solo falla si un flujo futuro intenta crear ese proveedor.

Los errores del adaptador se normalizan (`ProviderAuthenticationError`, `ProviderRateLimitError`, etc.) y conservan `request_id`, estado HTTP y `Retry-After` cuando existen. Los timeouts se traducen; `asyncio.CancelledError` se propaga sin envolver para permitir cancelación. El detalle de Reflection está en [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Interfaz

`PSEApp` es una `App[None]` de Textual con título, CSS externo y bindings `Q`/`Esc`. El menú principal usa `ListView`, por lo que las flechas y `Enter` funcionan sin lógica adicional. Las secciones pendientes abren `PendingScreen`; *Settings* abre `SettingsScreen` con la configuración efectiva y el esquema aplicado. `ErrorScreen` muestra un mensaje comprensible y la ruta del log.

No hay frontend web ni servidor HTTP. La persistencia de la UI se limita al contexto de aplicación y a la base de datos local.

## Seguridad y privacidad

- El contenido importado se trata como datos; no se ejecuta.
- No se envían proyectos completos a proveedores. En Fase 1 no hay llamadas externas.
- Las credenciales se leen del entorno o `.env` local ignorado por Git y se enmascaran en logs y pantallas.
- No se registran cuerpos de peticiones ni cabeceras de autorización.
- Los artefactos deben permanecer dentro de `artifacts_dir`; la validación de rutas lo impone en el dominio.
