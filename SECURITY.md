# Security Policy

PSE handles local project metadata, prompts, skills, knowledge and optional AI
provider credentials. We take security reports seriously and ask that you
report vulnerabilities privately.

## Supported versions

| Version | Supported |
|---|---|
| 0.11.x | Yes |
| 0.10.x and older | No (upgrade to the latest release) |

## Reporting a vulnerability

**Do not open a public GitHub issue, discussion, or pull request for a security
vulnerability.**

Send a private report to [contacto@operiasystems.com](mailto:contacto@operiasystems.com)
with the subject `PSE Security Report`. Include:

- the affected version and operating system;
- a clear description of the issue and its security impact;
- minimal reproduction steps, if available;
- any relevant logs or configuration **with tokens, API keys, credentials,
  private paths, and personal data removed**.

Never send real credentials, private keys, or sensitive user data. If you need
to demonstrate a secret-handling issue, use clearly synthetic placeholder values.

## What to expect

- We aim to acknowledge receipt within **5 business days**.
- We aim to provide an initial assessment and next steps within **10 business days**.
- We will coordinate disclosure with you and aim to release a fix, or a documented
  mitigation, within **90 days** of confirming a vulnerability. Timelines may vary
  with severity and complexity; we will keep you informed of material delays.
- We will credit reporters in the release notes if requested and appropriate,
  unless you prefer to remain anonymous.

## Scope

Reports about the following are especially welcome:

- secret exposure or credential leakage through logs, UI, SQLite, profiles,
  exports, or provider requests;
- execution of imported prompt, skill, or knowledge content;
- path traversal, unsafe artifact handling, backup/restore weaknesses, or
  symlink escapes;
- SSRF, URL validation, redirect, TLS, or provider error-handling weaknesses;
- bypasses of approval, masking, budget, role, or local-only guarantees.

The following are generally out of scope unless they demonstrate a concrete
security impact: findings that require an already-compromised local account or
modified installation; social engineering; denial of service against a local
desktop solely through expected resource limits; and reports about third-party
services or the AI provider's own infrastructure.

## Safe harbor

We support good-faith security research that respects privacy, avoids
destructive actions, does not access other users' data, and gives us reasonable
time to fix the issue before public disclosure. Do not test against systems or
accounts you do not own or have permission to test.

## Security updates

Security fixes are released in the latest supported release and documented in
[`docs/CHANGELOG.md`](docs/CHANGELOG.md) and the GitHub release notes when
available. Please keep your installation updated.
