# GitHub repository metadata

**English** | [Español](es/github-metadata.md)

> **Internal document:** repository publishing notes; not required to use PSE.

This file records the public-facing metadata and remaining owner-only checks
for `https://github.com/Phosky71/prompt-skill-engineer`, which is public. It
does not change repository visibility, settings, secrets, branches, tags, or
releases.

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
on Gitea (`.gitea/workflows/ci.yml`). The repository and workflow are public and
the badge renders publicly. Do not add a different placeholder URL.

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

This is the historical suggested text for 0.11.0. No GitHub Release has been
created; tags and releases remain deliberately deferred by owner decision. Do
not create a release, tag, or PyPI publication without explicit authorization.

## Workflow separation between `.gitea` and `.github`

Automatic CI runs on Gitea with `.gitea/workflows/ci.yml`. The GitHub workflow
is manual-only (`workflow_dispatch`, `Actions → CI → Run workflow`), has no
`push` or `pull_request` triggers, and never uses `pull_request_target`.

As defense in depth, every job in `.github/workflows/ci.yml` also has the
job-level guard:

```yaml
if: ${{ github.server_url == 'https://github.com' }}
```

This keeps GitHub-hosted jobs inactive if the workflow is ever processed by
another server. `.github/workflows/ci.yml` is the workflow used for manual
GitHub verification.

## Minimum-privilege design of the GitHub workflow

- Read-only `permissions: contents: read`; no write scopes.
- Every checkout uses `persist-credentials: false`.
- All actions are pinned to full commit SHAs with release tag comments; the
  Dependabot configuration has been removed, so dependency versions and action
  pins are reviewed and updated manually with `uv` and the CI dependency audit.
- Uses only GitHub-hosted runners: `ubuntu-latest`, `windows-latest`, and
  `macos-latest`; never `self-hosted`.
- Every job has a `timeout-minutes` limit.
- Requires no repository secrets; optional real Reflection verification remains
  manual in the Gitea workflow with its existing opt-in input.
- Automatic jobs on Gitea run on Linux only; the manual GitHub workflow covers
  Linux, Windows, and macOS.

## Owner checklist for the public repository

- [x] Verify with `gh repo view Phosky71/prompt-skill-engineer --json visibility`
      that the repository is public.
- [x] Keep the description in **About** equal to the short description above
      (144 characters; the description is already applied).
- [x] Confirm no new secrets, tokens, private keys, telemetry, or local machine
      paths are committed.
- [x] Confirm the authoring metadata policy for the public history is accepted;
      the existing commit and tag authoring metadata was not rewritten.
- [x] Confirm GitHub Actions is enabled for hosted runners for the manual-only
      workflow with read-only default workflow permissions and no unnecessary
      repository secrets or write tokens.
- [x] Verify the README CI badge renders and the issue templates appear.
- [ ] Apply the 20 topics above in **About → Topics**; the repository currently
      has no topics configured. Verify them on the repository page and through
      the GitHub API.
- [ ] As the repository owner, configure a `main` ruleset that blocks force-push
      and deletion. Do not require status checks: the GitHub CI workflow is
      manual-only, while automatic CI runs on Gitea.
- [ ] As the repository owner, enable **Private vulnerability reporting** in
      **Settings → Code security**; it is currently disabled.
- [ ] Do not create GitHub Releases, publish to PyPI, create new tags, or change
      other owner-only security settings without explicit authorization.
      Dependabot alerts remain a separate owner-only GitHub setting.
