# Prompt & Skill Engineer (PSE)

Aplicación **local de terminal (TUI)** para ingeniería de prompts, creación de skills y mantenimiento de conjuntos de instrucciones para sistemas de IA. No es un servicio web ni depende de un agente externo: el estado vive en SQLite y los artefactos son archivos normales y editables.

## Estado actual

La **Fase 8 — Project Knowledge** está implementada sobre las fases anteriores:

| Área | Estado |
|---|---|
| Arquitectura por capas (`domain`, `application`, `infrastructure`, `intelligence`, `interface`) | Implementada |
| Configuración Pydantic, logging y enmascarado de secretos | Implementados |
| SQLite con migraciones versionadas (esquema 8), claves foráneas y WAL | Implementado |
| Puertos y repositorios con `update`, `delete`, paginación por `Page` y recuperación de sesiones | Implementados |
| `ArtifactStore`: archivos normales, SHA-256, tamaño, autor, origen y motivo | Implementado |
| Escritura atómica archivo/BD con journal y reconciliación al arrancar | Implementada |
| Integridad de archivos y protección contra *path traversal* | Implementadas y testeadas |
| Diff textual y reversión como nueva versión | Implementados |
| `SpecificationState` persistido y sesiones recuperables, sin IA | Implementado |
| **Entrevista adaptativa**: turnos, preguntas, contradicciones, suficiencia determinista y reanudación | Implementada |
| **Generación de prompts** con salida JSON validada, reparación acotada y trazabilidad a la especificación | Implementada |
| **Linter determinista** y revisión IA combinada con origen por hallazgo | Implementados |
| **Optimización revisable**: propuestas con diff, aceptación/rechazo, aplicación atómica y nueva versión | Implementada |
| **Prompt Engineering** en la TUI: entrevista, generación, revisión, propuestas, exportación e historial | Implementado |
| **Skill Architect**: entrevista propia, generación validada, linter, revisión, propuestas, versionado y exportación OpenCode | Implementado |
| **Skill Creation** en la TUI: entrevista, workspace, revisión, propuestas, aplicación y exportación | Implementado |
| **History & Versions** en la TUI: artefactos, versiones, contenido y diff | Implementado (solo lectura) |
| **Skill Optimizer**: importación segura, análisis determinista + IA, propuestas, versionado, comparación y exportación | Implementado |
| **Skill Optimization** en la TUI: lista, importador, workspace, filtros, propuestas y exportación | Implementado |
| **Skill Suite Architect**: miembros con pin, dependencias, contratos, interfaces, convenciones, validación conjunta, impacto y cambios coordinados | Implementado |
| **Skill Suite Management** en la TUI: lista, creación, workspace, editor JSON, validación, impacto, change sets, exportación y reversión | Implementado |
| **Project Knowledge**: proyectos, entradas versionadas, enlaces, relaciones, búsqueda FTS5/alternativa y paquetes de contexto aprobados | Implementado |
| **Project Knowledge** en la TUI: proyectos, editor, importación, historial, análisis, propuestas, contexto y exportación | Implementado |

Todas las secciones del menú principal están disponibles. Prompt Engineering cubre el flujo completo de Prompt Architect hasta la exportación del prompt; Skill Creation cubre el flujo completo de Skill Architect hasta la exportación de `SKILL.md` y sus recursos. Skill Optimization importa una skill existente como copia versionada y permite analizarla, proponer cambios y exportar una versión nueva sin tocar el original salvo confirmación explícita. Skill Suite Management compone skills en una suite versionada con dependencias, contratos, interfaces y convenciones, valida el conjunto, calcula impacto y aplica cambios coordinados todo-o-nada. Project Knowledge mantiene objetivos, requisitos, restricciones, decisiones, documentación y riesgos por proyecto, con versionado, búsqueda, paquetes de contexto aprobados y registro de envíos. History & Versions permite navegar por teclado los artefactos, versiones, contenido verificado y diff entre una versión y la anterior.

Consulta `docs/ROADMAP.md` para la equivalencia entre la numeración del contrato y las fases del roadmap histórico.

## Requisitos

- Python **3.11 o superior**. Validado en **3.11, 3.12, 3.13 y 3.14**.
- Terminal con soporte de TUI (Windows Terminal, PowerShell, bash, etc.).
- No se necesita conexión de red para arrancar ni para ejecutar los tests.

## Instalación reproducible

El repositorio incluye `uv.lock`. La instalación recomendada usa `uv` y el lockfile:

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe
```

Si no se usa `uv`, se puede instalar en editable con `pip`, aunque el lockfile es el mecanismo recomendado de reproducibilidad:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Para regenerar el lockfile tras cambiar `pyproject.toml`:

```powershell
uv lock
uv lock --check
```

## Ejecución

```powershell
.\.venv\Scripts\pse.exe
# o
.\.venv\Scripts\python.exe -m pse
```

Atajos:

| Tecla | Acción |
|---|---|
| `↑` / `↓` | Navegar por menús y listas |
| `Enter` | Abrir artefacto, versión, sección o entrevista |
| `D` | En History: diff con la versión anterior |
| `N` / `P` | Página siguiente / anterior en listas |
| `Esc` | Volver a la pantalla anterior |
| `Q` | Salir |

En **Prompt Engineering**:

| Tecla | Acción |
|---|---|
| `N` | Nueva entrevista |
| `Ctrl+S` | Enviar turno o iniciar entrevista |
| `Ctrl+G` / `Ctrl+R` | Confirmar / rechazar todas las inferencias |
| `Ctrl+T` | Reintentar el último turno fallido |
| `Ctrl+X` | Cancelar el turno en curso |
| `F2` | Guardar/versionar la especificación |
| `F3` | Cerrar la entrevista con pendientes |
| `F5` | Abrir el workspace de prompt |

En el **workspace de prompt**:

| Tecla | Acción |
|---|---|
| `G` | Generar prompt |
| `V` | Revisión determinista + IA |
| `O` | Crear propuestas desde hallazgos |
| `A` / `D` | Aceptar / rechazar propuesta seleccionada |
| `Ctrl+A` / `Ctrl+D` | Aceptar / rechazar todas |
| `Ctrl+S` | Aplicar propuestas aceptadas |
| `E` | Exportar a la ruta indicada (vacío = `exports/`) |
| `M` | Adoptar edición manual como nueva versión |
| `H` | Historial de versiones |
| `Ctrl+X` | Cancelar la actividad en curso |

En **Skill Creation** y su workspace:

| Tecla | Acción |
|---|---|
| `N` | Nueva entrevista de skill |
| `F5` | Generar la skill y abrir el workspace |
| `G` | Generar o regenerar la skill |
| `V` / `O` | Revisar / crear propuestas |
| `A` / `D` | Aceptar / rechazar propuesta seleccionada |
| `Ctrl+A` / `Ctrl+D` | Aceptar / rechazar todas |
| `Ctrl+S` | Aplicar propuestas aceptadas |
| `E` / `Ctrl+E` | Exportar / confirmar sobrescritura |
| `M` | Adoptar una edición manual del manifiesto |
| `H` / `Ctrl+X` | Historial / cancelar la actividad en curso |

En **Skill Optimization** y su workspace:

| Tecla | Acción |
|---|---|
| `N` | Abrir el importador de una skill existente |
| `Ctrl+I` | Vista previa del informe de importación (no guarda) |
| `Ctrl+S` | Importar la skill como copia versionada |
| `V` | Análisis determinista + IA |
| `O` | Crear propuestas desde hallazgos |
| `A` / `D` | Aceptar / rechazar propuesta seleccionada |
| `Ctrl+A` / `Ctrl+D` | Aceptar / rechazar todas |
| `Ctrl+G` | Confirmar una propuesta de alto impacto |
| `Ctrl+S` / `Ctrl+R` | Aplicar / aplicar aunque la revalidación empeore |
| `T` | Comparar la versión actual con el original importado |
| `E` / `Ctrl+E` | Exportar / confirmar sobrescritura |
| `Ctrl+O` | Confirmar exportación al directorio original |
| `F` / `C` / `L` | Filtrar por severidad / categoría / archivo |
| `M` / `H` / `Ctrl+X` | Adoptar edición externa / historial / cancelar |

El original importado no se modifica salvo la exportación explícita al directorio de origen. Consulta [`docs/SKILL_OPTIMIZER.md`](docs/SKILL_OPTIMIZER.md).

Project Knowledge usa estas teclas en el workspace:

| Tecla | Acción |
|---|---|
| `N` / `E` / `D` / `A` | Nueva entrada / editar / eliminar / archivar |
| `I` / `H` | Importar documentación / historial de versiones |
| `P` / `Ctrl+A` | Construir y aprobar paquete de contexto / análisis determinista |
| `F` / `S` / `O` / `G` | Revisar vigencia / registro de envíos / política / propuestas |
| `X` / `Ctrl+R` | Exportar Markdown / actualizar |

El conocimiento solo llega a un proveedor desde un paquete previsualizado y aprobado. Consulta [`docs/PROJECT_KNOWLEDGE.md`](docs/PROJECT_KNOWLEDGE.md).

Skill Suite Management usa estas teclas en el workspace:

| Tecla | Acción |
|---|---|
| `V` | Validación conjunta determinista |
| `A` / `E` | Añadir miembro / editar la definición como JSON |
| `I` / `C` | Analizar impacto / preparar change set con propuestas aceptadas |
| `Ctrl+S` | Aplicar el change set con confirmación de impacto y regresión |
| `X` / `R` / `H` | Exportar / revertir a una versión nueva / historial |

La suite se exporta como directorios OpenCode más `pse-suite.json`, un manifiesto PSE fuera de las skills. Consulta [`docs/SKILL_SUITE.md`](docs/SKILL_SUITE.md).
El arranque crea los directorios locales, configura el logging, abre SQLite, aplica migraciones y reconcilia escrituras de artefactos incompletas. Si algo falla, se registra el detalle y se muestra una pantalla comprensible; la aplicación no se cierra con un traceback opaco.

## Datos de demostración

Existe un script **manual** que crea datos de ejemplo en un directorio temporal, sin tocar los datos reales del usuario:

```powershell
.\.venv\Scripts\python.exe scripts\create_demo_data.py
```

Para usar un directorio concreto:

```powershell
.\.venv\Scripts\python.exe scripts\create_demo_data.py --data-dir .\demo-data
$env:PSE_DATA_DIR = (Resolve-Path .\demo-data)
.\.venv\Scripts\pse.exe
```

El script no se ejecuta automáticamente y no envía datos a ningún proveedor.

## Configuración

La configuración se documenta en [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md). Precedencia (mayor a menor):

1. Valores explícitos pasados al constructor.
2. Variables de entorno `PSE_*`.
3. Archivo `.env` del directorio actual.
4. Archivo TOML (`PSE_CONFIG_FILE` o `./pse.toml`).
5. Valores por defecto.

Los datos se guardan por defecto en el directorio de datos del usuario (`platformdirs`), no en el repositorio. Los secretos deben ir en `PSE_AI_API_KEY`; nunca en el repositorio, SQLite ni logs. El proveedor por defecto es `fake`; Reflection Beam es opt-in explícito. Una entrevista solo consulta al proveedor cuando el usuario la inicia; el contexto se limita a idea, especificación e historial acotado.

## Artefactos

Cada artefacto tiene un archivo canónico legible en `artifacts_dir` y un snapshot inmutable por versión bajo `.pse/history`. SQLite guarda ruta relativa, SHA-256, tamaño, fecha, autor, origen y motivo. La escritura usa temporales privados, `os.replace`, journal y reconciliación; una interrupción no deja referencias huérfanas ni sobrescribe el contenido anterior antes del commit. Detalle en [`docs/ARTIFACT_STORE.md`](docs/ARTIFACT_STORE.md).

## Tests y validaciones

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest --cov=pse --cov-report=term-missing
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src
```

Matriz local de Python (una vez creados los entornos con `uv venv --python X.Y .venvX`):

```powershell
.\.venv311\Scripts\python.exe -m pytest -q
.\.venv312\Scripts\python.exe -m pytest -q
.\.venv313\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -q
```

Los tests no usan red, credenciales ni servicios reales. SQLite y los archivos se prueban en directorios temporales; la TUI se prueba con el pilot de Textual en modo headless. La CI de GitHub Actions ejecuta la matriz 3.11–3.14 con tests, ruff, format y mypy (el workflow está en `.github/workflows/ci.yml`; no se ejecutó ni se hizo push desde este entorno).

## Documentación

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): capas, arranque, persistencia, migraciones y proveedores.
- [`docs/INTERVIEW_ENGINE.md`](docs/INTERVIEW_ENGINE.md): motor de entrevista, contrato JSON, suficiencia y UI.
- [`docs/PROMPT_GENERATION.md`](docs/PROMPT_GENERATION.md): plantilla, trazabilidad, linter, revisión, propuestas y exportación.
- [`docs/SKILL_ARCHITECT.md`](docs/SKILL_ARCHITECT.md): entrevista de skill, dimensiones, generación, linter, propuestas, versionado y TUI.
- [`docs/SKILL_FORMAT.md`](docs/SKILL_FORMAT.md): formato OpenCode, `SKILL.md`, manifiesto compuesto y límites.
- [`docs/SKILL_OPTIMIZER.md`](docs/SKILL_OPTIMIZER.md): importación segura, detectores, análisis IA, propuestas y exportación.
- [`docs/SKILL_SUITE.md`](docs/SKILL_SUITE.md): suites, dependencias, contratos, validación conjunta, impacto, cambios coordinados y exportación.
- [`docs/PROJECT_KNOWLEDGE.md`](docs/PROJECT_KNOWLEDGE.md): conocimiento por proyecto, versionado, búsqueda, paquetes de contexto y privacidad.
- [`docs/ARTIFACT_STORE.md`](docs/ARTIFACT_STORE.md): almacén, atomicidad, reconciliación, integridad, diff y reversión.
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): opciones, precedencia, rutas y secretos.
- [`docs/REFLECTION_BEAM.md`](docs/REFLECTION_BEAM.md): integración verificada y pendientes.
- [`docs/DOMAIN_MODEL.md`](docs/DOMAIN_MODEL.md): modelos implementados.
- [`docs/project-state.md`](docs/project-state.md): estado operativo, validación, pendientes y sesión de OpenCode.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): decisiones y ADRs.
- [`docs/ROADMAP.md`](docs/ROADMAP.md): fases y estado.
- [`docs/PENDING.md`](docs/PENDING.md): pendientes explícitos.
- [`docs/QUALITY_GATES.md`](docs/QUALITY_GATES.md): puertas de calidad y resultados.
- [`docs/CHANGELOG.md`](docs/CHANGELOG.md): cambios por versión.

## Principios de seguridad

- El contenido importado (skills, prompts, scripts) se trata siempre como **datos**; nunca se ejecuta.
- La skill original importada no se modifica; el Optimizer trabaja sobre una copia versionada. Exportar al origen exige confirmación reforzada.
- Los secretos detectados en una skill importada se enmascaran en UI, logs y proveedor; la copia local conserva el original para no perder identidad.
- No se envía el proyecto completo a un proveedor externo. La entrevista envía solo idea, especificación, preguntas/contradicciones abiertas e historial acotado; la generación envía la especificación y la plantilla; la revisión envía la especificación y el prompt. Con el proveedor `fake` no hay red.
- Las credenciales se leen de variables de entorno (o `.env` local ignorado) y se enmascaran en logs y pantallas.
- Los artefactos son archivos legibles; SQLite guarda solo metadatos y referencias.
- Las rutas de artefactos se resuelven dentro de `artifacts_dir`, rechazando `..`, rutas absolutas, nombres reservados y enlaces que escapan.
- Los cambios de usuario no se sobrescriben silenciosamente.
