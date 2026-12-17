# AI Providers and Credential Store

**English** | [Español](es/PROVIDERS.md)


PSE selects the provider with `PSE_AI_PROVIDER`. There are three registered
providers:

| Provider | Use | Network | Key |
|---|---|---|---|
| `fake` | Tests and deterministic local use (default) | None | No key used |
| `reflection` | Reflection Beam (`https://api.reflection.ai/openai/v1`) | Only when a user action requires it | `PSE_AI_API_KEY` or secure store |
| `openai_compatible` | Any service compatible with OpenAI Chat Completions | Only when a user action requires it | `PSE_AI_API_KEY` or secure store |

`pse context` does not use any of these providers, does not read the `PSE_*`
configuration, and does not open network connections.

## `openai_compatible` provider

It implements only non-streaming Chat Completions (`POST /chat/completions`)
and the optional `GET /models` query for verification. It does not use the
Responses API, SSE streaming, tool calling, `response_format`, or other
extensions. The standard parameters it supports are `model`, `messages`,
`temperature`, `max_completion_tokens`, and `reasoning_effort` when the caller
specifies them. `reasoning_content` from assistant messages is not forwarded
because it is not part of the standard Chat Completions contract.

Non-secret configuration:

| Variable | Field | Required with `openai_compatible` |
|---|---|---|
| `PSE_AI_PROVIDER=openai_compatible` | `ai_provider` | Yes |
| `PSE_AI_BASE_URL` | `ai_base_url` | Yes (base URL, usually ending in `/v1`) |
| `PSE_AI_MODEL` | `ai_model` | Yes |
| `PSE_AI_API_KEY` | `ai_api_key` | Not in the file; resolved as described in the keys section |
| `PSE_AI_TIMEOUT_SECONDS` | `ai_timeout_seconds` | No (60 s; range 1–600 s) |
| `PSE_AI_MAX_COMPLETION_TOKENS` | `ai_max_completion_tokens` | No |

Nominal example:

```powershell
$env:PSE_AI_PROVIDER = "openai_compatible"
$env:PSE_AI_BASE_URL = "https://provider.example/v1"
$env:PSE_AI_MODEL = "my-model"
$env:PSE_AI_API_KEY = "<key>"   # alternative to the secure store
pse doctor --verify-provider
```

### Base URL validation

Every base URL is validated in `Settings`, when constructing the provider, and
when running `pse provider set`; there is no path that skips it:

- `https` scheme required. `http` is allowed only on loopback (`localhost`,
  `127.0.0.0/8`, `::1`) and private network addresses (`10.0.0.0/8`,
  `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `fc00::/7`,
  `fe80::/10`). In that case an explicit warning is displayed that traffic and
  the key may be observed on the local network.
- Embedded credentials (`user:password@`), query parameters (`?`), and
  fragments (`#`), schemes other than `http`/`https`, invalid ports, and spaces
  or control characters are rejected.
- URLs that already include an endpoint are rejected: they end in
  `/chat/completions`, `/responses`, or `/models` (with or without a trailing
  slash). The **base URL** must be provided, for example the one ending in
  `/v1`.
- The trailing slash is normalized: `https://provider.example/v1/` is stored
  and used as `https://provider.example/v1`.
- TLS is always verified (`verify=True`); there is no configuration option to
  disable it. HTTP redirects are not followed (`follow_redirects=False`) so the
  `Authorization` header is not leaked to another host.
- Each request has a bounded timeout (`PSE_AI_TIMEOUT_SECONDS`, 1–600 s) and
  the response body is read up to a maximum of 2 MiB. Error bodies are neither
  read nor reproduced.

### HTTP errors

Errors are translated into readable messages without including response bodies
or headers:

| HTTP | Exception | User message |
|---|---|---|
| 401/403 | `ProviderAuthenticationError` | Authentication rejected; check the key |
| 404 | `ProviderRequestError` | Resource not found; check base URL and model |
| 429 | `ProviderRateLimitError` | Rate limit reached; retry later (with numeric `Retry-After` in the attribute) |
| 5xx | `ProviderResponseError` | Provider internal error |
| 3xx | `ProviderResponseError` | Redirect not allowed; redirects are not followed |
| Other 4xx | `ProviderRequestError` | Request rejected; check base URL, model, and parameters |

Timeout, network failure, invalid JSON, missing `choices`, and responses
exceeding the maximum size are translated into `ProviderTimeoutError`,
`ProviderNetworkError`, or `ProviderResponseError` without exposing the key.

## Persisted non-secret configuration

`pse provider set` saves the provider, base URL, model, and approved hosts in
`<data_dir>/provider.json` (by default the `platformdirs` data directory; it
can be changed with `--data-dir` or `PSE_DATA_DIR`). The file contains:

```json
{
  "version": 1,
  "provider": "openai_compatible",
  "base_url": "https://provider.example/v1",
  "model": "my-model",
  "approved_hosts": ["provider.example"]
}
```

It never contains the key. The current configuration precedence is:
constructor > `PSE_*` environment > `.env` > TOML (`PSE_CONFIG_FILE` or
`./pse.toml`) > `provider.json` > defaults. Therefore, an environment variable
or an explicit TOML overrides the saved profile.

## API key and credential store

Dependency: `keyring>=25.7,<26.0` (MIT license). The `pse` service is used with
a stable username per provider profile:
`<provider>@<host>[:<port>]`, for example `openai_compatible@provider.example`
or `openai_compatible@127.0.0.1:8765`. Reads always use explicit
`get_password(service, username)`; ambiguous credentials are not used.

### Resolution order

1. `PSE_AI_API_KEY` (environment or loaded configuration; highest priority).
2. Key stored in the system credential store for the `provider@host` profile.
3. None: the provider reports a missing key and `pse doctor --verify-provider`
   warns without making network requests.

Reports (`pse provider show`, `pse doctor`, and `doctor --verify-provider`)
show the **origin** of the key and the backend, never its value. The key is
masked in logs, exceptions, `repr`, reports, SQLite, and files; it is never
written to `.env`, `provider.json`, logs, or command-line arguments.

### Supported and rejected backends

Only system secure stores are accepted:

- Windows Credential Manager (`keyring.backends.Windows.WinVaultKeyring`).
- macOS Keychain (`keyring.backends.macOS.Keyring`).
- Secret Service (`keyring.backends.SecretService.Keyring`) and libsecret
  (`keyring.backends.libsecret.Keyring`).
- KWallet (`keyring.backends.kwallet.DBusKeyring` and
  `DBusKeyringKWallet4`).
- A `ChainerBackend` chain only if all its backends are secure.

The following are explicitly rejected, without storing anything in plaintext:
`keyrings.alt` (plaintext or fallback backend), `keyring.backends.fail.Keyring`
(no backend), the null backend (`keyring.backends.null.Keyring`), and any
unknown backend. If no usable backend is available (common on Linux without a
graphical session or D-Bus), the message states the reason and
`PSE_AI_API_KEY` continues to work as an alternative without persisting the
key.

## `pse provider` commands

### `pse provider set`

Interactive: asks for the provider, base URL, and model (or receives them with
`--provider`, `--base-url`, and `--model`) and prompts for the key with hidden
input. The key can also be piped with `--key-stdin`; it is never accepted as a
command-line argument (`--key`, `--api-key`, `--token`, etc. are rejected
without reproducing their value).

The first time a host other than Reflection (`api.reflection.ai`) is configured,
it shows the destination host, warns that approved content will be sent to that
service, and requires typing `CONFIRMAR` exactly. The approved host is kept in
`approved_hosts`; subsequent configurations of the same host do not ask again.
If the host changes, confirmation is required again. Choosing `fake` saves only
the provider and does not ask for a URL or key.

```powershell
pse provider set
pse provider set --provider openai_compatible --base-url https://provider.example/v1 --model my-model
# --key-stdin reads a line from stdin from a secure source of your choice; do not
# store it in .env files or in arguments.
pse provider set --provider openai_compatible --base-url https://provider.example/v1 --model my-model --key-stdin
```

Do not use `--key` or similar options: they do not exist and the value would be
rejected. If the backend is not secure or fails, the command exits with code 1,
explains the reason, and does not save the key or the profile.

### `pse provider show`

Shows the provider, base URL, destination host, model, key origin, credential
backend, and profile (`service pse, user ...`). It does not show the key or make
network requests.

```powershell
pse provider show
```

### `pse provider clear`

Deletes the key from the store for the configured profile; asks you to type
`BORRAR` (unless `--yes` is used). It does not delete the non-secret profile or
the environment variable. If there was no stored key, it says so and exits with
code 0.

```powershell
pse provider clear
pse provider clear --yes
```

Exit codes for `pse provider`: `0` success; `1` store or write failure; `2`
invalid arguments/configuration or cancelled confirmation.

## Verification with `pse doctor --verify-provider`

With `openai_compatible`, the command shows the destination host, model, key
origin, and backend, and performs the same **three minimal Chat Completions
requests** as with Reflection:

1. connectivity/authentication with a brief response;
2. structured JSON generation validated locally;
3. request with an invalid model to check error translation.

Additionally, before those three, it optionally queries `GET /models` to report
the catalog and whether the configured model appears in it. If the server does
not implement `/models` (404/405/501), it degrades with a clear message and
continues with the three requests. Error bodies and headers are not sent to the
output, and the key never appears. Exit codes remain: `0` success or warning
without credentials; `1` verification failure; `2` argument or configuration
error.

## Reflection Beam

Reflection's official documentation, re-verified on 2026-12-17, still
indicates the base URL `https://api.reflection.ai/openai/v1` for its
OpenAI-compatible endpoint. The `reflection` provider remains intact: it keeps
its specific handling of `reasoning_content`, `reasoning_effort`, retention
headers, and error details, so it is not reimplemented as an
`openai_compatible` configuration. Details in
[`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Guarantees and tests

The suite does not use the network or real keys: providers are tested with
`httpx.MockTransport` and the store with an in-memory keyring backend; an
automatic fixture blocks the real store in all tests. It covers URL validation,
key precedence, missing/insecure backends, `provider set/show/clear`, host
confirmation, redirects not followed, 401/403/404/429/5xx errors, timeout,
maximum size, `/models` degradation, masking, and absence of the fake key in
outputs, logs, SQLite, and files; `fake`, `reflection`, and `pse context`
maintain their guarantees.
