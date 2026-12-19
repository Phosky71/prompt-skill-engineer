# Configuración

[English](../CONFIGURATION.md) | **Español**


Toda la configuración se valida con Pydantic Settings al arrancar. Una configuración inválida produce un `ConfigurationError`; en la CLI se muestra un mensaje y se sale con código 2, sin dejar la aplicación en un estado a medias.

## Precedencia

De mayor a menor prioridad:

1. Valores explícitos pasados al constructor de `Settings` (uso interno/tests).
2. Variables de entorno con prefijo `PSE_`.
3. Archivo `.env` del directorio actual.
4. Archivo TOML indicado por `PSE_CONFIG_FILE`; si no se indica, se usa `./pse.toml` cuando existe.
5. Perfil no secreto del proveedor guardado en `<data_dir>/provider.json` por `pse provider set` (`provider`, `base_url`, `model` y `approved_hosts`; nunca la clave).
6. Valores por defecto.

`PSE_CONFIG_FILE` debe apuntar a un archivo existente; si no, el arranque falla con un error claro. La ausencia del `pse.toml` por defecto es válida. `pse context` no carga este archivo de configuración; solo lee `PSE_LANGUAGE` y el idioma persistido en `provider.json` bajo `PSE_DATA_DIR`/`--data-dir` para localizar la salida. Sus opciones están en [`CLI.md`](CLI.md#pse-context). Los valores vacíos de variables de entorno se ignoran (`env_ignore_empty`); los espacios en blanco en campos que no los admiten producen error de validación.

El archivo `.env` está en `.gitignore`. No guardes secretos reales en `pse.toml` ni en `.env`; usa el entorno de la sesión o el almacén seguro mediante `pse provider set`. `pse provider set` tampoco escribe secretos en `.env`: solo guarda la configuración no secreta en `<data_dir>/provider.json` y la clave en el almacén del sistema.

## Variables de entorno

| Variable | Campo | Por defecto | Descripción |
|---|---|---|---|
| `PSE_DATA_DIR` | `data_dir` | Directorio de datos de usuario de `platformdirs` | Raíz de datos locales |
| `PSE_DATABASE_PATH` | `database_path` | `<data_dir>/pse.sqlite3` | Archivo SQLite de metadatos |
| `PSE_ARTIFACTS_DIR` | `artifacts_dir` | `<data_dir>/artifacts` | Archivos de artefactos |
| `PSE_LOGS_DIR` | `logs_dir` | `<data_dir>/logs` | Logs rotados |
| `PSE_LANGUAGE` | `language` | `en` | Idioma activo (`en` o `es`); `--language` lo sobrescribe |
| `PSE_LOG_LEVEL` | `log_level` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `PSE_LOG_CONSOLE` | `log_console` | `false` | Log de depuración a `stderr` (opt-in) |
| `PSE_AI_PROVIDER` | `ai_provider` | `fake` | `fake`, `reflection` u `openai_compatible` |
| `PSE_AI_BASE_URL` | `ai_base_url` | `https://api.reflection.ai/openai/v1` | URL base validada; obligatoria con `openai_compatible` |
| `PSE_AI_API_KEY` | `ai_api_key` | vacío | Secreto; resolución `PSE_AI_API_KEY` (entorno/configuración) > almacén de credenciales > ninguna; nunca se registra ni persiste en archivos |
| `PSE_AI_MODEL` | `ai_model` | `Beam-1.0-501B-A23B` | Identificador del modelo; obligatorio con `openai_compatible` |
| `PSE_AI_TIMEOUT_SECONDS` | `ai_timeout_seconds` | `60` | Timeout de petición (1–600 s) |
| `PSE_AI_MAX_COMPLETION_TOKENS` | `ai_max_completion_tokens` | vacío | Límite opcional de tokens de salida |
| `PSE_INTERVIEW_LANGUAGE` | `interview_language` | `es` | Idioma de las plantillas (`es`, `en`, etc.) |
| `PSE_INTERVIEW_HISTORY_LIMIT` | `interview_history_limit` | `8` | Turnos previos incluidos en el contexto (2–50) |
| `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` | `interview_max_repair_attempts` | `1` | Reintentos de reparación por turno (0–3) |
| `PSE_INTERVIEW_MAX_CRITICAL_PENDING` | `interview_max_critical_pending` | `0` | Pendientes críticos tolerados para cerrar (0-20) |
| `PSE_PROMPT_MAX_CHARS` | `prompt_max_chars` | `60000` | Longitud máxima del prompt (1.000-200.000) |
| `PSE_PROMPT_MAX_SECTION_CHARS` | `prompt_max_section_chars` | `8000` | Longitud máxima por sección (200-50.000) |
| `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` | `prompt_max_repair_attempts` | `1` | Reparaciones de salida del prompt (0-3) |
| `PSE_PROMPT_MAX_OPTIMIZATION_ITERATIONS` | `prompt_max_optimization_iterations` | `5` | Iteraciones de optimización por generación (1-20) |
| `PSE_SKILL_MAX_CHARS` | `skill_max_chars` | `80000` | Longitud máxima del `SKILL.md` (1.000-300.000) |
| `PSE_SKILL_MAX_SECTION_CHARS` | `skill_max_section_chars` | `10000` | Longitud máxima por sección de skill (200-60.000) |
| `PSE_SKILL_MAX_DESCRIPTION_CHARS` | `skill_max_description_chars` | `1024` | Longitud máxima de `description` (20-4.000) |
| `PSE_SKILL_MAX_REPAIR_ATTEMPTS` | `skill_max_repair_attempts` | `1` | Reparaciones de salida de skill (0-3) |
| `PSE_SKILL_MAX_OPTIMIZATION_ITERATIONS` | `skill_max_optimization_iterations` | `5` | Iteraciones de optimización por skill (1-20) |
| `PSE_SKILL_IMPORT_MAX_FILES` | `skill_import_max_files` | `100` | Archivos máximos por importación (1-1.000) |
| `PSE_SKILL_IMPORT_MAX_FILE_BYTES` | `skill_import_max_file_bytes` | `200000` | Bytes máximos por archivo (1.000-2.000.000) |
| `PSE_SKILL_IMPORT_MAX_TOTAL_BYTES` | `skill_import_max_total_bytes` | `2000000` | Bytes totales aceptados (1.000-20.000.000) |
| `PSE_SKILL_IMPORT_MAX_DEPTH` | `skill_import_max_depth` | `6` | Profundidad máxima de directorios (1-12) |
| `PSE_SKILL_REDUNDANCY_THRESHOLD` | `skill_redundancy_threshold` | `0.9` | Similitud mínima para redundancia (0.5-1.0) |
| `PSE_SKILL_ANALYSIS_MAX_CONTEXT_CHARS` | `skill_analysis_max_context_chars` | `60000` | Contexto máximo enviado al analizador (1.000-200.000) |
| `PSE_SUITE_MAX_MEMBERS` | `suite_max_members` | `200` | Miembros máximos por suite (1-2.000) |
| `PSE_SUITE_MAX_DEPENDENCIES` | `suite_max_dependencies` | `1000` | Dependencias máximas por suite (1-10.000) |
| `PSE_SUITE_HIGH_IN_DEGREE` | `suite_high_in_degree` | `4` | Grado de entrada que marca un punto único de fallo (1-100) |
| `PSE_SUITE_RESPONSIBILITY_THRESHOLD` | `suite_responsibility_threshold` | `0.82` | Similitud mínima para responsabilidades solapadas (0.5-1.0) |
| `PSE_SUITE_ANALYSIS_MAX_CONTEXT_CHARS` | `suite_analysis_max_context_chars` | `60000` | Contexto máximo enviado al análisis de suite (1.000-200.000) |
| `PSE_KNOWLEDGE_MAX_ENTRIES` | `knowledge_max_entries` | `5000` | Entradas máximas por proyecto (1-50.000) |
| `PSE_KNOWLEDGE_ENTRY_MAX_CHARS` | `knowledge_entry_max_chars` | `200000` | Longitud máxima de una entrada (1.000-1.000.000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILES` | `knowledge_import_max_files` | `50` | Archivos escaneados por importación (1-1.000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILE_BYTES` | `knowledge_import_max_file_bytes` | `1000000` | Bytes por documento (1.000-20.000.000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_TOTAL_BYTES` | `knowledge_import_max_total_bytes` | `10000000` | Bytes totales importados (1.000-100.000.000) |
| `PSE_KNOWLEDGE_IMPORT_MAX_DEPTH` | `knowledge_import_max_depth` | `4` | Profundidad de documentos (1-12) |
| `PSE_KNOWLEDGE_CONTEXT_MAX_CHARS` | `knowledge_context_max_chars` | `12000` | Presupuesto por defecto del paquete (500-200.000) |
| `PSE_KNOWLEDGE_CONTEXT_MAX_TOKENS` | `knowledge_context_max_tokens` | `3000` | Tokens estimados por defecto (100-50.000) |
| `PSE_KNOWLEDGE_CONTEXT_MAX_ENTRIES` | `knowledge_context_max_entries` | `50` | Entradas máximas por paquete (1-500) |
| `PSE_KNOWLEDGE_CONTEXT_ITEM_MAX_CHARS` | `knowledge_context_item_max_chars` | `4000` | Caracteres por entrada en el paquete (200-100.000) |
| `PSE_KNOWLEDGE_SEARCH_MAX_CANDIDATES` | `knowledge_search_max_candidates` | `5000` | Candidatos máximos de búsqueda (100-20.000) |
| `PSE_KNOWLEDGE_DUPLICATE_SIMILARITY` | `knowledge_duplicate_similarity` | `0.9` | Similitud para duplicados (0.5-1.0) |
| `PSE_KNOWLEDGE_USE_FTS` | `knowledge_use_fts` | `true` | Usar FTS5 si está disponible; si no, alternativa determinista |
| `PSE_BACKUP_BEFORE_MIGRATION` | `backup_before_migration` | `true` | Copia verificada antes de migrar una base existente |
| `PSE_BACKUP_KEEP` | `backup_keep` | `5` | Backups conservados por rotación (1-100) |
| `PSE_CONFIG_FILE` | — | `./pse.toml` si existe | Selecciona el TOML de configuración |

Las rutas relativas se resuelven contra el directorio de trabajo. `~` se expande. El directorio de datos por defecto depende del sistema (`platformdirs`), por ejemplo `%LOCALAPPDATA%\Operia\pse` en Windows o `~/.local/share/pse` en Linux; no se asume una ruta absoluta concreta en el código.

## Ejemplo TOML

Copia `config/pse.toml.example` a `pse.toml` (ignorado por Git) o apunta `PSE_CONFIG_FILE` a tu archivo:

```toml
data_dir = "C:/ruta/a/mis/datos"   # ejemplo; usa una ruta válida de tu equipo
log_level = "INFO"
log_console = false

ai_provider = "fake"
ai_model = "Beam-1.0-501B-A23B"
# Para openai_compatible define también ai_base_url (URL base validada).
# pse provider set guarda provider, base_url y model en <data_dir>/provider.json
# (no secreto) y la clave en el almacén seguro del sistema.
ai_timeout_seconds = 60
interview_language = "es"
interview_history_limit = 8
interview_max_repair_attempts = 1
interview_max_critical_pending = 0
prompt_max_chars = 60000
prompt_max_section_chars = 8000
prompt_max_repair_attempts = 1
prompt_max_optimization_iterations = 5
skill_max_chars = 80000
skill_max_section_chars = 10000
skill_max_description_chars = 1024
skill_max_repair_attempts = 1
skill_max_optimization_iterations = 5
skill_import_max_files = 100
skill_import_max_file_bytes = 200000
skill_import_max_total_bytes = 2000000
skill_import_max_depth = 6
skill_redundancy_threshold = 0.9
skill_analysis_max_context_chars = 60000
suite_max_members = 200
suite_max_dependencies = 1000
suite_high_in_degree = 4
suite_responsibility_threshold = 0.82
suite_analysis_max_context_chars = 60000
knowledge_max_entries = 5000
knowledge_entry_max_chars = 200000
knowledge_import_max_files = 50
knowledge_import_max_file_bytes = 1000000
knowledge_import_max_total_bytes = 10000000
knowledge_import_max_depth = 4
knowledge_context_max_chars = 12000
knowledge_context_max_tokens = 3000
knowledge_context_max_entries = 50
knowledge_context_item_max_chars = 4000
knowledge_search_max_candidates = 5000
knowledge_duplicate_similarity = 0.9
knowledge_use_fts = true
# No pongas ai_api_key aquí. Usa PSE_AI_API_KEY en el entorno o `pse provider set`.
```

El TOML usa las claves planas del modelo, no una sección `[pse]`.

## Logging

- Archivo: `<logs_dir>/pse.log`.
- Rotación: 1 MB por archivo, 5 copias.
- Formato: fecha, nivel, logger y mensaje.
- La consola (`stderr`) solo se activa con `PSE_LOG_CONSOLE=true` o `log_console = true`; está pensada para depuración y se mantiene separada de la TUI.
- `RedactingFormatter` enmascara el valor de `PSE_AI_API_KEY`, la clave resuelta del almacén de credenciales y patrones como `Bearer ...`, `api_key=...` y `sk-...`, incluidos los tracebacks.
- La pantalla de error muestra un mensaje comprensible y la ruta del log, no el contenido técnico.

## Proveedor de IA

`fake` es el valor por defecto para que el arranque y las pruebas sean locales y deterministas. No realiza red ni lee la clave.

Para habilitar Reflection Beam de forma explícita:

```powershell
$env:PSE_AI_PROVIDER = "reflection"
$env:PSE_AI_API_KEY = "<clave>"
pse
```

Para usar cualquier servicio compatible con OpenAI Chat Completions:

```powershell
$env:PSE_AI_PROVIDER = "openai_compatible"
$env:PSE_AI_BASE_URL = "https://proveedor.example/v1"
$env:PSE_AI_MODEL = "mi-modelo"
# PSE_AI_API_KEY en el entorno o clave guardada con `pse provider set`
pse provider show
pse doctor --verify-provider
```

También puedes ejecutar `pse provider set` (interactivo con entrada oculta o
`--key-stdin`), `pse provider show` y `pse provider clear` (con `--yes` para
omitir confirmación). La primera vez que se configura un host distinto de
Reflection se muestra el destino y se exige escribir `CONFIRMAR`; los hosts
autorizados se guardan en `provider.json` (no secreto). La clave **nunca** se
acepta como argumento de línea de comandos.

La URL base debe ser `https` (o `http` solo en loopback/red privada, con aviso
explícito), no puede incluir credenciales embebidas, consultas, fragmentos ni
terminar en `/chat/completions`, `/responses` o `/models`, y normaliza la barra
final. TLS se verifica siempre, no se siguen redirecciones y timeout y tamaño de
respuesta están acotados. El proveedor genérico solo usa Chat Completions sin
streaming y `GET /models` opcional para la verificación (degrada con mensaje
claro si no existe).

El proveedor se construye al arrancar para la entrevista y el prompt, pero **no
se envía ninguna petición** hasta que el usuario inicia una entrevista o
genera/revisa un prompt. Si `PSE_AI_PROVIDER=reflection` u `openai_compatible` y
falta la clave, el arranque de la TUI sigue funcionando y las pantallas de
entrevista/prompt muestran que el proveedor no está disponible. Detalle completo
de proveedores, validación, errores y almacén de credenciales en
[`PROVIDERS.md`](PROVIDERS.md) y [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Entrevista

`PSE_INTERVIEW_LANGUAGE` se sustituye en las plantillas versionadas de `application/interview/prompts/`. `PSE_INTERVIEW_HISTORY_LIMIT` acota los turnos previos enviados al proveedor; la especificación completa siempre se incluye para que el contexto sea coherente. Los reintentos de reparación solo cubren JSON inválido o propuestas rechazadas por las reglas de la aplicación, nunca reintentos de red.

## Generación y optimización de prompts

`PSE_PROMPT_MAX_CHARS` y `PSE_PROMPT_MAX_SECTION_CHARS` alimentan el linter determinista. `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` limita los reintentos ante JSON inválido o propuestas que incumplen las reglas. `PSE_PROMPT_MAX_OPTIMIZATION_ITERATIONS` impide bucles de optimización por generación. Los valores se validan al arrancar. Detalle en [`PROMPT_GENERATION.md`](PROMPT_GENERATION.md).

## Skill Architect

Los valores `PSE_SKILL_*` alimentan el linter y los límites del Skill Architect: longitud del artefacto compuesto, longitud por sección, longitud de la descripción exportable, reparaciones de JSON estructurado e iteraciones de optimización por generación. Se validan al arrancar. Detalle en [`SKILL_ARCHITECT.md`](SKILL_ARCHITECT.md).

## Skill Optimizer

`PSE_SKILL_IMPORT_*` limita la importación antes de leer contenido: número de archivos, tamaño por archivo, tamaño total y profundidad. Lo rechazado se registra en el informe con su motivo. `PSE_SKILL_REDUNDANCY_THRESHOLD` controla la detección de párrafos casi idénticos. `PSE_SKILL_ANALYSIS_MAX_CONTEXT_CHARS` acota lo que se envía al proveedor; el contenido se recorta y se enmascaran secretos conocidos. Detalle en [`SKILL_OPTIMIZER.md`](SKILL_OPTIMIZER.md).

## Skill Suite

`PSE_SUITE_MAX_MEMBERS` y `PSE_SUITE_MAX_DEPENDENCIES` limitan el tamaño de la
suite antes de analizarla. `PSE_SUITE_HIGH_IN_DEGREE` define cuándo un miembro se
considera punto único de fallo. `PSE_SUITE_RESPONSIBILITY_THRESHOLD` controla la
detección de responsabilidades solapadas. `PSE_SUITE_ANALYSIS_MAX_CONTEXT_CHARS`
acota el contexto enviado al proveedor; el contenido se recorta y se enmascaran
secretos. Detalle en [`SKILL_SUITE.md`](SKILL_SUITE.md).

El cierre por suficiencia lo decide la aplicación con cobertura de dimensiones obligatorias, contradicciones abiertas y pendientes críticos; la sugerencia del modelo no lo fuerza. Detalle en [`INTERVIEW_ENGINE.md`](INTERVIEW_ENGINE.md).

## Project Knowledge

Los valores `PSE_KNOWLEDGE_*` limitan entradas, importación, búsqueda y paquetes de contexto. `PSE_KNOWLEDGE_USE_FTS` activa FTS5 cuando SQLite lo soporta; si no, se usa la tabla normal con el mismo contrato. El presupuesto y la política por proyecto se guardan como datos y se pueden ajustar desde la UI. Detalle en [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).

`PSE_BACKUP_BEFORE_MIGRATION` y `PSE_BACKUP_KEEP` controlan las copias consistentes en `data_dir/backups`. `pse backup` crea por defecto un ZIP completo (base + artefactos + manifiesto); `pse backup --db-only` y el backup previo a migración son parciales de base de datos. Un backup previo a migración se crea solo si la base ya tenía esquema anterior y datos; un fallo de backup impide migrar. Los respaldos no están cifrados y contienen artefactos completos. Detalle y restauración en [`RELEASE.md`](RELEASE.md#6-respaldo-y-restauración).

## Secretos y privacidad

- No guardes claves en el repositorio, en SQLite, en `pse.toml`, en
  `provider.json` ni en logs. `pse provider set` solo escribe la clave en el
  almacén seguro del sistema (`keyring`, servicio `pse`) y nunca en archivos.
- Resolución de la clave: `PSE_AI_API_KEY` en el entorno/configuración >
  almacén de credenciales del sistema para el perfil `<proveedor>@<host>` >
  ninguna. Los informes muestran el origen y el backend, nunca el valor.
- Solo se admiten backends seguros del sistema (Windows Credential Manager,
  macOS Keychain, Secret Service/libsecret, KWallet; cadena solo con todos
  seguros). Se rechazan `keyrings.alt`, `fail`, nulo y desconocidos; sin backend
  utilizable se informa y `PSE_AI_API_KEY` sigue siendo la alternativa.
- Los resúmenes de configuración muestran `***` o `(no configurada)`.
- No se envía el proyecto completo a un proveedor. La entrevista envía idea, especificación, preguntas/contradicciones abiertas e historial acotado.
- El contenido importado se trata como datos, nunca se ejecuta.

## Dónde viven los datos

| Dato | Ubicación |
|---|---|
| SQLite | `database_path` (por defecto `<data_dir>/pse.sqlite3`) |
| Artefactos | `artifacts_dir` (archivos normales) |
| Logs | `logs_dir/pse.log` y rotaciones |
| Exportaciones por defecto | `<data_dir>/exports/prompt-<session_id>.md` si no se indica ruta |
| Perfil de proveedor (no secreto) | `<data_dir>/provider.json` (`provider`, `base_url`, `model`, `approved_hosts`) |
| Credenciales | Variable de entorno `PSE_AI_API_KEY` o almacén seguro del sistema (`keyring`, servicio `pse`); nunca SQLite ni archivos |

Los archivos `.sqlite3`, `.db`, `.env`, `workspace/`, `pse.toml` y los entornos `.venv*` están excluidos por `.gitignore`.

## Artefactos y almacén

`artifacts_dir` contiene el archivo canónico de cada artefacto y un directorio interno reservado `.pse/` con snapshots, journals, temporales y cuarentena. No edites `.pse/` a mano: el arranque reconcilia journals incompletos y detecta archivos alterados. Las rutas de usuario no pueden empezar por `.pse` ni salir de `artifacts_dir`.

La estructura, el protocolo de escritura y la estrategia de integridad están en [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md).

## Reproducibilidad

El repositorio incluye `uv.lock`, generado con `uv 0.13.14`. Para instalar exactamente las versiones bloqueadas:

```powershell
uv sync --frozen --extra dev
```

Tras cambiar `pyproject.toml`, regenera y valida:

```powershell
uv lock
uv lock --check
```

La integración continua automática ejecuta las mismas comprobaciones fuera de
GitHub sobre Ubuntu Linux con Python 3.11–3.14. El workflow de GitHub Actions es
solo manual (`Actions → CI → Run workflow`). La referencia completa de la CLI,
instalación global y variables en CMD/PowerShell está en [`CLI.md`](CLI.md).
