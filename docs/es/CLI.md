# Interfaz de línea de comandos (CLI)

[English](../CLI.md) | **Español**


PSE se instala como herramienta local y expone el comando `pse`. Sin argumentos
abre la TUI; con subcomandos ejecuta operaciones de terminal. Esta guía describe
la instalación global, el uso desde cualquier directorio en Windows (CMD y
PowerShell), las variables de entorno, todos los comandos con sus opciones y
códigos de salida reales, el nuevo `pse context` y la solución de problemas.
Para una guía práctica de uso diario con casos de uso y ejemplos reales, consulta
[`docs/USAGE_GUIDE.md`](USAGE_GUIDE.md).

## Instalación

### Construir los artefactos

Desde la raíz del repositorio (requiere `uv` 0.13.14 o compatible):

```powershell
uv build
```

Genera el wheel y el sdist en `dist\`. Para la versión actual:

- `dist\prompt_skill_engineer-0.11.0-py3-none-any.whl`
- `dist\prompt_skill_engineer-0.11.0.tar.gz`

### Instalación global con `uv tool install`

`uv tool install` crea un entorno aislado para la herramienta y deja el
ejecutable `pse` en el directorio de binarios de herramientas de `uv`:

```powershell
uv tool install .\dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
```

También se puede instalar el sdist (compila el wheel al instalar):

```powershell
uv tool install .\dist\prompt_skill_engineer-0.11.0.tar.gz
```

Si el directorio de binarios de `uv` aún no está en `PATH`, añádelo a la
configuración del shell:

```powershell
uv tool update-shell
```

Cierra y vuelve a abrir la terminal después de `uv tool update-shell` para que
el `PATH` actualizado surta efecto.

### Comprobar la instalación con `where pse`

En CMD:

```bat
where pse
pse --version
pse --help
```

En PowerShell, `where` es un alias de `Where-Object`; usa `where.exe`:

```powershell
where.exe pse
pse --version
pse --help
```

La versión esperada es `pse 0.11.0` y la ayuda debe listar los comandos
`doctor`, `backup`, `restore`, `context` y `provider`.

### Actualizar y desinstalar

Para actualizar desde un wheel local nuevo (por ejemplo tras `uv build`):

```powershell
uv tool install --force .\dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
```

Cuando el paquete esté disponible en un índice configurado,
`uv tool upgrade prompt-skill-engineer` actualiza la herramienta instalada. Si
el repositorio sigue siendo privado y sin publicación en un índice, instala el
wheel o sdist local con `--force`.

Para desinstalar la herramienta:

```powershell
uv tool uninstall prompt-skill-engineer
```

### Desarrollo con `--editable`

Para desarrollar el repositorio y probar la TUI o la CLI con el código local:

```powershell
uv sync --frozen --extra dev
uv tool install --editable .
```

`--editable` instala la herramienta apuntando al código fuente del repositorio;
los cambios se reflejan sin reinstalar. También puedes ejecutar el binario del
entorno de desarrollo directamente:

```powershell
.\.venv\Scripts\pse.exe context --help
uv run pse context --help
```

Para dejar de usar la instalación editable: `uv tool uninstall prompt-skill-engineer`.

### Uso desde cualquier directorio (CMD y PowerShell)

Una vez instalada como herramienta global, `pse` funciona desde cualquier
directorio del proyecto sin depender del repositorio:

En CMD:

```bat
cd /d C:\ruta\proyecto
pse context --output C:\ruta\contexto.md
```

En PowerShell:

```powershell
Set-Location "C:\ruta\proyecto"
pse context -o "C:\ruta\contexto.md"
```

Las rutas con espacios o caracteres Unicode deben ir entre comillas:

```powershell
pse context "C:\ruta\mi proyecto con espacios" -o "C:\ruta\salida del proyecto.md"
```

Si la ruta del proyecto es relativa, se resuelve respecto al directorio actual.
No hace falta que el proyecto sea el repositorio de PSE.

## Opciones globales

Las opciones globales van antes del subcomando:

| Opción | Efecto |
|---|---|
| `--version` | Muestra `pse 0.11.0` y termina con código 0. |
| `-h`, `--help` | Muestra la ayuda y termina con código 0. |
| `--data-dir DIRECTORIO` | Directorio de datos alternativo para la TUI, `doctor`, `backup`, `restore`, `provider` y `language`. `pse context` no lee ni escribe datos de PSE; solo lee el idioma persistido de ese directorio. |
| `--language {en,es}` | Selecciona el idioma activo para esta invocación (también se acepta después del subcomando). Tiene prioridad sobre `PSE_LANGUAGE` y la configuración persistida. |

## Variables de entorno

La configuración de la TUI y de los comandos que usan datos se controla con
variables `PSE_*`, `.env` o `pse.toml`. La lista completa, precedencia y
valores por defecto están en [`CONFIGURATION.md`](CONFIGURATION.md). Variables
frecuentes:

| Variable | Uso |
|---|---|
| `PSE_DATA_DIR` | Raíz de datos locales (SQLite, artefactos, logs, backups). |
| `PSE_AI_PROVIDER` | `fake` (por defecto, sin red), `reflection` u `openai_compatible`. |
| `PSE_AI_BASE_URL` | URL base del proveedor (validada; por defecto la de Reflection). |
| `PSE_AI_MODEL` | Modelo solicitado (por defecto `Beam-1.0-501B-A23B`). |
| `PSE_AI_API_KEY` | Credencial del proveedor; se prefiere el almacén seguro del sistema y nunca se muestra ni se registra. |
| `PSE_LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR` o `CRITICAL`. |
| `PSE_BACKUP_KEEP` | Número de backups conservados (1–100). |

En CMD, `set` afecta solo a la ventana actual; `setx` guarda el valor para
terminales nuevas (no cambia la ventana actual):

```bat
:: Solo para esta ventana de CMD
set PSE_DATA_DIR=C:\ruta\datos

:: Persistente para el usuario (abre una terminal nueva después)
setx PSE_DATA_DIR "C:\ruta\datos"
```

En PowerShell:

```powershell
# Solo para esta ventana de PowerShell
$env:PSE_DATA_DIR = "C:\ruta\datos"

# Persistente para el usuario (abre una terminal nueva después)
[Environment]::SetEnvironmentVariable("PSE_DATA_DIR", "C:\ruta\datos", "User")
```

Evita guardar secretos como `PSE_AI_API_KEY` con `setx` o en `pse.toml`
versionado; usa una variable de la sesión, un `.env` local no versionado o
guarda la clave con `pse provider set` en el almacén seguro del sistema. La
clave siempre tiene prioridad desde `PSE_AI_API_KEY` (entorno/configuración)
sobre el almacén. `pse context` no usa proveedor de IA; la única variable de
entorno que lee es `PSE_LANGUAGE` (y el idioma persistido con
`--data-dir`/`PSE_DATA_DIR`).
de IA.

## Ayuda real de la CLI

Las siguientes salidas corresponden literalmente a `pse --help` y a cada
`pse <comando> --help` (ancho de 80 columnas).

### `pse --help`

```text
usage: pse [-h] [--version] [--language {en,es}] [--data-dir DATA_DIR]
           {doctor,backup,restore,context,provider,language} ...

Prompt & Skill Engineer, aplicación local de terminal.

positional arguments:
  {doctor,backup,restore,context,provider,language}
    doctor              Diagnóstico de solo lectura; no modifica datos.
    backup              Crear una copia de seguridad verificada.
    restore             Restaurar una copia de seguridad.
    context             Genera contexto Markdown de solo lectura de un
                        proyecto.
    provider            Configura proveedor, URL base, modelo y clave en el
                        almacén seguro.
    language            Mostrar o cambiar el idioma.

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  --language {en,es}    Idioma de la interfaz (en o es).
  --data-dir DATA_DIR   Directorio de datos alternativo para este proceso.
```

### `pse doctor --help`

```text
usage: pse doctor [-h] [--language {en,es}] [--repair] [--verify-provider]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
  --repair            Reconciliar artefactos pendientes (pide confirmación).
  --verify-provider   Hacer tres peticiones mínimas al proveedor configurado.
```

### `pse backup --help`

```text
usage: pse backup [-h] [--language {en,es}] [--db-only]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
  --db-only           Respaldo parcial: solo la base de datos, sin artefactos.
```

### `pse restore --help`

```text
usage: pse restore [-h] [--language {en,es}] [--yes] backup

positional arguments:
  backup

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
  --yes               No pedir confirmación interactiva.
```

### `pse context --help`

```text
usage: pse context [-h] [--language {en,es}] [-o ARCHIVO] [--force]
                   [--max-files N] [--max-bytes N] [--max-file-bytes N]
                   [--max-depth N] [--include PATRÓN] [--exclude PATRÓN]
                   [--tree-only | --no-tree] [--no-date]
                   [RUTA]

Lee un proyecto en modo solo lectura y escribe un contexto Markdown en UTF-8
(árbol, archivos omitidos, secretos enmascarados y contenidos). No ejecuta
código del proyecto, no usa red y no llama a proveedores de IA.

positional arguments:
  RUTA                  Directorio del proyecto (por defecto: directorio
                        actual).

options:
  -h, --help            show this help message and exit
  --language {en,es}    Idioma de la interfaz (en o es).
  -o, --output ARCHIVO  Escribe la salida en ARCHIVO (UTF-8); por defecto se
                        imprime por stdout.
  --force               Sobrescribe ARCHIVO si ya existe.
  --max-files N         Máximo de archivos incluidos (por defecto: 100).
  --max-bytes N         Presupuesto total de bytes de contenido (por defecto:
                        2000000).
  --max-file-bytes N    Tamaño máximo por archivo (por defecto: 200000).
  --max-depth N         Profundidad máxima de directorios explorada (por
                        defecto: 6).
  --include PATRÓN      Incluye solo archivos que coincidan con PATRÓN
                        (repetible).
  --exclude PATRÓN      Excluye archivos o directorios que coincidan con
                        PATRÓN (repetible).
  --tree-only           Muestra solo cabecera, árbol y archivos omitidos (sin
                        contenidos).
  --no-tree             Omite la sección del árbol de directorios.
  --no-date             Omite la fecha de la cabecera para salida
                        determinista.
```

### `pse provider --help`

```text
usage: pse provider [-h] {set,show,clear} ...

positional arguments:
  {set,show,clear}
    set             Configura proveedor, URL base, modelo y clave (entrada
                    oculta o --key-stdin).
    show            Muestra proveedor, host de destino, modelo, origen de la
                    clave y backend.
    clear           Borra la clave del almacén de credenciales (pide
                    confirmación).

options:
  -h, --help        show this help message and exit
```

### `pse provider set --help`

```text
usage: pse provider set [-h] [--language {en,es}] [--provider NOMBRE]
                        [--base-url URL] [--model MODELO] [--key-stdin]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
  --provider NOMBRE   Proveedor (fake, reflection u openai_compatible); si se
                      omite, se pregunta.
  --base-url URL      URL base del proveedor; si se omite, se pregunta.
  --model MODELO      Modelo del proveedor; si se omite, se pregunta.
  --key-stdin         Lee la clave de API desde stdin en lugar de entrada
                      oculta.
```

### `pse provider show --help`

```text
usage: pse provider show [-h] [--language {en,es}]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
```

### `pse provider clear --help`

```text
usage: pse provider clear [-h] [--language {en,es}] [--yes]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
  --yes               No pedir confirmación interactiva.
```

### `pse language --help`

```text
usage: pse language [-h] {show,set} ...

positional arguments:
  {show,set}
    show      Muestra el idioma activo.
    set       Guarda el idioma predeterminado.

options:
  -h, --help  show this help message and exit
```

### `pse language show --help`

```text
usage: pse language show [-h] [--language {en,es}]

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
```

### `pse language set --help`

```text
usage: pse language set [-h] [--language {en,es}] {en,es}

positional arguments:
  {en,es}             Código de idioma (en o es).

options:
  -h, --help          show this help message and exit
  --language {en,es}  Idioma de la interfaz (en o es).
```

## Comandos existentes

### `pse`

Sin subcomando abre la interfaz Textual y usa la configuración disponible. Los
flujos de la TUI están en [`USER_GUIDE.md`](USER_GUIDE.md). El arranque usa el
proveedor `fake` por defecto y no accede a la red.

### `pse doctor`

Diagnóstico de solo lectura del estado local. Informa de versión de
aplicación/Python/esquema, rutas, integridad SQLite, claves foráneas,
artefactos frente a sus hashes, journals pendientes, FTS5, proveedor, host de
destino, modelo, presencia y **origen** de la clave (entorno/configuración,
almacén de credenciales o ninguna), backend de credenciales, URL base (con
aviso si usa HTTP en loopback/red privada), último respaldo y tamaño de datos.
No muestra el valor de la clave, no crea directorios y no modifica la base en
su modo por defecto.

Ejemplos:

```powershell
pse doctor
pse --data-dir C:\ruta\datos doctor
pse doctor --repair
pse doctor --verify-provider
```

- `--repair`: reconcilia artefactos pendientes y exige escribir `REPARAR` por
  consola.
- `--verify-provider`: hace tres peticiones mínimas Chat Completions al
  proveedor configurado (`fake` es informativo; sin credencial avisa y no sale
  a la red); con `openai_compatible` consulta además opcionalmente `GET /models`
  y degrada con mensaje claro si no existe. Muestra host, modelo y origen de la
  clave, traduce 401/403/404/429/5xx sin repetir cuerpos ni cabeceras, y es
  opt-in (no se ejecuta en la suite de tests).

### `pse backup`

Crea una copia de seguridad verificada en `backups/` dentro del directorio de
datos. Por defecto es un ZIP completo (instantánea SQLite, artefactos y
manifiesto con tamaños y SHA-256). `--db-only` crea un respaldo parcial solo de
la base de datos y lo indica explícitamente.

```powershell
pse backup
pse backup --db-only
pse --data-dir C:\ruta\datos backup
```

Los respaldos completos contienen el contenido íntegro de los artefactos,
incluidos posibles secretos, y no están cifrados; guárdalos con permisos
restrictivos.

### `pse restore`

Restaura un respaldo `.zip` o `.sqlite3`. Valida formato, manifiesto, rutas,
límites, hashes, integridad SQLite y coherencia base/artefactos antes de tocar
nada; crea una copia `pre-restore` completa y usa un journal de recuperación.
Detén las instancias de PSE antes de restaurar.

```powershell
pse restore "C:\ruta\datos\backups\pse-2026-...-manual.zip"
pse restore "C:\ruta\respaldo.zip" --yes
```

Sin `--yes`, pide escribir `RESTAURAR` para confirmar. Los respaldos antiguos
`.sqlite3` o `--db-only` restauran solo la base y avisan de que los artefactos
no se restauran.

### Códigos de salida de `doctor`, `backup` y `restore`

| Código | Significado |
|---|---|
| `0` | Operación correcta (o `--help` / `--version`). |
| `1` | Fallo de diagnóstico, reparación, verificación del proveedor, respaldo o restauración. |
| `2` | Error de argumentos o configuración, o confirmación cancelada/no escrita (`REPARAR` / `RESTAURAR`). |

## `pse provider`

Configura el proveedor, la URL base y el modelo en un perfil local no secreto
(`<data_dir>/provider.json`) y guarda o borra la clave en el almacén de
credenciales seguro del sistema (`keyring`, servicio `pse`, usuario estable
`<proveedor>@<host>[:<puerto>]`). La referencia completa de validación de URL,
resolución de clave, backends aceptados/rechazados y verificación está en
[`PROVIDERS.md`](PROVIDERS.md).

```text
pse provider set [--provider NOMBRE] [--base-url URL] [--model MODELO] [--key-stdin]
pse provider show
pse provider clear [--yes]
```

### `pse provider set`

Interactivo si faltan `--provider`, `--base-url` o `--model`: pregunta los
valores no secretos y la clave con entrada oculta. La clave **nunca** se acepta
como argumento de línea de comandos; alternativas: entrada oculta o
`--key-stdin` (lee una línea de `stdin`). No existe `--key`/`--api-key` y su
uso se rechaza sin reproducir el valor.

- Proveedores: `fake`, `reflection`, `openai_compatible`. `fake` no pide URL ni
  clave.
- Validación de URL base: solo `https`; `http` solo en loopback (`localhost`,
  `127.0.0.0/8`, `::1`) y redes privadas con aviso explícito; rechaza
  credenciales embebidas, consultas, fragmentos y URLs que terminen en
  `/chat/completions`, `/responses` o `/models`; normaliza la barra final.
- Primera vez en un host distinto de Reflection (`api.reflection.ai`): muestra
  el host de destino, avisa de que el contenido aprobado se enviará a ese
  servicio y exige escribir `CONFIRMAR`. El host queda autorizado en el perfil
  no secreto; un host nuevo vuelve a pedir confirmación.
- Si el almacén no está disponible o es inseguro (por ejemplo `keyrings.alt`,
  backend nulo o sin backend), termina con código 1, muestra el motivo y sugiere
  `PSE_AI_API_KEY`; no guarda la clave en archivos.
- La clave se escribe solo en el almacén; `provider.json` no contiene secretos.
- Códigos: `0` correcto; `1` fallo del almacén/escritura; `2` argumentos o
  configuración inválidos o confirmación cancelada.

### `pse provider show`

Muestra proveedor, URL base, host de destino, modelo, origen de la clave
(`PSE_AI_API_KEY (entorno/configuración)`, `almacén de credenciales del
sistema` o `ninguna`), backend de credenciales y perfil del almacén. Nunca
muestra la clave ni usa red.

### `pse provider clear`

Borra la clave del almacén para el perfil configurado. Sin `--yes` pide
escribir `BORRAR`; si se cancela (o `EOF`) sale con código 2 sin borrar nada. Si
no hay clave guardada lo informa y sale con `0`. No modifica el perfil no
secreto ni `PSE_AI_API_KEY`. Códigos: `0` correcto, `1` fallo del almacén, `2`
confirmación cancelada.

### Resolución de la clave

Orden documentado y probado: `PSE_AI_API_KEY` (entorno o configuración cargada)
> almacén de credenciales del sistema > ninguna. Solo se admiten backends
seguros del sistema (Windows Credential Manager, macOS Keychain, Secret
Service/libsecret, KWallet; cadena solo si todos son seguros) y se rechazan
`keyrings.alt`, `fail`, nulo y desconocidos. Las lecturas usan siempre
`get_password` explícito con servicio/ usuario. Los informes dicen el origen y
el backend, nunca el valor.

## `pse language`

```text
pse language show
pse language set {en,es}
```

`show` muestra el idioma activo (`Idioma: es` / `Language: en`) aplicando la
precedencia habitual: `--language` > `PSE_LANGUAGE` > `.env` > `pse.toml` >
`<data_dir>/provider.json` persistido > inglés por defecto. `set` valida y guarda
el idioma predeterminado en el perfil no secreto del proveedor sin modificar el
resto de campos. Un idioma no admitido termina con código 2 y no cambia el estado
persistido.

## `pse context`

Lee un proyecto en modo **solo lectura** y genera un contexto Markdown con
árbol de directorios, archivos omitidos con su motivo, secretos enmascarados y
contenido de archivos de texto. Sirve para pegarlo en un chat o guardarlo en un
archivo.

`pse context` no escribe datos de PSE, no crea paquetes de contexto y nunca
llama a un proveedor. Para usar una instantánea del proyecto en el orquestador
de PSE, abre **Project Knowledge -> paquete de contexto (`P`)** en la TUI,
indica la carpeta local del proyecto en el campo opcional de ruta de proyecto,
pulsa `B` para construir una vista previa determinista sin fecha con su
presupuesto de caracteres/tokens, SHA-256 del escaneo y hash del paquete, pulsa
`A` para aprobar ese hash exacto y después adjunta el ID del paquete aprobado a
una entrevista nueva de Prompt Engineering o Skill Creation, a la pantalla de
importación de Skill Optimization o a un workspace. Toda llamada al proveedor
que incluya contenido de un paquete aprobado pasa por las comprobaciones de
aprobación, hash, proyecto activo y `never_send`, y queda en el registro de
envíos solo con metadatos.

```text
pse context [RUTA] [opciones]
```

- `RUTA`: directorio del proyecto; por defecto el directorio actual. Acepta
  rutas relativas y absolutas, con espacios y Unicode.
- Salida por defecto: Markdown UTF-8 por `stdout`.
- `-o`, `--output ARCHIVO`: escribe en `ARCHIVO` (UTF-8, saltos de línea LF) en
  lugar de `stdout`. No sobrescribe un archivo existente sin `--force`.
- `--force`: permite sobrescribir `ARCHIVO` con `--output`.
- `--no-date`: omite la fecha de la cabecera para obtener salida determinista
  (útil en tests y comparaciones).
- `--tree-only`: muestra cabecera, árbol, archivos omitidos y secretos
  enmascarados, sin la sección de contenidos.
- `--no-tree`: omite la sección del árbol de directorios.
- `--include PATRÓN` y `--exclude PATRÓN`: filtros repetibles con comodines de
  `fnmatch` (`*`, `?`, `[secuencia]`) evaluados sobre la ruta relativa POSIX y
  sobre el nombre cuando el patrón no contiene `/`. Los separadores `\` se
  normalizan a `/`. Los patrones distinguen mayúsculas y minúsculas.

### Límites y valores por defecto

| Opción | Defecto | Descripción |
|---|---:|---|
| `--max-files N` | `100` | Máximo de archivos incluidos. |
| `--max-bytes N` | `2000000` | Presupuesto total de bytes de contenido leídos. |
| `--max-file-bytes N` | `200000` | Tamaño máximo por archivo; los mayores se omiten sin leerlos. |
| `--max-depth N` | `6` | Profundidad máxima de directorios explorada (raíz = 0; mínimo 1). |

Todos los límites deben ser enteros positivos; un valor inválido termina con
código 2. Los límites aplicados se muestran siempre en la cabecera.

### Contenido y orden de la salida

La salida tiene estas secciones:

1. **Cabecera** con la ruta relativa del proyecto (`.`, `proyecto` o el nombre
   del directorio si se pasa una ruta externa al directorio actual), fecha UTC
   ISO 8601 salvo `--no-date`, número de archivos incluidos/omitidos, número de
   directorios omitidos, archivos truncados, archivos con secretos
   enmascarados, límites, patrones, estado de `.gitignore` y modos de árbol y
   contenidos.
2. **Árbol de directorios** de los archivos incluidos (se omite con `--no-tree`).
3. **Archivos omitidos**, cada uno con su motivo: `binario`, `demasiado grande`,
   `excluido`, `secreto`, `límite alcanzado`, `symlink`, nombres no seguros,
   errores de lectura, etc.
4. **Secretos enmascarados**, con la ruta de cada archivo donde se sustituyeron
   valores por `***`, sin mostrar el valor original.
5. **Contenidos**, con un bloque de código por archivo, su ruta relativa y el
   lenguaje deducido de la extensión o del nombre. Si el contenido contiene
   vallas de tres tildes (```` ``` ````), se usa una valla más larga. Los archivos
   vacíos también se incluyen.

El orden es determinista: árbol y listas ordenados por ruta, y contenidos
ordenados por prioridad de contexto:

1. `README*` en la raíz.
2. Metadatos principales en la raíz (`pyproject.toml`, `package.json`,
   `Cargo.toml`, `go.mod`, `Makefile`, `Dockerfile`, etc.).
3. Documentación principal (`docs/**` y archivos `.md`/`.rst` de la raíz).
4. Entrypoints (`main`, `app`, `cli`, `__main__`, `index`, `server`, etc.).
5. Resto de archivos.

Cuando se alcanza `--max-files`, los archivos de menor prioridad se marcan como
`límite alcanzado (máximo de archivos: N)`. Cuando el presupuesto de bytes no
alcanza para un archivo completo, ese archivo se incluye **truncado** con la
nota `(truncado: X de Y bytes)` y los siguientes se omiten con
`límite alcanzado (presupuesto de bytes: N)`. Un archivo mayor que
`--max-file-bytes` se omite como `demasiado grande` sin cargarlo en memoria.

### Exclusiones por defecto y `.gitignore`

Se excluyen por defecto:

- Directorios: `.git`, `.hg`, `.svn`, `node_modules`, `.venv*`, `venv`,
  `__pycache__`, `dist`, `build`, `target`, `coverage`, `htmlcov`,
  `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.nox`, `.cache`,
  `.next`, `.nuxt`, `.eggs`, `.gradle`, `.terraform`, `bin`, `obj` y
  `*.egg-info`.
- Archivos: `.coverage`, `Thumbs.db`, `.DS_Store`, `coverage.xml` y extensiones
  `.log`, `.pyc`, `.pyo`, `.pyd`, `.tmp`, `.swp`, `.swo`, `.sqlite`,
  `.sqlite3`, `.sqlite3-wal`, `.sqlite3-shm`, `.db`.

Se interpreta únicamente un subconjunto seguro del `.gitignore` **de la raíz**:
líneas vacías, comentarios `#`, patrones con `*` y `?`, patrón de directorio
terminado en `/`, patrón anclado con `/` inicial y patrones con `/` relativo a
la raíz. Si el archivo contiene `!` (negación), `**`, clases `[...]`, escapes
`\`, NUL, supera 64 KiB, no es UTF-8, es un directorio o un symlink, el archivo
completo se considera **no interpretado** y la cabecera lo indica; no se simula
ese soporte. Los `.gitignore` anidados no se leen; usa `--exclude` para casos
adicionales.

### Secretos

Nunca se incluyen por nombre (no existe opción para forzarlo, ni siquiera con
`--include`):

- `.env`, `.env.*`, `.envrc` (incluido `.env.example` por la regla `.env*`).
- Directorios `.ssh`, `.aws`, `.gnupg`.
- `.netrc`, `_netrc`, `.npmrc`, `.pypirc`, `.git-credentials`, `.htpasswd`,
  `credentials`, `credentials.*`, `secrets.json`, `secrets.yaml`,
  `secrets.yml`, `secrets.toml`.
- `id_rsa*`, `id_dsa*`, `id_ecdsa*`, `id_ed25519*`, `id_xmss*`.
- Extensiones `.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.keystore`, `.kdbx`,
  `.ppk`, `.gpg`.

En archivos de texto se reutiliza la utilidad de redacción existente:
`sk-...`, claves `AKIA...`, `Bearer ...`, asignaciones de
`api_key`/`secret`/`token`/`password` y bloques completos de clave privada PEM
se sustituyen por `***`. Cada exclusión y cada archivo enmascarado se informa en
la salida sin revelar el valor.

### Seguridad y comportamiento de lectura

- **Solo lectura:** no escribe nada en el proyecto leído. El único archivo que
  puede crear o sobrescribir es el indicado con `--output`.
- **Sin ejecución:** no usa `eval`, `exec`, `subprocess` ni importa módulos del
  proyecto. Todo el contenido es texto inerte.
- **Sin red y sin proveedor:** no inicializa proveedores de IA, no lee la
  configuración de proveedor `PSE_*`/`pse.toml` (solo lee `PSE_LANGUAGE` y el
  idioma persistido para localizar la salida) y no abre conexiones de red. `--data-dir` no
  tiene efecto en este comando.
- **Enlaces y rutas:** no sigue symlinks ni junctions; una entrada enlazada se
  omite como `symlink (no seguido)`. Se rechazan nombres reservados de Windows
  (`CON`, `NUL`, `COM1`...), caracteres prohibidos, controles, separadores de
  ruta, travesía, nombres o rutas demasiado largas y bucles de directorios. Si
  un archivo o directorio no se puede leer, se omite con motivo y se continúa.
- **Binarios y codificaciones:** un archivo con bytes nulos o más de un 30 % de
  bytes de control en los primeros 8 KiB se omite como `binario`. La lectura
  está acotada por `--max-file-bytes` y el presupuesto restante; UTF-8 inválido
  se decodifica sustituyendo bytes inválidos por `\ufffd`.

### Ejemplos de `pse context`

A pantalla desde el directorio actual:

```powershell
pse context
```

Guardar en archivo (sin sobrescribir si existe):

```powershell
pse context "C:\ruta\mi proyecto" --output "C:\ruta\contexto.md"
```

Sobrescribir de forma explícita:

```powershell
pse context "C:\ruta\mi proyecto" -o "C:\ruta\contexto.md" --force
```

Excluir carpetas y limitar tamaño y profundidad:

```powershell
pse context -o contexto.md --max-files 40 --max-bytes 500000 --max-file-bytes 100000 --max-depth 5
```

Incluir solo ciertos patrones y excluir otros (repetibles):

```powershell
pse context --include "*.py" --include "*.md" --exclude "tests/*" --exclude "docs/legacy/*" --tree-only
```

Solo árbol, sin contenidos:

```powershell
pse context --tree-only
```

Sin fecha para comparar salidas de forma determinista:

```powershell
pse context --no-date
```

### Códigos de salida de `pse context`

| Código | Significado |
|---|---|
| `0` | Contexto generado correctamente (o `--help` / `--version`). |
| `2` | Argumentos inválidos u opciones incompatibles (error de argparse). |
| `3` | La ruta indicada no existe. |
| `4` | La ruta indicada existe pero no es un directorio. |
| `5` | Permisos insuficientes para leer el proyecto o escribir la salida. |
| `6` | El archivo de `--output` ya existe y no se pasó `--force`. |
| `7` | Otro error de E/S al escribir la salida (por ejemplo, directorio padre inexistente o error de escritura). |

Los errores se muestran en `stderr` con un mensaje claro y sin traza de
Python. No se modifica el archivo de salida si falla la generación.

### UTF-8 en Windows

`pse context` reconfigura `stdout` a UTF-8 cuando es posible y escribe los
archivos con `--output` en UTF-8 con saltos LF. Si una consola antigua de
Windows muestra mal los caracteres del árbol o las tildes:

- En CMD: ejecuta `chcp 65001` antes de `pse context`, o redirige a un archivo
  UTF-8 y ábrelo con un editor UTF-8.
- En PowerShell: `[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()`.
- Para uso programático, usa `--output` y lee el archivo como UTF-8.

## Solución de problemas

| Síntoma | Comprobación y solución |
|---|---|
| `'pse' no se reconoce como comando` | Ejecuta `uv tool update-shell`, abre una terminal nueva o comprueba `where.exe pse`. En desarrollo usa `.\.venv\Scripts\pse.exe` o `uv run pse`. |
| `pse context` termina con código 6 | El archivo de `--output` ya existe; usa otro nombre o `--force`. |
| `pse context` termina con código 3 o 4 | Revisa la ruta: debe existir y ser un directorio; entrecomilla rutas con espacios. |
| `pse context` termina con código 5 | Comprueba permisos de lectura del proyecto y de escritura del directorio de salida. |
| `pse context` termina con código 7 | Comprueba que el directorio padre de `--output` existe y que la ruta no es un directorio ni un symlink. |
| Acentos o árbol ilegibles en consola | Usa `chcp 65001` en CMD, ajusta `[Console]::OutputEncoding` en PowerShell o guarda con `--output`. |
| `.gitignore` aparece como `no interpretado` | Contiene sintaxis fuera del subconjunto seguro (negaciones, `**`, clases o escapes); usa `--exclude` o simplifica el archivo. |
| `.env.example` no aparece | Se excluye por la regla de secretos `.env*`; no hay opción para incluirlo. Mantén una plantilla con otro nombre si necesitas documentarla. |
| Faltan archivos por límite o tamaño | Revisa la sección de omitidos; ajusta `--max-files`, `--max-bytes`, `--max-file-bytes` o `--max-depth`. |
| El proveedor o la configuración fallan | No afecta a `pse context`: no carga configuración de proveedor ni `pse.toml` (solo la selección de idioma). Para la TUI usa `pse doctor`, `pse provider show` y revisa [`CONFIGURATION.md`](CONFIGURATION.md) y [`PROVIDERS.md`](PROVIDERS.md). |
| `pse provider set` no guarda la clave | El backend no está disponible o es inseguro (`keyrings.alt`, nulo o sin sesión gráfica). Revisa el mensaje; usa `PSE_AI_API_KEY` en el entorno sin guardar la clave en archivos. |
| La TUI no arranca o falla la base de datos | Ejecuta `pse doctor`; revisa `logs/pse.log` y restaura un respaldo si es necesario (`pse restore`). |

## Documentación relacionada

- [`USAGE_GUIDE.md`](USAGE_GUIDE.md): guía práctica de uso diario en Windows, con ejemplos y casos de uso.
- [`PROVIDERS.md`](PROVIDERS.md): proveedores, `openai_compatible`, validación de URL, comandos `pse provider` y almacén de credenciales.
- [`USER_GUIDE.md`](USER_GUIDE.md): flujos de la TUI y uso de la CLI.
- [`CONFIGURATION.md`](CONFIGURATION.md): variables `PSE_*`, `.env`, `pse.toml` y precedencia.
- [`RELEASE.md`](RELEASE.md): construcción, verificación y lanzamiento.
- [`DECISIONS.md`](DECISIONS.md): arquitectura, ADR-049 de `pse context` y ADR-050 de proveedor genérico y credenciales.
- [`PROVIDERS.md`](PROVIDERS.md): proveedores, validación de URL y almacén seguro.
- [`QUALITY_GATES.md`](QUALITY_GATES.md): puertas de calidad y validación.
