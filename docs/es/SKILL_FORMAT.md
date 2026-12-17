# Formato de skill, importación y exportación

[English](../SKILL_FORMAT.md) | **Español**


## Fuentes verificadas

Reverificado el **2026-12-12**:

- OpenCode Skills: <https://opencode.ai/docs/skills/>

La documentación vigente describe skills como instrucciones reutilizables
descubiertas por clientes compatibles. La forma recomendada es un directorio con
`SKILL.md` y recursos relativos; también se admiten archivos Markdown planos
en la raíz de una fuente. El frontmatter es **totalmente opcional**: `name` es
solo una etiqueta visible y el **ID se deriva de la ruta**, no de `name`. Una
skill sin `description` no se anuncia al modelo.

PSE importa el formato verificado en dos variantes: un directorio con
`SKILL.md` o un archivo `SKILL.md` suelto. Los archivos `.md` planos con otro
nombre no se importan actualmente; quedan como pendiente documentado.

## Estructura

```text
<skill>/
  SKILL.md
  references/...
  templates/...
  scripts/...
```

OpenCode busca en estas fuentes:

| Ámbito | Rutas |
|---|---|
| Global | `~/.config/opencode/skills` |
| Compatibilidad global | `~/.claude/skills`, `~/.agents/skills` |
| Proyecto | `.opencode/skills` |
| Compatibilidad de proyecto | `.claude/skills`, `.agents/skills` |

La búsqueda de proyecto recorre desde el directorio actual hasta la raíz. Los
archivos ocultos y `node_modules` se ignoran; la búsqueda se detiene seis
niveles por debajo de la fuente. PSE replica esos límites de forma configurable
y conservadora al importar.

Rutas típicas de exportación:

```text
.opencode/skills/<skill-id>/SKILL.md
```

PSE no impone la ruta de descubrimiento: exporta al directorio indicado y
mantiene las rutas relativas. La interfaz propone
`<data_dir>/exports/<skill-id>` y exige confirmación antes de sobrescribir.

## `SKILL.md`

```markdown
---
name: "Git Release"
description: "Prepara notas, versión y release cuando el usuario lo pide."
metadata:
  opencode/autoinvoke: false
---

# Git Release

## Workflow

...
```

Campos documentados:

| Campo | Comportamiento |
|---|---|
| `name` | Etiqueta visible; si falta, se usa el ID derivado de la ruta |
| `description` | Resumen para descubrimiento; sin él la skill no se anuncia |
| `metadata.opencode/autoinvoke` | `false` oculta la skill del listado automático |
| `disable-model-invocation` | `true` equivale al anterior |

PSE aplica estas reglas adicionales de calidad, no impuestas por OpenCode:

- ID portable kebab-case `^[a-z0-9]+(-[a-z0-9]+)*$`, 1–64 caracteres.
- `description` no vacía y con límite configurable (`skill_max_description_chars`,
  por defecto 1024) para una activación fiable.
- Frontmatter serializado como strings JSON válidos, que también son YAML.
- Secciones Markdown `## <título>`.
- Recursos solo en `references/`, `templates/` o `scripts/`.
- `SKILL.md` solo puede estar en la raíz de la skill; los anidados se rechazan.

## Recursos

- `references/`: notas y material de consulta.
- `templates/`: plantillas reutilizables.
- `scripts/`: automatizaciones auxiliares, siempre tratadas como datos inertes.

PSE escanea scripts y recursos en busca de comandos destructivos, ejecución
remota, secretos y exfiltración. **Nunca los ejecuta**. Los archivos binarios,
no UTF-8, ocultos, symlinks, rutas peligrosas o fuera de los límites se omiten
y se informan en el informe de importación.

## Artefacto compuesto y versionado

La fuente de verdad interna no depende del formato OpenCode. Cada generación o
importación se guarda como manifiesto JSON canónico en:

```text
skills/<session_id>/manifest.json
```

```json
{
  "format": "pse-skill-manifest",
  "format_version": 1,
  "skill_id": "review-changes",
  "name": "Review changes",
  "description": "Revisa cambios cuando el usuario pide una revisión.",
  "files": [
    {
      "path": "SKILL.md",
      "content": "...",
      "sha256": "...",
      "kind": "document"
    }
  ]
}
```

`ArtifactStore` versiona el conjunto de forma atómica. La versión 1 de una
skill importada conserva el estado original y es inmutable. Reimportar la misma
ruta detecta el cambio por hash y crea una versión nueva o una sesión nueva,
sin sobrescribir la anterior. El original en disco no se modifica salvo una
exportación explícita con confirmación reforzada.

## Límites de importación

| Límite | Por defecto |
|---|---|
| Archivos | 100 |
| Bytes por archivo | 200.000 |
| Bytes totales | 2.000.000 |
| Profundidad | 6 |
| Codificación | UTF-8 estricto |
| Symlinks | No seguidos |

Todo lo omitido aparece en el informe con ruta relativa y motivo. Los
comprimidos y las URL no se soportan actualmente.

## Compatibilidad

- PSE valida el formato que importa y exporta; no instala ni registra skills.
- No se añadió PyYAML: el frontmatter se interpreta con un subconjunto de
  escalares de nivel superior y el resto se conserva como texto.
- Las rutas de exportación se validan y no se sobrescriben silenciosamente.
- Cambios futuros de OpenCode deben resolverse en el importador/exportador sin
  alterar el modelo interno.
