# Skill format, import, and export

**English** | [Español](es/SKILL_FORMAT.md)


## Verified sources

Re-verified on **2026-12-12**:

- OpenCode Skills: <https://opencode.ai/docs/skills/>

The current documentation describes skills as reusable instructions
discovered by compatible clients. The recommended form is a directory with
`SKILL.md` and relative resources; flat Markdown files at the root of a source are also
accepted. Frontmatter is **fully optional**: `name` is
only a visible label and the **ID is derived from the path**, not from `name`. A
skill without a `description` is not advertised to the model.

PSE imports the verified format in two variants: a directory with
`SKILL.md` or a standalone `SKILL.md` file. Flat `.md` files with any other
name are not imported currently; they remain documented as pending work.

## Structure

```text
<skill>/
  SKILL.md
  references/...
  templates/...
  scripts/...
```

OpenCode searches these sources:

| Scope | Paths |
|---|---|
| Global | `~/.config/opencode/skills` |
| Global compatibility | `~/.claude/skills`, `~/.agents/skills` |
| Project | `.opencode/skills` |
| Project compatibility | `.claude/skills`, `.agents/skills` |

Project search walks from the current directory up to the root. Hidden
files and `node_modules` are ignored; the search stops six
levels below the source. PSE replicates those limits in a configurable and
conservative way when importing.

Typical export paths:

```text
.opencode/skills/<skill-id>/SKILL.md
```

PSE does not impose the discovery path: it exports to the specified directory and
keeps relative paths. The interface proposes
`<data_dir>/exports/<skill-id>` and requires confirmation before overwriting.

## `SKILL.md`

```markdown
---
name: "Git Release"
description: "Prepares notes, version, and release when the user asks for it."
metadata:
  opencode/autoinvoke: false
---

# Git Release

## Workflow

...
```

Documented fields:

| Field | Behavior |
|---|---|
| `name` | Visible label; if missing, the ID derived from the path is used |
| `description` | Summary for discovery; without it the skill is not advertised |
| `metadata.opencode/autoinvoke` | `false` hides the skill from automatic listing |
| `disable-model-invocation` | `true` is equivalent to the above |

PSE applies these additional quality rules, not imposed by OpenCode:

- Portable kebab-case ID `^[a-z0-9]+(-[a-z0-9]+)*$`, 1–64 characters.
- Non-empty `description` with a configurable limit (`skill_max_description_chars`,
  default 1024) for reliable activation.
- Frontmatter serialized as valid JSON strings, which are also valid YAML.
- Markdown sections `## <title>`.
- Resources only in `references/`, `templates/`, or `scripts/`.
- `SKILL.md` can only be at the skill root; nested ones are rejected.

## Resources

- `references/`: notes and reference material.
- `templates/`: reusable templates.
- `scripts/`: auxiliary automations, always treated as inert data.

PSE scans scripts and resources for destructive commands, remote
execution, secrets, and exfiltration. **It never executes them**. Binary,
non-UTF-8, hidden, symlink, dangerous, or out-of-bounds files are skipped
and reported in the import report.

## Composite, versioned artifact

The internal source of truth does not depend on the OpenCode format. Each generation or
import is saved as a canonical JSON manifest at:

```text
skills/<session_id>/manifest.json
```

```json
{
  "format": "pse-skill-manifest",
  "format_version": 1,
  "skill_id": "review-changes",
  "name": "Review changes",
  "description": "Reviews changes when the user asks for a review.",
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

`ArtifactStore` versions the set atomically. Version 1 of an
imported skill preserves the original state and is immutable. Reimporting the same
path detects the change by hash and creates a new version or a new session,
without overwriting the previous one. The original on disk is not modified except for an explicit
export with reinforced confirmation.

## Import limits

| Limit | Default |
|---|---|
| Files | 100 |
| Bytes per file | 200,000 |
| Total bytes | 2,000,000 |
| Depth | 6 |
| Encoding | Strict UTF-8 |
| Symlinks | Not followed |

Everything skipped appears in the report with its relative path and reason. Archives
and URLs are not supported currently.

## Compatibility

- PSE validates the format it imports and exports; it does not install or register skills.
- PyYAML was not added: frontmatter is parsed with a subset of
  top-level scalars and the rest is preserved as text.
- Export paths are validated and are not overwritten silently.
- Future OpenCode changes must be handled in the importer/exporter without
  altering the internal model.
