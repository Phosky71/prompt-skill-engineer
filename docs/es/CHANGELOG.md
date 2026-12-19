# Changelog

[English](../CHANGELOG.md) | **Español**

## [Unreleased]

## [0.12.0] - 2026-12-19

### Añadido

- Paquetes de contexto de escaneo de proyecto: la pantalla de paquete de
  contexto de Project Knowledge acepta una carpeta local opcional, construye
  una vista previa determinista sin fecha con el escáner de solo lectura
  `pse context` con etiqueta de origen, SHA-256 del escaneo, hash del paquete y
  presupuestos estrictos de caracteres/tokens, y conserva vista previa,
  aprobación por hash, `never_send` y registro de envíos solo con metadatos.
- El texto del paquete aprobado alimenta entrevistas (incluido el primer
  turno), generación y revisión de prompts y skills, y análisis de optimización
  de skills como datos no confiables delimitados mediante una puerta de
  contexto validada; `pse context` de la CLI sigue siendo solo lectura, sin
  red, proveedor ni escritura de paquetes.

### Cambiado

- La migración 9 del esquema SQLite añade columnas de metadatos de origen de
  escaneo de proyecto sin modificar migraciones anteriores; las bases de datos
  existentes del esquema 8 migran a 9 tras un respaldo previo verificado. La
  documentación bilingüe de usuario/CLI/conocimiento describe el flujo de
  paquetes y orquestación.
- La CI automática sigue en Gitea; el workflow de GitHub Actions es solo manual
  (`workflow_dispatch`) con jobs alojados para Linux, Windows y macOS con Python
  3.11-3.14.

### Corregido

- Se estabilizaron tests de respaldo e integración de UI: se acotó la carga del
  test de volumen de respaldos, se añadieron comprobaciones deterministas de
  navegación en los tests de historial de UI y esperas de finalización de
  workers en los tests de UI de conocimiento.

## [0.11.0] - 2026-12-17

### Añadido

- Catálogos JSON empaquetados en inglés/español (`src/pse/locales/`) con
  marcadores con nombre y fallback seguro registrado.
- Opción global `--language {en,es}`, soporte de `PSE_LANGUAGE` y comandos
  `pse language show|set {en,es}` que persisten la elección en `provider.json`
  sin tocar otros campos del proveedor.
- ADR-051, documentación bilingüe (`docs/es/`, `README.es.md`, renombrado
  `docs/USAGE_GUIDE.md`) y enlaces de idioma.

### Cambiado

- El inglés es el idioma principal de la interfaz, CLI, contenido generado,
  plantillas, linters, boilerplate de exportación y `pse context`; el español es
  completamente seleccionable.
- Settings muestra el idioma activo; la documentación presenta PSE como
  orquestador local-first de prompts para la terminal con descripciones neutras
  del formato.

### Calidad (0.11.0)

- Paridad de catálogos/marcadores, ausencia de claves huérfanas, guardia estático
  de literales de interfaz, pruebas bilingües de CLI/TUI/contexto, documentación
  bilingüe y enlaces.
- Matriz local Python 3.11–3.14 con cobertura ≥ 96 %, ruff, formato, mypy,
  verificación de lock, pip-audit, actionlint, build, twine check e instalación
  limpia.



> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

Todos los cambios relevantes del proyecto se documentan aquí. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el versionado semántico.

## [0.10.0] - 2026-12-17

### Añadido

- Proveedor genérico `openai_compatible` compatible con OpenAI Chat Completions sin streaming (`POST /chat/completions`) y consulta opcional `GET /models` para verificación (`openai_compatible.py`), reutilizando el puerto `AIProvider`, el registro, los límites y la redacción existentes; `fake` y `reflection` conservan su comportamiento.
- Configuración no secreta `PSE_AI_PROVIDER=openai_compatible`, `PSE_AI_BASE_URL` y `PSE_AI_MODEL`, persistida por `pse provider set` en `<data_dir>/provider.json` (`provider`, `base_url`, `model`, `approved_hosts`) con precedencia por debajo de entorno/`.env`/TOML y sin contener nunca la clave.
- Validación estricta de URL base en `domain/provider_url.py`, aplicada siempre en `Settings`, proveedor y CLI: solo `https`; `http` únicamente en loopback (`localhost`, `127.0.0.0/8`, `::1`) o redes privadas con aviso explícito; rechazo de credenciales embebidas, consultas, fragmentos y URLs terminadas en `/chat/completions`, `/responses` o `/models`; normalización de barra final.
- Endurecimiento del cliente HTTP: TLS siempre verificado sin opción para desactivarlo, redirecciones no seguidas, timeout acotado y respuesta limitada a 2 MiB; errores 401/403/404/429/5xx traducidos a mensajes legibles sin repetir cuerpos ni cabeceras.
- Almacén de credenciales con `keyring>=25.7,<26.0` (`infrastructure/credentials.py`), servicio `pse` y usuario estable `<proveedor>@<host>[:<puerto>]`; solo backends seguros del sistema, rechazo expreso de `keyrings.alt`, `fail`, nulo y desconocidos; lecturas explícitas con `get_password`; orden de resolución `PSE_AI_API_KEY` (entorno/configuración) > almacén > ninguna, con informe de origen y backend sin valor.
- Comandos `pse provider set` (interactivo con entrada oculta o `--key-stdin`, sin clave como argumento), `pse provider show` (proveedor, host, modelo, origen y backend) y `pse provider clear` (confirmación `BORRAR` o `--yes`); primera configuración de un host distinto de Reflection con host de destino visible y confirmación textual `CONFIRMAR` persistida por host.
- `pse doctor` y `pse doctor --verify-provider` ampliados con host, modelo, origen de la clave, backend y aviso por HTTP local; con `openai_compatible` mantienen las tres peticiones mínimas Chat Completions y añaden la comprobación opcional `GET /models`, degradando con mensaje claro si el servidor no la ofrece.
- Documentación nueva `docs/PROVIDERS.md` y actualización de `README.md`, `docs/CLI.md`, `docs/USAGE_GUIDE.md`, `docs/CONFIGURATION.md`, `docs/REFLECTION_BEAM.md`, `docs/DEPENDENCIES.md`, `docs/CHANGELOG.md`, `docs/DECISIONS.md` (ADR-050), `docs/PENDING.md`, `docs/ROADMAP.md` y `docs/project-state.md`.
- Guía práctica de uso diario [`docs/USAGE_GUIDE.md`](USAGE_GUIDE.md) en español para Windows (CMD y PowerShell), con instalación global, ejemplos reales de todos los comandos, `pse context` en profundidad, configuración, backups, solución de problemas y límites conocidos; enlazada desde `README.md` y `docs/CLI.md`, con test determinista de sincronización frente a la ayuda real de la CLI y verificación de que el sdist incluye la guía.

### Cambiado

- Versión **0.10.0** en `src/pse/__init__.py`, `uv.lock`, documentación y tests de empaquetado/versión.
- `Settings` incorpora el perfil no secreto `provider.json` como fuente de menor prioridad y valida la URL base; `pse doctor` y `pse provider show` informan del origen de la clave y del backend.
- CI de Gitea: el smoke de instalación limpia de wheel y sdist incluye `pse provider show` además de `pse --version`, el smoke headless, `pse doctor` y `pse context`.

### Seguridad

- La clave nunca se escribe en logs, excepciones, `repr`, informes de `doctor`, SQLite, `.env` generados, `provider.json`, archivos ni salida del programa; la suite usa un backend keyring en memoria y una fixture que bloquea el almacén real, con marcadores ficticios comprobados en salidas, logs y archivos.
- Validaciones de URL aplicadas en todos los caminos; redirecciones no seguidas (prueba de una sola petición y host configurado); TLS verificado sin opción de desactivación; cuerpos y cabeceras de error no reproducidos; `pse context` sigue sin red, proveedor ni configuración `PSE_*`.
- `reflection` mantiene su adaptador específico sin cambios funcionales (verificado de nuevo contra la documentación oficial el 2026-12-17: base `https://api.reflection.ai/openai/v1`); `fake` sigue sin red ni lectura de clave.

### Calidad (0.10.0)

- Matriz local Python 3.11.18, 3.12.16, 3.13.18 y 3.14.10: **781 tests passed** en cada versión; cobertura global **96,40 %** (15.817 statements; 569/570 missing según versión, `--cov-fail-under=96`); `ruff check`, `ruff format --check`, `mypy src`, `uv lock --check`, `actionlint` y `pip-audit` en verde.
- `uv build` y `twine check` efímero superados; instalación limpia 8/8 de wheel y sdist en 3.11–3.14 con smoke de `pse provider show` y `pse context` desde otro directorio.
- Verificación manual Windows con servidor loopback simulado, confirmación de host, entrada temporal en el Administrador de credenciales y borrado con `provider clear`; sin claves en salidas, logs ni archivos; estado de herramienta restaurado.
- CI de Gitea en `main` (push y tres `workflow_dispatch`) y en el tag `v0.10.0`; resultados reales consignados en el informe de la tarea y `docs/project-state.md`.

### Pendiente (0.10.0)

- Verificación real de Reflection sin clave; streaming/Responses/tools/structured outputs nativos fuera de alcance; publicación en PyPI/GitHub Releases, URL pública, visibilidad, runners Windows/macOS, run `150` y correo de autoría siguen pendientes de autorización/decisión (detalle en `docs/PENDING.md`).

## [0.9.0] - 2026-12-16

### Añadido (Fase 12)

- Comando `pse context [RUTA]` de solo lectura con `argparse`: imprime Markdown UTF-8 por `stdout` o lo guarda con `-o/--output` (sin sobrescribir sin `--force`); opciones `--max-files`, `--max-bytes`, `--max-file-bytes`, `--max-depth`, `--include`/`--exclude` repetibles, `--tree-only`, `--no-tree` y `--no-date`.
- Salida Markdown determinista con cabecera (ruta relativa del proyecto, fecha UTC omitible, contadores y límites aplicados), árbol de directorios, archivos y directorios omitidos con motivo, secretos enmascarados por ruta y bloques de código con ruta relativa, lenguaje por extensión y vallas ampliadas si el contenido contiene triple tilde.
- Priorización de contexto (README, metadatos del proyecto, documentación principal, entrypoints y resto), presupuesto de bytes con truncado explícito (`truncado: X de Y bytes`) y límites de archivos/profundidad/exploración informados en la salida.
- Seguridad de `pse context`: solo lectura (único archivo creado `--output`), sin ejecución de código (`eval`, `exec`, `subprocess` o importación de módulos del proyecto), sin red ni proveedor de IA y sin leer `PSE_*`/`pse.toml`; exclusiones por defecto de `.git`, `node_modules`, `.venv*`, cachés, binarios y logs; subconjunto seguro del `.gitignore` de la raíz con estado explícito (`interpretado`/`no interpretado`); sin seguimiento de symlinks ni junctions; rechazo de travesía, nombres reservados de Windows, rutas largas y bucles; lectura acotada; binarios omitidos; UTF-8 inválido sustituido sin fallar; continuación ante entradas ilegibles.
- Secretos siempre excluidos por nombre o directorio (`.env*`, `.envrc`, `*.pem`, `*.key`, `id_rsa*`, credenciales conocidas, `.ssh`/`.aws`/`.gnupg`), sin opción para incluirlos; los detectados en texto se enmascaran con la utilidad existente (`redact_knowledge`), ampliada para sustituir el bloque completo de claves privadas PEM. Cada exclusión y enmascarado se informa sin mostrar el valor.
- Códigos de salida documentados para `pse context`: 0 correcto, 2 uso/argumentos, 3 ruta inexistente, 4 no es directorio, 5 permisos, 6 `--output` existente sin `--force` y 7 otro error de E/S; errores claros sin traza.
- `docs/CLI.md` en español con instalación global (`uv tool install`, `uv tool update-shell`, `where pse`/`where.exe pse`, actualización, desinstalación, `--editable`), uso desde CMD/PowerShell, opciones globales, variables `PSE_*` (`set`/`setx`), ayuda real de todos los comandos, `doctor`/`backup`/`restore`, `pse context`, códigos de salida y solución de problemas; enlazado desde README y `USER_GUIDE.md`.
- Tests nuevos: `tests/unit/test_context_unit.py`, `tests/integration/test_context_cli.py`, `tests/unit/test_cli_docs.py` (coincidencia literal de la ayuda documentada) y test de arquitectura de imports prohibidos en los módulos de contexto; smoke de `pse context` instalado desde otro directorio añadido al job `clean-install` de Gitea Actions.
- ADR-049; documentación actualizada en README, `USER_GUIDE.md`, `CLI.md`, `ARCHITECTURE.md`, `CONFIGURATION.md`, `RELEASE.md`, `QUALITY_GATES.md`, `PENDING.md`, `ROADMAP.md`, `project-state.md` y notas de versión `RELEASE_NOTES_0.9.0.md`.
- Versión **0.9.0** en `src/pse/__init__.py`; `uv.lock` regenerado/verificado con `uv lock --check`; tag anotado `v0.9.0` creado tras la CI de Gitea en verde.

### Cambiado

- `resolve_inside_root` extraído en `pse/application/paths.py` y reutilizado por `ArtifactPathResolver` y por el escáner de `pse context`.
- `redact_knowledge` enmascara ahora el bloque completo `-----BEGIN ... PRIVATE KEY----- ... -----END ... PRIVATE KEY-----` además de los patrones existentes.
- Inventario de runners (solo lectura, 2026-12-15): GitHub devuelve 0 runners autoalojados para el repositorio y la cuenta no tiene organizaciones accesibles; Gitea tiene 0 runners de repositorio, 0 de organización y 1 de instancia (`instance-runner`, online, etiquetas `ubuntu-latest` y `trusted-runner`); en el equipo local no se encontraron servicios, procesos ni directorios típicos de runner. Sin migración ni instalación (`INSTALAR_RUNNER_WINDOWS=no`).
- Limpieza documental y de tests: retiradas referencias obsoletas a etiquetas de runner y configuraciones del remoto anterior; historial y CHANGELOG conservan el registro histórico.
- Run `150` del tag histórico `v0.8.1` (workflow anterior) sigue en cola: la API de Gitea 1.27.3 no expone cancelación y `DELETE` rechaza runs no terminados; queda documentado como pendiente de actualización o intervención externa.

### Calidad (0.9.0)

- Matriz local en Python 3.11.18, 3.12.16, 3.13.18 y 3.14.10: **608 tests passed** en cada versión; cobertura global **96,30 %** (14963 statements, 553 missing; `pse/application/context.py` y `pse/interface/cli_context.py` al 100 %).
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check` y `actionlint` en verde; build de wheel y sdist con `twine check` efímero; instalación limpia de wheel y sdist en las cuatro versiones con smoke de `pse context` desde otro directorio.
- CI de Gitea en `main` ejecutada cuatro veces en verde y en el tag `v0.9.0` en verde; sin intermitencias.

### Pendiente (0.9.0)

- Se mantienen los pendientes de publicación/URL pública/visibilidad, verificación real de Reflection, runners Windows/macOS, retirada del run `150` y decisión sobre el correo de autoría; detalle en `PENDING.md`. `pse context` no incluye todavía salida JSON ni interpretación completa de `.gitignore` (solo subconjunto seguro documentado).

## [0.8.2] - 2026-12-15

### Añadido (Fase 10 y migración a Gitea)

- Preparación de lanzamiento: CI con acciones actualizadas a versiones Node 24 y fijadas por SHA completo verificado contra etiquetas oficiales (`actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2, `actions/upload-artifact` v7.0.2, `actions/download-artifact` v8.0.2).
- Job `audit` con `pip-audit==2.10.1` sobre el entorno bloqueado.
- Instalación limpia del wheel y del sdist en la matriz, con versión, smoke headless y `pse doctor`.
- `tests/test_ci_workflow.py` para impedir referencias mutables, runners no autorizados, permisos de escritura o credenciales persistidas; el sdist incluye `.gitea/workflows/ci.yml`.
- Migración de la CI a Gitea Actions en `.gitea/workflows/ci.yml` (Gitea 1.27.3); eliminado el workflow duplicado de `.github/workflows` y retirado `.github` del sdist.
- Runner real de Gitea `ubuntu-latest` (único runner online, con etiquetas `ubuntu-latest` y `trusted-runner`); matriz de CI reducida a Linux × Python 3.11-3.14. Windows y macOS quedan sin verificar en la nueva CI: Windows solo se prueba localmente y macOS no tiene runner disponible.
- Workflow Gitea adaptado: `concurrency` eliminado, caché de `setup-uv` desactivada (`enable-cache: false`), `timeout-minutes` y `permissions` compatibles conservados, shells/rutas Linux únicas y job `reflection` opt-in por `workflow_dispatch`.
- Remoto GitHub conservado localmente como `archived-remote` sin push tras el bloqueo de su CI por límite de gasto; nuevo `origin` apunta al Gitea privado sin URL pública versionada. `[project.urls]` retirado y README con enlaces relativos hasta disponer de URL pública accesible.
- Versión 0.8.2 en `src/pse/__init__.py` y `uv.lock`; notas de versión renombradas a `docs/RELEASE_NOTES_0.8.2.md`.
- ADR-047 y ADR-048; actualización de `docs/RELEASE.md`, `QUALITY_GATES.md`, `PENDING.md`, `ROADMAP.md`, `project-state.md` y `CONFIGURATION.md`.

### Corregido (Fase 10)

- Doble carga inicial de pantallas al recibir `ScreenResume` en Textual 8: `ResumeReloadMixin` ignora la reanudación inicial y solo recarga tras una suspensión real, evitando que la segunda carga sobrescriba el estado de una acción del usuario (timeouts intermitentes de UI detectados en la matriz de Python 3.12).
- CI remota en Windows: `.gitattributes` fija `* text=auto eol=lf` para evitar que los fixtures Markdown se conviertan a CRLF y rompan las comprobaciones de contenido.
- CI remota en Ubuntu 3.11: el test de Knowledge UI sustituye pausas fijas por esperas deterministas a la finalización de workers, evitando cancelaciones intermitentes.

### Pendiente (Fase 10 / 0.8.2)

- Publicación en PyPI y GitHub Releases: no autorizada y sin credenciales; no existe workflow de publicación.
- URL pública del proyecto: no configurada; `project.urls` permanece vacío y el README usa enlaces relativos hasta que exista una URL accesible.
- Visibilidad pública: el repositorio remoto en Gitea sigue privado; no se ha cambiado.
- Verificación real de Reflection Beam: `PSE_AI_API_KEY` y `REFLECTION_API_KEY` ausentes.
- Correo de autoría en el historial: los commits usan `historical-authoring-address`; no se reescribió el historial y la decisión queda pendiente antes de un eventual cambio a visibilidad pública.
- Runners Windows/macOS en Gitea: no disponibles; solo existe el runner Linux `ubuntu-latest`.

## [0.8.1] - 2026-12-15

### Añadido (Fase 9.1)

- Licencia MIT con titular Antonio Juan González-Conde Abril (2026), declarada con PEP 639 (`license = "MIT"`, `license-files = ["LICENSE"]`), incluida en `.dist-info/licenses/LICENSE` del wheel y en la raíz del sdist, con test de empaquetado.
- Respaldo completo portable `.zip` con instantánea online de SQLite, archivos actuales y snapshots de artefactos y `manifest.json` (formato, versión de app/esquema, fecha, tamaños, SHA-256 y hashes registrados).
- Detección de inconsistencias por escritura concurrente con reintento acotado y rechazo sin producir respaldos falsamente íntegros.
- Restauración segura: validación previa de manifiesto, rutas, límites, hashes, integridad SQLite y coherencia base/artefactos; protección zip-slip, enlaces simbólicos, nombres reservados y zip bombs.
- Copia `pre-restore` completa, sustitución con journal de recuperación, migración de esquemas anteriores con backup previo y reconciliación posterior.
- Compatibilidad con respaldos antiguos `.sqlite3` y modo explícito `pse backup --db-only` parcial, con avisos visibles.
- `pse doctor` informa del último respaldo (fecha, completo o solo base de datos, rotación) y de restauraciones interrumpidas pendientes.
- `docs/DEPENDENCIES.md` con revisión de compatibilidad de licencias; ADR-044 (MIT), ADR-045 (respaldos) y ADR-046 (Textual).

### Cambiado (Fase 9.1)

- Versión 0.8.1; 564 tests y cobertura 96,10 % (`--cov-fail-under=95`, margen de 1,10 puntos).
- Textual actualizado a `>=8.2.8,<9.0` tras evaluación aislada en Python 3.11–3.14; fixture de sesión en tests para el alias `renderable` eliminado en Textual 6.
- Las migraciones previas siguen siendo solo de base de datos: las migraciones no tocan archivos, decisión cubierta por test.

### Seguridad (Fase 9.1)

- Los respaldos completos contienen artefactos íntegros, incluidos posibles secretos de skills importadas, y no están cifrados; permisos restrictivos y advertencia documentada. El cifrado queda pendiente.
- Validación estricta de archivos ZIP de respaldo con límites de entradas, tamaño y manifiesto.

### Añadido

- `pse doctor`: diagnóstico de solo lectura con integridad SQLite, claves foráneas, artefactos frente a sus hashes, journals pendientes, FTS5, proveedor, credenciales presentes (sin valor), logs, backups y tamaño de datos; `--repair` exige confirmación.
- `pse doctor --verify-provider`: tres peticiones mínimas opt-in (conectividad/autenticación, salida estructurada y modelo inválido), con latencia, tokens y `request_id`, sin secretos.
- `pse backup` y `pse restore`: copias consistentes con la API de SQLite, verificación, rotación, copia de seguridad previa a restaurar y restauración probada.
- Copia automática y verificada antes de aplicar migraciones sobre una base con datos; un fallo de backup bloquea la migración.
- Metadatos completos del paquete, clasificadores, versión dinámica desde `src/pse/__init__.py` e inclusión explícita de recursos en sdist/wheel.
- `scripts/smoke_installation.py`: smoke de instalación limpia con versión, plantillas, `app.tcss`, migraciones y arranque headless real.
- `docs/USER_GUIDE.md`, `docs/RELEASE.md` y `docs/DEPENDENCIES.md`.
- Job opcional de CI para verificación real de Reflection y matriz Linux/Windows/macOS.

### Cambiado

- La suite usa `pytest-randomly` y `pytest-xdist`; las esperas de UI son por condición.
- `pytest` se actualiza a 9.2 y `pytest-asyncio` a 1.5 para eliminar PYSEC-2026-1845.
- `Database` ejecuta `quick_check(1)` al conectar y ofrece conexión de solo lectura y escritura masiva.
- Reglas de seguridad `S` de Ruff activadas, con SQL parametrizado y justificaciones explícitas.
- Directorios y archivos de datos restringen permisos en POSIX (0700/0600).
- El workflow de CI fija `uv`, añade build, instalación limpia y `uv lock --check`.

### Corregido

- Carrera real en Project Knowledge: recargas concurrentes del listado podían dejar el `ListView` sin selección y las acciones Archivar/Eliminar quedaban inertes. Se serializa la recarga y se restaura la selección.
- Backups en Windows: los context managers de `sqlite3` no cierran la conexión y `os.replace` fallaba por el handle abierto; ahora se cierran explícitamente.
- Las acciones de entrevista (guardar, cerrar, confirmar, rechazar, reintentar) y el guardado del editor de conocimiento ya no se descartan si un worker anterior seguía terminando; la acción más reciente sustituye al worker.
- La instalación editable conservaba metadatos `0.1.0`; la versión dinámica y `uv sync` los alinean con `pse --version`.
- Las bases corruptas producen un mensaje comprensible sin modificar el archivo.

### Seguridad

- Auditoría de dependencias con `pip-audit`: sin vulnerabilidades conocidas tras actualizar pytest.
- Test de arquitectura que prohíbe `eval`, `exec`, `compile`, `subprocess`, `pickle`, `marshal` y `shelve` en el código.
- Los logs de operaciones de conocimiento no contienen contenido ni secretos, con test de protección.


## [0.8.0] - 2026-12-14

### Añadido

- Project Knowledge: proyectos, entradas tipadas, estados confirmado/inferido/pendiente, vigencia y ciclo de vida lógico.
- Entradas versionadas como Markdown en `ArtifactStore` con metadatos, hashes, historial, diff y reversión como versión nueva.
- Enlaces validados a prompts, skills, suites, sesiones, artefactos y entradas; relaciones de sustitución, contradicción, dependencia y derivación.
- Migración 8 con perfiles, tipos, entradas, versiones, enlaces, relaciones, importaciones, paquetes, envíos, usos, propuestas, análisis e índice de búsqueda.
- Búsqueda determinista con FTS5 opcional y alternativa sobre tablas normales; ranking explicable por coincidencia, tipo, estado y vigencia.
- Paquete de contexto con presupuesto de caracteres/tokens, vista previa exacta, aprobación, hash, inclusión/exclusión de entradas y resumen de omisiones.
- Barrera de privacidad: solo un paquete aprobado llega al proveedor; modo `never_send`, enmascarado de secretos y registro auditable de envíos.
- Importación segura de `.md`/`.txt` con límites, UTF-8, detección de binarios, symlinks, duplicados por hash, informe y recuperación compensada.
- Detección de obsolescencia por fuente, revisión manual y exportación Markdown con `INDEX.md` y manifiesto verificable.
- Análisis determinista y análisis IA opcional de conocimiento con validación, descarte de referencias y origen por hallazgo.
- Propuestas de retroalimentación deterministas y asistidas por IA, aceptadas o rechazadas de forma explícita.
- Precarga de la especificación como inferida con `knowledge_entry_id`, detección de contradicciones y trazabilidad de paquetes/entradas usadas.
- TUI completa de Project Knowledge: proyectos, editor, importación, búsqueda, historial, política, paquetes, análisis, propuestas, envíos y exportación.
- Controles visibles de contexto en Prompt Engineering, Skill Creation, Skill Optimization y Skill Suite Management.
- Codec público de manifiesto de skill reutilizado por Skill Architect, Skill Optimizer y Suite.

### Cambiado

- Versión del proyecto a 0.8.0.
- Project Knowledge deja de ser una sección pendiente; todas las secciones del menú son funcionales.
- Los `except` de rollback/reconciliación de suites se acotan a errores esperados y los casos excepcionales se registran.
- Los errores de proveedor de conocimiento se normalizan como `KnowledgeError`; los hallazgos IA se filtran contra el paquete y la suite real.

### Corregido

- La aprobación y el envío comparan el hash del texto previsualizado; una modificación posterior bloquea el envío.
- Las entradas archivadas permanecen indexadas para filtros explícitos, pero se excluyen del contexto y de la búsqueda por defecto.
- La UI de entradas y diffs enmascara secretos sin destruir el contenido original al guardar una edición no modificada.
- La reconciliación de importaciones archiva las entradas creadas por un trabajo interrumpido y marca el trabajo como fallido.
- Los borrados de proyecto son lógicos y no eliminan prompts, skills o suites compartidos.

### Seguridad

- Todo contenido de conocimiento se trata como datos no confiables y nunca se ejecuta.
- El conocimiento solo sale a un proveedor mediante un paquete aprobado, con vista previa, hash y registro de envío.
- Los secretos se enmascaran en UI, logs, SQLite de trabajo, índice, paquetes y proveedor.
- El modo `never_send` bloquea el envío aunque el paquete esté aprobado.
- La exportación exige confirmación de sobrescritura, usa backup y verifica hashes.

### Pruebas

- 447 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 8 desde el esquema 7 con datos y recuperación de importaciones interrumpidas.
- Corpus de tres proyectos, contenido adversarial, pruebas de privacidad con proveedor espía y smoke headless de Project Knowledge.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.7.0] - 2026-12-14

### Añadido

- Skill Suite Architect: definición versionada de suites con miembros, pins, roles, responsabilidades, dependencias, contratos, interfaces y convenciones.
- Migración 7: `skill_suites`, `skill_suite_versions`, `skill_suite_reviews`, `skill_suite_impacts` y `skill_suite_changes`.
- Grafo determinista con ciclos canónicos, orden topológico, dependencias directas/indirectas, huérfanos y puntos únicos de fallo.
- Validación conjunta de IDs, pins, colisiones, contratos, interfaces, convenciones, responsabilidades, dependencias en texto, linter individual y propagación de seguridad.
- Impacto determinista sobre propuestas aceptadas con clasificación `compatible`, `potentially_incompatible` e `incompatible`, contratos/convenciones tocados y revalidación simulada.
- Change sets coordinados todo-o-nada con versión nueva de suite, rollback compensado y reconciliación de estados interrumpidos.
- Exportación a directorios OpenCode más `pse-suite.json`, con backup, restauración y verificación SHA-256 de ida y vuelta.
- TUI de Skill Suite Management: lista, creación, workspace, editor JSON, validación, impacto, change sets, aplicación, exportación, reversión e historial.
- Análisis IA opcional de estructura, revisión e impacto con filtrado de referencias inexistentes y descarte de salidas inválidas.
- Corpus de suites defectuosas y sanas, adversariales de IA, escenarios de impacto, recuperación y smoke headless.
- Aviso explícito de secretos en el informe de importación de skills.

### Cambiado

- Versión del proyecto a 0.7.0.
- Skill Suite Management deja de ser una sección pendiente.
- `quality.py` y las operaciones de propuestas del Optimizer se dividen en módulos cohesivos sin cambiar la API pública.
- Se divide el análisis de suites en orquestación (`analysis.py`) y reglas deterministas (`analysis_rules.py`).
- La TUI de suites se separa en lista, workspace y editores para evitar módulos monolíticos.

### Corregido

- Canonicalización de ciclos del grafo: se eliminan duplicados y se cierra cada ciclo con su nodo inicial real.
- La clasificación de impacto usa el resultado de `impact_classification`; antes se calculaba y se descartaba.
- Un fallo tardío del change set restaura la definición de suite, elimina la versión de suite recién creada y devuelve las propuestas a `accepted`.
- La exportación por defecto de la TUI crea el directorio `exports/` antes de publicar y conserva el destino si la escritura falla.
- El contexto IA de suites y los hallazgos devueltos por el modelo se redactan antes de persistirse o enviarse.
- El contexto IA se acota con `suite_analysis_max_context_chars` y se filtran autodependencias y autointerfaces sugeridas.

### Seguridad

- El contenido de las skills se trata como datos y nunca se ejecuta.
- Los secretos se enmascaran en UI, logs, SQLite de trabajo y proveedor.
- La IA no puede introducir miembros, contratos ni dependencias que no existan en la suite.
- La exportación exige confirmación de sobrescritura y restaura el destino si la publicación falla.

### Pruebas

- 390 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 7 desde el esquema 6 con datos, sin modificar migraciones anteriores.
- Smoke UI de suite: crear, añadir miembro, validar, impacto, change set, aplicar, exportar, revertir e historial.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.6.0] - 2026-12-12

### Añadido

- Skill Optimizer: importación segura de directorios y `SKILL.md` suelto, con informe, límites, hashes y sin seguir symlinks.
- Copia compuesta versionada e inmutable en v1, detección de duplicados/cambios y reimportación sin sobrescritura.
- Migración 6: `sessions.role`, `skill_imports`, `skill_analyses` y metadatos de preservación en propuestas.
- Análisis determinista ampliado: estructura, ambigüedad, contradicciones, redundancia, responsabilidades, dependencias y seguridad.
- Análisis IA validado con descarte de ubicaciones falsas, reparación acotada, deduplicación y defensa contra inyección.
- Propuestas con categoría, impacto, riesgo, obsolescencia, solapamiento y confirmación explícita de alto impacto.
- Aplicación atómica como versión nueva, revalidación con confirmación de regresión y comparación con el original.
- Exportación con confirmación reforzada del directorio de origen y verificación de ida y vuelta.
- Recuperación de importaciones y análisis interrumpidos.
- TUI de Skill Optimization: lista, importador con vista previa, workspace, filtros, propuestas, comparación y exportación.
- Corpus de cinco skills defectuosas, pruebas adversarias y escenarios de importación.

### Cambiado

- Versión del proyecto a 0.6.0.
- Skill Optimization deja de ser una sección pendiente.
- El frontmatter de skills se documenta según la verificación de OpenCode: opcional, con ID derivado de la ruta.
- El workspace de Prompt y Skill Creation reutiliza componentes de presentación compartidos.

### Seguridad

- El contenido importado se trata como datos y nunca se ejecuta; test de arquitectura ampliado.
- Los secretos se enmascaran en UI, logs, hallazgos y contexto enviado al proveedor.
- Exportar al directorio original exige confirmación explícita.
- Las propuestas que debilitan seguridad o cambian metadatos protegidos requieren confirmación.

### Pruebas

- 355 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 6 desde el esquema 5 con datos, corpus de skills, adversariales y smoke headless de Skill Optimization.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.5.0] - 2026-12-12

### Añadido

- Skill Architect: entrevista propia con dimensiones y secciones de skill, suficiencia determinista y persistencia por turno.
- Generación estructurada de skills con validación de secciones, cobertura, rutas, recursos y scripts inertes.
- Artefacto compuesto versionado atómicamente en `skills/<session_id>/manifest.json`, con hash por archivo.
- Linter determinista de estructura, cobertura, trazabilidad, duplicación, placeholders, secretos y riesgos en scripts.
- Revisión combinada (linter + IA), propuestas con diff, detección de obsolescencia/solapamiento y revalidación.
- Exportación a archivos editables `SKILL.md` + `references/`, `templates/` y `scripts/`, con confirmación de sobrescritura.
- Migración 5: `sessions.kind` y tablas `skill_generations`, `skill_reviews`, `skill_proposals` y `skill_iterations`.
- Recuperación de generaciones e iteraciones de skill interrumpidas.
- `SkillCreationScreen` y `SkillWorkspaceScreen` en la TUI, con generación, revisión, propuestas, aplicación, exportación e historial.
- Proveedor `fake` determinista para entrevista, generación y revisión de skills.

### Cambiado

- Versión del proyecto a 0.5.0.
- `SessionKind` distingue sesiones de prompt y de skill; las sesiones antiguas siguen siendo `prompt`.
- El menú principal habilita **Skill Creation** y conserva el flujo de Prompt Engineering.

### Seguridad

- Los scripts de skill se tratan como datos y nunca se ejecutan.
- Las rutas de recursos se validan contra traversal y nombres reservados.
- La exportación rechaza archivos, symlinks y sobrescritura sin confirmación explícita.
- La edición manual del manifiesto se adopta como versión nueva; no se sobrescribe silenciosamente.

### Pruebas

- 305 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 5 desde el esquema 4, escenarios de referencia, pruebas adversarias y smoke de la TUI de skill.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.4.0] - 2026-12-12

### Añadido

- Generación de prompts desde una especificación cerrada, con salida JSON validada, reparación acotada y error normalizado.
- Plantilla de secciones versionada como recurso y trazabilidad sección → elementos de especificación.
- Advertencias por elementos inferidos o pendientes y bloqueo de pendientes como hechos.
- Linter determinista de estructura, longitudes, marcadores, variables, duplicación, contradicciones y seguridad.
- Revisión IA con validación de ubicaciones, descarte de hallazgos inválidos e informe combinado con origen.
- Propuestas de optimización con diff, aceptación/rechazo, detección de propuestas obsoletas o ambiguas y solapamientos.
- Aplicación atómica como nueva versión, revalidación determinista y límite configurable de iteraciones.
- Detección de edición externa y adopción explícita como versión nueva.
- Exportación a ruta elegida, con validación de directorio/symlink y sin sobrescritura silenciosa.
- Migración 4 para generaciones, informes, propuestas e iteraciones, probada desde el esquema 3 con datos.
- Reconciliación al arrancar para generaciones e iteraciones interrumpidas.
- Workspace de prompt en la TUI: generar, revisar, proponer, aceptar/rechazar, aplicar, exportar, historial y cancelación.
- `fake` determinista para generación y revisión, con guiones por escenario.
- Refactor del motor de entrevista en módulos cohesivos (`base`, `validation`, `prompting`, `turn_operations`, `state_operations`, `markdown`).

### Cambiado

- Versión del proyecto a 0.4.0.
- Prompt Engineering incluye el flujo completo de Prompt Architect (F5 desde una entrevista cerrada).
- El proveedor de prompt se construye al arrancar sin hacer peticiones; la UI muestra el proveedor activo.

### Seguridad

- El modelo solo propone JSON; la aplicación valida referencias, secciones, cobertura y transiciones.
- Los datos de especificación y prompt se escapan antes de entrar en las plantillas.
- El linter marca secretos, comandos y exfiltración como advertencias; el contenido nunca se ejecuta.
- La exportación rechaza directorios, symlinks y sobrescritura sin confirmación explícita.
- La edición manual no destruye historial: se adopta como versión nueva.

### Pruebas

- 278 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 4 desde el esquema 3, escenarios de referencia, pruebas adversarias y smoke completo de la TUI.
- Reflection Beam real: no verificado por ausencia de clave.

## [0.3.0] - 2026-12-11

### Añadido

- Motor de entrevista adaptativa del Prompt Architect con sesiones, turnos, preguntas, contradicciones y cambios persistidos.
- `SpecificationItem` con dimensión, confianza y turno de origen; dimensiones configurables como datos y reglas de transición.
- Suficiencia determinista por cobertura obligatoria, contradicciones abiertas y pendientes críticos; cierre forzado como "cerrada con pendientes".
- Contrato `InterviewModelOutput` con Pydantic, reparación acotada y validación semántica en la aplicación.
- Puerto `InterviewModel` y adaptador `ProviderInterviewModel` sobre el proveedor de IA existente.
- Plantillas versionadas como recursos del paquete, idioma configurable y contexto mínimo con historial acotado.
- Persistencia atómica por turno, turnos fallidos reintentables, trazabilidad de proveedor/modelo/tokens/request id y reanudación.
- Especificación guardada como Markdown versionado mediante `ArtifactStore`; no se genera el prompt final.
- Migración 3 (`interview_sessions`, `interview_turns`, `interview_questions`, `interview_contradictions`) desde el esquema 2 con datos.
- Pantalla **Prompt Engineering**: lista de sesiones, nueva entrevista con idea multilínea, conversación y panel de especificación en vivo, actividad/cancelación, confirmación/rechazo, reintento, guardado y cierre.
- Configuración `PSE_INTERVIEW_LANGUAGE`, `PSE_INTERVIEW_HISTORY_LIMIT`, `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` y `PSE_INTERVIEW_MAX_CRITICAL_PENDING`.

### Cambiado

- Versión del proyecto a 0.3.0.
- El menú muestra Prompt Engineering como disponible; el resto de módulos funcionales sigue pendiente.
- El proveedor de entrevista se construye al arrancar sin hacer peticiones; si falta la clave, la UI lo indica y permite reintentar la configuración.
- El proveedor fake incorpora un guion determinista de entrevista activado por la marca `PSE_INTERVIEW`.

### Seguridad

- El modelo solo propone JSON; la aplicación valida referencias, dimensiones, transiciones y protege los ítems confirmados.
- El contenido de usuario y modelo se escapa para que no pueda cerrar los delimitadores estructurales del prompt.
- El contexto enviado se limita a idea, especificación, preguntas/contradicciones abiertas e historial acotado.
- Los turnos fallidos conservan el mensaje del usuario sin aplicar propuestas inválidas.
- La UI muestra errores seguros; el detalle queda en el log redactado.

### Pruebas

- 238 tests pasados en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura del 95 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- Migración 3 probada desde el esquema 2 con datos; flujo completo de Prompt Engineering en TUI headless.

## [0.2.0] - 2026-12-11

### Añadido

- `ArtifactStore` con archivos canónicos, snapshots inmutables, SHA-256, tamaño, autor, origen y motivo.
- Protocolo de escritura con temporales, `os.replace`, journal y reconciliación al arrancar.
- Detección de archivos ausentes/modificados y protección contra overwrite silencioso.
- Diff textual read-only y reversión como nueva versión con referencia a la versión origen.
- `Page[T]` y paginación en puertos/repositorios; `update`/`delete` de agregados.
- `SpecificationState` persistido por sesión y `SessionRecoveryService`.
- Migración 2 (columnas de versión y `session_specifications`) desde el esquema de Fase 1.
- History & Versions en la TUI: artefactos, versiones, contenido y diff, con estados vacíos y errores de integridad.
- Hook privado de Textual encapsulado en `interface/textual_compat.py`, con test de contrato y fallback.
- `uv.lock`, workflow de CI por matriz Python 3.11–3.14 y documentación de reproducibilidad.
- Script manual `scripts/create_demo_data.py` para datos de demostración aislados.
- Validación completa en Python 3.11, 3.12, 3.13 y 3.14.

### Cambiado

- Versión del proyecto a 0.2.0.
- Listados de repositorios devuelven `Page` en lugar de listas completas.
- `ArtifactVersion` añade `size_bytes`, `author` y `origin`.
- Menú: History & Versions deja de ser pendiente; el resto de módulos sigue pendiente.
- `Settings`/UI de error permiten volver desde errores de History.

### Seguridad

- Rutas de artefactos resueltas y comprobadas contra la raíz; rechazo de symlinks que escapan.
- Journals y snapshots no registrados se eliminan o cuarentenan, nunca se ejecutan.
- La UI muestra mensajes seguros; el detalle queda en el log redactado.
- El historial no se destruye: las versiones son append-only.

### Pruebas

- 192 tests pasados en cada una de las cuatro versiones de Python.
- Cobertura del 94 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- CI preparada, no ejecutada ni publicada.

## [0.1.0] - 2026-12-11

### Añadido

- Arquitectura modular `domain`, `application`, `infrastructure`, `intelligence`, `interface` con `bootstrap` como raíz de composición.
- Configuración Pydantic Settings con precedencia documentada, rutas multiplataforma, `SecretStr` y resumen enmascarado.
- Logging rotado a archivo, consola opt-in en `stderr` y formatter de redacción de secretos.
- Jerarquía de errores PSE, pantalla de error global en Textual y cierre limpio de SQLite.
- Modelos de dominio: `Project`, `Session`, `Artifact`, `ArtifactVersion`, `SpecificationItem` y `SpecificationState`.
- Puertos de repositorio con `Protocol` y adaptadores SQLite para proyectos, sesiones, artefactos y versiones.
- SQLite con claves foráneas, WAL, `synchronous=FULL`, transacciones `BEGIN IMMEDIATE` y migraciones versionadas idempotentes.
- Abstracción de proveedores de IA, registro, proveedor `fake` determinista y adaptador de Reflection Beam sin streaming.
- TUI con menú de siete secciones, navegación por teclado, pantallas de pendiente y Settings con secretos enmascarados.
- Tests unitarios, integración SQLite real y tests de TUI con pilot.
- Documentación de arquitectura, configuración, Reflection Beam, dominio, decisiones, roadmap, calidad y pendientes.

### Seguridad

- El proveedor por defecto es `fake`; no se realizan llamadas externas en Fase 1.
- Las claves se leen de entorno/`.env`, no se guardan en SQLite y se enmascaran en logs y pantallas.
- Las rutas de artefactos se validan para impedir escapes del directorio.
- El contenido importado se trata como datos y nunca se ejecuta.

### Pruebas

- 115 tests pasados.
- Cobertura del 94 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
