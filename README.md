# Prompt & Skill Engineer (PSE)

Aplicación **local de terminal (TUI)** para convertir ideas incompletas en
prompts, skills y suites versionadas, y para conservar conocimiento persistente
por proyecto. El estado vive en SQLite y los artefactos son archivos normales y
editables. No es un servicio web, no requiere un agente externo y no necesita
red para arrancar.

- Versión **0.8.1**, esquema SQLite **8**, Python **3.11–3.14**.
- Siete secciones de menú funcionales, sin módulos pendientes.
- Contenido importado o almacenado tratado siempre como **datos**: nunca se ejecuta.
- El conocimiento solo llega a un proveedor mediante un **paquete de contexto
  previsualizado y aprobado**.
- Repositorio remoto **privado**: <https://github.com/Phosky71/prompt-skill-engineer>.
  Tag anotado **v0.8.1** y primera CI remota en verde (runs `49540576898` en
  `main` y `49541230024` en el tag).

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
uv pip install --python .venv-pse\Scripts\python.exe dist\prompt_skill_engineer-0.8.1-py3-none-any.whl
.\.venv-pse\Scripts\pse.exe --version
```

También puede instalarse como herramienta aislada:

```powershell
uv tool install dist\prompt_skill_engineer-0.8.1-py3-none-any.whl
pse --version
pse doctor
```

El sdist se instala igual (`uv pip install dist\prompt_skill_engineer-0.8.1.tar.gz`)
y compila el wheel desde el código fuente.

## Licencia

PSE se distribuye bajo la licencia **MIT** (véase [`LICENSE`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/LICENSE)):
Copyright (c) 2026 **Antonio Juan González-Conde Abril**. El paquete declara
`License-Expression: MIT` y `License-File: LICENSE`; la licencia viaja dentro
del wheel (`.dist-info/licenses/LICENSE`) y del sdist. Las dependencias de
runtime y desarrollo son compatibles con MIT; el detalle está en
[`docs/DEPENDENCIES.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/DEPENDENCIES.md).

## Primer arranque

```powershell
pse
# equivalente: python -m pse
```

El arranque crea los directorios de datos, configura el logging, abre SQLite,
aplica migraciones pendientes (con copia de seguridad previa si la base ya tenía
datos) y reconcilia escrituras interrumpidas. Si algo falla, se muestra una
pantalla comprensible y el detalle queda en el log.

Por defecto los datos se guardan en el directorio de usuario de `platformdirs`
(Windows: `%LOCALAPPDATA%\Operia\pse`; Linux: `~/.local/share/pse`; macOS:
`~/Library/Application Support/pse`). Puedes cambiarlo con `PSE_DATA_DIR` o
`--data-dir`:

```powershell
pse --data-dir C:\ruta\datos
pse --data-dir C:\ruta\datos doctor
```

## Configuración mínima

| Variable | Valor por defecto | Uso |
|---|---|---|
| `PSE_DATA_DIR` | directorio de usuario | Datos, artefactos, logs y backups |
| `PSE_AI_PROVIDER` | `fake` | `fake` (offline) o `reflection` |
| `PSE_AI_API_KEY` | vacío | Credencial de Reflection; nunca se muestra ni se registra |
| `PSE_AI_MODEL` | `Beam-1.0-501B-A23B` | Modelo solicitado |
| `PSE_LOG_LEVEL` | `INFO` | Nivel de log |
| `PSE_BACKUP_BEFORE_MIGRATION` | `true` | Copia antes de migrar datos existentes |
| `PSE_BACKUP_KEEP` | `5` | Backups conservados (1–100) |

Precedencia: constructor > entorno `PSE_*` > `.env` > `pse.toml` >
valores por defecto. Detalle completo en
[`docs/CONFIGURATION.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/CONFIGURATION.md).

Con `fake` todo es determinista y offline: ideal para probar la aplicación. Con
`reflection` cada acción que consulta al modelo exige que el usuario la inicie.
El conocimiento añade una barrera adicional: paquete previsualizado, aprobación
por hash y registro de envío.

## Las siete secciones

### 1. Prompt Engineering (Prompt Architect)

Entrevista adaptativa → especificación versionada → prompt generado → linter →
revisión IA → propuestas aceptadas/rechazadas → aplicación atómica →
exportación. Todo hallazgo conserva su origen (determinista o modelo) y toda
sección del prompt se traza a la especificación.

### 2. Skill Creation (Skill Architect)

Entrevista propia de skills → `SKILL.md` + recursos → linter → revisión →
propuestas → versionado → exportación OpenCode. Los scripts exportados son
inertes: PSE nunca los ejecuta.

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
caracteres/tokens, vista previa completa, aprobación por hash, modo `never_send`
y registro auditable de cada envío. Los secretos se enmascaran en UI, logs,
índice, paquetes y contexto enviado.

### 6. History & Versions

Navegación de solo lectura por artefactos, versiones, contenido verificado y
diff con la versión anterior. La reversión se realiza desde el workspace del
flujo correspondiente y crea una versión nueva; nunca destruye historial.

### 7. Settings

Resumen de configuración con la clave de API enmascarada, rutas de datos, nivel
de log, proveedor y esquema SQLite.

## Atajos principales

| Tecla | Acción |
|---|---|
| `↑` / `↓` | Navegar por menús y listas |
| `Enter` | Abrir la selección |
| `N` / `P` | Página siguiente / anterior |
| `Esc` | Volver |
| `Q` | Salir |

Los atajos específicos de cada workspace aparecen en la barra inferior de la
pantalla y se detallan en [`docs/USER_GUIDE.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/USER_GUIDE.md).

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
`database/pse.sqlite3`, los archivos referenciados por la base bajo
`artifacts/` y `manifest.json`. Si la base y los artefactos no coinciden en el
momento de la copia (por ejemplo, por una escritura concurrente), el comando
reintenta de forma acotada y falla sin producir un respaldo falso.

Modo parcial explícito (solo base de datos, sin artefactos):

```powershell
pse backup --db-only
```

Restaurar (detén antes cualquier instancia de PSE; se valida todo antes de
tocar nada y se crea una copia de seguridad completa del estado actual):

```powershell
pse restore <ruta>\pse-...zip
```

Los respaldos antiguos `.sqlite3` (solo base de datos) siguen siendo
restaurables; PSE avisa por `stderr` de que los artefactos no se restauran y
recomienda ejecutar `pse doctor` después. Un esquema más nuevo que la
aplicación se rechaza sin modificar nada y un esquema anterior se migra con su
copia previa a migrar. Procedimiento detallado en
[`docs/RELEASE.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/RELEASE.md#6-respaldo-y-restauraci%C3%B3n).

> **Privacidad de los respaldos:** contienen la base y el contenido completo de
> los artefactos, incluidos posibles secretos embebidos en skills importadas.
> No están cifrados; guárdalos con permisos restrictivos (PSE crea 0700/0600 en
> POSIX) y fuera de ubicaciones compartidas. El cifrado está registrado como
> pendiente, no implementado.

## Diagnóstico y reparación

```powershell
pse doctor                      # solo lectura
pse doctor --verify-provider    # tres peticiones mínimas al proveedor (opt-in)
pse doctor --repair             # pide confirmación antes de reconciliar
```

`doctor` informa versión de aplicación/Python/esquema, rutas, integridad SQLite,
claves foráneas, integridad de artefactos frente a sus hashes, journals
pendientes, FTS5, proveedor configurado y presencia de credenciales **sin
mostrar su valor**, último respaldo (fecha, completo o solo base de datos y
posición en la rotación), restauración interrumpida pendiente y tamaño de datos.
No crea directorios ni modifica la base en su modo por defecto.

## Privacidad

- El contenido de prompts, skills y conocimiento se trata como datos y nunca se
  ejecuta.
- Con `fake` no hay red.
- La entrevista envía solo idea, especificación, preguntas/contradicciones
  abiertas e historial acotado.
- La generación envía la especificación y la plantilla; la revisión, la
  especificación y el prompt.
- Project Knowledge no envía nada sin paquete aprobado; `never_send` bloquea
  incluso paquetes ya aprobados.
- Los secretos se detectan y enmascaran antes de salir a un proveedor, y nunca
  se escriben en logs ni en el índice.
- Los artefactos y la base de datos se crean con permisos restrictivos en
  sistemas POSIX (0700/0600); Windows hereda las ACL del perfil de usuario.

## Solución de problemas

| Síntoma | Comprobación |
|---|---|
| La aplicación no arranca | `pse doctor`; revisa `logs/pse.log` |
| Error de base de datos | `pse doctor`; restaura un respaldo con `pse restore <archivo>` si la integridad falla |
| Migración fallida | El backup previo está en `backups/`; `pse restore <archivo>` |
| El proveedor falla | `pse doctor --verify-provider`; revisa clave y modelo |
| Faltan recursos tras instalar | Reinstala desde un wheel verificado; `python scripts/smoke_installation.py --data-dir ...` |
| La TUI se ve mal | Usa una terminal con soporte de color y al menos 100×30 |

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
Textual (rango probado `textual>=8.2.8,<9.0`). La matriz local cubre 3.11-3.14;
la CI de GitHub Actions añade Linux, Windows y macOS con runners explícitos,
acciones fijadas por SHA, build, auditoría de dependencias (`pip-audit`) e
instalación limpia de wheel y sdist. La primera ejecución remota quedó en verde
en `main` (run `49540576898`) y en el tag `v0.8.1` (run `49541230024`). El
repositorio remoto es privado; la publicación en PyPI/GitHub Releases y el
cambio a visibilidad pública siguen pendientes de autorización expresa.

## Documentación

- [`docs/USER_GUIDE.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/USER_GUIDE.md): recorrido detallado por los flujos.
- [`docs/RELEASE.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/RELEASE.md): proceso de lanzamiento y checklist.
- [`docs/ARCHITECTURE.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/ARCHITECTURE.md): capas, arranque y persistencia.
- [`docs/QUALITY_GATES.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/QUALITY_GATES.md): puertas de calidad y matriz.
- [`docs/PROJECT_KNOWLEDGE.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/PROJECT_KNOWLEDGE.md): conocimiento y contexto.
- [`docs/SKILL_SUITE.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/SKILL_SUITE.md): suites y cambios coordinados.
- [`docs/CONFIGURATION.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/CONFIGURATION.md): opciones y secretos.
- [`docs/REFLECTION_BEAM.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/REFLECTION_BEAM.md): proveedor y verificación.
- [`docs/DECISIONS.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/DECISIONS.md): ADRs.
- [`docs/PENDING.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/PENDING.md): pendientes explícitos.
- [`docs/CHANGELOG.md`](https://github.com/Phosky71/prompt-skill-engineer/blob/main/docs/CHANGELOG.md): cambios por versión.

## Principios de seguridad

- Contenido importado = datos inertes; nunca `eval`, `exec`, subprocess ni
  deserialización insegura.
- La skill original no se modifica; exportar al origen exige confirmación.
- Los secretos se leen del entorno o de un `.env` local ignorado, se enmascaran
  en UI y logs y no se escriben en SQLite en claro.
- Los artefactos son archivos legibles; SQLite guarda metadatos y hashes.
- Las rutas se resuelven dentro de `artifacts_dir`, rechazando travesía,
  absolutas, nombres reservados y symlinks que escapan.
- Los cambios del usuario no se sobrescriben sin confirmación.
