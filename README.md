# Prompt & Skill Engineer (PSE)

Aplicación **local de terminal (TUI)** para ingeniería de prompts, creación de skills y mantenimiento de conjuntos de instrucciones para sistemas de IA. No es un servicio web ni depende de un agente externo: el estado vive en SQLite y los artefactos son archivos normales y editables.

## Estado actual

La **Fase 1 — cimentación técnica** está implementada:

| Área | Estado |
|---|---|
| Arquitectura por capas (`domain`, `application`, `infrastructure`, `intelligence`, `interface`) | Implementada |
| Configuración centralizada con Pydantic Settings | Implementada |
| Logging con rotación y enmascarado de secretos | Implementado |
| Jerarquía de errores y pantalla de error global en la TUI | Implementada |
| Modelos de dominio iniciales y puertos de repositorio | Implementados |
| SQLite, migraciones versionadas e idempotentes, repositorios | Implementado |
| Abstracción de proveedores de IA y proveedor `fake` | Implementada |
| Adaptador de Reflection Beam (Chat Completions, sin streaming) | Implementado y documentado |
| Menú principal navegable con las siete secciones | Implementado |
| Prompt Architect, Skill Architect, Skill Optimizer, Skill Suite, Knowledge e History | **Pendientes** (fases posteriores) |
| Entrevista adaptativa, generación, diff, importación/exportación | **Pendientes** |

Las seis secciones funcionales abren una pantalla que las identifica explícitamente como **PENDIENTES**. No simulan funcionalidad. *Settings* muestra la configuración efectiva con los secretos enmascarados.

Consulta `docs/ROADMAP.md` para la equivalencia entre la numeración del contrato de Fase 1 y las fases del roadmap histórico.

## Requisitos

- Python **3.11 o superior**. Validado en Python 3.14.10.
- Terminal con soporte de TUI (Windows Terminal, PowerShell, bash, etc.).
- No se necesita conexión de red para arrancar ni para ejecutar los tests.

## Instalación

```powershell
# Desde la raíz del repositorio
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
```

Alternativa con `pip`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

En Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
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
| `↑` / `↓` | Navegar por el menú |
| `Enter` | Abrir la sección seleccionada |
| `Esc` | Volver a la pantalla anterior |
| `Q` | Salir |

El arranque crea los directorios locales, configura el logging, abre SQLite y aplica las migraciones pendientes. Si algo falla, se registra el detalle y se muestra una pantalla comprensible; la aplicación no se cierra con un traceback opaco.

## Configuración

La configuración se documenta en [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md). Resumen de precedencia (mayor a menor):

1. Valores explícitos pasados al constructor.
2. Variables de entorno `PSE_*`.
3. Archivo `.env` del directorio actual.
4. Archivo TOML (`PSE_CONFIG_FILE` o `./pse.toml`).
5. Valores por defecto.

Los datos se guardan por defecto en el directorio de datos del usuario (`platformdirs`), no en el repositorio. `PSE_DATA_DIR` permite cambiarlo. Los secretos deben ir en `PSE_AI_API_KEY`; nunca en el repositorio, en SQLite ni en logs. El proveedor por defecto es `fake`; Reflection Beam es opt-in explícito.

## Tests y validaciones

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest --cov=pse --cov-report=term-missing
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src
```

Los tests no usan red, credenciales ni servicios reales. SQLite se prueba sobre archivos temporales y la TUI se prueba con el pilot de Textual en modo headless.

## Documentación

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): capas, flujo de arranque, persistencia y migraciones.
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): opciones, precedencia, rutas y secretos.
- [`docs/REFLECTION_BEAM.md`](docs/REFLECTION_BEAM.md): integración verificada y pendientes.
- [`docs/DOMAIN_MODEL.md`](docs/DOMAIN_MODEL.md): modelos implementados.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): decisiones y ADRs.
- [`docs/ROADMAP.md`](docs/ROADMAP.md): fases y estado.
- [`docs/PENDING.md`](docs/PENDING.md): pendientes explícitos.
- [`docs/QUALITY_GATES.md`](docs/QUALITY_GATES.md): puertas de calidad.
- [`docs/CHANGELOG.md`](docs/CHANGELOG.md): cambios de la fase.

## Principios de seguridad

- El contenido importado (skills, prompts, scripts) se trata siempre como **datos**; nunca se ejecuta.
- No se envía el proyecto completo a un proveedor externo por defecto. En Fase 1 no se realiza ninguna llamada externa.
- Las credenciales se leen de variables de entorno (o `.env` local ignorado) y se enmascaran en logs y pantallas.
- Los artefactos son archivos legibles; SQLite guarda solo metadatos y referencias.
- Los cambios de usuario no se sobrescriben silenciosamente.
