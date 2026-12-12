# Formato de skill y exportación

## Fuentes verificadas

Consultado el **2026-12-12**:

- OpenCode Skills: <https://opencode.ai/docs/skills/>
- Claude Code Skills: <https://docs.claude.com/en/docs/claude-code/skills>

La documentación de OpenCode describe skills como carpetas con un archivo
`SKILL.md` y recursos auxiliares. El frontmatter YAML es opcional en el
ejemplo de OpenCode, pero `name` y `description` son los campos que el agente
usa para descubrir y decidir cuándo cargar la skill. PSE genera ambos de forma
explícita.

## Estructura exportada

La exportación escribe archivos normales y editables:

```text
<destino>/
  SKILL.md
  references/...
  templates/...
  scripts/...
```

`<destino>` lo elige el usuario. Para que OpenCode descubra la skill, el
destino debe ser la carpeta de la skill dentro de una de sus rutas de
búsqueda, por ejemplo:

```text
.opencode/skills/<skill-id>/SKILL.md
```

Rutas documentadas por OpenCode:

- Proyecto: `.opencode/skills/<nombre>/SKILL.md`
- Global: `~/.config/opencode/skills/<nombre>/SKILL.md`
- Compatibilidad Claude: `.claude/skills/<nombre>/SKILL.md`

PSE no impone la ruta de descubrimiento: exporta al directorio indicado y
mantiene las rutas relativas de los recursos. La interfaz propone
`<data_dir>/exports/<skill-id>` como destino por defecto y pide confirmación
antes de sobrescribir un directorio existente.

## `SKILL.md`

PSE genera un `SKILL.md` con frontmatter y secciones Markdown:

```markdown
---
name: "review-changes"
description: "Revisa cambios cuando el usuario pide una revisión de código."
---

# Review changes

## Purpose

...
```

Reglas aplicadas por PSE:

- El identificador (`skill_id`) es kebab-case: `^[a-z0-9]+(-[a-z0-9]+)*$`,
  entre 1 y 64 caracteres.
- `name` y `description` se serializan como strings JSON válidos, que también
  son YAML válidos. No se usa un parser YAML externo.
- La `description` tiene un límite configurable conservador
  (`skill_max_description_chars`, por defecto 1024). OpenCode no impone ese
  límite en runtime; es una decisión de calidad de PSE.
- Las secciones se emiten como `## <título>` y su contenido es Markdown plano.
- El frontmatter se genera; no se aceptan recursos llamados `SKILL.md` ni
  rutas fuera de `references/`, `templates/` o `scripts/`.

## Recursos

- `references/`: notas, checklists y material de consulta.
- `templates/`: plantillas que la skill puede reutilizar.
- `scripts/`: automatizaciones auxiliares. PSE los marca como `script` aunque
  el modelo los declare como `reference` y los escanea en busca de riesgos.

Los scripts son **inertes por diseño**: PSE los escribe como texto, nunca los
ejecuta. El linter señala comandos destructivos, ejecución remota, `eval` y
posible exfiltración como advertencias; no los bloquea automáticamente.

## Artefacto compuesto y versionado

La fuente de verdad interna no depende del formato OpenCode. Cada generación
se guarda como un manifiesto JSON canónico en:

```text
skills/<session_id>/manifest.json
```

Con esta forma:

```json
{
  "format": "pse-skill-manifest",
  "format_version": 1,
  "skill_id": "review-changes",
  "name": "Review changes",
  "description": "Revisa cambios cuando el usuario pide una revisión de código.",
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

El `ArtifactStore` versiona el conjunto de forma atómica: una versión nueva
contiene todos los archivos y sus hashes. La exportación verifica de nuevo la
ruta y el hash de cada archivo antes de mover el directorio temporal al
destino. Un fallo durante la escritura restaura el directorio anterior si
existía.

## Límites y compatibilidad

- PSE valida el formato que genera; no valida skills de terceros.
- No se añadió PyYAML: el linter y el exportador trabajan con las estructuras
  que PSE controla.
- El formato de OpenCode puede evolucionar. Si cambia, el adaptador de
  exportación es el único punto a ajustar; el modelo interno de skill no
  debería cambiar.
- La exportación no instala la skill ni la registra en OpenCode. Solo escribe
  archivos.
