# Metadatos del repositorio en GitHub

[English](../github-metadata.md) | **Español**

> **Documento interno:** notas de publicación del repositorio; no son necesarias para usar PSE.

Este archivo recoge los metadatos públicos recomendados para
`https://github.com/Phosky71/prompt-skill-engineer` y las comprobaciones
pendientes hasta que el propietario cambie la visibilidad del repositorio. No
modifica visibilidad, ajustes, secretos, ramas ni releases del repositorio.

## Descripción corta (máximo 160 caracteres)

```text
Local-first prompt orchestrator for the terminal: versioned prompts, skills, suites, project knowledge, SQLite, and OpenAI-compatible providers.
```

Recuento de caracteres: 144 (incluidos espacios y punto final). El texto
recomendado se mantiene en inglés porque es la descripción pública del
repositorio.

## Topics (máximo 20; minúsculas con guiones)

```text
prompt-engineering
prompt-orchestration
prompt-management
ai-tools
llm
skills
skill-management
terminal-ui
tui
textual
local-first
sqlite
openai-compatible
cli
python
privacy
security
pydantic
developer-tools
knowledge-management
```

## Distintivo de la CI de GitHub

El README usa la URL real del workflow:

```text
https://github.com/Phosky71/prompt-skill-engineer/actions/workflows/ci.yml/badge.svg?branch=main
```

El workflow es solo manual (`Actions → CI → Run workflow`); la CI automática se
ejecuta en Gitea (`.gitea/workflows/ci.yml`). El workflow y el enlace son válidos
desde ahora, pero la imagen del distintivo solo se verá públicamente cuando el
repositorio de GitHub deje de ser privado. No añadas otra URL de marcador de
posición.

## Texto sugerido de la release

**Título:** `PSE 0.11.0 — English-first prompt orchestrator for the terminal`

**Cuerpo:**

```markdown
PSE 0.11.0 is a local-first prompt orchestrator for the terminal (TUI). It turns
incomplete ideas into versioned prompts, skills, and skill suites, and keeps
persistent project knowledge close to the work.

Highlights:
- English by default with complete selectable Spanish (`--language en|es`,
  `PSE_LANGUAGE`, and `pse language show|set`).
- Packaged locale catalogs with safe English fallback and no heavy i18n
  dependency.
- Prompt Engineering, Skill Creation, Skill Optimization, Skill Suite
  Management, Project Knowledge, History & Versions, and Settings in one
  terminal UI.
- Deterministic SQLite-backed local state, versioned file artifacts, encrypted
  credential storage integration (`keyring`), backups/restores, diagnostics, and
  read-only `pse context` export.
- Providers: offline `fake`, optional `reflection`, and `openai_compatible` for
  OpenAI Chat Completions compatible servers.
- Project knowledge reaches a provider only through a previewed, hash-approved
  context package; secrets are masked in UI, logs, indexes, and sent content.
- Python 3.11–3.14, MIT license, English/Spanish documentation in `docs/` and
  `docs/es/`.

See `docs/CHANGELOG.md` and `docs/RELEASE_NOTES_0.11.0.md` for details.
```

La tarea de preparación del repositorio no ha creado ninguna release de GitHub;
créala manualmente solo cuando esté autorizado.

## Prioridad entre `.gitea` y `.github`

Gitea 1.27.3 lee los directorios de workflows de la lista configurada
`WorkflowDirs`. El código oficial de v1.27.3 define el orden por defecto
`[".gitea/workflows", ".github/workflows"]` (`modules/setting/actions.go`) y
`listWorkflowsInDirs` en `modules/actions/workflows.go` se detiene en el primer
directorio existente. Como en este repositorio existe `.gitea/workflows`,
**`.gitea/workflows/ci.yml` tiene prioridad y Gitea no detecta
`.github/workflows/ci.yml`**.

Como defensa adicional, todos los jobs de `.github/workflows/ci.yml` incluyen la
guarda a nivel de job:

```yaml
if: ${{ github.server_url == 'https://github.com' }}
```

Así los jobs de GitHub quedan inactivos si cambia la disposición de directorios o
la configuración de Gitea. El workflow de Gitea se mantiene intacto y sigue usando
su único runner Linux.

## Diseño de mínimo privilegio del workflow de GitHub

- `permissions: contents: read` de solo lectura; sin permisos de escritura.
- Todos los checkouts usan `persist-credentials: false`.
- Todas las acciones están fijadas por SHA completo con comentario de versión;
  Dependabot actualiza esos pins semanalmente.
- Solo usa runners alojados de GitHub: `ubuntu-latest`, `windows-latest` y
  `macos-latest`; nunca `self-hosted`.
- Solo manual: se activa únicamente con `workflow_dispatch` (`Actions → CI → Run
  workflow`); no tiene disparadores `push` ni `pull_request` y nunca usa
  `pull_request_target`.
- Todos los jobs tienen límite `timeout-minutes`.
- No requiere secretos del repositorio; la verificación real opcional de
  Reflection sigue siendo manual en el workflow de Gitea con su entrada opt-in
  existente.
- Los jobs de Gitea usan solo `ubuntu-latest`, coherente con el único runner
  disponible.

## Lista de comprobación del propietario antes de hacerlo público

- [ ] Confirmar que el propietario del repositorio aprueba cambiar la visibilidad
      de GitHub de privado a público fuera de esta tarea del repositorio.
- [ ] Confirmar que no se han añadido secretos, tokens, claves privadas,
      telemetría ni rutas locales de la máquina.
- [ ] Confirmar que se acepta la política del correo de autoría para el historial
      público; los metadatos de autoría de commits y tags no se reescribieron.
- [ ] Confirmar que GitHub Actions está habilitado para runners alojados para el
      workflow solo manual y que no hay secretos ni tokens de escritura
      innecesarios configurados.
- [ ] Mantener `GITHUB_YA_PUBLICO=no` hasta que el propietario complete
      explícitamente el cambio de visibilidad.

## Lista de comprobación del propietario después de hacerlo público

- [ ] Verificar con `gh repo view Phosky71/prompt-skill-engineer --json visibility`
      que el repositorio es público.
- [ ] Renombrar localmente el remoto archivado de GitHub a `github`, por ejemplo `git remote rename <remoto-archivado> github` (usa el nombre del remoto local que apunta a la copia archivada de GitHub).
- [ ] Verificar que el historial previo de GitHub sigue siendo ancestro de `main`
      antes de empujar; detenerse si el push no es avance rápido y nunca usar
      `--force`.
- [ ] Empujar `main` y los tags existentes sin `--force`; no crear tags nuevos
      para los commits de preparación del repositorio.
- [ ] Ejecutar manualmente el workflow de GitHub (`Actions → CI → Run workflow`)
      tres veces para verificar Linux, Windows y macOS; corregir causas raíz en
      lugar de ocultar fallos con `skip`, `xfail` o reintentos.
- [ ] Establecer con `gh` la descripción pública, los topics y las
      características: descripción de la sección anterior, los 20 topics
      anteriores, issues activados y wiki/discussions desactivadas salvo
      justificación.
- [ ] Comprobar que se muestra el distintivo de CI del README y que aparecen las
      plantillas de issues.
- [ ] Como propietario del repositorio, configurar las reglas de la rama `main`
      protegida, las comprobaciones de CI requeridas y el reporte privado de
      vulnerabilidades; estos ajustes de seguridad solo del propietario no los
      modifica la automatización.
- [ ] No crear releases de GitHub, no publicar en PyPI ni cambiar otros ajustes de
      seguridad sin autorización explícita.
