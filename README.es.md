# Prompt & Skill Engineer (PSE)

[English](README.md) | **Español**

PSE es un **orquestador local-first de prompts para la terminal** (TUI). Convierte
ideas incompletas en prompts, skills y suites versionadas, y conserva conocimiento
persistente por proyecto cerca del trabajo. El estado vive en SQLite y los
artefactos son archivos normales y editables. No es un servicio web, no requiere un
agente externo y no necesita red para arrancar.

- Versión **0.11.0**, esquema SQLite **8**, Python **3.11–3.14**.
- Inglés por defecto con soporte completo de español (`--language en|es`,
  `PSE_LANGUAGE`, `pse language show|set`).
- Proveedores: `fake` (offline, por defecto), `reflection` y `openai_compatible`
  (cualquier servidor compatible con OpenAI Chat Completions), con la clave en el
  entorno o en el almacén seguro del sistema (`keyring`).
- Siete secciones de menú funcionales, sin módulos pendientes.
- El contenido importado o almacenado se trata siempre como **datos**: nunca se
  ejecuta.
- El conocimiento solo llega a un proveedor mediante un **paquete de contexto
  previsualizado y aprobado**.
- Exporta skills al formato de directorios usado por OpenCode; es una función de
  exportación existente y no implica afiliación ni respaldo.

## Instalación

### Desde el repositorio (recomendada para desarrollo)

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe
```

### Desde un wheel o sdist construido

```powershell
uv build
uv venv .venv-pse --python 3.12
uv pip install --python .venv-pse\Scripts\python.exe dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
.\.venv-pse\Scripts\pse.exe --version
```

También puede instalarse como herramienta aislada:

```powershell
uv tool install dist\prompt_skill_engineer-0.11.0-py3-none-any.whl
pse --version
pse doctor
pse context --help
```

El sdist se instala igual (`uv pip install dist\prompt_skill_engineer-0.11.0.tar.gz`)
y compila el wheel desde el código fuente. La referencia completa de instalación
global, actualización, desinstalación, variables de entorno y opciones está en
[`docs/es/CLI.md`](docs/es/CLI.md).

## Licencia

PSE se distribuye bajo la licencia **MIT** (véase [`LICENSE`](LICENSE)):
Copyright (c) 2026 **Antonio Juan González-Conde Abril**. El paquete declara
`License-Expression: MIT` y `License-File: LICENSE`; la licencia viaja dentro del
wheel (`.dist-info/licenses/LICENSE`) y del sdist. Las dependencias de runtime y
desarrollo son compatibles con MIT; el detalle está en
[`docs/es/DEPENDENCIES.md`](docs/es/DEPENDENCIES.md).

## Primer arranque e idioma

```powershell
pse
# equivalente: python -m pse
```

El arranque crea los directorios de datos, configura el logging, abre SQLite,
aplica migraciones pendientes (con copia de seguridad previa si la base ya tenía
datos) y reconcilia escrituras interrumpidas. Si algo falla, se muestra una pantalla
comprensible y el detalle queda en el log.

Por defecto los datos se guardan en el directorio de usuario de `platformdirs`
(Windows: `%LOCALAPPDATA%\Operia\pse`; Linux: `~/.local/share/pse`; macOS:
`~/Library/Application Support/pse`). Puedes cambiarlo con `PSE_DATA_DIR` o
`--data-dir`:

```powershell
pse --data-dir C:\ruta\datos
pse --data-dir C:\ruta\datos doctor
```

El inglés es el idioma por defecto. El español puede seleccionarse por invocación,
mediante el entorno o de forma persistente en el perfil no secreto del proveedor:

```powershell
pse --language es
pse --data-dir C:\ruta\datos language set es
pse --data-dir C:\ruta\datos language show
```

La precedencia del idioma es la misma que la del resto de ajustes: `--language`
explícito > `PSE_LANGUAGE` > `.env` > `pse.toml` > `<data_dir>/provider.json`
persistido > inglés por defecto. Los valores inválidos producen un error claro sin
cambiar el estado persistido. El contenido ya guardado (especificaciones, prompts,
skills y conocimiento) no se reescribe al cambiar el idioma.

## Configuración mínima

| Variable | Valor por defecto | Uso |
|---|---|---|
| `PSE_DATA_DIR` | directorio de usuario | Datos, artefactos, logs y backups |
| `PSE_LANGUAGE` | `en` | Idioma de interfaz y contenido generado (`en` o `es`) |
| `PSE_AI_PROVIDER` | `fake` | `fake` (offline), `reflection` u `openai_compatible` |
| `PSE_AI_BASE_URL` | `https://api.reflection.ai/openai/v1` | URL base validada del proveedor |
| `PSE_AI_API_KEY` | vacío | Credencial del proveedor; se prefiere el almacén seguro |
| `PSE_AI_MODEL` | `Beam-1.0-501B-A23B` | Modelo solicitado |
| `PSE_LOG_LEVEL` | `INFO` | Nivel de log |
| `PSE_BACKUP_BEFORE_MIGRATION` | `true` | Copia antes de migrar datos existentes |
| `PSE_BACKUP_KEEP` | `5` | Backups conservados (1–100) |

Precedencia: constructor > entorno `PSE_*` > `.env` > `pse.toml` > perfil del
proveedor > valores por defecto. Detalle completo en
[`docs/es/CONFIGURATION.md`](docs/es/CONFIGURATION.md).

Con `fake` todo es determinista y offline: ideal para probar la aplicación. Con
`reflection` u `openai_compatible` cada acción que consulta al modelo exige que el
usuario la inicie. La clave se resuelve en este orden: `PSE_AI_API_KEY`
(entorno/configuración) > almacén de credenciales seguro del sistema
(`pse provider set`) > ninguna; nunca se guarda en archivos ni se muestra. El
conocimiento añade una barrera adicional: paquete previsualizado, aprobación por
hash y registro de envío.

```powershell
pse provider set      # proveedor, URL base, modelo y clave con entrada oculta
pse provider show     # proveedor, host, modelo, origen de la clave y backend
pse provider clear    # borra la clave del almacén (pide confirmación; --yes)
```

La primera vez que se configura un host distinto de Reflection hay que confirmar
explícitamente el destino. Detalle de proveedores, validación de URL, backends
aceptados y resolución de clave en [`docs/es/PROVIDERS.md`](docs/es/PROVIDERS.md).

## Las siete secciones

### 1. Prompt Engineering (Prompt Architect)

Entrevista adaptativa → especificación versionada → prompt generado → linter →
revisión IA → propuestas aceptadas/rechazadas → aplicación atómica → exportación.
Todo hallazgo conserva su origen (determinista o modelo) y toda sección del prompt
se traza a la especificación.

### 2. Skill Creation (Skill Architect)

Entrevista propia de skills → `SKILL.md` + recursos → linter → revisión →
propuestas → versionado → exportación al formato de directorios usado por OpenCode.
Los scripts exportados son inertes: PSE nunca los ejecuta.

### 3. Skill Optimization

Importación segura de una skill existente como **copia versionada** (límites de
archivos, bytes, profundidad y symlinks), análisis determinista + IA, propuestas
con diff, aplicación atómica, comparación con el original y exportación. El
directorio original no se modifica salvo exportación explícita y confirmada.

### 4. Skill Suite Management

Composición de skills con miembros anclados a versiones, dependencias, contratos,
interfaces y convenciones. Validación conjunta, análisis de impacto, change sets
con propuestas aceptadas y aplicación todo-o-nada con rollback compensado. Se
exporta como directorios OpenCode más `pse-suite.json`.

### 5. Project Knowledge

Objetivos, requisitos, restricciones, decisiones, documentación, glosario y
riesgos por proyecto. Entradas Markdown versionadas, búsqueda FTS5 (o alternativa
determinista), vigencia, enlaces y relaciones, importación de documentos,
análisis, propuestas y exportación.

El paquete de contexto es la **única** vía al proveedor: presupuesto de
caracteres/tokens, vista previa completa, aprobación por hash, modo `never_send` y
registro auditable de cada envío. Los secretos se enmascaran en UI, logs, índice,
paquetes y contexto enviado.

### 6. History & Versions

Navegación de solo lectura por artefactos, versiones, contenido verificado y diff
con la versión anterior. La reversión se realiza desde el workspace del flujo
correspondiente y crea una versión nueva; nunca destruye historial.

### 7. Settings

Resumen de configuración con la clave de API enmascarada, rutas de datos, nivel de
log, idioma activo, proveedor y esquema SQLite.

## Atajos principales

| Tecla | Acción |
|---|---|
| `↑` / `↓` | Navegar por menús y listas |
| `Enter` | Abrir la selección |
| `N` / `P` | Página siguiente / anterior |
| `Esc` | Volver |
| `Q` | Salir |

Los atajos específicos de cada workspace aparecen en la barra inferior de la
pantalla y se detallan en [`docs/es/USER_GUIDE.md`](docs/es/USER_GUIDE.md).

## Datos, logs y backups

```text
<data_dir>/
├── pse.sqlite3          # metadatos, versiones y conocimiento indexado
├── pse.sqlite3-wal      # WAL de SQLite
├── artifacts/           # archivos canónicos e historial inmutable
├── logs/pse.log         # log rotado (1 MB × 5)
└── backups/             # copias consistentes antes de migrar/restaurar
```

Crear una copia verificada **completa** (base de datos + artefactos + manifiesto
con hashes):

```powershell
pse backup
```

El resultado es un único archivo portable `backups/pse-<fecha>-manual.zip` con
`database/pse.sqlite3`, los archivos referenciados por la base bajo `artifacts/` y
`manifest.json`. Si la base y los artefactos no coinciden en el momento de la copia
(por ejemplo, por una escritura concurrente), el comando reintenta de forma acotada
y falla sin producir un respaldo falso.

Modo parcial explícito (solo base de datos, sin artefactos):

```powershell
pse backup --db-only
```

Restaurar (detén antes cualquier instancia de PSE; se valida todo antes de tocar
nada y se crea una copia de seguridad completa del estado actual):

```powershell
pse restore <ruta>\pse-...zip
```

Los respaldos antiguos `.sqlite3` (solo base de datos) siguen siendo restaurables;
PSE avisa por `stderr` de que los artefactos no se restauran y recomienda ejecutar
`pse doctor` después. Un esquema más nuevo que la aplicación se rechaza sin
modificar nada y un esquema anterior se migra con su copia previa a migrar.
Procedimiento detallado en [`docs/es/RELEASE.md`](docs/es/RELEASE.md).

> **Privacidad de los respaldos:** contienen la base y el contenido completo de los
> artefactos, incluidos posibles secretos embebidos en skills importadas. No están
> cifrados; guárdalos con permisos restrictivos (PSE crea 0700/0600 en POSIX) y
> fuera de ubicaciones compartidas. El cifrado está registrado como pendiente, no
> implementado.

## Diagnóstico y reparación

```powershell
pse doctor                      # solo lectura
pse doctor --verify-provider    # tres peticiones mínimas al proveedor (opt-in)
pse doctor --repair             # pide confirmación antes de reconciliar
```

`doctor` informa versión de aplicación/Python/esquema, rutas, integridad SQLite,
claves foráneas, integridad de artefactos frente a sus hashes, journals pendientes,
FTS5, proveedor configurado y presencia de credenciales **sin mostrar su valor**,
último respaldo (fecha, completo o solo base de datos y posición en la rotación),
restauración interrumpida pendiente y tamaño de datos. No crea directorios ni
modifica la base en su modo por defecto.

## Contexto de proyecto para pegar o guardar (`pse context`)

`pse context` lee un proyecto en **solo lectura** y genera un contexto Markdown
determinista (árbol, archivos omitidos con su motivo, secretos enmascarados y
contenidos de texto) para pegarlo en un chat o guardarlo en un archivo:

```powershell
pse context                              # directorio actual, salida UTF-8 por stdout
pse context "C:\ruta\proyecto"           # ruta relativa o absoluta, con espacios
pse context -o "C:\ruta\contexto.md"     # guardar; no sobrescribe sin --force
pse context --force -o "C:\ruta\contexto.md" --max-files 40 --max-depth 5
pse --language es context --no-date      # informe en español
```

Excluye por defecto `.git`, `node_modules`, `.venv`, cachés, logs y archivos
sensibles (`.env*`, claves privadas, `*.pem`, `*.key`, `id_rsa*`, credenciales); no
existe una opción para incluir secretos y los detectados en texto se enmascaran con
`***`. No sigue symlinks ni junctions, no ejecuta código del proyecto, no usa red ni
proveedor de IA y no carga configuración de proveedor/datos `PSE_*` ni `pse.toml`
(solo `PSE_LANGUAGE` o el idioma persistido para la salida). El detalle de opciones, límites,
`.gitignore`, códigos de salida y ejemplos está en
[`docs/es/CLI.md`](docs/es/CLI.md).

## Privacidad

- El contenido de prompts, skills y conocimiento se trata como datos y nunca se
  ejecuta.
- Con `fake` no hay red.
- La entrevista envía solo idea, especificación, preguntas/contradicciones abiertas
  e historial acotado.
- La generación envía la especificación y la plantilla; la revisión, la
  especificación y el prompt.
- Project Knowledge no envía nada sin paquete aprobado; `never_send` bloquea incluso
  paquetes ya aprobados.
- Los secretos se detectan y enmascaran antes de salir a un proveedor, y nunca se
  escriben en logs ni en el índice. `pse context` excluye archivos sensibles y
  enmascara secretos en el texto sin posibilidad de incluirlos.
- Los artefactos y la base de datos se crean con permisos restrictivos en sistemas
  POSIX (0700/0600); Windows hereda las ACL del perfil de usuario.

## Solución de problemas

| Síntoma | Comprobación |
|---|---|
| La aplicación no arranca | `pse doctor`; revisa `logs/pse.log` |
| Error de base de datos | `pse doctor`; restaura un respaldo con `pse restore <archivo>` si la integridad falla |
| Migración fallida | El backup previo está en `backups/`; `pse restore <archivo>` |
| El proveedor falla | `pse doctor --verify-provider`; revisa clave y modelo |
| Faltan recursos tras instalar | Reinstala desde un wheel verificado; `python scripts/smoke_installation.py --data-dir ...` |
| La TUI se ve mal | Usa una terminal con soporte de color y al menos 100×30 |
| `pse context` devuelve código 3, 4, 5, 6 o 7 | Consulta [`docs/es/CLI.md`](docs/es/CLI.md#códigos-de-salida-de-pse-context); revisa ruta, permisos y `--force` |
| Idioma inesperado | `pse language show`; revisa `--language`, `PSE_LANGUAGE` y el idioma persistido |

## Desarrollo y calidad

```powershell
uv run pytest -q -n auto
uv run pytest --cov=pse --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv lock --check
uv build
```

La suite no usa red ni credenciales. Los tests de TUI usan el pilot headless de
Textual (rango probado `textual>=8.2.8,<9.0`). La matriz local cubre Python
3.11–3.14; la CI ejecuta las mismas puertas de calidad, auditoría de dependencias
(`pip-audit`), build e instalación limpia de wheel y sdist en Python 3.11–3.14.

## Documentación

- [`docs/es/USAGE_GUIDE.md`](docs/es/USAGE_GUIDE.md): guía práctica de uso diario (instalación global, CMD/PowerShell, ejemplos reales y `pse context`).
- [`docs/es/PROVIDERS.md`](docs/es/PROVIDERS.md): proveedores, `openai_compatible`, validación de URL, comandos `pse provider` y almacén de credenciales.
- [`docs/es/CLI.md`](docs/es/CLI.md): referencia técnica de la CLI, opciones, códigos de salida y `pse context`.
- [`docs/es/USER_GUIDE.md`](docs/es/USER_GUIDE.md): recorrido detallado por los flujos.
- [`docs/es/ARCHITECTURE.md`](docs/es/ARCHITECTURE.md): capas, arranque y persistencia.
- [`docs/es/CONFIGURATION.md`](docs/es/CONFIGURATION.md): opciones y secretos.
- [`docs/es/PROJECT_KNOWLEDGE.md`](docs/es/PROJECT_KNOWLEDGE.md): conocimiento y contexto.
- [`docs/es/SKILL_SUITE.md`](docs/es/SKILL_SUITE.md): suites y cambios coordinados.
- [`docs/es/REFLECTION_BEAM.md`](docs/es/REFLECTION_BEAM.md): proveedor y verificación.
- [`docs/es/DECISIONS.md`](docs/es/DECISIONS.md): ADR (documento interno).
- [`docs/es/PENDING.md`](docs/es/PENDING.md): pendientes explícitos (documento interno).
- [`docs/es/QUALITY_GATES.md`](docs/es/QUALITY_GATES.md): puertas de calidad y matriz (documento interno).
- [`docs/es/RELEASE.md`](docs/es/RELEASE.md): proceso de lanzamiento y checklist (documento interno).
- [`docs/es/CHANGELOG.md`](docs/es/CHANGELOG.md): cambios por versión.
- Documentación en inglés: [`README.md`](README.md) y [`docs/`](docs/).

## Principios de seguridad

- Contenido importado = datos inertes; nunca `eval`, `exec`, subprocess ni
  deserialización insegura.
- `pse context` es de solo lectura, sin red ni proveedor, no sigue enlaces y nunca
  escribe en el proyecto salvo `--output`.
- La skill original no se modifica; exportar al origen exige confirmación.
- Los secretos se leen del entorno, del almacén seguro del sistema o de un `.env`
  local ignorado; se enmascaran en UI, logs y errores y no se escriben en SQLite ni
  en archivos de perfil.
- El proveedor genérico valida siempre la URL base, verifica TLS, no sigue
  redirecciones y acota timeout y tamaño de respuesta.
- Los artefactos son archivos legibles; SQLite guarda metadatos y hashes.
- Las rutas se resuelven dentro de `artifacts_dir`, rechazando travesía, absolutas,
  nombres reservados y symlinks que escapan.
- Los cambios del usuario no se sobrescriben sin confirmación.
