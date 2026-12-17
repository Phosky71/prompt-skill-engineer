# PSE 0.10.0 - Release Notes

**English** | [Español](es/RELEASE_NOTES_0.10.0.md)


**Date:** 2026-12-17
**Version:** 0.10.0
**License:** MIT

## Summary

PSE 0.10.0 adds the generic `openai_compatible` provider, valid for any
service that implements non-streaming OpenAI Chat Completions, and stores the
API key in the system's secure store (`keyring`) instead of in files. `fake`,
`reflection` and `pse context` keep their behavior.

## What's New in 0.10.0

- **`openai_compatible` provider:** non-streaming Chat Completions and optional
  `GET /models` for verification; no API Responses, streaming, tools or
  extensions. Reuses the existing `AIProvider`, limits and redaction.
- **Configuration:** `PSE_AI_PROVIDER=openai_compatible`, `PSE_AI_BASE_URL` and
  `PSE_AI_MODEL`; `pse provider set` stores the non-secret profile in
  `<data_dir>/provider.json` under the current precedence.
- **Base URL validation:** `https` required; `http` only on loopback or a
  private network with an explicit warning; rejection of embedded credentials,
  queries, fragments and URLs ending in `/chat/completions`, `/responses` or
  `/models`; trailing slash normalized.
- **HTTP security:** TLS always verified with no option to disable it, no
  redirects followed, bounded timeout and maximum response of 2 MiB;
  401/403/404/429/5xx errors translated without reproducing bodies or headers.
- **Credential store:** `keyring>=25.7,<26.0`, service `pse` and stable user
  `<provider>@<host>[:<port>]`; only secure system backends
  (Windows Credential Manager, macOS Keychain, Secret Service/libsecret,
  KWallet; chains with all their members secure); rejection of `keyrings.alt`,
  `fail`, null and unknown backends. Resolution order: `PSE_AI_API_KEY`
  (environment/configuration) > store > none. Reports include origin and
  backend, never the value.
- **Commands:** `pse provider set` (interactive with hidden input or
  `--key-stdin`, never key as an argument), `pse provider show` and
  `pse provider clear` (`BORRAR` or `--yes`). First configuration of a host
  other than Reflection with the target host visible and textual confirmation
  `CONFIRMAR`, persisted per host.
- **Diagnostics:** `pse doctor` and `pse doctor --verify-provider` show host,
  model, key origin and backend; with `openai_compatible` they keep the three
  minimal Chat Completions requests and add optional `GET /models` with clear
  degradation if the server does not implement it.
- **Documentation:** new [`PROVIDERS.md`](PROVIDERS.md); update of README,
  usage guide, CLI, configuration, Reflection, dependencies, decisions
  (ADR-050), pending items, roadmap and project status.
- **Version:** 0.10.0 in the single source, `uv.lock`, documentation and tests.

## Planned Verification

- Local matrix on Python 3.11–3.14 with tests, coverage ≥96 %, `ruff check`,
  `ruff format --check`, `mypy src`, `uv lock --check`, `pip-audit`, `actionlint`,
  `uv build`, ephemeral `twine check` and clean install of wheel and sdist with
  smoke tests for `pse provider show` and `pse context`.
- Manual verification on Windows with a simulated server on loopback, a
  temporary entry in Credential Manager cleaned up at the end, and the previous
  installation state of `pse` restored.
- CI green on `main` and annotated tag `v0.10.0` after CI is green.
- Live Reflection: not verified due to the absence of `PSE_AI_API_KEY` in the
  environment (re-verified on 2026-12-17).
