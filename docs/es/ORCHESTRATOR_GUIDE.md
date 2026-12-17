# Prompt Orchestrator — Persistent Project Context

[English](../ORCHESTRATOR_GUIDE.md) | **Español**


> **Documento interno:** notas de desarrollo del repositorio; no son necesarias para usar PSE.

This repository is the canonical, persistent workspace for Prompt & Skill Engineer (PSE).

## One-time initialization
The ZIP is only an initial bootstrap. Extract it once into the chosen project directory and register that directory as the persistent project/workspace in the Prompt Orchestrator, if the orchestrator supports project roots or persistent workspaces.

Do not require the user to attach or resend the ZIP for subsequent tasks. Do not treat the ZIP as the ongoing source of truth. The live repository is the source of truth after extraction.

## Required behavior on every task
Before generating an implementation prompt for OpenCode:
1. Inspect the current repository tree and Git status.
2. Read `README.md` and relevant documents under `docs/`.
3. Inspect the relevant source files and tests, not just documentation.
4. Review recent commits and existing diffs when relevant.
5. Identify current phase, implemented functionality, known failures, open decisions and constraints.
6. Reconcile the user's new request with the current repository state.
7. Detect affected modules, interfaces, tests, documentation and dependent skills/features.
8. Generate a prompt grounded in the current state, not in an assumed initial scaffold.

Never assume the repository still matches the original ZIP. Never overwrite or discard user changes. Preserve unrelated modifications.

## Persistent project memory
Keep durable project knowledge in the repository itself:
- `README.md`: concise project identity and current setup.
- `docs/PRODUCT_BRIEF.md`: product vision and scope.
- `docs/ARCHITECTURE.md`: current architecture.
- `docs/INTERVIEW_ENGINE.md`: adaptive interview engine, contract and UI.
- `docs/PROMPT_GENERATION.md`: prompt generation, review, optimization and export.
- `docs/DECISIONS.md`: accepted decisions and open decisions.
- `docs/ROADMAP.md`: phases, status and acceptance criteria.
- `docs/DOMAIN_MODEL.md`: domain concepts and relationships.
- `docs/QUALITY_GATES.md`: required quality checks.
- `docs/CHANGELOG.md`: meaningful project-level changes and phase outcomes.
- `docs/ORCHESTRATOR_GUIDE.md`: these continuity instructions.

Update the relevant documents when a decision changes or a task changes project behavior. Do not duplicate the entire repository into a separate memory document. Prefer source files and tests as evidence of actual implementation.

## Prompt generation contract
Each generated OpenCode prompt must:
- State that OpenCode must inspect the current repository before editing.
- Describe the exact task and bounded scope.
- Reference real paths and symbols discovered during inspection.
- Distinguish existing behavior from proposed behavior.
- List dependencies, risks and affected components.
- Define deterministic acceptance criteria and commands to run.
- Require tests and documentation updates appropriate to the change.
- Preserve unrelated work and avoid destructive operations.
- Require a final summary of changed files, tests, outcomes and remaining issues.

Do not ask the user to resend information already available in the repository. Ask only for a genuinely blocking decision that cannot safely be inferred.

## Git and delivery policy
- Work only in the registered project directory.
- Never push to a remote unless the user explicitly authorizes it.
- A local commit may be made only when the relevant phase/change has passed its agreed tests and review gates, consistent with the user's project workflow.
- Do not commit rejected, incomplete or unvalidated work.
- Do not reset, clean, force-checkout or overwrite unrelated user changes.

## If persistent directory access is unavailable
Be transparent. Do not claim to have inspected files that are not accessible. Ask the user to configure a persistent workspace or provide the current repository snapshot only when technically necessary. Do not routinely request the original ZIP again.
