# Skill Architect

[English](../SKILL_ARCHITECT.md) | **Español**


Skill Architect crea skills portables desde una entrevista propia, las valida,
las revisa, propone mejoras y las exporta como archivos editables. No comparte
el modelo de datos del prompt final: reutiliza la maquinaria de aplicación
(entrevista, proveedor, artefactos, propuestas y UI) y mantiene un modelo
interno de skill independiente del formato de destino.

## Flujo

```text
Entrevista de skill
  -> especificación suficiente y consecuencias confirmadas
  -> generación estructurada validada
  -> linter determinista + revisión IA
  -> propuestas con diff
  -> aplicación atómica de una nueva versión
  -> exportación a SKILL.md + recursos
```

La sesión se marca con `SessionKind.SKILL`. Las sesiones antiguas siguen
siendo `SessionKind.PROMPT`, por lo que Prompt Engineering no cambia de
comportamiento. Los listados, repositorios y pantallas filtran por tipo.

## Entrevista

Las dimensiones de skill viven en `application/skill_architect/config.py`:

| Dimensión | Sección generada | Obligatoria |
| --- | --- | --- |
| `purpose` | Purpose | Sí |
| `responsibilities` | Responsibilities | Sí |
| `scope` | Scope | Sí |
| `triggers` | When to use | Sí |
| `inputs` | Inputs | Sí |
| `outputs` | Outputs | Sí |
| `tools` | Tools | Sí |
| `constraints` | Constraints | Sí |
| `dependencies` | Dependencies | Sí |
| `examples` | Examples | No |
| `quality` | Quality criteria | Sí |
| `risks` | Risks | Sí |

`instructions` se exige siempre como sección de síntesis, pero no tiene una
dimensión propia: se construye a partir de responsabilidades, ámbito y
activación.

La suficiencia es determinista y la decide la aplicación, no el modelo. El
cierre exige cobertura de dimensiones obligatorias, sin contradicciones
abiertas y sin pendientes críticos. La entrevista persiste cada turno y puede
cerrarse con pendientes de forma explícita; en ese caso la generación requiere
la opción `allow_pending`.

## Generación

El modelo devuelve JSON estricto (`SkillGenerationOutput`):

- `skill_id`, `name`, `description`.
- `sections[]` con `key`, `title`, `content` e `item_ids`.
- `resources[]` con `path`, `content` y `kind`.

Validaciones principales:

- El `skill_id` debe ser kebab-case.
- No se permiten secciones inventadas ni repetidas.
- Cada sección debe referenciar elementos existentes y confirmados.
- Todo elemento confirmado de una dimensión utilizada debe quedar cubierto.
- Los recursos solo pueden vivir en `references/`, `templates/` o `scripts/`.
- Las rutas se validan con `ArtifactPath`; no hay traversal.
- Los scripts se fuerzan a `kind=script`.

Si el JSON o la validación fallan, se reintenta hasta
`skill_max_repair_attempts` veces con un mensaje de reparación acotado. La
generación guarda la instantánea de la especificación (`spec_snapshot_hash`) y
el manifiesto versionado con hashes por archivo.

## Linter

`application/skill_architect/linter.py` es determinista y no ejecuta nada.
Detecta:

- Estructura: frontmatter, secciones obligatorias, secciones desconocidas,
  longitudes, `description` vacía o excesiva.
- Cobertura y trazabilidad: elementos pendientes o inferidos usados como
  hechos, elementos confirmados sin cobertura.
- Riesgos en recursos: secretos, comandos destructivos, ejecución remota,
  `eval`/`exec`, exfiltración y referencias a recursos inexistentes.
- Duplicación de párrafos entre secciones, placeholders y centinelas
  (`TODO`, `TBD`, `FIXME`, `PENDIENTE`).

Los scripts son inertes: se escriben como texto y nunca se ejecutan.

## Revisión, propuestas e iteraciones

La revisión combina hallazgos deterministas y hallazgos de IA. Los hallazgos
de IA se descartan si apuntan a una sección o recurso inexistente; si proponen
un texto idéntico al original, se convierten en informativos sin propuesta.
Cuando la sesión tiene adjunto un paquete de contexto aprobado, la generación y
la revisión IA de skills incluyen su texto aprobado exacto como datos no
confiables delimitados y la puerta de contexto valida aprobación, hashes,
proyecto activo y `never_send` mientras registra cada intento contra el
proveedor en el historial de envíos solo con metadatos.

Las propuestas se guardan con `PromptProposal` y se muestran con diff. Antes
de aplicar:

- Se comprueba que el texto original siga existiendo exactamente una vez.
- Se detectan propuestas obsoletas o ambiguas.
- Se respeta `skill_max_optimization_iterations`.
- El manifiesto se guarda como una versión nueva y atómica.
- Si el artefacto fue editado fuera de la aplicación, se bloquea con
  `PromptArtifactEditedError`.

La recuperación (`reconcile`) resuelve generaciones e iteraciones pendientes
tras un cierre inesperado: confirma las que coinciden con el manifiesto actual
y marca como fallidas las que no.

## Exportación

El servicio escribe `<destino>/SKILL.md` y los recursos con sus rutas
relativas. Antes de mover el directorio temporal:

- Rechaza destinos que sean archivos o symlinks.
- Exige que exista el directorio padre.
- No sobrescribe un destino existente salvo `overwrite=True`.
- Verifica la ruta resuelta y el hash de cada archivo.
- Si algo falla, restaura el directorio anterior.

La interfaz pide confirmación (`Ctrl+E`) antes de sobrescribir. El formato y
las rutas de OpenCode están documentados en
[`SKILL_FORMAT.md`](SKILL_FORMAT.md).

## Persistencia

La migración 5 añade:

- `sessions.kind` (`prompt` o `skill`).
- `skill_generations`
- `skill_reviews`
- `skill_proposals`
- `skill_iterations`

Las migraciones 1–4 no se modifican. El manifiesto canónico se guarda en
`skills/<session_id>/manifest.json` mediante `ArtifactStore`.

## Interfaz

- Menú principal → **Skill Creation**: lista sesiones de skill, permite crear
  una entrevista nueva y reanudar.
- `F5` en una entrevista de skill genera o abre el workspace.
- `SkillWorkspaceScreen`:
  - `G`: generar o regenerar.
  - `V`: revisar (determinista + IA).
  - `O`: crear propuestas.
  - `A` / `D`: aceptar o rechazar la propuesta seleccionada.
  - `Ctrl+A` / `Ctrl+D`: aceptar o rechazar todas.
  - `Ctrl+S`: aplicar propuestas aceptadas.
  - `M`: adoptar una edición manual del manifiesto.
  - `E`: exportar; `Ctrl+E`: confirmar sobrescritura.
  - `H`: historial; `Ctrl+X`: cancelar la tarea en curso.

## Estado

Skill Architect está implementado y probado con proveedor fake determinista,
sin red por defecto. Skill Optimization trabaja sobre una
copia importada; consulta [`SKILL_OPTIMIZER.md`](SKILL_OPTIMIZER.md).

La verificación con Reflection Beam real queda pendiente de una clave
`PSE_AI_API_KEY`/`REFLECTION_API_KEY`; no bloquea el flujo local.

Pendientes de fases posteriores: Skill Suite y Project Knowledge.
