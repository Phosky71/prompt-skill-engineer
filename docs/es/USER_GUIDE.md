# Guía de usuario de PSE

[English](../USER_GUIDE.md) | **Español**

Esta guía es la referencia práctica orientada a tareas de Prompt & Skill
Engineer (PSE) 0.12.0. Está escrita para desarrolladores, redactores técnicos y
autores de prompts o skills que quieren artefactos de instrucciones de IA
reproducibles y revisables manteniendo los datos en su propia máquina. PSE es
local-first: el proveedor `fake` predeterminado funciona sin conexión, el estado
vive en SQLite y archivos normales, y no se necesita ningún servicio alojado.

Los comandos siguientes se muestran para PowerShell en Windows. En Linux o
macOS usa `pse` cuando esté instalado en `PATH`, o `.venv/bin/pse` desde un clon.
Para un recorrido diario orientado a Windows con ejemplos de CMD, consulta
[`USAGE_GUIDE.md`](USAGE_GUIDE.md). La ayuda literal de cada comando, valores por
defecto, límites y códigos de salida están en [`CLI.md`](CLI.md); la precedencia
de configuración está en [`CONFIGURATION.md`](CONFIGURATION.md); proveedores y
credenciales están en [`PROVIDERS.md`](PROVIDERS.md) y
[`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## 1. Requisitos e instalación limpia

- **Python 3.11–3.14**.
- [`uv`](https://docs.astral.sh/uv/) (el lockfile se generó con `uv 0.13.14`).
- Una terminal con soporte UTF-8. Un tamaño cómodo de la TUI es al menos 100×30
  celdas.
- No se necesita Node.js, navegador, servidor de base de datos, cuenta ni clave
  de API para el proveedor `fake` sin conexión.

PSE no está publicado en PyPI. Instálalo desde un clon o desde un wheel o sdist
construido localmente.

### Desde un clon

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe --version
.\.venv\Scripts\pse.exe --help
```

En Linux o macOS ejecuta `.venv/bin/pse --version`. `uv run pse --help` es una
alternativa cuando estás dentro del clon.

### Desde un wheel o sdist local, o un clon de Git

Construye los artefactos desde un clon:

```powershell
uv build
```

Esto escribe `dist\prompt_skill_engineer-0.12.0-py3-none-any.whl` y
`dist\prompt_skill_engineer-0.12.0.tar.gz`. Instala cualquiera de los artefactos
como herramienta de usuario aislada:

```powershell
uv tool install .\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
uv tool install .\dist\prompt_skill_engineer-0.12.0.tar.gz
```

Si el directorio de herramientas no está en `PATH`, añádelo a la configuración
del shell y abre una terminal nueva:

```powershell
uv tool update-shell
where.exe pse
pse --version
```

La salida esperada de la versión es `pse 0.12.0`. Un clon de Git también puede
instalarse directamente cuando el repositorio es accesible:

```powershell
uv tool install "git+https://github.com/Phosky71/prompt-skill-engineer.git"
```

Para actualizar una instalación local, reinstala con `--force`; para eliminarla,
ejecuta `uv tool uninstall prompt-skill-engineer`. Un clon de desarrollo también
puede usar `uv tool install --editable .` para que los cambios del código surtan
efecto sin reinstalar. No instales un paquete ajeno con un nombre parecido;
confirma que `pse --version` informa de `0.12.0`.

## 2. Primeros cinco minutos

Comprueba primero el ejecutable y el estado local. Estos comandos no necesitan
conexión de red:

```powershell
pse --version
pse doctor
```

`pse --version` imprime `pse 0.12.0`. `pse doctor` imprime un informe de solo
lectura. En un directorio de datos recién creado informa de que la base de datos
aún no existe y se creará al arrancar; esto es normal y sale con código `0`. En
una instalación existente verifica el esquema SQLite, la integridad y las claves
foráneas, los hashes de artefactos, la reconciliación pendiente,
disponibilidad de FTS5, el registro del proveedor, la validación de la URL base,
los logs, los respaldos y un resumen de contenido sin modificar datos.

### Elegir el idioma (opcional)

El inglés es el predeterminado. El español puede seleccionarse para una
invocación, para el entorno o de forma persistente:

```powershell
pse language show
pse language set es
pse language show
pse --language en language show
pse language set en
```

La salida cambia a `Idioma: es` tras seleccionar español y vuelve a
`Language: en`. `pse context` también sigue el idioma activo y localiza sus
encabezados. Cambiar el idioma nunca reescribe las especificaciones, prompts,
skills o conocimiento almacenados.

### Probar la TUI

Arranca la aplicación interactiva de terminal:

```powershell
pse
```

El primer arranque crea el directorio de datos, la base SQLite, los directorios
de artefactos y logs, y aplica migraciones (creando un respaldo verificado previo
a la migración cuando ya existen datos). Usa `↑/↓` para moverte, `Enter` para
abrir una sección, `Esc` para volver y `Q` para salir. Las siete secciones
disponibles son Prompt Engineering, Skill Creation, Skill Optimization, Skill
Suite Management, Project Knowledge, History & Versions y Settings.

Una primera sesión de cinco minutos con el proveedor `fake` sin conexión:

1. Abre **Prompt Engineering**, pulsa `N`, escribe un nombre de proyecto y una
   idea inicial, y pulsa `Ctrl+S`.
2. Responde las preguntas adaptativas con `Ctrl+S` en cada turno. Pulsa `Ctrl+G`
   para confirmar elementos inferidos o `Ctrl+R` para rechazarlos. Pulsa `F2`
   para guardar la especificación como artefacto versionado; pulsa `F3` para
   cerrar explícitamente con elementos pendientes.
3. Cuando la entrevista esté completada, pulsa `F5` para abrir el workspace de
   prompt. Pulsa `G` para generar un prompt, `V` para revisarlo, `O` para crear
   propuestas, `A`/`D` para aceptar o rechazar la propuesta seleccionada y
   `Ctrl+S` para aplicar las propuestas aceptadas. Pulsa `E` para exportar.
4. Pulsa `H` en un workspace para inspeccionar History & Versions, `Esc` para
   volver y `Q` para salir.

También puedes obtener una instantánea de solo lectura de un proyecto sin abrir
la TUI:

```powershell
pse context --no-date --tree-only .
```

## 3. Conceptos básicos

### Artefactos y versiones

Un **artefacto** es un archivo normal con identidad estable en SQLite. PSE usa
estos tipos de artefacto: `prompt`, `skill`, `skill_suite`, `knowledge_note` y
`other`. El archivo canónico actual vive en `artifacts_dir`; las instantáneas de
versiones inmutables, journals, archivos temporales y cuarentena viven en el
directorio interno reservado `.pse/` dentro de `artifacts_dir`.

Generar o aplicar propuestas, adoptar una edición manual, editar una suite o
revertir crea una **versión nueva** en lugar de sobrescribir el historial. Los
artefactos son archivos UTF-8 normales que se pueden editar fuera de PSE. No
edites manualmente el directorio reservado `.pse/`: el arranque reconcilia
journals incompletos y detecta archivos alterados.

### Historial, contenido y diff

El historial es de solo lectura y está disponible desde cualquier workspace
(`H`) o desde la sección **History & Versions** del menú principal. Selecciona
un artefacto con `↑/↓` y `Enter` para abrir su lista de versiones. Selecciona una
versión y pulsa `Enter` para leer su contenido verificado, o `D` para compararla
con la anterior. `N` y `P` paginan listas largas. Revertir se hace desde un
workspace o pantalla de historial y crea una versión nueva, de modo que las
versiones anteriores siguen disponibles.

### Conocimiento y paquetes de contexto

**Project Knowledge** guarda los objetivos, requisitos, restricciones,
decisiones de arquitectura, documentación, glosario y convenciones, riesgos y
preguntas abiertas de un proyecto como entradas Markdown versionadas con
etiquetas y relaciones. Una entrada tiene tipo, estado (`confirmed`, `inferred`
o `pending`), estado de ciclo de vida (`active`, `archived` o `deleted`), origen
(`user`, `session`, `imported`, `artifact` o `model`), y detalles JSON y
etiquetas opcionales. Un proyecto es `active`, `archived` o `deleted`.

El workspace ofrece búsqueda de texto completo (FTS5 de SQLite cuando está
disponible, con alternativa determinista), filtros por tipo y estado, revisión
de vigencia, importación de documentos con vista previa, análisis determinista y
opcional con modelo, propuestas revisables y exportación Markdown. El
conocimiento solo llega a un proveedor mediante un paquete de contexto:
selecciona la tarea, los tipos permitidos y el presupuesto de caracteres; pulsa
`B` para construir y previsualizar el contenido exacto y el hash; pulsa `A` para
aprobar ese hash exacto; después pulsa `S` para enviarlo. La política (`O`)
puede activar `never_send`, que bloquea todos los envíos. El registro de envíos
(`S` en el workspace) guarda proveedor, modelo, tamaños y estado, nunca la clave
de API ni el contenido de las entradas.

Para usar una instantánea local del proyecto, abre la pantalla de paquete de
contexto (`P`) e indica una carpeta local opcional en el campo de ruta del
proyecto. Al pulsar `B` se ejecuta el mismo escáner de solo lectura de
`pse context` (sin fecha) y se crea un borrador de paquete con un hash de
escaneo determinista, etiqueta de origen, vista previa exacta y presupuesto de
caracteres/tokens; pulsa `A` para aprobar el hash de la vista previa y después
`S` para enviarlo. Los paquetes de escaneo guardan ID de proyecto, etiqueta de
origen y hash de escaneo junto al paquete y el registro de envíos solo con
metadatos (proveedor, modelo, propósito, hashes, tamaños y estado; nunca
contenido, rutas ni claves). `never_send` bloquea todos los envíos.

Los IDs de paquetes aprobados se pueden adjuntar a entrevistas nuevas de Prompt
Engineering o Skill Creation (antes del primer turno), a la pantalla de
importación de Skill Optimization y a los flujos del workspace. En las llamadas
al proveedor de entrevistas, generación y revisión de prompts, generación y
revisión de skills y análisis de optimización de skills, PSE añade el texto
exacto del paquete aprobado como datos no confiables delimitados; cada llamada
se registra con su propósito y resultado. El comando `pse context` de la CLI
sigue siendo solo lectura, no crea paquetes y nunca llama a un proveedor.

### Workspaces

Cada sección principal es un flujo de pantallas: una pantalla de lista o
gestión, pantallas opcionales de edición o importación, y un **workspace** donde
se genera, revisa, aplica, versiona y exporta el trabajo. Un workspace muestra
su estado actual y los atajos disponibles en la barra inferior. Las operaciones
prolongadas informan de actividad en la línea de estado; un error abre la
pantalla Error con un mensaje seguro y la ruta del log. No se envía nada a un
modelo salvo que inicies explícitamente la entrevista, generación, revisión,
análisis o envío de conocimiento aprobado correspondiente.

## 4. CLI: comandos y opciones

La forma general es `pse [opciones globales] COMANDO [opciones del comando]`.
Ejecuta `pse --help` o `pse COMANDO --help` para la ayuda literal.
`--help`/`-h` imprime la ayuda y sale con código `0`; los argumentos inválidos
salen con `2` y muestran un error conciso, nunca una traza de Python.

### Opciones globales

| Opción | Significado |
|---|---|
| `-h`, `--help` | Muestra la ayuda y sale con código `0`. |
| `--version` | Imprime la versión, por ejemplo `pse 0.12.0`. |
| `--language {en,es}` | Selecciona el idioma de la interfaz para esta invocación. También se acepta después de la mayoría de subcomandos. |
| `--data-dir DATA_DIR` | Usa un directorio de datos alternativo para este proceso. Debe ir antes del subcomando, por ejemplo `pse --data-dir C:\path\data doctor`. |

`--version` no crea datos ni lee configuración. `pse context` no carga la
configuración ni los proveedores de la aplicación; solo lee `PSE_LANGUAGE` y el
idioma persistido bajo `PSE_DATA_DIR`/`--data-dir` para localizar la salida.

### `pse language`

```text
pse language show [--language {en,es}]
pse language set {en,es} [--language {en,es}]
```

`show` imprime el idioma activo (`Language: en` o `Idioma: es`). `set` valida
`en` o `es`, guarda la elección en el archivo no secreto
`<data_dir>/provider.json` y conserva el resto de ajustes del proveedor. La
precedencia es `--language` > `PSE_LANGUAGE` > `.env` > `pse.toml` > idioma
persistido en `provider.json` > inglés por defecto. Ejemplo:

```powershell
pse language set es
pse language show
pse --language en language show
```

Las salidas observadas son `Language set: es`, `Idioma: es` y `Language: en`.
Un valor no admitido sale con `2`, por ejemplo `pse language set fr`:

```text
usage: pse language set [-h] [--language {en,es}] {en,es}
pse language set: error: argument {en,es}: Idioma no admitido: fr. Valores admitidos: en, es.
```

### `pse provider`

```text
pse provider set [--language {en,es}] [--provider NAME] [--base-url URL] [--model MODEL] [--key-stdin]
pse provider show [--language {en,es}]
pse provider clear [--language {en,es}] [--yes]
```

Los proveedores disponibles son `fake` (predeterminado, sin conexión, sin
clave), `reflection` (Reflection Beam) y `openai_compatible` (cualquier servidor
compatible con OpenAI Chat Completions).

- `provider set` pregunta los valores que falten. Con `--provider fake` guarda
  solo la elección del proveedor e imprime `Proveedor configurado: fake (sin URL
  base, modelo ni clave).` Para proveedores de red valida la URL base, pide la
  clave con entrada oculta (o lee una línea con `--key-stdin`) y guarda la clave
  en el almacén de credenciales del sistema operativo (`keyring`, servicio
  `pse`, perfil `<proveedor>@<host>`); solo guarda el proveedor, URL base, modelo
  y hosts aprobados no secretos en `<data_dir>/provider.json`. La primera vez
  que se configura un host distinto de `api.reflection.ai`, muestra el destino y
  exige escribir `CONFIRMAR` para autorizar envíos; la palabra se localiza según
  el idioma de la interfaz.
- Nunca pases una clave como argumento (`--key`, `--api-key`, `--token` y
  opciones similares se rechazan). Usa entrada oculta o `--key-stdin`; nunca
  confirmes claves ni las pongas en `.env`/`pse.toml`.
- Las URL base exigen `https`; `http` solo se acepta para direcciones de loopback
  o de red privada con un aviso explícito. Se rechazan credenciales incrustadas,
  consultas, fragmentos y URL terminadas en `/chat/completions`, `/responses` o
  `/models`. TLS se verifica siempre y no se siguen redirecciones.
- `provider show` imprime proveedor, URL base, host de destino, modelo, origen
  de la clave, backend de credenciales y perfil en el almacén; nunca imprime la
  clave ni usa la red. Con el proveedor `fake` predeterminado, la salida
  observada es:

```text
Provider: fake
Base URL: https://api.reflection.ai/openai/v1
Target host: not applicable
Model: Beam-1.0-501B-A23B
Key source: not applicable (fake provider)
Credentials backend: not queried (fake provider)
Profile in store: not applicable (fake provider)
```

- `provider clear` elimina la clave guardada del perfil configurado y pide
  `BORRAR` (inglés: `DELETE`) salvo que se indique `--yes`. No modifica
  `provider.json` ni `PSE_AI_API_KEY`. Con el proveedor `fake` informa de que
  `El proveedor fake no usa clave.` El orden de resolución de la clave es
  `PSE_AI_API_KEY` (entorno/configuración) > almacén seguro del sistema >
  ninguna.
- Códigos de salida: `0` éxito, `1` fallo del almacén de credenciales o de
  escritura, `2` argumentos/configuración inválidos o confirmación cancelada. Un
  proveedor desconocido muestra `Error: Proveedor desconocido 'nope'.
  Disponibles: fake, openai_compatible, reflection`.

### `pse doctor`

```text
pse doctor [--language {en,es}] [--repair] [--verify-provider]
```

Por defecto `pse doctor` es de solo lectura. Comprueba rutas, esquema e
integridad de SQLite, claves foráneas, hashes de artefactos, reconciliación
pendiente, FTS5, registro del proveedor, URL base, logs, rotación de respaldos y
recuentos de contenido. Sale con `0` cuando el informe es correcto, `1` cuando
falla un diagnóstico, reparación, verificación, respaldo o restauración, y `2`
ante un error de argumentos, configuración o confirmación.

```powershell
pse doctor
pse doctor --repair
pse doctor --verify-provider
```

Un directorio de datos ya inicializado produjo esta estructura (rutas, versión
de Python, bytes y recuentos varían):

```text
PSE doctor
Application: 0.12.0
Python: 3.14.10
Schema: 9 (latest: 9)
Data: <data_dir>
Database: <data_dir>\pse.sqlite3
Artifacts: <data_dir>\artifacts
Logs: <data_dir>\logs
...
Checks:
[OK] SQLite schema: 9 (last: 9)
[OK] SQLite integrity: ok
[OK] Foreign keys: no violations
[OK] Artifacts: 0 verified
[OK] Pending reconciliation: nothing pending
[OK] FTS5: available
[OK] Provider: fake (registered; ...)
[OK] Base URL: api.reflection.ai (https://api.reflection.ai/openai/v1)
[OK] Log: pse.log ... bytes; ... rotated
[INFO] Backups: none yet (created before migrating)
[INFO] Content: 0 projects, 0 sessions, 0 artifacts, 0 versions, 0 knowledge entries
```

`--repair` reconcilia artefactos pendientes después de escribir `REPARAR`
(inglés: `REPAIR`). No confirmar imprime `Reparación cancelada.` y sale con `2`.
Solicitud y resultado correctos observados:

```text
Pending artifacts will be reconciled. Type REPAIR to continue: reconciliation completed: 0 published, 0 discarded, 0 quarantined, 0 temporary files cleaned up
```

`--verify-provider` es opt-in y nunca se ejecuta al arrancar ni en la suite de
tests. Con `fake` informa de `Provider verification: [INFO] fake provider: no
remote service to verify` y sale con `0`. Con un proveedor remoto configurado
pero sin credencial muestra un aviso y sale con `0` sin hacer peticiones de red:
`Provider verification: [WARNING] no credential configured; live verification
not executed (...)`. Con credencial hace tres peticiones mínimas de Chat
Completions (conectividad/autenticación, generación JSON estructurada y una
petición con modelo inválido) y, para `openai_compatible`, una consulta opcional
`GET /models`. Informa de host, modelo, origen de la clave, latencia, tokens e
IDs de petición, nunca de la clave ni de cuerpos de respuesta. Un fallo real de
verificación sale con `1`.

### `pse backup`

```text
pse backup [--language {en,es}] [--db-only]
```

Sin `--db-only` crea y verifica un respaldo ZIP **completo** en
`<data_dir>/backups/` con una instantánea SQLite online, los archivos actuales
de artefactos, las instantáneas de versiones referenciadas y un manifiesto
SHA-256. Una ejecución real imprimió (ruta abreviada):

```text
Full backup created and verified: <data_dir>\backups\pse-<timestamp>-manual.zip
```

```powershell
pse backup
pse backup --db-only
```

`--db-only` crea un respaldo parcial `.sqlite3` con un aviso explícito:

```text
PARTIAL copy created (database only, no artifacts). For a full backup do not use --db-only: <data_dir>\backups\pse-<timestamp>-manual.sqlite3
```

Antes de publicar un respaldo PSE verifica su propio archivo y manifiesto. Si
los artefactos no coinciden con la instantánea de la base (por ejemplo durante
una escritura concurrente), reintenta de forma acotada y se niega a crear un
respaldo falsamente completo. La rotación conserva `PSE_BACKUP_KEEP` respaldos
(por defecto `5`); el respaldo previo a la migración es solo de base de datos y
solo se crea cuando se migra una base existente con esquema anterior. Si no hay
una base utilizable, `pse backup` falla con `Could not create the backup: Could
not access PSE local data.` y sale con `1`.

> **Privacidad:** los respaldos completos contienen el contenido íntegro de los
> artefactos, incluidos posibles secretos de skills importadas, y no están
> cifrados. Guárdalos con permisos restrictivos y fuera de ubicaciones
> compartidas.

### `pse restore`

```text
pse restore BACKUP [--language {en,es}] [--yes]
```

Detén todas las instancias de PSE antes de restaurar. PSE valida el formato del
archivo, el manifiesto, las rutas, los límites, los hashes, la integridad de
SQLite y la coherencia base/artefactos **antes** de tocar los datos actuales.
Después crea un respaldo completo `pre-restore`, sustituye el estado mediante un
journal de recuperación (recuperado en el siguiente arranque si se interrumpe),
migra esquemas anteriores con su propio respaldo previo y reconcilia los
artefactos.

Sin `--yes` se exige confirmación; en español escribe `RESTAURAR` (inglés:
`RESTORE`). La solicitud y la cancelación observadas son:

```text
<data_dir>\pse.sqlite3 will be replaced with <backup path>. Type RESTORE to continue:
Restore cancelled.
```

Cancelar sale con `2`. Una restauración correcta imprimió (rutas abreviadas):

```text
Data restored: <data_dir>\pse.sqlite3
Full backup: database and artifacts restored.
Previous backup kept: <data_dir>\backups\pse-<timestamp>-pre-restore.zip
```

Los respaldos antiguos `.sqlite3` o `--db-only` restauran solo la base y avisan
de que los artefactos no se han restaurado; ejecuta `pse doctor` después. Un
respaldo con un esquema más nuevo que la aplicación se rechaza sin cambios. Usa
`--yes` solo cuando quieras omitir intencionadamente la confirmación
interactiva.

### `pse context`

```text
pse context [PATH] [-h] [--language {en,es}] [-o FILE] [--force]
            [--max-files N] [--max-bytes N] [--max-file-bytes N]
            [--max-depth N] [--include PATTERN] [--exclude PATTERN]
            [--tree-only | --no-tree] [--no-date]
```

| Opción | Valor por defecto | Significado |
|---|---|---|
| `PATH` | directorio actual | Directorio del proyecto a leer. |
| `-o FILE`, `--output FILE` | stdout | Escribe Markdown UTF-8 en `FILE` en lugar de stdout. |
| `--force` | desactivado | Permite sobrescribir el archivo de `--output`. |
| `--max-files N` | `100` | Número máximo de archivos incluidos. |
| `--max-bytes N` | `2000000` | Presupuesto total de bytes de contenido. |
| `--max-file-bytes N` | `200000` | Tamaño máximo por archivo. |
| `--max-depth N` | `6` | Profundidad máxima de directorios explorada. |
| `--include PATTERN` | ninguno | Incluye solo archivos que coincidan con `PATTERN` (repetible). |
| `--exclude PATTERN` | ninguno | Excluye archivos o directorios que coincidan con `PATTERN` (repetible). |
| `--tree-only` | desactivado | Muestra solo cabecera, árbol y archivos omitidos; sin contenidos. |
| `--no-tree` | desactivado | Omite la sección del árbol de directorios. |
| `--no-date` | desactivado | Omite la fecha de la cabecera para una salida determinista. |

`pse context` lee el proyecto en modo de solo lectura, nunca ejecuta código del
proyecto, nunca usa la red ni un proveedor de IA y no crea archivos salvo el
destino explícito de `--output`. No sigue symlinks ni junctions. Genera Markdown
con cabecera (nombre del proyecto, recuentos, límites, patrones include/exclude,
estado de `.gitignore`, modo árbol/contenidos), árbol de directorios, archivos
omitidos con motivos, secretos enmascarados y bloques de código con lenguaje por
extensión. Los archivos `.env*`, claves privadas y credenciales se excluyen
siempre por nombre; no hay opción para incluirlos. Los secretos detectados en
texto se enmascaran como `***`. Se aplica un subconjunto seguro del
`.gitignore` de la raíz y se informa si se interpretó o no;
`--include`/`--exclude` pueden refinar el escaneo. Los archivos binarios se
omiten; el UTF-8 inválido se sustituye y se informa; los archivos mayores que
`--max-file-bytes` se omiten sin cargarse por completo; cuando se alcanza
`--max-bytes`, el archivo que no cabe se trunca y se marca, y el resto se omite
por presupuesto.

Una ejecución sobre un proyecto de ejemplo de tres archivos (`README.md`,
`docs/notes.md`, `config.py`) con `.env` presente produjo:

```powershell
pse context --no-date --tree-only sample-project
```

```text
# Project context

- **Project:** `sample-project`
- **Included files:** 3
- **Omitted files:** 1
- **Omitted directories:** 0
- **Truncated files:** 0
- **Files with masked secrets:** 1
- **Limits:** max-files=100, max-bytes=2000000, max-file-bytes=200000, max-depth=6
- **Include:** (none)
- **Exclude:** (none)
- **.gitignore:** not present
- **Tree:** included
- **Contents:** skipped (--tree-only)

## Directory tree

sample-project/
├── docs/
│   └── notes.md
├── config.py
└── README.md

## Omitted files

- `.env` — secret (sensitive file name)

## Masked secrets

- `config.py`
```

Con `--output` el mismo contenido se escribe en un archivo; sin `--force`, un
destino existente falla con código `6` y `Error: El archivo de salida ya existe.
Usa --force para sobrescribirlo.`:

```powershell
pse context --no-date -o context.md sample-project
pse context --no-date --force -o context.md sample-project
pse context --no-date --tree-only --include "*.py" sample-project
```

Errores y códigos observados:

| Situación | Mensaje en `stderr` | Salida |
|---|---|---:|
| Ruta inexistente | `Error: La ruta indicada no existe.` | `3` |
| La ruta es un archivo | `Error: La ruta indicada no es un directorio.` | `4` |
| Salida existente sin `--force` | `Error: El archivo de salida ya existe. Usa --force para sobrescribirlo.` | `6` |
| Límite no positivo | `pse context: error: argument --max-files: debe ser un entero positivo` | `2` |
| `--tree-only` con `--no-tree` | `pse context: error: argument --no-tree: not allowed with argument --tree-only` | `2` |
| Error de escritura de `--output` u otra E/S | `Error: ...`/`I/O error: ...` | `7` |

Si la consola muestra mal los caracteres del árbol o los acentos en una
terminal Windows antigua, ejecuta `chcp 65001` en CMD o establece
`[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()` en PowerShell;
para uso programático prefiere `--output` y lee el archivo como UTF-8.

## 5. Pantallas y atajos de la TUI

La TUI se maneja con el teclado. La barra inferior muestra siempre los atajos
disponibles; `↑/↓` recorre las listas, `Enter` abre o selecciona, `Esc` vuelve
cuando es seguro y `Q` sale de la aplicación. Los campos de texto usan las
teclas normales de edición; `Ctrl+S` guarda o envía en las pantallas de edición.
Cuando una operación falla, la pantalla Error muestra un mensaje legible y la
ruta del log, mientras el detalle técnico queda en el log redactado; `Esc`
vuelve cuando el flujo lo permite.

### Menú principal y arranque

El arranque muestra una breve pantalla de inicialización y después el menú
principal. Todas las secciones están disponibles:

```text
Prompt Engineering       · available
Skill Creation           · available
Skill Optimization       · available
Skill Suite Management   · available
Project Knowledge        · available
History & Versions       · available
Settings                 · available
```

Usa `↑/↓`, `Enter`, `Esc` y `Q`. Si el arranque falla, la pantalla Error muestra
el motivo y la ruta del log en lugar de una traza.

### Prompt Engineering

- **Pantalla de lista:** `Enter` abre la entrevista seleccionada; `N` crea una
  entrevista nueva; `Esc` vuelve.
- **Nueva entrevista:** introduce nombre de proyecto, idea inicial e ID opcional
  de paquete de conocimiento aprobado; `Ctrl+S` inicia la entrevista.
- **Pantalla de entrevista:** `Ctrl+S` envía el turno, `Ctrl+X` cancela la
  actividad en curso, `Ctrl+G` confirma todas las inferencias, `Ctrl+R` las
  rechaza, `Ctrl+T` reintenta tras un error, `F2` guarda la especificación como
  artefacto versionado, `F3` cierra explícitamente con elementos pendientes y
  `F5` abre el workspace de prompt cuando la entrevista está completada. `Esc`
  vuelve.

| Tecla del workspace de prompt | Acción |
|---|---|
| `G` | Generar el prompt desde la especificación |
| `V` | Revisión determinista + IA |
| `O` | Crear propuestas desde los hallazgos de la revisión |
| `A` / `D` | Aceptar / rechazar la propuesta seleccionada |
| `Ctrl+A` / `Ctrl+D` | Aceptar / rechazar todas las propuestas |
| `Ctrl+S` | Aplicar propuestas aceptadas como versión nueva y revalidar |
| `E` | Exportar (ruta vacía = `<data_dir>/exports/prompt-<session_id>.md`) |
| `M` | Adoptar una edición manual como versión nueva |
| `H` | Abrir History & Versions |
| `Ctrl+X` | Cancelar la actividad en curso |
| `Esc` | Volver |

El workspace muestra el estado de generación actual, el prompt, los hallazgos
de revisión, las propuestas y la ruta de exportación. Si el archivo del prompt
se edita externamente, PSE lo detecta y `M` adopta la edición en lugar de
sobrescribir silenciosamente el historial.

### Skill Creation

Skill Creation usa el mismo flujo de entrevista que Prompt Engineering con
dimensiones propias de skill (propósito, activación, entradas, salidas,
restricciones, recursos, verificación y seguridad). `N` crea una entrevista de
skill nueva desde la lista, `Ctrl+S` envía turnos, `F2` guarda una versión de la
especificación, `F3` cierra con pendientes y `F5` abre el workspace de skill al
completarse.

| Tecla del workspace de skill | Acción |
|---|---|
| `G` | Generar la skill (`SKILL.md` y recursos) |
| `V` | Revisión determinista + IA |
| `O` | Crear propuestas desde los hallazgos |
| `A` / `D` | Aceptar / rechazar la propuesta seleccionada |
| `Ctrl+A` / `Ctrl+D` | Aceptar / rechazar todas |
| `Ctrl+S` | Aplicar propuestas aceptadas como versión nueva |
| `E` | Exportar (ruta vacía = `<data_dir>/exports/<skill_id>/`) |
| `Ctrl+E` | Confirmar sobrescritura cuando el destino de exportación existe |
| `M` | Adoptar una edición manual del manifiesto |
| `H` | Abrir History & Versions |
| `Ctrl+X` | Cancelar la actividad en curso |
| `Esc` | Volver |

Las skills exportadas usan el formato de directorio portable con `SKILL.md` y
recursos de apoyo. Los scripts se exportan como texto inerte; PSE nunca los
ejecuta.

### Skill Optimization

La pantalla de lista tiene `N` para importar una skill existente, `R` para
actualizar y `Enter` para abrir una importación seleccionada. La pantalla de
importación tiene un campo de ruta y un ID opcional de paquete de contexto
aprobado; `Ctrl+I` previsualiza archivos aceptados y omitidos con motivos, y
`Ctrl+S` importa una copia versionada (el original no se modifica).

| Tecla del workspace de optimización | Acción |
|---|---|
| `V` | Ejecutar análisis determinista + IA opcional |
| `O` | Crear propuestas desde los hallazgos |
| `A` / `D` | Aceptar / rechazar la propuesta seleccionada |
| `Ctrl+A` / `Ctrl+D` | Aceptar / rechazar todas |
| `Ctrl+G` | Confirmar explícitamente una propuesta de alto impacto |
| `Ctrl+S` | Aplicar propuestas aceptadas como versión nueva |
| `Ctrl+R` | Aplicar con confirmación explícita de regresión |
| `E` | Exportar al destino del campo o por defecto `exports/<skill_id>` |
| `Ctrl+E` | Exportar y confirmar sobrescritura |
| `Ctrl+O` | Exportar al directorio original (requiere confirmación explícita) |
| `M` | Adoptar una edición manual |
| `T` | Comparar la versión actual con el original |
| `F` / `C` / `L` | Ciclar filtros de severidad / categoría / archivo |
| `H` | Abrir History & Versions |
| `Ctrl+X` | Cancelar la actividad en curso |
| `Esc` | Volver |

### Skill Suite Management

La pantalla de lista tiene `N` (suite nueva), `R` (actualizar) y `Enter` (abrir
una suite). La pantalla de suite nueva usa `Ctrl+S` para crear la suite. Dentro
del workspace de suite, `A` abre **Add member** (`Enter` o `A` añade, `Esc`
vuelve); `E` abre el editor de definición JSON donde `Ctrl+S` guarda.

| Tecla del workspace de suite | Acción |
|---|---|
| `V` | Validar la suite de forma determinista |
| `A` | Añadir un miembro de skill anclado a versión |
| `E` | Editar la definición de la suite como JSON validado |
| `I` | Analizar el impacto de propuestas aceptadas de los miembros |
| `C` | Preparar un change set coordinado |
| `Ctrl+S` | Aplicar el change set tras las confirmaciones necesarias |
| `X` | Exportar directorios OpenCode de skills y `pse-suite.json` |
| `R` | Revertir a la versión anterior de la suite como versión nueva |
| `H` | Abrir History & Versions |
| `Esc` | Volver |

Aplicar un change set es todo-o-nada: si un miembro falla, los cambios ya
aplicados se compensan y el almacén se reconcilia. El workspace tiene entradas
opcionales para un directorio de exportación y un ID de paquete de contexto
aprobado.

### Project Knowledge

- **Pantalla de gestión:** `N` crea un proyecto; `R` actualiza; `A` archiva el
  proyecto seleccionado; `D` lo elimina lógicamente solo tras pulsar `D` otra
  vez para confirmar; `X` exporta; `Enter` abre el workspace. El editor de
  proyecto usa `Ctrl+S` para crear el proyecto.
- **Filtros del workspace:** el campo de búsqueda filtra por texto, con campos
  opcionales de tipo y estado; `Ctrl+R` recarga con los filtros actuales.
  `↑/↓` selecciona una entrada y sus detalles aparecen en el panel inferior.

| Tecla del workspace de conocimiento | Acción |
|---|---|
| `N` | Editor de entrada nueva |
| `E` | Editar la entrada seleccionada |
| `D` | Eliminar lógicamente la entrada tras pulsar `D` otra vez |
| `A` | Archivar la entrada seleccionada |
| `I` | Importar documentos Markdown/texto (con vista previa previa) |
| `H` | Historial de la entrada y diff/reversión de versiones |
| `P` | Construir un paquete de contexto |
| `Ctrl+A` | Ejecutar análisis determinista |
| `F` | Revisar vigencia |
| `X` | Exportar el proyecto a Markdown |
| `S` | Mostrar el registro de envíos |
| `O` | Editar la política de conocimiento del proyecto |
| `G` | Mostrar propuestas de análisis de IA |
| `Ctrl+R` | Recargar el workspace |
| `Esc` | Volver |

Las pantallas relacionadas usan estos atajos:

| Pantalla | Teclas |
|---|---|
| Editor de entrada | `Ctrl+S` guardar; campos: clave estable (solo creación), título, tipo, estado (`confirmed`/`inferred`/`pending`), etiquetas, contenido y detalles JSON |
| Historial de entrada | `D` diff con la versión anterior; `R` revertir a la versión seleccionada (crea una versión nueva); `Esc` volver |
| Pantalla de importación | `F8` vista previa; `F9` importar; se previsualizan archivos aceptados/omitidos y motivos antes de escribir nada; las importaciones interrumpidas se recuperan al arrancar |
| Pantalla de política | `Ctrl+S` guardar; `never_send` bloquea todos los envíos, incluidos paquetes aprobados previamente |
| Pantalla de propuestas | `A` aceptar; `D` rechazar; `Esc` volver |
| Pantalla de paquete de contexto | `Espacio` incluir/excluir la entrada seleccionada; el campo de ruta del proyecto escanea una carpeta local en solo lectura; `B` construir vista previa y hash; `A` aprobar el hash exacto; `S` enviar y analizar; `Esc` volver |

Una vista previa de paquete de contexto muestra la tarea, las entradas
seleccionadas, las exclusiones, el presupuesto exacto de caracteres/tokens y el
hash. Con una ruta de proyecto, la vista previa muestra en su lugar la etiqueta
de origen, el SHA-256 del escaneo, el texto escaneado con presupuesto y el hash
del paquete; deja la ruta vacía para empaquetar las entradas de conocimiento
seleccionadas como antes. `A` solo aprueba la vista previa actual; cualquier
cambio la invalida. `S` requiere aprobación previa; el estado del envío y del
resultado se informa y registra sin la clave de API ni el contenido. Con
`never_send`, `S` no envía nada.

### History & Versions

La entrada del menú principal abre una lista paginada de artefactos de solo
lectura. `N`/`P` pasan a la página siguiente/anterior; `Enter` abre una lista de
versiones. En la lista de versiones, `Enter` abre el contenido verificado, `D`
muestra el diff con la versión anterior y `N`/`P` paginan; `Esc` vuelve. Las
pantallas de contenido y diff de versión son de solo lectura (usa `Esc` para
volver). Revertir está disponible en la pantalla de historial de conocimiento y
en los flujos de workspace, y siempre crea una versión nueva.

### Settings

Settings es una vista de solo lectura de la configuración efectiva: directorio
de datos, ruta de base de datos, directorio de artefactos, directorio de logs,
nivel de log, opción de consola, idioma, proveedor, URL base, host de destino,
modelo, timeout, clave de API enmascarada, ajustes de entrevista/prompt/skill/
suite/conocimiento/respaldo, archivo de configuración, versión del esquema
SQLite y ruta del log. La clave se muestra enmascarada o como no configurada. Los
secretos no se pueden editar desde la TUI; usa el entorno o `pse provider set` /
`pse provider clear`.

## 6. Respaldos: crear, verificar y restaurar

Los respaldos se guardan en `<data_dir>/backups/` y se rotan conservando
`backup_keep` (por defecto 5). Los nombres usan una marca de tiempo UTC y un
motivo, por ejemplo `pse-<timestamp>-manual.zip`,
`pse-<timestamp>-manual.sqlite3`,
`pse-<timestamp>-pre-migration-v<esquema>.sqlite3` o
`pse-<timestamp>-pre-restore.zip`.

1. **Crear:** ejecuta `pse backup` para un ZIP completo (instantánea de base,
   archivos actuales, instantáneas de versiones referenciadas y manifiesto con
   tamaños, SHA-256 y hashes registrados), o `pse backup --db-only` para un
   respaldo parcial explícito solo de base. Los datos de origen nunca se
   modifican.
2. **Verificar:** PSE verifica el archivo que crea antes de publicarlo. El
   manifiesto valida el esquema e integridad de la instantánea de base, rutas y
   tamaños de artefactos, hashes SHA-256 y coherencia base/artefactos; las
   entradas ZIP rechazan traversal de rutas, rutas absolutas, nombres
   reservados, symlinks, duplicados, tipos no admitidos y límites de tamaño/
   entradas.
3. **Restaurar:** detén PSE y ejecuta `pse restore <respaldo.zip>` (escribe
   `RESTAURAR` salvo `--yes`). PSE valida el respaldo antes de cambiar nada, crea
   un respaldo completo `pre-restore`, sustituye el estado mediante un journal de
   recuperación, migra esquemas anteriores con un respaldo previo y reconcilia
   artefactos. Si el proceso se interrumpe, el siguiente arranque restaura el
   estado anterior.
4. **Después de restaurar:** ejecuta `pse doctor` para verificar la base y los
   artefactos. Un respaldo parcial o antiguo solo de base restaura únicamente la
   base y avisa de que los artefactos no se han restaurado. Un respaldo de un
   esquema más nuevo se rechaza sin tocar nada.

Ejecuta `pse backup`/`pse restore` con el mismo `--data-dir` o `PSE_DATA_DIR`
que usa la aplicación. Los respaldos completos no están cifrados; protégelos
como archivos locales sensibles.

## 7. Reflection y otros proveedores

El proveedor predeterminado es `fake`: determinista, sin conexión y sin clave.
Para modelos reales, configura `reflection` (Reflection Beam) u
`openai_compatible` (cualquier servidor compatible con OpenAI Chat
Completions). Ambos usan solo Chat Completions sin streaming. Las llamadas
reales a la API solo se hacen cuando un usuario inicia un turno de entrevista,
generación, revisión, análisis o un envío de conocimiento aprobado; `pse
context` nunca usa un proveedor.

### Configurar Reflection con `pse provider set`

Los valores por defecto de Reflection son URL base
`https://api.reflection.ai/openai/v1` y modelo `Beam-1.0-501B-A23B`. Configura
el perfil no secreto y guarda la clave de forma segura con entrada oculta:

```powershell
pse provider set --provider reflection --base-url https://api.reflection.ai/openai/v1 --model Beam-1.0-501B-A23B
pse provider show
```

O pasa la clave desde una fuente segura con `--key-stdin` (solo una línea; nunca
pases la clave como argumento ni la guardes en `.env`):

```powershell
pse provider set --provider reflection --base-url https://api.reflection.ai/openai/v1 --model Beam-1.0-501B-A23B --key-stdin
```

`provider set` escribe proveedor, URL base, modelo y hosts aprobados en
`<data_dir>/provider.json` y escribe la clave solo en el almacén de credenciales
del sistema operativo (Administrador de credenciales de Windows, Llavero de
macOS, Secret Service/libsecret o KWallet; los backends inseguros o desconocidos
se rechazan). Si no hay un almacén seguro disponible, usa `PSE_AI_API_KEY` en el
entorno para esa sesión. `pse provider show` informa de proveedor, host de
destino, modelo, origen de la clave, backend y perfil sin revelar la clave.
`pse provider clear` elimina solo la clave guardada (pide `BORRAR`, o usa
`--yes`).

También puedes configurar una sesión con variables de entorno:

```powershell
$env:PSE_AI_PROVIDER = "reflection"
$env:PSE_AI_API_KEY = "<key>"
pse doctor --verify-provider
```

Para `openai_compatible`, define también `PSE_AI_BASE_URL` (por ejemplo
`https://provider.example/v1`) y `PSE_AI_MODEL`; ambos son obligatorios para ese
proveedor. Las URL base exigen `https` (HTTP solo se permite en loopback/red
privada con aviso) y no deben incluir credenciales incrustadas, consultas,
fragmentos ni sufijos de endpoint como `/chat/completions` o `/models`.

### Verificar con `pse doctor --verify-provider`

Ejecuta `pse doctor --verify-provider` después de configurar una credencial.
Con `reflection` hace tres peticiones mínimas: comprobación de conectividad/
autenticación, generación JSON estructurada validada localmente y una petición
con modelo inválido para verificar la traducción de errores. Con
`openai_compatible` también consulta opcionalmente `GET /models` y degrada con
un mensaje claro si el endpoint no está disponible. Informa del host de destino,
modelo, origen de la clave, latencia, uso de tokens e ID de petición; nunca
imprime la clave. Es opt-in y no se ejecuta al arrancar. Sin credencial
configurada informa de `no credential configured; live verification not
executed` y sale con `0`; un fallo real de verificación sale con `1`. La
verificación real de Reflection no se ha realizado en este repositorio porque no
hay una clave real disponible; el contrato de peticiones está documentado en
[`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

### Qué datos salen de la máquina

- **Entrevistas:** solo se envían al modelo de entrevista la idea inicial, la
  especificación actual, las preguntas/contradicciones abiertas y el historial
  acotado. No se envían el proyecto completo, el sistema de archivos ni la base
  de conocimiento.
- **Generación/revisión de prompts:** se envían la especificación y las
  plantillas versionadas del prompt, más el prompt para la revisión, al modelo
  de prompt. El optimizador envía solo la skill importada con secretos
  enmascarados.
- **Análisis de suites:** se envía la definición de la suite y resúmenes
  acotados de miembros; el conocimiento opcional solo se incluye mediante un
  paquete aprobado.
- **Project Knowledge:** las entradas se envían solo desde un paquete de
  contexto aprobado (vista previa, aprobación de hash exacto, política opcional;
  `never_send` bloquea todo). Los secretos se enmascaran antes de salir de la
  máquina y en logs, UI, índice y registros. El registro de envíos guarda
  metadatos y estado, no la clave ni el contenido.
- **Comandos locales:** `pse context`, `pse backup`, `pse restore`, `pse doctor`
  (sin `--verify-provider`), `pse language` y `pse provider show` no llaman a
  ningún proveedor de IA. El proveedor `fake` no hace llamadas de red.
- **Almacenamiento:** las claves de API viven en el entorno o en el almacén
  seguro de credenciales, nunca en `provider.json`, SQLite, logs, respaldos ni
  exportaciones. `provider.json` solo guarda proveedor, URL base, modelo, idioma
  y hosts aprobados.

## 8. Configuración y variables de entorno

Precedencia (de mayor a menor): valores explícitos pasados al constructor de
ajustes (interno/tests), variables de entorno `PSE_*`, `.env` en el directorio
actual, archivo TOML seleccionado por `PSE_CONFIG_FILE` o `./pse.toml` cuando
existe, perfil no secreto persistido `<data_dir>/provider.json` y valores por
defecto. Los valores vacíos de entorno se ignoran. Un `PSE_CONFIG_FILE`
explícito que no existe es un error; un `pse.toml` predeterminado ausente es
válido. No guardes claves de API reales en `pse.toml` ni `.env`; usa el entorno o
`pse provider set`.

| Variable | Valor por defecto | Propósito |
|---|---|---|
| `PSE_DATA_DIR` | directorio de datos del usuario de la plataforma | Raíz de SQLite, artefactos, logs y respaldos. |
| `PSE_DATABASE_PATH` | `<data_dir>/pse.sqlite3` | Archivo SQLite de metadatos. |
| `PSE_ARTIFACTS_DIR` | `<data_dir>/artifacts` | Archivos canónicos y almacén reservado `.pse/`. |
| `PSE_LOGS_DIR` | `<data_dir>/logs` | Archivos `pse.log` rotados. |
| `PSE_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` o `CRITICAL`. |
| `PSE_LOG_CONSOLE` | `false` | También escribe logs de depuración en `stderr`. |
| `PSE_LANGUAGE` | `en` | Idioma activo (`en` o `es`); `--language` lo sobrescribe. |
| `PSE_AI_PROVIDER` | `fake` | `fake`, `reflection` u `openai_compatible`. |
| `PSE_AI_BASE_URL` | `https://api.reflection.ai/openai/v1` | URL base validada del proveedor; obligatoria para `openai_compatible`. |
| `PSE_AI_API_KEY` | vacío | Clave secreta; nunca se registra ni guarda en archivos. |
| `PSE_AI_MODEL` | `Beam-1.0-501B-A23B` | Identificador del modelo; obligatorio para `openai_compatible`. |
| `PSE_AI_TIMEOUT_SECONDS` | `60` | Timeout de petición (`1`–`600` segundos). |
| `PSE_AI_MAX_COMPLETION_TOKENS` | vacío | Límite opcional de tokens de salida (`> 0`). |
| `PSE_INTERVIEW_LANGUAGE` | `es` | Idioma de las plantillas de prompt de entrevista. |
| `PSE_INTERVIEW_HISTORY_LIMIT` | `8` | Turnos anteriores incluidos en el contexto (`2`–`50`). |
| `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` | `1` | Intentos de reparación JSON por turno (`0`–`3`). |
| `PSE_INTERVIEW_MAX_CRITICAL_PENDING` | `0` | Pendientes críticos tolerados para cerrar (`0`–`20`). |
| `PSE_PROMPT_MAX_CHARS` | `60000` | Longitud máxima del prompt (`1000`–`200000`). |
| `PSE_PROMPT_MAX_SECTION_CHARS` | `8000` | Longitud máxima por sección (`200`–`50000`). |
| `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` | `1` | Reparaciones de salida del prompt (`0`–`3`). |
| `PSE_PROMPT_MAX_OPTIMIZATION_ITERATIONS` | `5` | Iteraciones de optimización por generación (`1`–`20`). |
| `PSE_SKILL_MAX_CHARS` | `80000` | Longitud máxima de `SKILL.md` (`1000`–`300000`). |
| `PSE_SKILL_MAX_SECTION_CHARS` | `10000` | Longitud máxima por sección de skill (`200`–`60000`). |
| `PSE_SKILL_MAX_DESCRIPTION_CHARS` | `1024` | Longitud máxima de la descripción (`20`–`4000`). |
| `PSE_SKILL_MAX_REPAIR_ATTEMPTS` | `1` | Reparaciones de salida de skill (`0`–`3`). |
| `PSE_SKILL_MAX_OPTIMIZATION_ITERATIONS` | `5` | Iteraciones de optimización por skill (`1`–`20`). |
| `PSE_SKILL_IMPORT_MAX_FILES` | `100` | Archivos máximos por importación (`1`–`1000`). |
| `PSE_SKILL_IMPORT_MAX_FILE_BYTES` | `200000` | Bytes máximos por archivo de skill (`1000`–`2000000`). |
| `PSE_SKILL_IMPORT_MAX_TOTAL_BYTES` | `2000000` | Bytes totales por importación (`1000`–`20000000`). |
| `PSE_SKILL_IMPORT_MAX_DEPTH` | `6` | Profundidad máxima de directorio (`1`–`12`). |
| `PSE_SKILL_REDUNDANCY_THRESHOLD` | `0.9` | Umbral de similitud para redundancia (`0.5`–`1.0`). |
| `PSE_SKILL_ANALYSIS_MAX_CONTEXT_CHARS` | `60000` | Contexto máximo para análisis de skill (`1000`–`200000`). |
| `PSE_SUITE_MAX_MEMBERS` | `200` | Miembros máximos por suite (`1`–`2000`). |
| `PSE_SUITE_MAX_DEPENDENCIES` | `1000` | Dependencias máximas por suite (`1`–`10000`). |
| `PSE_SUITE_HIGH_IN_DEGREE` | `4` | Grado de entrada que marca un punto único de fallo (`1`–`100`). |
| `PSE_SUITE_RESPONSIBILITY_THRESHOLD` | `0.82` | Umbral de solapamiento de responsabilidades (`0.5`–`1.0`). |
| `PSE_SUITE_ANALYSIS_MAX_CONTEXT_CHARS` | `60000` | Contexto máximo para análisis de suite (`1000`–`200000`). |
| `PSE_KNOWLEDGE_MAX_ENTRIES` | `5000` | Entradas máximas por proyecto (`1`–`50000`). |
| `PSE_KNOWLEDGE_ENTRY_MAX_CHARS` | `200000` | Longitud máxima de una entrada (`1000`–`1000000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILES` | `50` | Archivos escaneados por importación (`1`–`1000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_FILE_BYTES` | `1000000` | Bytes por documento importado (`1000`–`20000000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_TOTAL_BYTES` | `10000000` | Bytes totales importados (`1000`–`100000000`). |
| `PSE_KNOWLEDGE_IMPORT_MAX_DEPTH` | `4` | Profundidad máxima de importación (`1`–`12`). |
| `PSE_KNOWLEDGE_CONTEXT_MAX_CHARS` | `12000` | Presupuesto predeterminado de caracteres por paquete (`500`–`200000`). |
| `PSE_KNOWLEDGE_CONTEXT_MAX_TOKENS` | `3000` | Presupuesto predeterminado de tokens estimados (`100`–`50000`). |
| `PSE_KNOWLEDGE_CONTEXT_MAX_ENTRIES` | `50` | Entradas máximas por paquete (`1`–`500`). |
| `PSE_KNOWLEDGE_CONTEXT_ITEM_MAX_CHARS` | `4000` | Caracteres por entrada en un paquete (`200`–`100000`). |
| `PSE_KNOWLEDGE_SEARCH_MAX_CANDIDATES` | `5000` | Candidatos máximos de búsqueda (`100`–`20000`). |
| `PSE_KNOWLEDGE_DUPLICATE_SIMILARITY` | `0.9` | Umbral de similitud de duplicados (`0.5`–`1.0`). |
| `PSE_KNOWLEDGE_USE_FTS` | `true` | Usa FTS5 cuando está disponible; si no, alternativa determinista. |
| `PSE_BACKUP_BEFORE_MIGRATION` | `true` | Crea un respaldo verificado previo a migrar datos existentes. |
| `PSE_BACKUP_KEEP` | `5` | Respaldos conservados por la rotación (`1`–`100`). |
| `PSE_CONFIG_FILE` | `./pse.toml` si existe | Selecciona un archivo TOML; un archivo explícito inexistente es error. |

Consulta [`CONFIGURATION.md`](CONFIGURATION.md) para descripciones y un ejemplo
TOML completo. Los logs rotan a 1 MB con 5 copias, se escriben bajo `logs_dir` y
enmascaran secretos conocidos y patrones habituales de tokens; la pantalla Error
solo muestra un mensaje seguro y la ruta del log.

## 9. Ubicaciones de datos

El directorio de datos predeterminado es el directorio de datos del usuario de
la plataforma (por ejemplo `<perfil de usuario>\AppData\Local\Operia\pse` en
Windows, o `~/.local/share/pse` en Linux). Usa `PSE_DATA_DIR` o
`pse --data-dir <ruta>` para sobrescribirlo en un proceso.

| Elemento | Ubicación |
|---|---|
| Metadatos y migraciones SQLite | `<data_dir>/pse.sqlite3` |
| Artefactos actuales e historial | `<data_dir>/artifacts/` (archivos canónicos y `.pse/` reservado) |
| Logs | `<data_dir>/logs/pse.log` y rotaciones |
| Respaldos | `<data_dir>/backups/` |
| Perfil no secreto del proveedor | `<data_dir>/provider.json` |
| Exportaciones de prompts/skills/optimización | `<data_dir>/exports/` cuando no se indica ruta en el workspace |
| Exportaciones de conocimiento | `<data_dir>/knowledge-exports/` cuando no se indica ruta |
| Credenciales | Variable de entorno o almacén seguro del sistema (nunca SQLite/archivos) |

`artifacts_dir` contiene archivos normales editables; su subdirectorio `.pse/`
guarda instantáneas internas, journals pendientes, temporales, huérfanos y
cuarentena. No edites `.pse/` a mano. El arranque reconcilia operaciones
interrumpidas y comprueba la coherencia de artefactos con SQLite. Los respaldos
completos incluyen los archivos actuales y las instantáneas de versiones
referenciadas, no los directorios internos reservados.

## 10. Solución de problemas

| Síntoma | Qué hacer |
|---|---|
| `'pse' no se reconoce como comando` | Ejecuta `uv tool update-shell` y abre una terminal nueva, o comprueba `where.exe pse`; desde un clon usa `.\.venv\Scripts\pse.exe` o `uv run pse`. |
| `Configuration error: PSE_CONFIG_FILE does not point to a readable file: <path>` | Corrige `PSE_CONFIG_FILE` o elimínalo para no requerir un archivo TOML (`pse.toml` es opcional). |
| `Configuration error: Invalid PSE configuration: ... log_level must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL` | Corrige `PSE_LOG_LEVEL` (o la clave TOML) a un nivel válido. |
| `Configuration error: Invalid PSE configuration: ... ai_base_url (PSE_AI_BASE_URL) is required when ai_provider is openai_compatible` | Define `PSE_AI_BASE_URL` y `PSE_AI_MODEL` (ambos obligatorios para `openai_compatible`), o usa `pse provider set`. |
| `Error: Proveedor desconocido 'nope'. Disponibles: fake, openai_compatible, reflection` | Usa uno de los tres nombres de proveedor. |
| `Error: la clave de API es obligatoria.` | Proporciona la clave con entrada oculta o `--key-stdin`; no pases `--key`/`--api-key`/`--token`. |
| `Error: La URL base no debe terminar en un endpoint (/chat/completions)` | Proporciona la URL base, por ejemplo una que termine en `/v1`, no una URL de endpoint. |
| `Provider verification: [WARNING] no credential configured; live verification not executed` | No hay clave disponible; define `PSE_AI_API_KEY` o guarda una con `pse provider set`. El comando sale con `0`. |
| `pse backup` informa de `Could not create the backup: Could not access PSE local data.` | No hay una base utilizable en el directorio de datos seleccionado. Arranca `pse` o revisa `PSE_DATA_DIR`/`--data-dir`. |
| La verificación o restauración de un respaldo lo rechaza | El archivo está corrupto, manipulado, procede de un esquema más nuevo o supera límites; no se cambió nada. Conserva un respaldo verificado y comprueba `pse doctor`. |
| `Restore cancelled.` / `Repair cancelled.` | No se escribió la confirmación exacta (`RESTAURAR`/`REPARAR`, inglés `RESTORE`/`REPAIR`) o la entrada terminó; vuelve a ejecutar y escribe la palabra, o usa `--yes` solo para restaurar cuando sea intencionado. |
| `Error: La ruta indicada no existe.` (salida `3`) | Comprueba la ruta de `pse context`; entrecomilla rutas con espacios. |
| `Error: La ruta indicada no es un directorio.` (salida `4`) | Pasa un directorio de proyecto, no un archivo. |
| `Error: El archivo de salida ya existe. Usa --force para sobrescribirlo.` (salida `6`) | Elige otra ruta de `--output` o pasa `--force`. |
| `pse context: error: argument --max-files: debe ser un entero positivo` | Pasa un entero positivo en los límites; `--tree-only` y `--no-tree` son mutuamente excluyentes. |
| Los acentos o caracteres del árbol se ven mal en la terminal | Usa `chcp 65001` en CMD, configura `[Console]::OutputEncoding` en PowerShell o usa `--help`/`--output`; `pse context` escribe UTF-8 con LF. |
| `.env.example` no aparece en la salida de `pse context` | Los archivos `.env*` se excluyen siempre como sensibles; no hay opción para incluirlos. |
| Aparece una pantalla de error en la TUI | Lee el mensaje y la ruta del log mostrada; pulsa `Esc` si la pantalla permite volver e inspecciona el log redactado para el detalle técnico. |
| `pse doctor` informa de un esquema más nuevo que la aplicación | Actualiza PSE; las versiones anteriores se niegan a modificar datos más nuevos. |

Si el problema continúa, ejecuta `pse doctor`, revisa el archivo de log mostrado
en la pantalla Error o en la salida de `pse doctor`, e incluye el comando, el
mensaje de error y un extracto redactado del log en un informe de fallo. Nunca
incluyas claves de API, tokens, claves privadas ni contenido de proyecto
sensible.

## 11. Ayuda, contribución y seguridad

- Ejecuta `pse --help` o `pse <comando> --help`; la ayuda literal completa y la
  referencia de comandos están en [`CLI.md`](CLI.md).
- El uso diario, ejemplos de CMD/PowerShell, casos de uso de `pse context` y
  detalles de instalación en Windows están en [`USAGE_GUIDE.md`](USAGE_GUIDE.md).
- La precedencia de configuración y todos los ajustes están en
  [`CONFIGURATION.md`](CONFIGURATION.md); proveedores, reglas de URL y almacenes
  de credenciales están en [`PROVIDERS.md`](PROVIDERS.md); los detalles de
  Reflection están en [`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).
- La arquitectura y las fronteras de seguridad están en
  [`ARCHITECTURE.md`](ARCHITECTURE.md) y [`ARTIFACT_STORE.md`](ARTIFACT_STORE.md);
  los detalles de Project Knowledge están en [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).
- Para contribuir, lee [`../../CONTRIBUTING.md`](../../CONTRIBUTING.md) (entorno de
  desarrollo, `uv`, pruebas, estilo, sincronización de documentación y
  expectativas de pull requests) y [`../../CODE_OF_CONDUCT.md`](../../CODE_OF_CONDUCT.md).
- Informa de problemas de seguridad en privado según [`../../SECURITY.md`](../../SECURITY.md);
  no abras una incidencia pública para una vulnerabilidad. Nunca adjuntes
  credenciales reales, claves privadas, skills propietarias importadas ni datos
  sensibles de proyectos.
- PSE se distribuye bajo la licencia MIT; consulta [`../../LICENSE`](../../LICENSE).

Limitaciones conocidas de 0.12.0: el proveedor `fake` es sin conexión y
determinista; `reflection` y `openai_compatible` implementan solo Chat
Completions sin streaming (sin streaming, tool calling, API Responses ni salidas
estructuradas nativas); la verificación real de Reflection requiere una clave
real y es opt-in; los respaldos no están cifrados; no hay multiusuario ni
sincronización en la nube; las skills y suites importadas nunca se ejecutan; y
PSE no publica paquetes ni releases.
