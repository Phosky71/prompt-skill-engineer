# Metadatos del repositorio en GitHub

[English](../github-metadata.md) | **Español**

> **Documento interno:** notas de publicación del repositorio; no son necesarias para usar PSE.

Este archivo recoge los metadatos públicos y las comprobaciones manuales
pendientes del propietario para
`https://github.com/Phosky71/prompt-skill-engineer`, que es público. No
modifica visibilidad, ajustes, secretos, ramas, tags ni releases del
repositorio.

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
ejecuta en Gitea (`.gitea/workflows/ci.yml`). El repositorio y el workflow son
públicos y el distintivo se muestra públicamente. No añadas otra URL de
marcador de posición.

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

Este es el texto sugerido histórico de 0.11.0. No se ha creado ninguna release
de GitHub; los tags y las releases siguen aplazados deliberadamente por
decisión del propietario. No crear una release, tag ni publicación en PyPI sin
autorización explícita.

## Separación de workflows entre `.gitea` y `.github`

La CI automática se ejecuta en Gitea con `.gitea/workflows/ci.yml`. El workflow
de GitHub es solo manual (`workflow_dispatch`, `Actions → CI → Run workflow`),
no tiene disparadores `push` ni `pull_request` y nunca usa
`pull_request_target`.

Como defensa adicional, todos los jobs de `.github/workflows/ci.yml` incluyen la
guarda a nivel de job:

```yaml
if: ${{ github.server_url == 'https://github.com' }}
```

Así los jobs alojados en GitHub quedan inactivos si el workflow se procesa en
otro servidor. `.github/workflows/ci.yml` es el workflow usado para la
verificación manual en GitHub.

## Diseño de mínimo privilegio del workflow de GitHub

- `permissions: contents: read` de solo lectura; sin permisos de escritura.
- Todos los checkouts usan `persist-credentials: false`.
- Todas las acciones están fijadas por SHA completo con comentario de versión;
  la configuración de Dependabot se ha eliminado, por lo que las versiones de
  dependencias y los pins de acciones se revisan y actualizan manualmente con
  `uv` y la auditoría de dependencias de la CI.
- Solo usa runners alojados de GitHub: `ubuntu-latest`, `windows-latest` y
  `macos-latest`; nunca `self-hosted`.
- Todos los jobs tienen límite `timeout-minutes`.
- No requiere secretos del repositorio; la verificación real opcional de
  Reflection sigue siendo manual en el workflow de Gitea con su entrada opt-in
  existente.
- Los jobs automáticos de Gitea se ejecutan solo en Linux; el workflow manual de
  GitHub cubre Linux, Windows y macOS.

## Lista de comprobación del propietario para el repositorio público

- [x] Verificar con `gh repo view Phosky71/prompt-skill-engineer --json visibility`
      que el repositorio es público.
- [x] Mantener la descripción de **About** igual a la descripción corta anterior
      (144 caracteres; la descripción ya está aplicada).
- [x] Confirmar que no se han añadido secretos, tokens, claves privadas,
      telemetría ni rutas locales de la máquina.
- [x] Confirmar que se acepta la política de metadatos de autoría para el
      historial público; los metadatos de autoría de commits y tags existentes
      no se reescribieron.
- [x] Confirmar que GitHub Actions está habilitado para runners alojados para el
      workflow solo manual, con permisos predeterminados de workflow de solo
      lectura y sin secretos ni tokens de escritura innecesarios.
- [x] Comprobar que se muestra el distintivo de CI del README y que aparecen las
      plantillas de issues.
- [ ] Aplicar los 20 topics anteriores en **About → Topics**; actualmente el
      repositorio no tiene topics configurados. Verificarlos en la página del
      repositorio y mediante la API de GitHub.
- [ ] Como propietario del repositorio, configurar un ruleset de `main` que
      bloquee force-push y borrado. No exigir checks de estado: el workflow de
      CI de GitHub es solo manual, mientras que la CI automática se ejecuta en
      Gitea.
- [ ] Como propietario del repositorio, activar **Private vulnerability
      reporting** en **Settings → Code security**; actualmente está desactivado.
- [ ] No crear releases de GitHub, no publicar en PyPI, no crear tags nuevos ni
      cambiar otros ajustes de seguridad solo del propietario sin autorización
      explícita. Las alertas de Dependabot son un ajuste independiente del
      propietario.
