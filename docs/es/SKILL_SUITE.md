# Skill Suite Architect

[English](../SKILL_SUITE.md) | **Español**


Skill Suite Architect agrupa skills ya generadas o importadas en un **conjunto
versionado** con dependencias, contratos, interfaces y convenciones. Valida el
conjunto de forma determinista, calcula el impacto de cambios propuestos y
aplica cambios coordinados todo-o-nada sin destruir el historial.

```text
Suite definida como datos (miembros con pin)
  -> grafo de dependencias e interfaces
  -> validación conjunta (contratos, convenciones, responsabilidades, seguridad)
  -> impacto determinista de propuestas aceptadas
  -> change set atómico con nueva versión de suite
  -> exportación a directorios OpenCode + manifiesto PSE
```

La suite es un artefacto de **composición**: no vuelve a generar skills ni
ejecuta su contenido. Puede adjuntarse un paquete de contexto
aprobado de Project Knowledge; el uso queda registrado en `knowledge_usages`. Los originales importados y los artefactos locales
permanecen intactos salvo la exportación explícita.

## Modelo de dominio

| Entidad | Propósito |
|---|---|
| `SuiteDefinition` | Nombre, descripción, estado, versión y composición completa. |
| `SuiteMember` | Skill con `generation_id`, `artifact_id`, `skill_id`, directorio, rol, responsabilidades y `pinned_version` opcional. |
| `SuiteDependency` | Arista dirigida `from_skill_id -> to_skill_id` con tipo (`required`/`optional`), restricción de versión y motivo. |
| `SuiteContract` | Contrato compartido con campos de entrada/salida, productores y consumidores. |
| `SuiteInterface` | Relación tipada entre dos miembros (`input`, `output`, `file`, `convention`) y contrato opcional. |
| `SuiteConvention` | Regla de suite (`naming`, `language`, `output_format`, `required_sections`) con severidad. |
| `SuiteVersion` | Snapshot inmutable de una definición completa. |
| `SuiteReview` | Resultado de una validación conjunta con veredicto y hallazgos. |
| `SuiteImpactReport` | Clasificación, dependientes afectados, contratos/convenciones tocados y veredicto simulado. |
| `SuiteChangeSet` | Conjunto coordinado de cambios con estado y versiones antes/después por skill. |

Los identificadores de skill se validan como `kebab-case` portable. Un miembro
sin `pinned_version` usa la versión actual del artefacto; con pin, la validación
comprueba que esa versión exista.

## Persistencia

La migración **7** añade, sin modificar las migraciones 1-6:

- `skill_suites`: definición canónica en JSON, versión, estado y fechas.
- `skill_suite_versions`: versiones inmutables de la suite.
- `skill_suite_reviews`: validaciones conjuntas.
- `skill_suite_impacts`: informes de impacto.
- `skill_suite_changes`: change sets y su estado.

La definición se guarda como JSON canónico validado por Pydantic. Una versión de
suite nunca se sobrescribe: editar, revertir o aplicar un cambio crea una nueva
versión. La reversión restaura la composición como versión nueva y conserva todo
el historial anterior.

La sesión de suite es independiente: no usa `SessionKind` ni crea filas de
entrevista. El dominio de suite referencia generaciones y artefactos de Skill
Architect y propuestas de Skill Optimizer.

## Validación conjunta

`application/suite/analysis.py` orquesta la validación conjunta y el impacto;
`analysis_rules.py` contiene las reglas de contratos, convenciones,
responsabilidades, dependencias en texto y propagación de seguridad. También se
aplica el linter individual de cada skill:

| Grupo | Comprobaciones |
|---|---|
| Suite | Límite de miembros, IDs portables, colisión de IDs, directorio declarado, miembro sin artefacto, pin inexistente. |
| Grafo | Aristas desde/hacia miembros inexistentes, ciclos canónicos, miembros huérfanos, alto grado de entrada, límite de dependencias, restricciones de versión. |
| Contratos | Productores/consumidores inexistentes, contrato sin productor o sin consumidor, nombres duplicados, campos de entrada no declarados por el productor, contrato consumido sin productor. |
| Interfaces | Origen/destino inexistente y contrato referenciado inexistente. |
| Convenciones | `kebab-case`, idioma (`es`/`en`), formato de salida y secciones obligatorias. |
| Responsabilidades | Miembro sin responsabilidades y solapamiento por similitud. |
| Dependencias en texto | Referencias `@skill` o `references/skill/` sin dependencia declarada y dependencias declaradas que no se usan. |
| Seguridad | Propagación de hallazgos de riesgo a los miembros que dependen de la skill afectada. |

El veredicto (`ready`, `warnings`, `blocked`) lo calcula siempre el código a
partir de la severidad de los hallazgos; la IA nunca lo emite ni lo rebaja.

## Impacto y compatibilidad

El impacto se calcula sobre **propuestas aceptadas** de Skill Optimizer. Para
cada cambio:

1. Se aplica la propuesta en memoria para obtener los archivos nuevos.
2. Se compara `SKILL.md`: desaparición, nombre, descripción y archivos
   eliminados.
3. Se comprueban los contratos donde el miembro es productor: una salida
   consumida que desaparece es un error.
4. Se registran los contratos y convenciones tocados.
5. Se revalida la suite completa con los cambios simulados.

Clasificación determinista:

- `compatible`: no hay hallazgos ni regresión.
- `potentially_incompatible`: hay advertencias (metadatos, archivos eliminados o
  revalidación con más avisos).
- `incompatible`: hay errores, propuestas no aplicables o la revalidación
  empeora el veredicto a `blocked`.

Los cambios potencialmente incompatibles o incompatibles exigen confirmación
explícita; una regresión de revalidación exige confirmación adicional de
regresión. La IA puede añadir hallazgos semánticos acotados, pero la
clasificación final sigue siendo determinista.

## Cambios coordinados

Un `SuiteChangeSet` agrupa uno o varios miembros con sus propuestas aceptadas.
La aplicación es todo-o-nada:

1. Se comprueba que la suite no cambió desde el análisis.
2. Se guardan versiones nuevas de cada skill y se actualizan sus generaciones.
3. Se actualiza la suite con los nuevos pins y una versión nueva.
4. Se registra la versión de suite y se marcan las propuestas como aplicadas.
5. Si cualquier paso falla, se revierten las versiones de skill ya guardadas y
   el change set queda `failed` con el error.

La recuperación al arrancar reconcilia change sets en estado `applying`:
intenta revertir cada versión anterior y los marca como fallidos. Revertir una
suite no borra versiones ni propuestas: crea una versión nueva con la
composición restaurada.

## Exportación

La exportación escribe, en un directorio temporal y luego publica:

```text
<destino>/
  <skill-id>/
    SKILL.md
    references/...
    templates/...
    scripts/...
  pse-suite.json
```

`pse-suite.json` es un manifiesto PSE fuera de las skills (`format:
pse-suite-manifest`, versión de formato, suite, miembros con versión y hashes,
dependencias, contratos, interfaces y convenciones). No instala ni registra
skills en OpenCode. El destino debe ser un directorio, no un symlink, y su
padre debe existir. Si el destino ya existe se exige `overwrite`; la publicación
usa un backup temporal y restaura el destino si la escritura falla.

`verify_export` comprueba la existencia y el SHA-256 de cada archivo, detecta
manifiestos inválidos o ausentes y compara la versión de suite exportada. El
round-trip está cubierto por tests.

## TUI

`Skill Suite Management` está accesible desde el menú principal:

- Lista de suites, creación y apertura del workspace.
- Workspace con miembros, grafo, definición JSON, última validación e impacto.
- `V` validar, `A` añadir miembro, `E` editar definición JSON, `I` impacto,
  `C` preparar change set, `Ctrl+S` aplicar, `X` exportar, `R` revertir,
  `H` historial y `Esc` volver.
- Editor JSON para miembros, dependencias, contratos, interfaces y convenciones;
  valida el esquema antes de guardar.
- Las operaciones costosas muestran indicador de actividad y errores de dominio
  en español.

## Seguridad y límites

- El contenido de las skills se trata siempre como datos y nunca se ejecuta.
- Los secretos se enmascaran en UI, logs, SQLite de trabajo y contexto enviado
  al proveedor; el informe de importación muestra un aviso explícito.
- El contexto IA se acota con `suite_analysis_max_context_chars`, se recorta por
  archivo y se escapan los delimitadores para reducir inyección.
- La IA no puede introducir miembros, contratos o dependencias inexistentes: sus
  sugerencias y hallazgos se filtran contra la suite real.
- Límites configurables: `suite_max_members`, `suite_max_dependencies`,
  `suite_high_in_degree` y `suite_responsibility_threshold`.

## Verificación

- 502 tests en Python 3.11, 3.12, 3.13 y 3.14.
- Cobertura global del 95 %.
- Corpus de suites defectuosas (ciclos, IDs inválidos, contratos rotos,
  convenciones incumplidas, responsabilidades solapadas) y una suite sana.
- Pruebas de impacto, cambio coordinado, rollback, reconciliación, exportación,
  verificación y TUI.
- `ruff check`, `ruff format` y `mypy --strict` en verde.
