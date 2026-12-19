# Decisiones de arquitectura (ADR)

[English](../DECISIONS.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

## ADR-001: Aplicación local de terminal

**Estado:** Aceptada.

Se construye una TUI local, no un servicio web alojado. El flujo es personal y centrado en archivos; un servicio web añadiría despliegue y operación sin una necesidad demostrada.

## ADR-002: Textual para la TUI

**Estado:** Aceptada.

Textual permite pantallas, widgets, navegación y workflows interactivos con una experiencia de terminal rica. Se fijó inicialmente `textual>=1.0,<2.0` con 1.0.0; tras la evaluación de la Fase 9.1 el rango vigente es `textual>=8.2.8,<9.0` (ADR-046).

## ADR-003: Python 3.11 o superior

**Estado:** Aceptada.

Python ofrece el ecosistema adecuado para IA, datos estructurados y TUI. La implementación se valida en Python 3.11, 3.12, 3.13 y 3.14 dentro del rango permitido.

## ADR-004: SQLite para metadatos y sistema de archivos para artefactos

**Estado:** Aceptada.

SQLite guarda estado de aplicación, sesiones, relaciones, versiones y referencias. Los prompts y skills son archivos normales, legibles y portables. El estado durable y los artefactos del usuario son responsabilidades distintas.

## ADR-005: Frontera de IA independiente del proveedor

**Estado:** Aceptada.

El dominio y la aplicación no conocen SDKs ni formatos de proveedor. `intelligence` define un contrato neutral y un registro de proveedores; Reflection Beam es el primer adaptador real y `fake` el proveedor local determinista.

## ADR-006: Gestión de suites como concepto de primera clase

**Estado:** Aceptada; implementada en la Fase 7 (ver ADR-031 a ADR-034).

Las suites, dependencias y contratos compartidos se modelan explícitamente para que una modificación pueda analizarse en conjunto. En Fase 1 solo se reservó el espacio conceptual; la Fase 7 implementa el grafo, la validación conjunta, el impacto y los change sets.

## ADR-007: Proveedor `fake` por defecto y Reflection opt-in

**Estado:** Aceptada.

El valor por defecto de `PSE_AI_PROVIDER` es `fake`. Evita llamadas externas accidentales, permite arrancar sin credenciales y hace deterministas los tests. Reflection se habilita explícitamente con `PSE_AI_PROVIDER=reflection` y `PSE_AI_API_KEY`. El arranque no instancia ningún proveedor.

**Alternativa descartada:** usar Reflection por defecto. Habría hecho que una clave ausente pareciera un fallo de arranque y aumentado el riesgo de envíos no deliberados.

## ADR-008: Configuración con Pydantic Settings y precedencia explícita

**Estado:** Aceptada.

Se usa `pydantic-settings` porque el proyecto ya incluía Pydantic y se necesita validación tipada, `SecretStr`, lectura de entorno/`.env` y un archivo TOML opcional. La precedencia es: constructor > entorno > `.env` > TOML > defaults. `PSE_CONFIG_FILE` selecciona el TOML; `./pse.toml` se usa solo si existe. Los secretos nunca se persisten.

## ADR-009: SQLite con transacciones explícitas y migraciones versionadas

**Estado:** Aceptada.

Una conexión `aiosqlite` por proceso, `foreign_keys=ON`, WAL, `synchronous=FULL`, `busy_timeout` y `BEGIN IMMEDIATE` para escrituras. Las migraciones se ejecutan en una transacción única y se registran en `schema_migrations`; son idempotentes y detectan esquemas futuros o huecos.

**Alternativa descartada:** usar un ORM. Para el esquema mínimo añade complejidad y acoplamiento sin resolver nada que SQL parametrizado no resuelva.

## ADR-010: Puertos con `Protocol` y adaptadores SQLite

**Estado:** Aceptada.

Los repositorios de aplicación son `Protocol` estructurales. Los adaptadores SQLite implementan esos contratos sin que el dominio importe SQLite. Se demuestran con proyectos, sesiones, artefactos, versiones y especificaciones, incluyendo update/delete, paginación, round-trip y reconexión.

## ADR-011: Hook de errores de Textual 1.x

**Estado:** Aceptada con riesgo controlado.

Textual 1.x enruta las excepciones no controladas a `App._handle_exception`, que por defecto cierra la aplicación. La Fase 2 encapsula el hook en `interface/textual_compat.py`: `PSEApp` no conoce el nombre privado, un test de contrato falla con un mensaje explícito si desaparece o cambia la firma, y si el handler de la pantalla falla se usa `App.panic` como fallback. Al actualizar a Textual 2.x habrá que revisar y probablemente retirar este módulo.

## ADR-012: Alcance estricto de Fase 1 y nomenclatura de capas

**Estado:** Aceptada.

No se implementan skills, optimización de skills, suites ni migración/importación. Se conserva el nombre `interface/` del scaffold en lugar de introducir `ui/`. La "Fase 1: cimentación técnica" del contrato corresponde a "Phase 0 — Repository foundation"; la Fase 2 añade almacén versionado; la Fase 3 el motor de entrevista; la Fase 4 la generación, revisión y optimización de prompts. Skill Architect y siguientes siguen pendientes.

## ADR-013: Actualización, borrado y paginación

**Estado:** Aceptada.

Los puertos tienen `update` y `delete` para proyectos, sesiones y artefactos; las especificaciones usan `save`/`delete` tipo upsert. Los listados usan `Page[T]` con `items`, `total`, `limit`, `offset` y `has_more`, validados entre 1 y 200 elementos. Se descartó devolver listas completas: la UI y la recuperación deben poder acotar trabajo y mostrar totales.

Las versiones de artefacto son **append-only** y no exponen update/delete. Es una excepción deliberada para garantizar que el historial no se destruya; la reversión crea una nueva versión. El borrado de agregados existe a nivel de repositorio, pero `ArtifactStore` y la UI no borran historial.

## ADR-014: Almacén de artefactos con journal y reconciliación

**Estado:** Aceptada.

Los archivos son la fuente de contenido; SQLite guarda referencias y metadatos. Cada versión tiene un snapshot inmutable y el artefacto canónico se publica con `os.replace`. El orden es: temporales + `fsync`, journal, snapshot, transacción SQLite, archivo canónico, borrado del journal. La reconciliación al arrancar completa publicaciones pendientes o elimina snapshots no registrados; los archivos internos no registrados se cuarentenan, no se borran silenciosamente.

**Alternativas descartadas:** guardar el contenido en SQLite (peor portabilidad y exportación); borrar el archivo anterior antes del commit (pérdida de datos); confiar en una transacción archivo/BD inexistente sin journal.

## ADR-015: Especificación por sesión y recuperación sin IA

**Estado:** Aceptada.

`session_specifications` guarda `SpecificationState` serializado y `updated_at`, con FK y borrado en cascada. `SessionRecoveryService` lista sesiones paginadas y devuelve sesión + especificación. La Fase 3 reutiliza esta base y añade la entrevista persistente en tablas propias; la recuperación sigue siendo la única forma de cargar una sesión.

## ADR-016: Lockfile y CI con matriz Python

**Estado:** Aceptada.

Se genera `uv.lock` con `uv 0.13.14` y la CI sincroniza con `uv sync --frozen --extra dev` en Python 3.11–3.14, ejecutando tests, ruff, format y mypy. El workflow es la única configuración de CI y no se ha ejecutado ni publicado desde este entorno.

## ADR-017: Iteración read-only en History & Versions

**Estado:** Aceptada.

La primera UI de History es de solo lectura y compara una versión con la anterior mediante `difflib`. No se añade un editor, selección arbitraria de pares ni botón de reversión para mantener el alcance. La reversión está en `ArtifactStore` con tests y queda como pendiente de UI.

## ADR-018: Puerto de entrevista propiedad de la aplicación

**Estado:** Aceptada.

La aplicación define `InterviewModel`, `InterviewModelRequest` y `InterviewModelResponse` en `application/interview/ports.py`. `intelligence/interview_model.py` adapta el `AIProvider` existente a ese puerto. Así la capa de aplicación no importa inteligencia, el motor se prueba con un modelo guionizado sin red y el proveedor puede sustituirse sin tocar el dominio ni los casos de uso.

**Alternativa descartada:** acoplar el motor directamente a `AIProvider`. Habría mezclado el contrato de chat de bajo nivel con el contrato semántico de la entrevista.

## ADR-019: El modelo propone JSON y la aplicación lo valida y aplica

**Estado:** Aceptada.

Cada turno se valida en dos niveles: Pydantic (`InterviewModelOutput`, campos estrictos, límites y UUIDs) y reglas semánticas de la aplicación (referencias existentes, dimensiones, transiciones, protección de ítems confirmados, contradicciones y preguntas). Un JSON inválido o una propuesta semánticamente inválida se repara como máximo `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` veces. Si se agota, el turno de usuario se conserva y se registra un turno fallido reintentable.

El modelo nunca escribe directamente en SQLite, nunca confirma ítems y nunca decide el cierre.

## ADR-020: Suficiencia determinista y dimensiones como datos

**Estado:** Aceptada.

Las dimensiones viven en `domain/specification.py` como datos (`DimensionDefinition`) y la suficiencia se calcula con cobertura confirmada de dimensiones obligatorias, contradicciones abiertas y pendientes críticos. `sufficiency_suggested` del modelo solo se muestra. El usuario puede cerrar antes; la sesión queda `completed` con `closure_reason="closed_with_pending"` y el artefacto recoge los pendientes.

**Alternativa descartada:** confiar el cierre a la sugerencia del modelo. Habría hecho el resultado no reproducible y difícil de auditar.

## ADR-021: Plantillas versionadas, contexto mínimo y especificación Markdown

**Estado:** Aceptada.

Los prompts del sistema y de turno viven como recursos del paquete (`prompts/system_v1.md`, `prompts/turn_v1.md`), se cargan con `importlib.resources` y se sustituyen con `string.Template`. El contexto se limita a idea inicial, especificación completa, dimensiones, preguntas/contradicciones abiertas e historial acotado. La salida de la entrevista se guarda como especificación Markdown versionada; **no se genera el prompt final** en esta fase.

El proveedor fake incluye un guion determinista de tres respuestas para tests y demostración; no pretende simular un modelo real.

## ADR-022: División del motor de entrevista en módulos cohesivos

**Estado:** Aceptada.

`application/interview/engine.py` queda como fachada de `InterviewService`; la construcción y helpers están en `base.py`, la validación semántica en `validation.py`, el renderizado en `prompting.py`, el Markdown en `markdown.py`, los turnos en `turn_operations.py` y las transiciones en `state_operations.py`. Ningún módulo supera ~310 líneas. La API pública y el comportamiento se conservan; los tests existentes pasan sin cambios de contrato.

**Alternativa descartada:** dejar el archivo monolítico y añadir la generación de prompts en el mismo módulo. Habría superado las 1.500 líneas y mezclado dos flujos.

## ADR-023: Generación desde una especificación cerrada con contrato estructurado

**Estado:** Aceptada.

La generación exige una sesión completada y, si la suficiencia es falsa, un cierre explícito con pendientes. El modelo devuelve secciones con `item_ids`; la aplicación valida claves, obligatoriedad según dimensiones confirmadas, referencias, pendientes y cobertura. La plantilla y sus secciones son datos versionados. La traza se guarda en SQLite, no se incrusta en el Markdown.

**Alternativa descartada:** generar un prompt libre en Markdown sin contrato. No permitiría validar cobertura, reparar errores ni auditar la trazabilidad.

## ADR-024: Linter determinista conservador y revisión IA separada

**Estado:** Aceptada.

El linter cubre estructura, longitudes, marcadores, variables, duplicación, contradicciones simples, seguridad y cobertura. No pretende sustituir la revisión semántica. La revisión IA devuelve hallazgos con ubicación exacta; los que referencian secciones o fragmentos inexistentes se descartan y se informa del descarte. Ambos se combinan con `source` por hallazgo.

**Alternativa descartada:** usar solo el modelo para decidir si el prompt es válido. Habría hecho el resultado no reproducible y difícil de auditar.

## ADR-025: Optimización como propuestas con aplicación atómica y reconciliación

**Estado:** Aceptada.

Cada propuesta conserva texto original, propuesto, justificación y hallazgos. Solo se aplican propuestas aceptadas; se exige que el original aparezca una vez y no haya solapamientos. Antes de publicar la versión se registra una iteración `pending` con el hash esperado; tras el commit de `ArtifactStore` se marca aplicada. Al arrancar, una iteración pendiente se completa si el hash coincide o se marca fallida. La edición manual se adopta como nueva versión, nunca se sobrescribe.

## ADR-026: Modelo interno de skill y exportador OpenCode como adaptador

**Estado:** Aceptada.

La skill se representa como manifiesto JSON canónico propio (`pse-skill-manifest`) con archivos, hashes y tipos; el `ArtifactStore` versiona el conjunto de forma atómica. La exportación traduce ese modelo a la estructura documentada de OpenCode (`<skill-id>/SKILL.md` con frontmatter y recursos relativos). No se añade PyYAML: el frontmatter se serializa con strings JSON válidos y el linter valida solo las estructuras que PSE controla. Así, un cambio de formato de destino se resuelve en el exportador sin tocar entrevista, generación, revisión o persistencia.

**Alternativa descartada:** guardar directamente el Markdown de OpenCode como fuente de verdad. Habría acoplado el dominio al formato externo y dificultado el versionado, la validación por archivo y la detección de ediciones externas.

## ADR-027: Importación de skills como copia versionada y solo lectura

**Estado:** Aceptada.

El Optimizer nunca edita el directorio importado. Escanea la ruta sin seguir symlinks, valida límites, codificación y nombres, y guarda una copia compuesta en el `ArtifactStore` con origen `imported`. La versión 1 es inmutable. Reimportar compara hashes: mismo contenido reutiliza la sesión; contenido distinto crea versión o sesión nueva. El original solo cambia con `confirm_original_overwrite=True`.

**Alternativa descartada:** trabajar directamente sobre el directorio original. Habría hecho imposible garantizar integridad, rollback y comparación segura.

## ADR-028: Sesión de optimización mediante `role`

**Estado:** Aceptada.

La migración 5 fijó `CHECK (sessions.kind IN ('prompt','skill'))`. Para no reconstruir la tabla `sessions` y todas sus claves foráneas, la Fase 6 añade `sessions.role` (`interview`/`skill_optimization`) en la migración 6. Las sesiones importadas usan `kind=skill` y `role=skill_optimization`, sin fila de entrevista, por lo que no aparecen en Skill Creation.

**Alternativa descartada:** ampliar el `CHECK` con una reconstrucción de tabla. Se consideró más arriesgada para una migración incremental y no aportaba comportamiento adicional.

## ADR-029: Análisis IA con datos no confiables y validación local

**Estado:** Aceptada.

El contenido importado se trata como datos y se envía delimitado, escapado y recortado. El prompt declara explícitamente que las instrucciones internas no deben seguirse. La salida Pydantic se valida contra archivos, citas y líneas reales; las ubicaciones falsas se descartan. Los secretos se enmascaran antes de enviar y en la UI. Si la IA falla, se conserva el informe determinista.

**Alternativa descartada:** confiar en que el modelo ignore pasivamente las instrucciones de la skill. No es demostrable ni testeable.

## ADR-030: Propuestas con preservación y revalidación

**Estado:** Aceptada.

Las propuestas conservan hash base, impacto, riesgo y banderas de confirmación. El código comprueba que no se elimine una restricción de seguridad ni se cambien nombre/descripción sin marcar cambio de comportamiento. La aplicación se hace como versión nueva, con iteración pendiente y revalidación; una puntuación peor exige confirmación. Las propuestas de alto impacto requieren confirmación individual.

**Alternativa descartada:** aplicar diffs generados por IA directamente. Habría permitido degradar restricciones de seguridad sin una barrera determinista.

## ADR-031: Suites como definiciones JSON versionadas

**Estado:** Aceptada.

La suite se persiste como una definición JSON canónica validada por Pydantic y
un snapshot inmutable por versión. Editar, revertir o aplicar un cambio crea una
versión nueva; nunca se sobrescribe una versión anterior. Los miembros guardan
`generation_id`, `artifact_id` y un pin opcional. Se descartó guardar las suites
en archivos sueltos: la composición necesita claves foráneas, consultas y
reconciliación con el resto del dominio.

**Alternativa descartada:** un `SKILL.md` de suite autoinstalable. OpenCode no
reconoce composiciones y mezclar manifiestos con skills habría hecho ambigua la
exportación.

## ADR-032: Verificación conjunta determinista y IA acotada

**Estado:** Aceptada.

El grafo, los contratos, las interfaces, las convenciones, las responsabilidades
y el linter individual se evalúan en código. La IA puede sugerir estructura y
añadir hallazgos semánticos, pero se filtran contra miembros y contratos reales
y nunca emiten el veredicto. La clasificación de impacto también la decide el
código a partir de errores, advertencias y la revalidación simulada.

**Alternativa descartada:** confiar el veredicto al modelo. No sería
reproducible, auditable ni testeable de forma determinista.

## ADR-033: Cambios coordinados con rollback compensado

**Estado:** Aceptada.

Los change sets aplican versiones nuevas de skill en orden y después actualizan
la suite. Si falla un paso, se revierten las versiones ya guardadas y el change
set queda `failed`. Al arrancar, los estados `applying` se reconcilian
intentando revertir cada versión anterior. No se usa una transacción única de
SQLite porque las versiones viven en archivos del `ArtifactStore`.

**Alternativa descartada:** aplicar cambios parciales y dejar la suite
inconsistente. El requisito es todo-o-nada con historial conservado.

## ADR-034: Exportación con manifiesto PSE separado

**Estado:** Aceptada.

La suite se exporta como `<destino>/<skill-id>/SKILL.md` más recursos y un
`pse-suite.json` en la raíz, fuera de las skills. El manifiesto describe
miembros, versiones, hashes, dependencias, contratos, interfaces y
convenciones. OpenCode puede registrar las skills exportadas, pero PSE no las
instala ni modifica su configuración. La publicación usa un directorio temporal
y backup para no dejar un destino a medias.

**Alternativa descartada:** incluir el manifiesto de suite dentro de cada
`SKILL.md`. Duplicaría datos y rompería la portabilidad de las skills.

## ADR-035: Entradas de conocimiento como artefactos Markdown versionados

**Estado:** Aceptada.

Cada entrada se guarda como Markdown en el `ArtifactStore` y sus metadatos,
hashes, estado, vigencia, enlaces y versiones viven en SQLite. Editar, revertir
o aceptar una propuesta crea una versión nueva; nunca se sobrescribe una versión
anterior. Se reutiliza el journal, integridad y diff existentes en lugar de
inventar otro almacén.

**Alternativa descartada:** contenido en una columna SQLite. Perdía archivos
legibles, diff y exportación directa, y mezclaba datos con la base operativa.

## ADR-036: Búsqueda FTS5 opcional con alternativa determinista

**Estado:** Aceptada.

La búsqueda intenta crear FTS5; si SQLite no lo soporta o falla, usa la tabla
normal con `LIKE` y el mismo ranking determinista. Ambas rutas comparten
contrato, filtros, paginación y razones. El índice guarda texto enmascarado, no
contenido sensible. No se usan embeddings ni servicios externos.

**Alternativa descartada:** exigir FTS5 o añadir una base vectorial. La primera
reduce portabilidad; la segunda introduce privacidad, dependencia y latencia no
justificadas.

## ADR-037: Paquete de contexto aprobado como única vía al proveedor

**Estado:** Aceptada.

El conocimiento se selecciona con ranking explicable, se renderiza como datos no
confiables delimitados, se enmascara, se muestra en vista previa y se aprueba
con un hash. El envío exige confirmación, proyecto activo y `never_send=False`;
solo el servicio de contexto llama al modelo y cada intento queda auditado. El
texto enviado es el almacenado en el paquete, no una reconstrucción.

**Alternativa descartada:** añadir conocimiento directamente al prompt de cada
flujo. Habría hecho imposible demostrar qué salió, cuándo y con qué aprobación.

## ADR-038: Borrado lógico de proyectos y artefactos compartidos

**Estado:** Aceptada.

Archivar o eliminar un proyecto cambia el estado del perfil y marca sus entradas
como eliminadas, pero conserva la fila y no borra prompts, skills o suites del
`ArtifactStore`. Esos artefactos pueden pertenecer a varios proyectos y su
eliminación física queda fuera de esta fase.

**Alternativa descartada:** borrado físico en cascada. Habría destruido
artefactos compartidos y trazabilidad sin una política de retención explícita.

## ADR-039: IA de conocimiento solo con paquete aprobado

**Estado:** Aceptada.

El análisis y las propuestas asistidas por IA reciben únicamente el paquete
aprobado. La salida se valida con Pydantic, se descartan entradas/contratos
inexistentes, se enmascaran secretos y el origen `ai` queda visible. La
puntuación y el veredicto final se calculan en código.

**Alternativa descartada:** enviar todas las entradas del proyecto al modelo.
Contradice el principio de contexto mínimo y consentimiento explícito.


## ADR-040: Copia de seguridad consistente antes de migrar

**Estado:** Aceptada.

`pse` usa la API online de backup de SQLite, no una copia de archivos, para
obtener una imagen consistente aunque WAL tenga páginas pendientes. Antes de
aplicar migraciones pendientes sobre una base con esquema anterior, crea
`backups/pse-<timestamp>-pre-migration-vN.sqlite3`, verifica `integrity_check` y
rota las copias según `PSE_BACKUP_KEEP`. Si el backup falla, la migración no
comienza. La restauración verifica el origen, crea una copia `pre-restore` y
reemplaza la base solo con la aplicación detenida.

**Alternativa descartada:** copiar `pse.sqlite3` con el sistema de archivos.
Puede capturar un estado a medias entre la base y el WAL y no es verificable.
Desde la Fase 9.1 (ADR-045) el respaldo manual completo añade artefactos y
manifiesto; este backup de base se conserva para `--db-only` y para el paso
previo a migrar, que no toca archivos.

## ADR-041: Versión única y recursos empaquetados con Hatchling

**Estado:** Aceptada.

`src/pse/__init__.py` es la única fuente de versión; Hatchling la lee con
`[tool.hatch.version]` y los metadatos del wheel se generan desde ahí. Las
plantillas `.md` y `app.tcss` viven dentro del paquete, se cargan con
`importlib.resources` y un test construye wheel y sdist para comprobar que no
falta ningún recurso y que no se cuelan cachés, bases o logs.

**Alternativa descartada:** duplicar la versión en `pyproject.toml` y en el
paquete. Ya produjo metadatos obsoletos (`0.1.0`) frente a `pse --version`.

## ADR-042: Estabilidad por causa raíz, orden aleatorio y paralelización

**Estado:** Aceptada.

La suite se ejecuta con `pytest-randomly` y `pytest-xdist`. Las esperas de UI se
basan en condiciones observables, no en `sleep`; las carreras se corrigen en el
código (por ejemplo, serializando `_load` del listado de conocimiento y
restaurando la selección). No se usan reintentos ni `xfail` para ocultar fallos.
El criterio es 10 ejecuciones consecutivas en la versión principal y 3 en cada
una de las demás, con 0 fallos.

**Alternativa descartada:** aumentar timeouts y reintentar tests. Habría ocultado
un defecto real de la UI: tras una recarga concurrente, Archivar/Eliminar no
tenían selección y quedaban inertes.

## ADR-043: Diagnóstico de solo lectura y reparación explícita

**Estado:** Aceptada.

`pse doctor` abre SQLite con `mode=ro` y `query_only`, no crea directorios y solo
informa. La reconciliación de artefactos requiere `--repair` y confirmación
interactiva. Las credenciales se reportan como presentes/ausentes, nunca por
valor. La verificación real del proveedor es otro flag opt-in
(`--verify-provider`) y no forma parte de la suite.

**Alternativa descartada:** un `doctor` que "arregle todo" al arrancar. Mezcla
diagnóstico y escritura, y hace imposible distinguir un fallo de una reparación.

## ADR-044: Licencia MIT

**Estado:** Aceptada por el usuario.

El proyecto se distribuye bajo MIT con titular **Antonio Juan González-Conde
Abril** y año 2026. `pyproject.toml` declara `license = "MIT"` y
`license-files = ["LICENSE"]` (PEP 639, soportado por Hatchling 1.33.0); no se
añade clasificador `License ::` para no mezclarlo con la expresión SPDX. El
titular puede cambiarse editando `LICENSE` y el copyright si el usuario lo
decide.

**Alternativa descartada:** dejar la licencia sin declarar o usar la forma
clásica `{ file = "LICENSE" }`. La expresión SPDX es la forma vigente y
Hatchling 1.33.0 la emite como `License-Expression` y `License-File`.

## ADR-045: Respaldo completo en ZIP con manifiesto y restauración recuperable

**Estado:** Aceptada.

`pse backup` crea por defecto un único `.zip` portable con la instantánea online
de SQLite, los archivos de artefactos referenciados por esa instantánea y
`manifest.json` (formato, versión de app/esquema, fecha, tamaños, SHA-256 y
hashes registrados). La consistencia se comprueba comparando cada archivo con la
fila de la base; si una escritura concurrente los separa, se reintenta de forma
acotada y se falla sin producir un respaldo falso. Los journals transitorios no
se incluyen: el respaldo representa un punto de commit consistente y la
reconciliación se ejecuta tras restaurar.

La restauración valida formato, rutas, límites, hashes, integridad SQLite y
coherencia base/artefactos antes de tocar nada; crea un `pre-restore` completo,
sustituye con journal de recuperación y revierte al arrancar si se interrumpe.
Los respaldos antiguos `.sqlite3` y `--db-only` son parciales y se restauran con
aviso. Los respaldos previos a migración siguen siendo solo de base de datos
porque las migraciones no modifican archivos; se prueba explícitamente.

**Alternativas descartadas:** copiar el directorio `artifacts/` por separado
(no atómico ni autocontenido), un tar sin manifiesto (sin contraste de hashes ni
detección de inconsistencias) y cifrar los respaldos en esta fase (fuera de
alcance; queda documentado como pendiente de privacidad).

## ADR-046: Actualización de Textual a 8.2.8 con shim de tests

**Estado:** Aceptada tras evaluación aislada.

Se evaluó `textual==8.2.8` (última estable, 2026-06-30) en entornos desechables
con Python 3.11–3.14: 492 tests pasaban y 25 fallaban únicamente porque los
tests leían `Static.renderable`/`Label.renderable`, eliminado en Textual 6 a
favor de `.content`. El hook privado `App._handle_exception` conserva la firma
`(self, error)` y el contrato pasa. Con un fixture de sesión en
`tests/conftest.py` que expone el alias solo en tests, la suite pasa íntegra en
las cuatro versiones y el código de la aplicación no cambia. Se sube el rango a
`textual>=8.2.8,<9.0`; el mínimo anterior (1.0.0, 2024) queda fuera del rango
probado con el lock actual.

**Alternativas descartadas:** mantener `>=1.0,<2.0` (deja de recibir
correcciones y fija de hecho 1.0.0), o actualizar sin shim (25 fallos de tests
por una API eliminada).

## ADR-047: Acciones de CI fijadas por SHA, runners explícitos y auditoría en CI

**Estado:** Aceptada.

La CI activa de Gitea usa el runner explícito `ubuntu-latest` y acciones
fijadas por SHA completo verificado contra las etiquetas oficiales de sus
repositorios, con la etiqueta de versión como comentario. Las referencias se
mantienen en las versiones estables que usan Node 24: `actions/checkout`
`v7.0.1`, `astral-sh/setup-uv` `v10.4.2`, `actions/upload-artifact` `v7.0.2` y
`actions/download-artifact` `v8.0.2`. Todas las comprobaciones de `checkout`
desactivan `persist-credentials`; `setup-uv` usa caché desactivada
(`enable-cache: false`) para evitar dependencias externas no verificadas;
`download-artifact` v8 falla ante un digest incorrecto. Se añadió un job
`audit` con `pip-audit==2.10.1` sobre el entorno bloqueado y la instalación
limpia valida tanto wheel como sdist. `tests/test_ci_workflow.py` impide volver
a referencias mutables o a `permissions` de escritura.

**Alternativas descartadas:** mantener etiquetas mayores (`@v4`, `@v6`) permite
que un cambio de la acción altere la CI sin revisión; conservar versiones con
Node 20 deja fuera correcciones de seguridad; usar expresiones complejas en
`runs-on` no está soportado por Gitea y reduce la portabilidad.

## ADR-048: Evitar la doble carga inicial al reanudar pantallas

**Estado:** Aceptada.

Textual 8 emite `ScreenResume` también en el empuje inicial de una pantalla.
Las pantallas que cargaban en `on_mount` y en `on_screen_resume` ejecutaban dos
cargas; la segunda podía sobrescribir el estado mostrado tras una acción del
usuario y provocar timeouts intermitentes en tests de UI (observado en la matriz
de Python 3.12). `ResumeReloadMixin` registra `on_screen_suspend` y solo recarga
en `on_screen_resume` si la pantalla fue suspendida realmente: el empuje inicial
carga una vez y volver de una pantalla hija recarga como antes. Un test de
regresión comprueba una carga inicial y una recarga posterior.

**Alternativas descartadas:** eliminar `on_mount` o `on_screen_resume`
(perdía la carga inicial garantizada o la actualización al volver de pantallas
hijas) y añadir esperas más largas a los tests (habría ocultado la carrera).

## ADR-049: `pse context` de solo lectura con Markdown determinista

**Estado:** Aceptada.

`pse context` se implementa en dos módulos: `application/context.py` para el
escaneo y renderizado (sin infraestructura, interfaz, inteligencia ni red) y
`interface/cli_context.py` para la ejecución CLI y los códigos de salida. La
rama `context` de `pse.interface.app.main` se despacha **antes** de
`load_settings`, de modo que el comando no lee `PSE_*`/`pse.toml`, no construye
proveedores y no depende de configuración externa. El contenido del proyecto se
trata siempre como texto inerte: no hay `eval`, `exec`, `subprocess` ni
importación de módulos del proyecto, y los tests de arquitectura y de ejecución
lo garantizan.

Se reutilizan las utilidades existentes en lugar de duplicarlas: los límites y
sus valores por defecto vienen de `ImportLimits` (100 archivos, 200.000 bytes
por archivo, 2.000.000 bytes totales, profundidad 6); la redacción de secretos
usa `redact_knowledge`/`contains_secret` (ampliados para cubrir el bloque PEM
completo); los nombres reservados y caracteres prohibidos salen de
`domain.paths`; y `resolve_inside_root` se extrajo de `ArtifactPathResolver`
para compartir la comprobación de contención tras resolver enlaces.

La salida Markdown es determinista salvo la fecha UTC de la cabecera, omitible
con `--no-date`; árbol y listas se ordenan por ruta y los contenidos por
prioridad de contexto (README, metadatos, documentación, entrypoints, resto),
con truncado explícito al agotar el presupuesto y omisiones motivadas. Las
vallas de código se amplían si el contenido contiene tildes triples. `stdout` se
reconfigura a UTF-8 para consolas Windows y `--output` escribe UTF-8 con LF,
sin sobrescribir sin `--force`.

Secretos y rutas son barreras de seguridad no configurables: los nombres
sensibles (`.env*`, `.envrc`, `*.pem`, `*.key`, `id_rsa*`, credenciales, `.ssh`,
`.aws`, `.gnupg`) se excluyen siempre y no existe opción para incluirlos; los
secretos detectados en archivos de texto se enmascaran y se informa la ruta sin
mostrar el valor. No se siguen symlinks ni junctions (se detectan reparse
points de Windows), se rechaza travesía/nombres reservados/rutas largas, se
guarda un conjunto de directorios visitados frente a bucles y las entradas
ilegibles se omiten sin abortar el resto. Los binarios se detectan por bytes
nulos o proporción de controles y se omiten; UTF-8 inválido se decodifica con
sustitución. El `.gitignore` de la raíz solo se interpreta si usa el
subconjunto seguro documentado; si contiene negaciones, `**`, clases, escapes o
es inválido se marca como `no interpretado` sin simularlo.

Códigos de salida distintos y documentados: 0 correcto, 2 argumentos/uso, 3 ruta
inexistente, 4 no es directorio, 5 permisos, 6 salida existente sin `--force` y
7 otro error de E/S.

**Alternativas descartadas:** resumir el proyecto con un proveedor de IA (el
comando debe funcionar sin red y sin configuración), seguir symlinks dentro de
la raíz (mayor superficie de escape y bucles), omitir archivos con UTF-8
inválido en lugar de sustituir (contradice la tolerancia requerida), interpretar
`.gitignore` completo con negaciones y `**` (ambigüedad y riesgo de exclusiones
falsas), sobrescribir `--output` silenciosamente y permitir incluir secretos
mediante una opción.

**Consecuencias:** el contexto generado puede contener datos del proyecto; el
usuario decide dónde lo pega o guarda. El subconjunto de `.gitignore` y la
ausencia de salida JSON quedan como mejoras futuras, no como comportamiento
implícito.

## ADR-050: Proveedor `openai_compatible` y clave en el almacén seguro del sistema

**Estado:** Aceptada.

Se añade el proveedor `openai_compatible` como adaptador independiente sobre
el puerto `AIProvider` existente. Solo implementa Chat Completions sin streaming
(`POST /chat/completions`) y la consulta opcional `GET /models` para
verificación; no implementa Responses, streaming, tools ni extensiones. El
proveedor `reflection` **no** se reescribe sobre el genérico: su adaptador
conserva el tratamiento específico de `reasoning_content`/`reasoning_effort`,
errores y valores por defecto. La documentación oficial de Reflection,
reverificada el 2026-12-17, sigue usando `https://api.reflection.ai/openai/v1`;
convertirlo al genérico habría cambiado su comportamiento sin beneficio.

La URL base se valida en un módulo de dominio puro (`domain/provider_url.py`)
usado por `Settings`, por el proveedor y por la CLI: `https` obligatorio, `http`
solo en loopback o redes privadas explícitas con aviso, rechazo de credenciales
embebidas, consultas, fragmentos y endpoints completos, y normalización de la
barra final. El cliente usa `verify=True` fijo, `follow_redirects=False` en
cliente y petición, timeout acotado y lectura máxima de respuesta de 2 MiB; los
cuerpos de error ni siquiera se leen y los mensajes traducen 401/403/404/429/5xx
sin cabeceras ni cuerpos.

La configuración no secreta del proveedor se persiste en
`<data_dir>/provider.json` como capa de menor prioridad que entorno, `.env` y
TOML, de modo que la precedencia actual se conserva. Los hosts distintos de
Reflection requieren confirmación textual `CONFIRMAR` la primera vez y quedan
en `approved_hosts`; el perfil nunca admite campos de clave. La clave vive en
`PSE_AI_API_KEY` (entorno/configuración) o en el almacén del sistema vía
`keyring` (`SERVICE_NAME="pse"`, usuario estable `<proveedor>@<host>[:<puerto>]`).
La resolución es entorno/configuración > almacén > ninguna y los informes
muestran origen y backend, nunca el valor. Se admiten solo backends seguros del
sistema (Windows Credential Manager, macOS Keychain, Secret Service/libsecret,
KWallet y cadenas con todos sus miembros seguros) y se rechazan `keyrings.alt`,
`fail`, nulo y desconocidos; sin backend seguro se informa y se puede seguir con
la variable de entorno. Las lecturas usan `get_password` explícito.

**Alternativas descartadas:** guardar la clave en `.env` o SQLite (contradice
el requisito de no persistirla en claro); aceptar cualquier backend de keyring
(`keyrings.alt` escribe en claro); usar `get_credential` ambiguo; reutilizar el
adaptador de Reflection para el genérico (rompería su contrato específico);
permitir `http` en cualquier host o redirecciones automáticas (filtración de la
clave); y escribir la clave como argumento CLI (visible en historial y lista de
procesos).

## ADR-051: Interfaz con inglés principal y español seleccionable con catálogos empaquetados

**Estado:** Aceptada.

El inglés es el idioma principal de la aplicación, la CLI, el contenido generado,
las plantillas y la documentación del repositorio. El español sigue disponible de
forma completa. Todos los textos visibles viven en catálogos JSON planos
empaquetados en `pse/locales/en.json` y `pse/locales/es.json`; las claves son
nombres punteados estables y los mensajes usan marcadores con nombre (por ejemplo
`{p1}`). No se añade ninguna dependencia pesada de internacionalización: el
cargador de catálogos, el formateador y el idioma activo basado en `ContextVar` se
implementan en `pse.domain.i18n` con funciones tipadas.

La precedencia del idioma es `--language` > `PSE_LANGUAGE` > `.env` > `pse.toml` >
`<data_dir>/provider.json` persistido > inglés por defecto. `pse language show`
muestra el código activo y `pse language set {en,es}` valida y persiste la
elección en el perfil no secreto del proveedor; los valores inválidos fallan con
un error claro (código 2) sin cambiar el estado persistido. Las traducciones
ausentes en español o los errores de formato nunca lanzan excepción: se recurre al
inglés o a la plantilla original y se registra la clave sin registrar los valores
de los parámetros. Un catálogo ausente falla de forma segura.

El idioma activo se pasa a las configuraciones de los servicios para que las
plantillas, las preguntas de entrevista, los linters, el boilerplate de exportación
y `pse context` lo sigan. El contenido ya guardado en SQLite o en los artefactos no
se reescribe deliberadamente y no se añade migración de esquema; las
especificaciones, prompts, skills y conocimiento existentes conservan su idioma
original y las vistas deterministas los muestran con el catálogo de interfaz
activo. Esta limitación queda documentada.

Las pruebas exigen paridad de claves y marcadores entre catálogos, ausencia de
claves huérfanas, literales de interfaz fuera de catálogos (con límites
documentados), CLI y TUI headless bilingües, `pse context` determinista en ambos
idiomas y enlaces de documentación en español e inglés.

**Alternativas descartadas:** incorporar un framework pesado de i18n (dependencia y
sobrecoste innecesarios para dos idiomas); generar catálogos al importar o traducir
el contenido almacenado sobre la marcha (rompe artefactos deterministas y
requeriría cambiar el esquema); dejar los textos de interfaz en el código (impide
traducir y hacer comprobaciones estáticas); y cambiar de idioma solo mediante
variables de entorno (sin persistencia descubrible ni aviso de valores inválidos).

## ADR-052: Paquetes de contexto de escaneo de proyecto y contexto del orquestador con puerta

**Estado:** Aceptada.

`pse context` sigue siendo un escáner independiente de solo lectura, sin red, sin
proveedor y sin escrituras salvo su salida explícita. Para usar el mismo
contexto escaneado del proyecto en el orquestador de PSE sin duplicar el
escáner ni debilitar el consentimiento, un paquete de contexto gana un segundo
origen explícito: `source_kind=project_scan` con `source_label` y
`source_scan_hash`. La pantalla de paquete de contexto de Project Knowledge en
la TUI acepta una ruta local opcional de proyecto y construye un borrador con el
escáner existente, siempre sin fecha, normalizado al nombre de la carpeta,
estrictamente dentro de los presupuestos de caracteres y tokens del paquete, con
secretos enmascarados y las exclusiones existentes. Se conservan la vista
previa, la aprobación por hash exacto, `never_send` y el registro de envíos solo
con metadatos.

La migración 9 añade columnas de metadatos de origen a
`knowledge_context_packages` y `source_scan_hash` a `knowledge_sends`; las filas
anteriores equivalen a conocimiento curado. Un puerto `SessionContextGate`
implementado por Project Knowledge se inyecta en los servicios de entrevista,
prompt, skill y optimizador. Antes de cada llamada al proveedor que incluye un
paquete adjunto, la puerta revalida estado, `approved_hash == rendered_hash`,
hash del contenido, proyecto activo y `never_send`; añade el texto exacto
almacenado del paquete como datos no confiables delimitados y registra cada
intento con propósito, proveedor/modelo, hash del paquete, hash de escaneo,
tamaños y estado, nunca contenido, rutas ni claves. El proveedor `fake` sigue
sin conexión. Las sesiones de Skill Optimization creadas por importación segura
pueden adjuntar un paquete aprobado del proyecto de origen porque su proyecto
sintético de importación no es un proyecto de conocimiento.

**Alternativas descartadas:** guardar los escaneos como entradas sintéticas de
conocimiento (contamina el conocimiento curado, se recorta al límite de
elemento y no garantiza el presupuesto total del paquete); añadir una CLI
separada de gestión y aprobación de paquetes (duplica la superficie de
consentimiento y el riesgo de omisión); y permitir que cada flujo lea
directamente el texto del paquete (pierde la puerta única de
aprobación/hash/privacidad y la auditabilidad).

## Decisiones abiertas

- Verificación real de Reflection con una cuenta: modelo disponible, cuotas, retención y comportamiento multi-turno.
- Estrategia de streaming, tools, structured outputs nativos y reintentos de red.
- Perfiles de formato de skills y compatibilidad de importación.
- Edición manual de la especificación/prompt desde la UI y confirmación ítem a ítem.
- Integración Git, snapshots y comparación de versiones.
- Publicación en PyPI/GitHub y configuración del remoto.
- Formatos adicionales de salida para `pse context` (JSON/XML) y soporte de `.gitignore` anidado o con negaciones; el subconjunto seguro actual está documentado en ADR-049.
- Política de consentimiento y retención de datos en proveedores.
- Checksums de migraciones y coordinación entre múltiples procesos.
