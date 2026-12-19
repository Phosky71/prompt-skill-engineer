# Generación, revisión y optimización de prompts

[English](../PROMPT_GENERATION.md) | **Español**


## Alcance

El flujo del **Prompt Architect**: a partir de una entrevista cerrada, genera un prompt profesional, lo revisa con reglas deterministas y con el modelo, propone optimizaciones revisables y versiona cada aplicación. **No genera skills ni suites** y no ejecuta el prompt generado.

El principio se mantiene: el modelo propone JSON; la aplicación valida, normaliza y aplica. Nada se escribe en el artefacto sin aceptación explícita.

## Flujo

```text
Entrevista cerrada
  -> generar prompt (validación + reparación acotada)
  -> artefacto Markdown versionado
  -> revisión determinista
  -> revisión IA (opt-in por el botón V de la TUI)
  -> propuestas con diff
  -> aceptar / rechazar
  -> aplicar aceptadas
  -> nueva versión + revalidación determinista
  -> exportar (ruta explícita)
```

La generación exige una sesión `completed`. Si la especificación no es suficiente, solo se permite cuando la entrevista se cerró explícitamente con `closed_with_pending` o con `allow_pending=True` en la API.

## Plantilla y secciones

Las secciones viven como datos en `application/prompt_generation/config.py`:

| Clave | Título | Obligatoria | Dimensión de especificación |
|---|---|---|---|
| `role` | Rol | Sí | — |
| `context` | Contexto | Si hay audiencia confirmada | `audience` |
| `objective` | Objetivo | Sí | `objective` |
| `inputs` | Entradas | Si hay entradas confirmadas | `inputs` |
| `instructions` | Instrucciones | Sí | — |
| `output_format` | Formato de salida | Si hay salidas confirmadas | `outputs` |
| `constraints` | Restricciones | Si hay restricciones confirmadas | `constraints` |
| `examples` | Ejemplos | Solo si hay ejemplos | `examples` |
| `quality_criteria` | Criterios de calidad | Si hay calidad confirmada | `quality` |

El modelo recibe la lista permitida y las claves obligatorias para esa especificación. No puede añadir secciones fuera de la plantilla. Una sección sin elementos de especificación no se genera; no se rellena con datos inventados.

Plantillas versionadas como recursos del paquete:

- `prompts/system_v1.md` y `prompts/user_v1.md` para generación.
- `prompts/review_system_v1.md` y `prompts/review_user_v1.md` para revisión.
- Versión registrada en cada generación (`template_version`).

## Contrato estructurado

`PromptGenerationOutput` incluye `title`, `sections` y `variables`. Cada sección aporta `key`, `title`, `content` e `item_ids`.

Validaciones de la aplicación:

- claves permitidas y secciones obligatorias presentes;
- sin claves duplicadas y sin secciones vacías (Pydantic);
- todos los `item_ids` existen en la especificación de la sesión;
- ninguna sección usa elementos pendientes como hechos;
- todo elemento confirmado de una dimensión mapeada queda cubierto por al menos una sección;
- variables declaradas con nombre válido y sin duplicados.

Si falla el JSON o la semántica, se reintenta con feedback acotado (`prompt_max_repair_attempts`). Si se agota, se devuelve `PromptModelError` y no se crea artefacto.

## Trazabilidad

Cada sección persistida guarda los UUID de los elementos que la sustentan. La UI muestra la traza (`sección: dimensión:estado`) y el informe advierte sobre inferidos o pendientes. La traza **no se incrusta en el Markdown entregable**: es metadato en SQLite. El prompt solo contiene contenido profesional.

El artefacto es `prompts/<session_id>.md`, de tipo `prompt`, con autor `PSE`, origen `model` y nota de plantilla. Se versiona con `ArtifactStore`; nunca se sobrescribe una versión.

## Linter determinista

El informe combina reglas deterministas y hallazgos de IA. El determinista comprueba:

- secciones obligatorias presentes y no vacías;
- secciones duplicadas o no declaradas;
- longitud total y por sección (`prompt_max_chars`, `prompt_max_section_chars`);
- marcadores sin resolver (`TODO`, `TBD`, `PENDIENTE`, `FIXME`), expresiones `${...}` y variables `{{...}}` usadas sin declarar o declaradas sin usar;
- párrafos idénticos de 80+ caracteres en secciones distintas;
- contradicciones simples: idioma inglés/español, incluir/no incluir ejemplos, citar/no citar fuentes, listas/no listas;
- secretos con formato conocido, peticiones de ejecutar comandos y exfiltración;
- cobertura de elementos confirmados y trazabilidad de inferidos (advertencia) y pendientes (error);
- referencias a elementos de especificación inexistentes.

**Límites:** no evalúa semántica fina, calidad real de las instrucciones ni contradicciones que no encajen en las reglas. Esas comprobaciones corresponden a la revisión IA y a la revisión humana. Tampoco verifica que el texto de una sección mencione literalmente el elemento trazado; comprueba la cobertura declarada por el modelo.

## Revisión IA

Cuando la sesión tiene adjunto un paquete de contexto aprobado (incluido un
paquete de escaneo de proyecto sin fecha construido desde `pse context`), la
generación y la revisión IA añaden el texto aprobado exacto del paquete al
mensaje de usuario como datos no confiables delimitados. Antes de cada llamada
al proveedor, la puerta de contexto comprueba aprobación, hashes de vista
previa, proyecto activo y `never_send`; cada intento queda en el registro de
envíos solo con metadatos, con propósito, hashes de paquete/escaneo, proveedor,
modelo, tamaños y estado. Sin paquete adjunto, los mensajes no cambian.

`PromptReviewOutput` devuelve hallazgos con categoría, severidad, sección, fragmento exacto, justificación y cambio propuesto opcional. La aplicación:

- descarta hallazgos que referencien secciones inexistentes o fragmentos que no estén literalmente en la sección;
- añade un hallazgo informativo con el número de descartes;
- combina deterministas e IA en un único informe con `source` por hallazgo;
- guarda el informe con sus hallazgos y permite recuperarlo.

## Propuestas y aplicación

Cada hallazgo IA con `proposed_text` puede convertirse en `PromptProposal`: sección, texto original, texto propuesto, justificación, hallazgos que la motivan y estado (`proposed`, `accepted`, `rejected`, `obsolete`, `applied`).

Al aplicar:

1. se exige que el hash actual del artefacto coincida con el de la generación;
2. se comprueban propuestas aceptadas, sección existente y aparición **exacta una vez** del texto original;
3. se rechazan solapamientos entre rangos de la misma sección;
4. se crea una iteración `pending` con el hash esperado;
5. se guarda una nueva versión con `ArtifactStore`;
6. se marcan propuestas e iteración como aplicadas y se actualiza la generación;
7. se reejecuta el linter y se guarda un nuevo informe determinista.

El límite `prompt_max_optimization_iterations` evita bucles. Una interrupción entre 4 y 6 se reconcilia al arrancar: si el hash actual coincide con el esperado, la iteración queda aplicada; si no, queda fallida y no se crea una versión parcial.

## Edición manual y exportación

- `adopt_manual_edit` detecta que el archivo canónico difiere de su versión registrada y lo adopta como **nueva versión** con origen usuario. No se pierde historial.
- La exportación exige una ruta explícita, directorio existente, destino que no sea directorio ni symlink y no sobrescribe sin `overwrite=True`. Se escribe con temporal y `os.replace`.
- La TUI exporta por defecto a `<data_dir>/exports/prompt-<session_id>.md` si el campo se deja vacío.

## Recuperación

`PromptService.reconcile()` se ejecuta al arrancar, después de `ArtifactStore.reconcile()`:

- generaciones `pending`: si el artefacto actual coincide con el hash esperado, se marca `generated`; si no, `failed`;
- iteraciones `pending`: se aplican lógicamente si el hash coincide; si no, `failed`.

`ArtifactStore` garantiza que no haya archivos o versiones a medias. Una interrupción puede dejar metadatos pendientes, pero no un artefacto corrupto.

## Proveedores

`ProviderPromptModel` adapta el `AIProvider` existente al puerto `PromptModel`. No hay streaming, tool calling ni structured outputs nativos. El proveedor `fake` genera respuestas deterministas a partir de la especificación para generación y revisión, y acepta guiones por escenario (`scripts={marcador: (...)}`) para pruebas adversarias.

No se ha verificado Reflection Beam en vivo: no hay clave en el entorno. Los tests no usan red.

## Límites y pendientes

- No se genera ni revisa el prompt final de una skill.
- No hay edición libre del prompt desde la TUI (solo edición externa adoptada).
- La revisión IA depende del proveedor; sus hallazgos no se consideran verdad objetiva.
- El linter determinista es deliberadamente conservador y limitado.
- La exportación no ofrece un diálogo interactivo de confirmación de sobrescritura; la API exige `overwrite=True` y la UI informa del conflicto.
