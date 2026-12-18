# GitHub repository metadata

**English** | [Español](es/github-metadata.md)

> **Internal document:** repository publishing notes; not required to use PSE.

This file records the recommended public-facing metadata for
`https://github.com/Phosky71/prompt-skill-engineer` and the checks pending until
the repository visibility is changed by the owner. It does not change repository
visibility, settings, secrets, branches, or releases.

## Short description (160 characters maximum)

```text
Local-first prompt orchestrator for the terminal: versioned prompts, skills, suites, project knowledge, SQLite, and OpenAI-compatible providers.
```

Character count: 144 (including spaces and final period).

## Topics (maximum 20; lowercase with hyphens)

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

## GitHub CI badge

The README uses the real workflow URL:

```text
https://github.com/Phosky71/prompt-skill-engineer/actions/workflows/ci.yml/badge.svg?branch=main
```

The workflow is manual-only (`Actions → CI → Run workflow`); automatic CI runs
on Gitea (`.gitea/workflows/ci.yml`). The workflow and link are valid now, but
the badge image will render publicly only after the GitHub repository is changed
from private to public. Do not add a different placeholder URL.

## Suggested release text

**Title:** `PSE 0.11.0 — English-first prompt orchestrator for the terminal`

**Body:**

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

No GitHub Release has been created by the repository preparation task; create it
manually only when authorized.

## Workflow priority between `.gitea` and `.github`

Gitea 1.27.3 reads workflow directories from the configured `WorkflowDirs` list.
The official v1.27.3 source sets the default order to
`[".gitea/workflows", ".github/workflows"]`
(`modules/setting/actions.go`) and `listWorkflowsInDirs` in
`modules/actions/workflows.go` stops at the first existing directory. Because
`.gitea/workflows` exists in this repository, **`.gitea/workflows/ci.yml` takes
priority and `.github/workflows/ci.yml` is not detected by Gitea**.

As defense in depth, every job in `.github/workflows/ci.yml` also has the
job-level guard:

```yaml
if: ${{ github.server_url == 'https://github.com' }}
```

This keeps GitHub-hosted jobs inactive if the directory layout or Gitea
configuration changes. The Gitea workflow is kept intact and continues to use
its single Linux runner.

## Minimum-privilege design of the GitHub workflow

- Read-only `permissions: contents: read`; no write scopes.
- Every checkout uses `persist-credentials: false`.
- All actions are pinned to full commit SHAs with release tag comments; the
  Dependabot configuration updates those pins weekly.
- Uses only GitHub-hosted runners: `ubuntu-latest`, `windows-latest`, and
  `macos-latest`; never `self-hosted`.
- Manual-only: triggered only with `workflow_dispatch` (`Actions → CI → Run
  workflow`); it has no `push` or `pull_request` triggers and never uses
  `pull_request_target`.
- Every job has a `timeout-minutes` limit.
- Requires no repository secrets; optional real Reflection verification remains
  manual in the Gitea workflow with its existing opt-in input.
- Gitea jobs use only `ubuntu-latest`, matching the single available runner.

## Owner checklist before going public

- [ ] Confirm the repository owner approved changing GitHub visibility from
      private to public outside this repository task.
- [ ] Confirm no new secrets, tokens, private keys, telemetry, or local machine
      paths were committed.
- [ ] Confirm the authoring email policy for the public history is accepted; the
      existing commit/tag authoring metadata was not rewritten.
- [ ] Confirm GitHub Actions is enabled for hosted runners for the manual-only
      workflow and that no unnecessary repository secrets or write tokens are
      configured.
- [ ] Keep `GITHUB_YA_PUBLICO=no` until the owner explicitly completes the
      visibility change.

## Owner checklist after going public

- [ ] Verify with `gh repo view Phosky71/prompt-skill-engineer --json visibility`
      that the repository is public.
- [ ] Rename the archived GitHub remote locally to `github`, for example `git remote rename <archived-remote> github` (use the local remote name that points to the archived GitHub copy).
- [ ] Verify the previous GitHub history is still an ancestor of `main` before
      pushing; stop if the push is not a fast-forward and never use `--force`.
- [ ] Push `main` and the existing tags without `--force`; do not create new tags
      for repository preparation commits.
- [ ] Trigger the manual GitHub workflow (`Actions → CI → Run workflow`) three
      times to verify Linux, Windows, and macOS; correct root causes rather than
      hiding failures with `skip`, `xfail`, or retries.
- [ ] Set the public description, topics, and features with `gh`:
      description from the section above, the 20 topics above, issues enabled,
      and wiki/discussions disabled unless justified.
- [ ] Verify the README CI badge renders and the issue templates appear.
- [ ] As the repository owner, configure protected `main` branch rules, required
      CI checks, and private vulnerability reporting; these owner-only security
      settings are intentionally not changed by automation.
- [ ] Do not create GitHub Releases, publish to PyPI, or change other security
      settings without explicit authorization.
