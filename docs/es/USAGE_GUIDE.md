# Guía de uso diario de PSE en Windows

[English](../USAGE_GUIDE.md) | **Español**


Esta guía está pensada para una persona que quiere usar **Prompt & Skill Engineer**
desde Windows (CMD o PowerShell), en cualquier carpeta y sin abrir el código del
repositorio. Explica cómo instalar el comando `pse`, cómo usarlo desde cualquier
directorio, qué hace cada comando y cómo sacar partido a `pse context`.

La referencia técnica completa —todas las opciones, valores por defecto, listas
exhaustivas de exclusiones, ayuda literal y códigos de salida— está en
[`docs/CLI.md`](CLI.md). Esta guía no la sustituye: la resume con casos de uso y
enlaza a ella cuando hace falta el detalle.

En los ejemplos se usan rutas genéricas como `C:\ruta\a\mi-proyecto` o
`C:\ruta\a\datos`; sustitúyelas por las tuyas. Los fragmentos de salida son
ejemplos reales de ejecución (las rutas, fechas y tamaños variarán en tu equipo).

## 1. Instalación global en Windows

### 1.1. Requisitos

- Windows 10/11 con CMD o PowerShell.
- `uv` instalado y disponible en el `PATH` (la versión usada para preparar esta
  guía fue `uv 0.13.14`). No hace falta Node.js para usar PSE.
- El wheel o el sdist de PSE construidos localmente, o un clon del repositorio
  para `uv tool install`; la instalación se hace desde el repositorio o desde el
  artefacto generado.

### 1.2. Construir el wheel e instalarlo con `uv tool install`

En una terminal, sitúate en la raíz del repositorio de PSE y construye los
artefactos:

```powershell
uv build
```

Esto crea el wheel y el sdist en `dist\`. Para la versión actual:

- `dist\prompt_skill_engineer-0.12.0-py3-none-any.whl`
- `dist\prompt_skill_engineer-0.12.0.tar.gz`

Instala el wheel como herramienta aislada de usuario:

```powershell
uv tool install C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

`uv tool install` crea un entorno propio para `pse` y coloca el ejecutable en el
directorio de binarios de herramientas de `uv`. Si ya estabas dentro de la raíz
del repositorio, la ruta relativa equivalente es:

```powershell
uv tool install .\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

También se puede instalar el sdist (uv compila el wheel al instalar):

```powershell
uv tool install C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0.tar.gz
```

### 1.3. Añadir `pse` al `PATH` con `uv tool update-shell`

Si el directorio de binarios de `uv` no está en tu `PATH`, añádelo:

```powershell
uv tool update-shell
```

Cierra y **vuelve a abrir** la terminal después de `uv tool update-shell` para
que el nuevo `PATH` se aplique.

### 1.4. Comprobar la instalación con `where pse`

En **CMD**:

```bat
where pse
pse --version
```

En **PowerShell**, `where` es un alias de `Where-Object`; usa `where.exe`:

```powershell
where.exe pse
pse --version
```

Salida esperada de `pse --version`:

```text
pse 0.12.0
```

Si `where pse` o `where.exe pse` muestra la ruta del ejecutable y `pse
--version` devuelve `pse 0.12.0`, la herramienta está lista para usarse desde
cualquier directorio.

### 1.5. Instalación desde el repositorio con `--editable`

Para desarrollar o probar cambios locales del repositorio sin reinstalar la
herramienta cada vez, desde la raíz del repositorio:

```powershell
uv tool install --editable C:\ruta\a\pse
```

También puedes usar la ruta relativa desde la raíz del repositorio:

```powershell
uv tool install --editable .
```

Con `--editable`, `pse` apunta al código fuente del repositorio y los cambios se
reflejan sin volver a instalar. Para volver a una instalación normal desde
wheel, desinstala y reinstala:

```powershell
uv tool uninstall prompt-skill-engineer
uv tool install C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

### 1.6. Actualizar con `--force` y desinstalar

Si reconstruyes un wheel nuevo (por ejemplo tras `uv build`), actualiza la
herramienta instalada con `--force`:

```powershell
uv tool install --force C:\ruta\a\pse\dist\prompt_skill_engineer-0.12.0-py3-none-any.whl
```

`uv tool upgrade prompt-skill-engineer` solo sirve cuando el paquete está
disponible en un índice configurado; mientras PSE se instale desde un wheel
local, usa `uv tool install --force` con la ruta del wheel nuevo.

Para desinstalar la herramienta:

```powershell
uv tool uninstall prompt-skill-engineer
```

### 1.7. Si `pse` no se reconoce

Si al escribir `pse --version` aparece un mensaje como `'pse' no se reconoce como
un comando interno o externo, programa o archivo por lotes ejecutable`, prueba en
este orden:

1. Ejecuta `uv tool update-shell`, cierra la terminal y abre una nueva.
2. Comprueba `uv tool list`: debe aparecer `prompt-skill-engineer` con el
   ejecutable `pse`.
3. Comprueba la ruta de binarios con `uv tool dir --bin` y, en CMD, `where pse`;
   en PowerShell, `where.exe pse`.
4. Si la terminal se abrió antes de instalar la herramienta, ábrela de nuevo.
5. Como comprobación temporal en la ventana actual de PowerShell, puedes añadir
   el directorio que muestre `uv tool dir --bin` al `PATH` de la sesión, o
   ejecutar el `pse.exe` con su ruta completa; para una solución permanente usa
   `uv tool update-shell` y una terminal nueva.

### 1.8. Alternativa `python -m pse` y sus límites

Si PSE está instalado en el entorno del Python activo (por ejemplo, en un
entorno virtual de desarrollo o en un Python donde instalaste el wheel con
`uv pip install`), puedes invocarlo como módulo:

```powershell
python -m pse --version
```

o, en un entorno virtual de desarrollo del repositorio:

```powershell
.\.venv\Scripts\python.exe -m pse --version
```

Salida esperada cuando el paquete está disponible en ese Python:

```text
pse 0.12.0
```

**Importante:** `uv tool install` aísla PSE en su propio entorno; no instala el
paquete en el Python global. Por eso `python -m pse` **no funciona** desde
cualquier terminal salvo que ese Python concreto tenga PSE instalado. Además,
`python -m pse` usa las dependencias y la versión de ese entorno, no la
herramienta aislada de `uv tool`; si el `python` del `PATH` es otro intérprete,
verás `No module named pse`. Para el uso diario recomienda `pse`; reserva
`python -m pse` para entornos donde controlas explícitamente el Python activo.

## 2. Usarlo desde cualquier directorio

Una vez instalada la herramienta global, `pse` funciona desde cualquier carpeta:
no hace falta estar en el repositorio de PSE ni cambiar variables de entorno.

### 2.1. Rutas relativas y absolutas

Desde `C:\ruta\a` puedes leer un proyecto con ruta relativa:

```bat
pse context --no-date mi-proyecto
```

O con ruta absoluta:

```bat
pse context --no-date "C:\ruta\a\mi-proyecto"
```

### 2.2. CMD

```bat
cd /d "C:\ruta\a\mi-proyecto"
pse context --no-date
pse --version
```

`cd /d` cambia también de unidad (por ejemplo, de `C:` a `D:`). En CMD las rutas
con espacios o caracteres especiales se escriben entre comillas dobles:

```bat
cd /d "C:\ruta\a\mi proyecto con espacios"
pse context --no-date -o "C:\ruta\a\salida del proyecto.md"
```

### 2.3. PowerShell

```powershell
Set-Location -LiteralPath 'C:\ruta\a\mi-proyecto'
pse context --no-date
pse --version
```

En PowerShell puedes usar comillas simples o dobles para rutas con espacios:

```powershell
Set-Location -LiteralPath 'C:\ruta\a\mi proyecto con espacios'
pse context --no-date -o 'C:\ruta\a\salida del proyecto.md'
```

### 2.4. Diferencias de comillas entre CMD y PowerShell

- En CMD las variables se escriben `%PSE_DATA_DIR%` y las rutas con espacios se
  protegen con comillas dobles `"..."`.
- En PowerShell las variables de entorno de proceso se escriben
  `$env:PSE_DATA_DIR`; las comillas simples `'...'` no interpolan variables y
  las dobles `"..."` sí. Para rutas literales con espacios, las comillas simples
  suelen ser más cómodas.
- No uses comillas tipográficas (`“ ”`); escribe siempre `"` o `'` normales.
- Si el nombre de una carpeta empieza por `-` o contiene caracteres especiales,
  pasa la ruta al final entre comillas y ejecuta los comandos desde la carpeta
  padre o con `--` cuando corresponda; en los ejemplos habituales las rutas no
  empiezan por guion.

## 3. Cada comando con salida real y código de salida

Salvo que se indique otra cosa, los ejemplos se ejecutan en **CMD**. El código
de salida se muestra ejecutando `echo %ERRORLEVEL%` en la línea siguiente (en
CMD no pongas `%ERRORLEVEL%` en la misma línea que el comando, porque CMD expande
la variable antes de ejecutarlo). En PowerShell puedes obtener el equivalente
con `$LASTEXITCODE` después del comando.

### 3.1. `pse` — TUI interactiva

Sin subcomando se abre la interfaz de terminal (TUI). Es una aplicación
interactiva: usa las flechas y `Enter` para moverte y abrir secciones, `Esc`
para volver y `Q` para salir. Se recomienda una terminal de al menos **100×30**
caracteres, con soporte de color.

```bat
pse
```

Contenido real de la pantalla inicial de una ejecución de PSE 0.12.0 (resumen de
textos; los bordes, colores y el subtítulo pueden variar según la terminal):

```text
Prompt & Skill Engineer
Prompt Engineering · disponible
Skill Creation · disponible
Skill Optimization · disponible
Skill Suite Management · disponible
Project Knowledge · disponible
History & Versions · disponible
Settings · disponible
↑/↓ Navegar · Enter Abrir · Esc Volver · Q Salir
```

Al salir con `Q` la aplicación se cierra limpiamente con código `0`. Los atajos
propios de cada pantalla se muestran en la barra inferior y se detallan en
[`docs/USER_GUIDE.md`](USER_GUIDE.md). La primera vez que arranca la TUI se
crean el directorio de datos, la base SQLite y los directorios de artefactos,
logs y backups; las migraciones se aplican con copia previa si ya había datos.

### 3.2. `--version` y ayuda global

```bat
pse --version
echo %ERRORLEVEL%
```

```text
pse 0.12.0
0
```

`--version` muestra la versión y termina con código `0`. `-h` y `--help` (en la
forma larga `--help` y la corta `-h`) muestran la ayuda y terminan con `0`; la
ayuda de cada subcomando se consulta con `pse <comando> --help`. La ayuda
literal de todos los comandos está también en [`docs/CLI.md`](CLI.md#ayuda-real-de-la-cli).

### 3.3. `--data-dir` — usar otro directorio de datos

`--data-dir` es una opción global y va **antes** del subcomando. Sirve para usar
un directorio de datos distinto del predeterminado; es útil para probar sin
tocar tus datos reales o para separar proyectos:

```bat
pse --data-dir C:\ruta\a\datos doctor
echo %ERRORLEVEL%
```

Salida de ejemplo (recortada; las rutas se muestran tal como las pasa `pse`):

```text
PSE doctor
Aplicación: 0.12.0
Python: 3.14.10
Esquema: 9 (último: 9)
Datos: C:\ruta\a\datos
Base de datos: C:\ruta\a\datos\pse.sqlite3
Artefactos: C:\ruta\a\datos\artifacts
Logs: C:\ruta\a\datos\logs
...
0
```

`pse context` **no** usa `--data-dir` ni el directorio de datos de PSE: lee
únicamente el proyecto que se le indique. Si usas `--data-dir` con `doctor`,
`backup`, `restore` o la TUI, se aplica a ese comando. El directorio se crea al
arrancar la TUI o al ejecutar operaciones que escriben; `doctor` en su modo por
defecto es de solo lectura y no crea nada.

### 3.4. `pse doctor` — diagnóstico de solo lectura

Comprueba la versión, Python, esquema SQLite, rutas, integridad de la base,
claves foráneas, artefactos frente a sus hashes, journals pendientes, FTS5,
proveedor configurado, presencia de credenciales (sin mostrar su valor), logs,
backups y tamaño de datos. No modifica la base ni crea directorios en su modo
por defecto.

```bat
pse --data-dir C:\ruta\a\datos doctor
echo %ERRORLEVEL%
```

Salida de ejemplo de un directorio de datos ya inicializado (recortada en la
zona de comprobaciones; la ruta y los tamaños variarán en tu equipo):

```text
PSE doctor
Aplicación: 0.12.0
Python: 3.14.10
Esquema: 9 (último: 9)
Datos: C:\ruta\a\datos
Base de datos: C:\ruta\a\datos\pse.sqlite3
Artefactos: C:\ruta\a\datos\artifacts
Logs: C:\ruta\a\datos\logs
Proveedor: fake / Beam-1.0-501B-A23B (credencial ausente)
Tamaño de datos: 583168 bytes

Comprobaciones:
[OK] Esquema SQLite: 9 (último: 9)
[OK] Integridad SQLite: ok
[OK] Claves foráneas: sin violaciones
[OK] Artefactos: 0 verificados
[OK] Reconciliación pendiente: nada pendiente
[OK] FTS5: disponible
[OK] Proveedor: fake (registrado; credencial ausente)
[OK] Log: pse.log 1536 bytes; 0 rotado(s)
[INFO] Backups: ninguno todavía (se crean antes de migrar)
[INFO] Contenido: 0 proyectos, 0 sesiones, 0 artefactos, 0 versiones, 0 entradas de conocimiento

Diagnóstico de solo lectura. Nada se ha modificado.
Para reparar reconciliaciones pendientes: pse doctor --repair
0
```

#### `pse doctor --verify-provider`

Hace tres peticiones mínimas al proveedor configurado. Es una opción opt-in;
con el proveedor `fake` no hay red y responde que no hay servicio remoto que
verificar:

```bat
pse --data-dir C:\ruta\a\datos doctor --verify-provider
echo %ERRORLEVEL%
```

Salida de ejemplo (recortada; el resto del informe es como `pse doctor`):

```text
PSE doctor
...
Verificación del proveedor: [INFO] proveedor fake: no hay servicio remoto que verificar

Diagnóstico de solo lectura. Nada se ha modificado.
Para reparar reconciliaciones pendientes: pse doctor --repair
0
```

Con un proveedor real (`reflection`), esta opción requiere una clave configurada
y hace peticiones reales; no se ejecuta automáticamente en la suite de tests.
Si no hay credencial, informa de que la verificación en vivo no se ha ejecutado.

#### `pse doctor --repair`

Reconcilia artefactos pendientes. Exige escribir `REPARAR` por consola; si
escribes otra cosa o cierras la entrada, la reparación se cancela y termina con
código `2`.

```bat
pse --data-dir C:\ruta\a\datos doctor --repair
echo %ERRORLEVEL%
```

Salida de ejemplo (tras escribir `REPARAR` y pulsar Enter; se recorta el
informe final, que es como el de `pse doctor`):

```text
Se reconciliarán artefactos pendientes. Escribe REPARAR para continuar: reconciliación completada: 0 publicados, 0 descartados, 0 en cuarentena, 0 temporales limpiados
PSE doctor
...
Diagnóstico de solo lectura. Nada se ha modificado.
Para reparar reconciliaciones pendientes: pse doctor --repair
0
```

### 3.5. `pse backup` — copia de seguridad completa

Crea un ZIP verificable con la base de datos, los artefactos y un manifiesto
(con tamaños, SHA-256 y hashes registrados) dentro de `backups\` del directorio
de datos. Rota según `PSE_BACKUP_KEEP` (por defecto se conservan 5 copias).

```bat
pse --data-dir C:\ruta\a\datos backup
echo %ERRORLEVEL%
```

Salida de ejemplo (el nombre del archivo incluye la fecha UTC y variará en cada
ejecución):

```text
Copia de seguridad completa creada y verificada: C:\ruta\a\datos\backups\pse-20261216T165901584983Z-manual.zip
0
```

#### `pse backup --db-only`

Crea un respaldo parcial **solo de la base de datos** (no incluye artefactos) y
lo indica de forma explícita:

```bat
pse --data-dir C:\ruta\a\datos backup --db-only
echo %ERRORLEVEL%
```

```text
Copia PARCIAL creada (solo base de datos, sin artefactos). Para un respaldo completo no uses --db-only: C:\ruta\a\datos\backups\pse-20261216T165903009848Z-manual.sqlite3
0
```

### 3.6. `pse restore` — restaurar una copia

Restaura un respaldo `.zip` o `.sqlite3`. Antes de modificar nada valida el
manifiesto, las rutas, los límites, los hashes, la integridad SQLite y la
coherencia entre base y artefactos; crea una copia previa `pre-restore` y usa un
journal de recuperación. **Detén la TUI y cualquier proceso que use esos datos
antes de restaurar.**

Con `--yes` no pide confirmación interactiva:

```bat
pse --data-dir C:\ruta\a\datos restore "C:\ruta\a\datos\backups\pse-20261216T165901584983Z-manual.zip" --yes
echo %ERRORLEVEL%
```

Salida de ejemplo (los nombres de respaldo varían; usa el que exista en tu
carpeta `backups\`):

```text
Datos restaurados: C:\ruta\a\datos\pse.sqlite3
Respaldo completo: base de datos y artefactos restaurados.
Copia de seguridad previa conservada: C:\ruta\a\datos\backups\pse-20261216T165904457030Z-pre-restore.zip
0
```

Sin `--yes`, PSE pide escribir `RESTAURAR` para confirmar. Si cancelas, termina
con código `2`. Los respaldos antiguos `.sqlite3` o creados con `--db-only`
restauran solo la base de datos y avisan de que los artefactos no se restauran
(ver la sección de datos y copias).

### 3.7. `pse context` — leer un proyecto y generar contexto

Lee un proyecto en modo **solo lectura** y genera Markdown con árbol, archivos
omitidos y su motivo, secretos enmascarados y contenidos de texto. Por defecto
escribe por `stdout` en UTF-8; con `-o`/`--output` guarda en un archivo.

`pse context` por sí mismo nunca escribe datos de PSE, nunca crea un paquete de
contexto y nunca llama a un proveedor. Para llevar el mismo contexto escaneado
del proyecto al orquestador de PSE, abre **Project Knowledge**, pulsa `P`,
indica la carpeta local del proyecto en el campo opcional de ruta de proyecto,
pulsa `B` para construir la vista previa sin fecha con su presupuesto, SHA-256
del escaneo y hash del paquete, pulsa `A` para aprobar ese hash y adjunta el ID
del paquete a una entrevista nueva, a la pantalla de importación de Skill
Optimization o a un workspace. Toda llamada al proveedor que use el paquete
sigue condicionada por la aprobación, el hash, `never_send` y el registro de
envíos solo con metadatos.

```bat
pse context --no-date mi-proyecto
echo %ERRORLEVEL%
```

Primeras líneas reales de la salida (la salida completa está en el ejemplo de la
sección 4):

```text
# Contexto del proyecto

- **Proyecto:** `mi-proyecto`
- **Archivos incluidos:** 5
- **Archivos omitidos:** 1
- **Directorios omitidos:** 0
- **Archivos truncados:** 0
- **Archivos con secretos enmascarados:** 1
...
0
```

La sección 4 explica todas las opciones, valores por defecto, exclusiones,
prioridades y ejemplos completos.

### 3.8. `pse provider` — proveedor compatible con OpenAI y clave segura

`pse provider` configura el proveedor, la URL base, el modelo y la clave de API.
La clave se guarda en el **almacén de credenciales seguro del sistema**
(Administrador de credenciales de Windows, Llavero de macOS o Secret
Service/KWallet en Linux) y nunca en archivos, SQLite, logs ni argumentos de
línea de comandos. El orden de resolución es `PSE_AI_API_KEY` en el
entorno/configuración > almacén de credenciales > ninguna. El detalle completo
está en [`docs/PROVIDERS.md`](PROVIDERS.md).

```powershell
pse provider set
pse provider set --provider openai_compatible --base-url https://proveedor.example/v1 --model mi-modelo
pse provider show
pse provider clear
pse provider clear --yes
```

- `pse provider set` pregunta proveedor, URL base y modelo si no se pasan
  `--provider`, `--base-url` y `--model`; pide la clave con entrada oculta (o la
  lee de `stdin` con `--key-stdin`). No existe opción para pasar la clave como
  argumento.
- La primera vez que se configura un host distinto de Reflection
  (`api.reflection.ai`) muestra el host de destino y exige escribir
  `CONFIRMAR`; el host queda autorizado para próximas configuraciones.
- `pse provider show` muestra proveedor, URL base, host de destino, modelo,
  origen de la clave y backend, nunca la clave ni hace red.
- `pse provider clear` pide escribir `BORRAR` salvo con `--yes` y borra solo la
  clave del almacén para el perfil configurado.
- Códigos de salida: `0` correcto, `1` fallo del almacén/escritura, `2`
  argumentos o configuración inválidos o confirmación cancelada.

La URL base debe ser `https`; `http` solo se admite en loopback
(`localhost`, `127.0.0.0/8`, `::1`) o red privada, con aviso explícito. Se
rechazan credenciales embebidas, consultas, fragmentos y URLs que terminen en
`/chat/completions`, `/responses` o `/models`; se indica la URL base (por
ejemplo acabada en `/v1`). Con `openai_compatible`, `pse doctor
--verify-provider` hace las tres peticiones mínimas de Chat Completions, consulta
opcionalmente `GET /models` (degrada con mensaje claro si el servidor no lo
implementa) y muestra host, modelo y origen de la clave.

## 4. `pse context` a fondo

### 4.1. Qué hace y qué garantiza

`pse context` lee un directorio de proyecto sin modificarlo. No ejecuta código
del proyecto, no llama a proveedores de IA, no accede a la red y no lee la
configuración de proveedor/datos `PSE_*` ni `pse.toml`; para el idioma de
salida solo lee `PSE_LANGUAGE` y el idioma persistido con `--data-dir` (o
`PSE_DATA_DIR`). El único archivo que puede
crear o sobrescribir es el indicado con `--output`. El comando independiente
tampoco crea paquetes; empaquetar un escaneo para el orquestador es una acción
explícita de la TUI en la pantalla de paquete de contexto de Project Knowledge.

La salida Markdown contiene:

1. **Cabecera:** ruta relativa del proyecto, fecha UTC ISO 8601 (salvo
   `--no-date`), número de archivos incluidos y omitidos, directorios omitidos,
   archivos truncados, archivos con secretos enmascarados, límites aplicados,
   patrones, estado de `.gitignore` y si se incluyen árbol y contenidos.
2. **Árbol de directorios** de los archivos incluidos (se omite con `--no-tree`).
3. **Archivos omitidos** con su motivo: `secreto`, `excluido`, `binario`,
   `demasiado grande`, `symlink (no seguido)`, `límite alcanzado`, nombres no
   seguros, errores de lectura, etc.
4. **Secretos enmascarados:** rutas de los archivos donde se sustituyeron
   valores por `***`, nunca el valor original.
5. **Contenidos:** un bloque de código por archivo con su ruta relativa, el
   lenguaje deducido de la extensión o nombre y vallas más largas si el contenido
   contiene triple tilde. Los archivos vacíos también se incluyen.

### 4.2. Todas las opciones y valores por defecto reales

| Opción | Valor por defecto | Para qué sirve |
|---|---|---|
| `RUTA` (posicional) | `.` (directorio actual) | Directorio del proyecto que se va a leer. Acepta rutas relativas, absolutas, con espacios y Unicode. |
| `-o ARCHIVO`, `--output ARCHIVO` | `stdout` | Guarda el Markdown en `ARCHIVO` en UTF-8 con saltos LF. Sin esta opción se imprime por pantalla. |
| `--force` | Desactivado | Permite sobrescribir el archivo indicado por `--output`. Sin `--force`, un archivo existente produce error y código 6. |
| `--no-date` | Desactivado | Omite la línea de fecha de la cabecera para obtener una salida reproducible byte a byte. |
| `--tree-only` | Desactivado | Muestra cabecera, árbol, omitidos y secretos enmascarados, pero no los contenidos. |
| `--no-tree` | Desactivado | Omite la sección del árbol de directorios y mantiene los contenidos. No puede combinarse con `--tree-only`. |
| `--max-files N` | `100` | Máximo de archivos incluidos. Al superarlo, los de menor prioridad se omiten con motivo `límite alcanzado (máximo de archivos: N)`. |
| `--max-bytes N` | `2000000` | Presupuesto total de bytes de contenido leídos. Si un archivo no cabe entero, se incluye truncado; los siguientes se omiten por presupuesto. |
| `--max-file-bytes N` | `200000` | Tamaño máximo por archivo. Los mayores se omiten como `demasiado grande` sin cargarlos en memoria. |
| `--max-depth N` | `6` | Profundidad máxima de directorios explorada (raíz = 0; mínimo 1). Los directorios más profundos se omiten por límite de profundidad. |
| `--include PATRÓN` | Sin filtro | Incluye solo archivos que coincidan con el patrón; es repetible. Acepta comodines de `fnmatch` (`*`, `?`, `[secuencia]`). |
| `--exclude PATRÓN` | Sin filtro | Excluye archivos o directorios que coincidan con el patrón; es repetible. |

Notas sobre los límites y filtros:

- Todos los límites numéricos deben ser enteros positivos; un valor como `0` o
  texto produce un error de argumentos y código `2`.
- Los patrones se comparan con la ruta relativa en formato POSIX y con el nombre
  cuando el patrón no contiene `/`; los separadores `\` se normalizan a `/` y los
  patrones distinguen mayúsculas y minúsculas.
- `--tree-only` y `--no-tree` son mutuamente excluyentes.
- El valor por defecto de `RUTA` se comprueba en ejecución cuando se omite y se
  usa el directorio actual.

### 4.3. Qué excluye y enmascara por defecto

`pse context` aplica exclusiones conservadoras incluso si usas `--include`:

- **Directorios por defecto:** `.git`, `.hg`, `.svn`, `node_modules`, `.venv*`,
  `venv`, `__pycache__`, `dist`, `build`, `target`, `coverage`, `htmlcov`,
  `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.nox`, `.cache`,
  `.next`, `.nuxt`, `.eggs`, `.gradle`, `.terraform`, `bin`, `obj` y
  `*.egg-info`. Se informan como `excluido (patrón por defecto)`.
- **Archivos por defecto:** `.coverage`, `Thumbs.db`, `.DS_Store`,
  `coverage.xml` y extensiones `.log`, `.pyc`, `.pyo`, `.pyd`, `.tmp`, `.swp`,
  `.swo`, `.sqlite`, `.sqlite3`, `.sqlite3-wal`, `.sqlite3-shm` y `.db`.
- **Archivos y directorios sensibles:** nunca se incluyen `.env`, `.env.*` y
  `.envrc` (incluido `.env.example` por la regla `.env*`), directorios `.ssh`,
  `.aws` y `.gnupg`, `.netrc`, `_netrc`, `.npmrc`, `.pypirc`,
  `.git-credentials`, `.htpasswd`, `credentials`, `credentials.*`,
  `secrets.json`/`.yaml`/`.yml`/`.toml`, `id_rsa*`, `id_dsa*`, `id_ecdsa*`,
  `id_ed25519*`, `id_xmss*` y extensiones `.pem`, `.key`, `.p12`, `.pfx`,
  `.jks`, `.keystore`, `.kdbx`, `.ppk` y `.gpg`. No existe una opción para
  incluir estos archivos; ni siquiera `--include` los fuerza. Se informan como
  `secreto (nombre de archivo sensible)` o `secreto (directorio sensible)`.
- **Secretos dentro de texto:** se sustituyen por `***` patrones como `sk-...`,
  `AKIA...`, `Bearer ...`, asignaciones de `api_key`, `secret`, `token`,
  `password`/`passwd` y bloques completos de clave privada PEM. El archivo
  aparece como `(secretos enmascarados)` y su ruta se lista en la sección
  `Secretos enmascarados`; el valor original no se muestra.
- **`.gitignore` de la raíz:** solo se interpreta un subconjunto seguro
  (comentarios, patrones con `*`/`?`, `/` inicial, `/` final para directorios y
  patrones relativos con `/`). Si contiene `!`, `**`, clases `[...]`, escapes
  `\`, más de 64 KiB, codificación no UTF-8, NUL o es un symlink/directorio, se
  marca `no interpretado (...)` y no se simula. Los `.gitignore` anidados no se
  leen; usa `--exclude` para casos adicionales.
- **Otros motivos de omisión:** un archivo con bytes nulos o más de 30 % de
  bytes de control en los primeros 8 KiB se omite como `binario`; UTF-8 inválido
  se decodifica sustituyendo por `\ufffd` en lugar de fallar; los symlinks y
  junctions no se siguen y se reportan como `symlink (no seguido)`; los nombres
  reservados de Windows, travesía, controles o rutas demasiado largas se
  omiten con motivo; una entrada ilegible se omite y el resto continúa.

La lista exhaustiva y el comportamiento exacto están en
[`docs/CLI.md`](CLI.md#exclusiones-por-defecto-y-gitignore) y
[`docs/CLI.md`](CLI.md#secretos).

### 4.4. Orden, prioridad y truncado cuando hay límites

El árbol y las listas se ordenan por ruta de forma determinista. Los
**contenidos** se ordenan por prioridad para que, si el presupuesto no alcanza
para todo, primero aparezca lo más útil:

1. `README*` en la raíz.
2. Metadatos principales en la raíz (`pyproject.toml`, `package.json`,
   `Cargo.toml`, `go.mod`, `Makefile`, `Dockerfile`, etc.).
3. Documentación principal (`docs/**` y archivos `.md`/`.rst` de la raíz).
4. Entrypoints (`main`, `app`, `cli`, `__main__`, `index`, `server`, etc.).
5. Resto de archivos.

Cuando se alcanza `--max-files`, los archivos de menor prioridad se marcan como
`límite alcanzado (máximo de archivos: N)`. Cuando el presupuesto de
`--max-bytes` no alcanza para un archivo completo, ese archivo se incluye
**truncado** con la nota `(truncado: X de Y bytes)` y los siguientes se omiten con
`límite alcanzado (presupuesto de bytes: N)`. Un archivo mayor que
`--max-file-bytes` se omite como `demasiado grande (...)` sin leerlo entero.
Los directorios que superan `--max-depth` se reportan como
`límite alcanzado (profundidad máxima: N)`.

Ejemplo real de truncado y límite de bytes (`--max-bytes 100` sobre el proyecto
de ejemplo de la sección 4.5; se recorta la salida):

```bat
pse context --no-date --max-bytes 100 mi-proyecto
echo %ERRORLEVEL%
```

````text
# Contexto del proyecto

- **Proyecto:** `mi-proyecto`
- **Archivos incluidos:** 2
- **Archivos omitidos:** 4
- **Archivos truncados:** 1
- **Límites:** max-files=100, max-bytes=100, max-file-bytes=200000, max-depth=6
...
## Árbol de directorios

```text
mi-proyecto/
├── pyproject.toml
└── README.md
```

## Archivos omitidos

- `.env` — secreto (nombre de archivo sensible)
- `config.py` — límite alcanzado (presupuesto de bytes: 100)
- `docs/guia.md` — límite alcanzado (presupuesto de bytes: 100)
- `src/main.py` — límite alcanzado (presupuesto de bytes: 100)
...
### `pyproject.toml` (truncado: 32 de 53 bytes)

```toml
[project]
name = "proyecto-ejemp
```
0
````

### 4.5. Ejemplo completo sobre un proyecto pequeño

Supongamos esta estructura de proyecto de ejemplo en `C:\ruta\a\mi-proyecto`:

```text
mi-proyecto/
├── .env
├── config.py
├── docs/guia.md
├── pyproject.toml
├── README.md
└── src/main.py
```

El `.env` contiene valores ficticios que no deben aparecer en la salida;
`config.py` contiene una clave ficticia que debe quedar enmascarada. Desde
`C:\ruta\a` ejecuta:

```bat
pse context --no-date mi-proyecto
echo %ERRORLEVEL%
```

Salida completa real:

````text
# Contexto del proyecto

- **Proyecto:** `mi-proyecto`
- **Archivos incluidos:** 5
- **Archivos omitidos:** 1
- **Directorios omitidos:** 0
- **Archivos truncados:** 0
- **Archivos con secretos enmascarados:** 1
- **Límites:** max-files=100, max-bytes=2000000, max-file-bytes=200000, max-depth=6
- **Incluir:** (ninguno)
- **Excluir:** (ninguno)
- **.gitignore:** no presente
- **Árbol:** incluido
- **Contenidos:** incluidos

## Árbol de directorios

```text
mi-proyecto/
├── docs/
│   └── guia.md
├── src/
│   └── main.py
├── config.py
├── pyproject.toml
└── README.md
```

## Archivos omitidos

- `.env` — secreto (nombre de archivo sensible)

## Secretos enmascarados

- `config.py`

## Contenidos

### `README.md`

```markdown
# Proyecto de ejemplo

Aplicación pequeña para probar pse context.
```

### `pyproject.toml`

```toml
[project]
name = "proyecto-ejemplo"
version = "0.1.0"
```

### `docs/guia.md`

```markdown
# Guía rápida

Ejecuta el programa con python src/main.py.
```

### `src/main.py`

```python
def main() -> str:
    return "hola"
```

### `config.py` (secretos enmascarados)

```python
***
***
```
0
````

Observa que `.env` no se ha incluido (aparece solo en omitidos con motivo
`secreto`), `config.py` aparece enlazado en `Secretos enmascarados` y su
contenido sensible se ha sustituido por `***`. Los valores ficticios del `.env`
y de `config.py` no aparecen en la salida.

### 4.6. Casos de uso concretos

#### Ver solo el árbol

Útil para inspeccionar la estructura sin volcar contenidos:

```bat
pse context --no-date --tree-only mi-proyecto
echo %ERRORLEVEL%
```

Salida real recortada (cabecera y árbol; también muestra omitidos y secretos
enmascarados):

````text
# Contexto del proyecto

- **Proyecto:** `mi-proyecto`
- **Archivos incluidos:** 5
- **Archivos omitidos:** 1
- **Contenidos:** omitidos (--tree-only)
...
## Árbol de directorios

```text
mi-proyecto/
├── docs/
│   └── guia.md
├── src/
│   └── main.py
├── config.py
├── pyproject.toml
└── README.md
```

- `.env` — secreto (nombre de archivo sensible)
...
0
````

Si quieres árbol pero también contenidos, usa `--no-tree` para omitir el árbol.
Por ejemplo, para ver solo el README:

```bat
pse context --no-date --no-tree --include "README.md" mi-proyecto
echo %ERRORLEVEL%
```

#### Guardar en un archivo

```bat
pse context --no-date -o C:\ruta\a\contexto.md C:\ruta\a\mi-proyecto
echo %ERRORLEVEL%
```

Si el archivo no existía, el comando no imprime nada por `stdout` y termina con
código `0`. El archivo se escribe en UTF-8 con saltos de línea LF. Para
comprobar las primeras líneas:

```powershell
Get-Content -TotalCount 12 -Encoding utf8 C:\ruta\a\contexto.md
```

```text
# Contexto del proyecto

- **Proyecto:** `mi-proyecto`
- **Archivos incluidos:** 5
- **Archivos omitidos:** 1
...
```

Si `C:\ruta\a\contexto.md` ya existe, PSE no lo sobrescribe y devuelve el error
`El archivo de salida ya existe. Usa --force para sobrescribirlo.` con código
`6`. Para sobrescribir de forma explícita:

```bat
pse context --no-date --output C:\ruta\a\contexto.md --force C:\ruta\a\mi-proyecto
echo %ERRORLEVEL%
```

`-o` y `--output` son equivalentes.

#### Limitar tamaño, número de archivos o profundidad

```bat
pse context --no-date --max-files 4 --max-bytes 100000 --max-file-bytes 50000 --max-depth 2 mi-proyecto
echo %ERRORLEVEL%
```

En una ejecución real sobre el proyecto de ejemplo con `--max-files 4` se
omitió `config.py` con `límite alcanzado (máximo de archivos: 4)`; consulta en
la cabecera `Límites:` los valores aplicados y revisa siempre la sección de
omitidos para saber qué quedó fuera. Si necesitas que un archivo grande aparezca
completo, aumenta `--max-file-bytes` o `--max-bytes`; si supera
`--max-file-bytes`, se omite como `demasiado grande` en lugar de truncarse.

#### Incluir o excluir carpetas y archivos

Los filtros `--include` y `--exclude` se pueden repetir. Por ejemplo, para
incluir solo archivos Python y excluir los tests:

```bat
pse context --no-date --include "*.py" --exclude "tests/*" mi-proyecto
echo %ERRORLEVEL%
```

Salida real recortada:

````text
# Contexto del proyecto

- **Proyecto:** `mi-proyecto`
- **Archivos incluidos:** 2
- **Archivos omitidos:** 4
- **Límites:** max-files=100, max-bytes=2000000, max-file-bytes=200000, max-depth=6
- **Incluir:** `*.py`
- **Excluir:** `tests/*`
...
## Árbol de directorios

```text
mi-proyecto/
├── src/
│   └── main.py
└── config.py
```

## Archivos omitidos

- `.env` — secreto (nombre de archivo sensible)
- `docs/guia.md` — excluido (no coincide con --include)
- `pyproject.toml` — excluido (no coincide con --include)
- `README.md` — excluido (no coincide con --include)
...
0
````

Los patrones se evalúan sobre la ruta relativa y el nombre; `tests/*` excluye
los archivos bajo `tests/` y `*.py` incluye los `.py` del proyecto. Recuerda que
los filtros nunca pueden incluir archivos secretos excluidos por nombre.

#### Salida reproducible con `--no-date`

Sin `--no-date`, la cabecera incluye una línea con la fecha UTC actual, por
ejemplo `- **Fecha:** 2026-12-16T12:00:00Z`. Con `--no-date` esa línea desaparece
y, si el proyecto no cambia, dos ejecuciones producen exactamente el mismo
Markdown:

```bat
pse context --no-date -o contexto-a.md mi-proyecto
pse context --no-date -o contexto-b.md mi-proyecto
fc /b contexto-a.md contexto-b.md
```

Comparar ambos archivos con `fc /b` no muestra diferencias; es útil para tests,
revisiones y para comprobar que un cambio en el proyecto realmente modifica el
contexto.

#### Usar el archivo generado como contexto de una conversación

1. Genera el archivo fuera del proyecto o en una carpeta ignorada, por ejemplo
   `C:\ruta\a\contexto.md`:
   ```bat
   pse context --no-date -o C:\ruta\a\contexto.md C:\ruta\a\mi-proyecto
   ```
2. Abre `contexto.md` y revisa la cabecera, la sección `Archivos omitidos` y la
   sección `Secretos enmascarados` para saber qué se incluyó, qué se omitió y
   qué se enmascaró.
3. Adjunta el archivo o pega su contenido en la conversación con una petición
   concreta; por ejemplo: «Adjunto `contexto.md` de mi proyecto generado con
   `pse context`; está en Markdown y los secretos conocidos están enmascarados.
   Ayúdame a revisar la estructura y proponer mejoras sin inventar archivos que
   no aparezcan en el contexto.»
4. Si modificas el proyecto, regenera el contexto con `--force`:
   ```bat
   pse context --no-date --force -o C:\ruta\a\contexto.md C:\ruta\a\mi-proyecto
   ```
5. No publiques el archivo generado si contiene datos internos: PSE enmascara
   secretos conocidos y excluye archivos sensibles, pero el resto del contenido
   del proyecto sigue siendo información tuya. Guarda `contexto.md` con permisos
   restrictivos y no lo añadas al repositorio salvo que hayas revisado su
   contenido. PSE no sube ni envía nada a ningún servicio al generar el contexto:
   la forma de compartirlo la decides tú.

### 4.7. Códigos de salida de `pse context`

| Código | Significado |
|---|---|
| `0` | Contexto generado correctamente (o `--help`/`--version`). |
| `2` | Argumentos inválidos u opciones incompatibles (por ejemplo `--max-files 0`). |
| `3` | La ruta indicada no existe. |
| `4` | La ruta indicada existe pero no es un directorio. |
| `5` | Permisos insuficientes para leer el proyecto o escribir la salida. |
| `6` | El archivo de `--output` ya existe y no se pasó `--force`. |
| `7` | Otro error de E/S al escribir la salida (por ejemplo, directorio padre inexistente). |

Los errores se muestran en `stderr` con un mensaje claro y sin traza de Python.
Los códigos detallados del resto de comandos están en
[`docs/CLI.md`](CLI.md#códigos-de-salida-de-doctor-backup-y-restore).

## 5. Configuración

### 5.1. Variables `PSE_*`

PSE se configura con variables de entorno `PSE_*`, un archivo `.env` local o
`pse.toml`. La lista completa está en [`docs/CONFIGURATION.md`](CONFIGURATION.md).
Variables prácticas:

| Variable | Valor por defecto | Uso |
|---|---|---|
| `PSE_DATA_DIR` | directorio de usuario | Raíz de datos locales (SQLite, artefactos, logs y backups). En Windows, el valor por defecto es `%LOCALAPPDATA%\Operia\pse`. |
| `PSE_AI_PROVIDER` | `fake` | `fake` (offline, determinista), `reflection` u `openai_compatible` (cualquier servicio compatible con OpenAI Chat Completions). |
| `PSE_AI_BASE_URL` | `https://api.reflection.ai/openai/v1` | URL base validada del proveedor (obligatoria con `openai_compatible`). |
| `PSE_AI_API_KEY` | vacío | Credencial del proveedor; nunca se muestra ni se registra. Se prefiere `pse provider set` sobre `.env`/`setx`. |
| `PSE_AI_MODEL` | `Beam-1.0-501B-A23B` | Modelo solicitado cuando se usa un proveedor real (obligatorio con `openai_compatible`). |
| `PSE_LOG_LEVEL` | `INFO` | Nivel de log (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). Un valor inválido impide arrancar con error de configuración. |
| `PSE_BACKUP_BEFORE_MIGRATION` | `true` | Crea una copia antes de migrar una base existente. |
| `PSE_BACKUP_KEEP` | `5` | Número de backups conservados por rotación (1–100). |
| `PSE_CONFIG_FILE` | `./pse.toml` si existe | Ruta de un TOML de configuración específico. |

### 5.2. `set` frente a `setx` en CMD y equivalentes en PowerShell

En **CMD**, `set` cambia la variable solo en la ventana actual; `setx` la guarda
para terminales nuevas pero **no** modifica la ventana actual:

```bat
set PSE_DATA_DIR=C:\ruta\a\datos
setx PSE_DATA_DIR "C:\ruta\a\datos"
```

En **PowerShell**:

```powershell
# Solo para esta ventana de PowerShell
$env:PSE_DATA_DIR = 'C:\ruta\a\datos'

# Persistente para el usuario; afecta a terminales nuevas
[Environment]::SetEnvironmentVariable('PSE_DATA_DIR', 'C:\ruta\a\datos', 'User')
```

Después de un cambio persistente (`setx` o `SetEnvironmentVariable`), cierra y
abre una terminal nueva. Evita guardar secretos como `PSE_AI_API_KEY` con `setx`
o en `pse.toml` versionado; para secretos usa variables de la sesión, un `.env`
local no versionado o, preferiblemente, el almacén seguro con `pse provider set`
(la clave sigue sin escribirse en archivos).

### 5.3. Precedencia verificada

El orden de precedencia, de mayor a menor, es:

1. Opción/cli explícita (`--data-dir` para los comandos que la aceptan).
2. Variable de entorno del proceso (`PSE_*`).
3. Archivo `.env` del directorio actual.
4. Archivo TOML (`PSE_CONFIG_FILE` o `./pse.toml` si existe).
5. Perfil no secreto del proveedor (`<data_dir>/provider.json`, escrito por `pse provider set`; nunca contiene la clave).
6. Valores por defecto.

Se comprobó ejecutando `pse doctor` en directorios temporales con `.env`,
`pse.toml` y variable de proceso definidos a la vez: con `PSE_DATA_DIR` en el
proceso se usó `datos_proceso`; sin esa variable pero con `.env` se usó
`datos_env`; con solo `pse.toml` se usó `datos_toml`; con `--data-dir` se usó
`datos_cli`; y en un directorio vacío se usó el valor por defecto
`%LOCALAPPDATA%\Operia\pse`. `pse context` no carga la configuración de
proveedor/datos (solo `PSE_LANGUAGE` y el idioma persistido para la salida); no lee ninguna de estas
configuraciones.

### 5.4. Probar con el proveedor `fake` sin red

El proveedor por defecto es `fake`: no necesita clave, no hace peticiones de red
y produce resultados deterministas. Puedes fijarlo explícitamente en una
terminal y verificar que el diagnóstico lo reconoce:

```bat
set PSE_AI_PROVIDER=fake
pse --data-dir C:\ruta\a\datos doctor --verify-provider
echo %ERRORLEVEL%
```

La línea real de verificación es:

```text
Verificación del proveedor: [INFO] proveedor fake: no hay servicio remoto que verificar
0
```

Para usar Reflection Beam o un proveedor `openai_compatible` en un entorno real
hay que configurar el proveedor, la URL base y el modelo (por ejemplo con
`pse provider set`) y una credencial: `PSE_AI_API_KEY` en el entorno o la clave
guardada en el almacén seguro. La verificación en vivo no se ejecuta
automáticamente y el archivo de configuración no debe contener la clave en
claro. El detalle está en [`docs/PROVIDERS.md`](PROVIDERS.md),
[`docs/REFLECTION_BEAM.md`](REFLECTION_BEAM.md) y
[`docs/CONFIGURATION.md`](CONFIGURATION.md).

## 6. Datos y copias de seguridad

### 6.1. Estructura del directorio de datos

Por defecto, en Windows PSE usa `%LOCALAPPDATA%\Operia\pse` como directorio de
datos. Puedes cambiarlo con `PSE_DATA_DIR` o con `--data-dir` (en los comandos
que lo aceptan; `pse context` no usa este directorio). El contenido típico tras
el primer arranque y un backup es:

```text
<directorio-de-datos>\
├── pse.sqlite3
├── pse.sqlite3-wal        (puede aparecer mientras la base está abierta)
├── artifacts\
│   └── .pse\
│       ├── history\
│       ├── orphans\
│       ├── pending\
│       └── tmp\
├── logs\
│   └── pse.log
└── backups\
    ├── pse-<fecha>-manual.zip
    ├── pse-<fecha>-manual.sqlite3
    └── pse-<fecha>-pre-restore.zip
```

- Los **artefactos** son archivos normales y editables en `artifacts\`; dentro
  de `.pse\` están los snapshots internos inmutables y los journals que PSE
  reconcilia al arrancar. No edites `.pse\` a mano.
- Los **logs** se rotan en `logs\pse.log` (1 MB × 5 copias). La consola de logs
  es opt-in (`PSE_LOG_CONSOLE`).
- Los **backups** se guardan en `backups\` y se rotan según `PSE_BACKUP_KEEP`
  (5 por defecto).

### 6.2. Backups completos y parciales

- `pse backup` crea un **ZIP completo** con la instantánea online de SQLite, los
  archivos actuales y snapshots de artefactos, y un manifiesto con versión de
  formato, fecha, tamaños, SHA-256 y hashes registrados. Verifica el ZIP antes de
  publicarlo y aplica la rotación. El comando devuelve el nombre del archivo
  creado y código `0`.
- `pse backup --db-only` crea un respaldo **parcial** `.sqlite3` solo de la base
  de datos; el mensaje empieza por `Copia PARCIAL` y recuerda que no incluye
  artefactos. Úsalo solo cuando sepas que no necesitas los artefactos.

### 6.3. Restauración

1. Detén la TUI y cualquier proceso que esté usando el directorio de datos.
2. Ejecuta `pse --data-dir <directorio> restore <ruta-al-respaldo> --yes` (o sin
   `--yes` y escribe `RESTAURAR` cuando te lo pida). PSE valida formato,
   manifiesto, rutas, límites, hashes, integridad SQLite y coherencia entre base
   y artefactos antes de tocar nada.
3. Si el respaldo es un ZIP completo, se restauran base y artefactos; se
   conserva una copia previa `pre-restore` completa. Si es antiguo `.sqlite3` o
   `--db-only`, solo se restaura la base y aparecen avisos de que los artefactos
   no se restauran; después conviene ejecutar `pse doctor`.
4. Si el esquema restaurado es anterior, se migra con su propia copia previa y
   se reconcilia el almacén. Arranca después con `pse doctor` y luego `pse`.

Salida real de una restauración de un respaldo parcial (los avisos van por
`stderr` y también se ven en la consola):

```text
AVISO: El respaldo solo contiene la base de datos: los artefactos actuales no se han restaurado. Ejecuta pse doctor para comprobar la integridad frente a archivos.
Datos restaurados: C:\ruta\a\datos\pse.sqlite3
Respaldo antiguo solo base de datos: los artefactos no se han restaurado.
Copia de seguridad previa conservada: C:\ruta\a\datos\backups\pse-20261216T165905923518Z-pre-restore.zip
0
```

### 6.4. Privacidad de los respaldos

> **Importante:** los respaldos completos contienen la base y el contenido
> íntegro de los artefactos, incluidos posibles secretos de skills importadas, y
> **no están cifrados**. Guárdalos con permisos restrictivos (PSE aplica
> 0700/0600 en sistemas POSIX; en Windows hereda las ACL del perfil de usuario) y
> fuera de ubicaciones compartidas. No los subas a servicios públicos sin
> revisarlos y protege el directorio de datos como protegerías tus credenciales.

## 7. Solución de problemas

Los mensajes siguientes se reprodujeron con el binario instalado y se muestran
tal como aparecen en la consola. En CMD, el código se obtiene con
`echo %ERRORLEVEL%` en la línea siguiente al comando.

| Síntoma | Causa y comprobación |
|---|---|
| `'pse' no se reconoce como un comando interno o externo, programa o archivo por lotes ejecutable` | La herramienta no está instalada o su directorio de binarios no está en el `PATH`. Ejecuta `uv tool list`, `uv tool update-shell`, abre una terminal nueva y comprueba con `where pse` (CMD) o `where.exe pse` (PowerShell). Si usas `python -m pse`, ese Python debe tener PSE instalado; el `uv tool install` aislado no lo instala en el Python global. |
| `pse context` con ruta inexistente | Salida: `Error: La ruta indicada no existe.` Código `3`. Revisa la ruta y las comillas si contiene espacios. |
| `pse context` con un archivo en lugar de un directorio | Salida: `Error: La ruta indicada no es un directorio.` Código `4`. Pasa la carpeta del proyecto, no un archivo suelto. |
| `pse context -o contexto.md` cuando el archivo ya existe | Salida: `Error: El archivo de salida ya existe. Usa --force para sobrescribirlo.` Código `6`. Elige otro nombre o añade `--force`. |
| `pse context -o carpeta-inexistente\contexto.md` | Salida: `Error: No se pudo escribir el archivo de salida.` Código `7`. Crea el directorio padre o elige una ruta existente. |
| `pse context --max-files 0 proyecto` | Error de argumentos: `pse context: error: argument --max-files: debe ser un entero positivo` (y el uso de `pse context`). Código `2`. Los límites numéricos deben ser enteros positivos. |
| `pse backup` sin una base inicializada | Salida: `No se pudo crear la copia de seguridad: No se pudo acceder a los datos locales de PSE.` Código `1`. Comprueba el `--data-dir` o abre la TUI una vez para crear la base. |
| `PSE_LOG_LEVEL=INVALIDO pse doctor` | Salida: `Error de configuración: Invalid PSE configuration: : Value error, log_level must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL`. Código `2`. Usa uno de los niveles válidos. |
| `pse doctor --repair` sin escribir `REPARAR` | Salida: `Reparación cancelada.` (por `stderr`) y código `2`. Vuelve a ejecutarlo y escribe `REPARAR` exactamente cuando lo pida. |
| Acentos o árbol ilegibles en una consola antigua | Usa `chcp 65001` en CMD, ajusta `[Console]::OutputEncoding` en PowerShell o guarda con `pse context --output archivo.md` y abre el archivo como UTF-8. En PowerShell: `[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()`. |
| `.gitignore` aparece como `no interpretado` | Contiene sintaxis fuera del subconjunto seguro (negaciones, `**`, clases o escapes) o no es un archivo UTF-8 válido. Usa `--exclude` o simplifica el `.gitignore`; el detalle está en `docs/CLI.md`. |
| `.env.example` no aparece en el contexto | Se excluye por la regla de secretos `.env*` y no existe opción para incluirlo. Mantén las plantillas con otro nombre si necesitas documentarlas. |
| Faltan archivos por límite o tamaño | Revisa la sección `Archivos omitidos` y ajusta `--max-files`, `--max-bytes`, `--max-file-bytes` o `--max-depth`. Los archivos mayores que `--max-file-bytes` se omiten como `demasiado grande`. |
| El proveedor o la configuración fallan | `pse context` no usa proveedor ni carga configuración `PSE_*` (solo selección de idioma): si falla, el problema no es la configuración de IA. Para la TUI usa `pse doctor`, `pse provider show` y revisa [`docs/PROVIDERS.md`](PROVIDERS.md). |
| `pse provider set` no guarda la clave | El backend del sistema no está disponible o es inseguro (`keyrings.alt`, nulo o sin sesión gráfica). Revisa el mensaje; usa `PSE_AI_API_KEY` en el entorno como alternativa sin guardar la clave en archivos. |
| `pse provider show` no muestra la clave | Es deliberado: solo muestra el origen y el backend. La clave nunca se imprime. |
| La TUI no arranca o la base falla | Ejecuta `pse doctor`; revisa `logs\pse.log` y restaura un respaldo con `pse restore` si la integridad falla. |

## 8. Límites conocidos

- **`pse context` no es un sustituto de un asistente de IA:** solo lee y
  empaqueta texto del proyecto; no resume, no llama a proveedores, no accede a
  la red y no carga `.env`, `pse.toml` ni configuración de proveedor (solo
  `PSE_LANGUAGE`/idioma persistido para la salida).
- **`.gitignore`:** solo se interpreta el subconjunto seguro del `.gitignore` de
  la raíz descrito en la sección 4.3; no soporta negaciones `!`, `**`, clases,
  escapes ni `.gitignore` anidados. Si el archivo no cumple el subconjunto, se
  marca `no interpretado` y no se simula su contenido. Usa `--exclude`.
- **Enlaces y rutas:** no sigue symlinks ni junctions (incluso dentro de la
  raíz); los omite como `symlink (no seguido)`. Rechaza nombres reservados de
  Windows, travesía, controles y rutas demasiado largas, y se detiene ante
  bucles. Una entrada ilegible se omite y se informa, sin abortar el resto.
- **Contenido y tamaño:** no incluye secretos por nombre ni existe opción para
  forzarlos; los secretos detectados en texto se enmascaran con `***`. Los
  binarios (NUL o más de 30 % de controles en la muestra de 8 KiB) se omiten; los
  archivos mayores que `--max-file-bytes` se omiten sin cargarlos completos. Al
  agotar `--max-bytes`, el archivo que no cabe se trunca y se marca; el resto se
  omite por límite. UTF-8 inválido se decodifica con sustitución `\ufffd`. No
  hay salida JSON/XML ni compresión de salida.
- **Formato y plataforma:** `stdout` se reconfigura a UTF-8 cuando es posible y
  `--output` escribe UTF-8 con LF; una consola antigua puede necesitar
  `chcp 65001` o guardar a archivo. En Windows el comportamiento de permisos
  hereda las ACL del perfil; no se ejecuta código del proyecto leído.
- **Instalación y distribución:** PSE se instala desde el repositorio con
  `uv tool install`, o desde un wheel/sdist construido localmente. `uv tool
  update-shell` afecta al `PATH` de las terminales nuevas; si no quieres
  modificar tu configuración persistente, añade el directorio de `uv tool dir
  --bin` solo a la sesión o ejecuta `pse.exe` con su ruta completa. `python -m
  pse` depende del Python activo y no es una alternativa si ese intérprete no
  tiene PSE instalado.
- **TUI:** es interactiva y está pensada para una terminal con color y tamaño
  cómodo (se recomienda 100×30); los atajos específicos están en la pantalla y
  en [`docs/USER_GUIDE.md`](USER_GUIDE.md).
- **Respaldos:** los ZIP completos no están cifrados y pueden contener secretos
  de artefactos importados; protégelos con permisos restrictivos. El cifrado de
  respaldos y otras funciones de fases futuras no están implementados en esta
  versión.
- **Proveedor genérico:** `openai_compatible` solo usa Chat Completions sin
  streaming y `GET /models` opcional para verificación; no implementa Responses,
  streaming SSE, tool calling ni extensiones. Con `http` en loopback/red privada
  se avisa explícitamente; TLS se verifica siempre y no se siguen redirecciones.
  En sistemas sin almacén seguro utilizable la clave debe ir en
  `PSE_AI_API_KEY`; nunca se guarda en claro.
- **Versión:** esta guía corresponde a PSE **0.12.0** (no se ha creado un tag
  de versión para esta entrega); no es una guía de publicación en PyPI.

## Documentación relacionada

- [`docs/CLI.md`](CLI.md): referencia técnica completa, ayuda literal de todos
  los comandos, listas exhaustivas de exclusiones y códigos de salida.
- [`docs/PROVIDERS.md`](PROVIDERS.md): proveedores, `openai_compatible`,
  validación de URL, comandos `pse provider`, almacén de credenciales y
  verificación.
- [`docs/USER_GUIDE.md`](USER_GUIDE.md): recorrido por los flujos de la TUI y
  atajos por pantalla.
- [`docs/CONFIGURATION.md`](CONFIGURATION.md): todas las variables `PSE_*`,
  `.env`, `pse.toml` y precedencia.
- [`docs/REFLECTION_BEAM.md`](REFLECTION_BEAM.md): proveedor Reflection Beam y
  verificación.
- [`docs/RELEASE.md`](RELEASE.md): construcción, verificación y lanzamiento.
- [`docs/CHANGELOG.md`](CHANGELOG.md): cambios por versión.
- [`docs/QUALITY_GATES.md`](QUALITY_GATES.md): puertas de calidad y validación.


## Selección de idioma

PSE usa inglés por defecto y ofrece interfaz y salida completas en español.
El idioma activo puede elegirse de cualquiera de estas formas (mayor precedencia primero):

```powershell
pse --language es
$env:PSE_LANGUAGE = "es"
pse --data-dir C:\ruta\datos language set es
pse --data-dir C:\ruta\datos language show
pse language show
pse language set es
```

`pse language set {en,es}` guarda la elección en el perfil no secreto del proveedor
(`<data_dir>/provider.json`) y conserva el resto de ajustes del proveedor. Los
valores inválidos terminan con código 2 sin cambiar el estado persistido.
`pse context` es determinista en ambos idiomas y respeta `--language`,
`PSE_LANGUAGE` o el idioma persistido; las especificaciones, prompts, skills y
conocimiento ya guardados no se reescriben al cambiar el idioma.
