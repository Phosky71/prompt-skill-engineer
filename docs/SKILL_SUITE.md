# Skill Suite Architect

**English** | [Español](es/SKILL_SUITE.md)


Skill Suite Architect groups already generated or imported skills into a
**versioned set** with dependencies, contracts, interfaces and conventions. It
validates the set deterministically, computes the impact of proposed changes and
applies coordinated all-or-nothing changes without destroying history.

```text
Suite defined as data (members with pins)
  -> dependency and interface graph
  -> joint validation (contracts, conventions, responsibilities, security)
  -> deterministic impact of accepted proposals
  -> atomic change set with new suite version
  -> export to OpenCode directories + PSE manifest
```

The suite is a **composition** artifact: it does not regenerate skills or
execute their content. An approved Project Knowledge context
package can be attached; usage is recorded in `knowledge_usages`. Imported
originals and local artifacts remain intact except through explicit export.

## Domain model

| Entity | Purpose |
|---|---|
| `SuiteDefinition` | Name, description, status, version and complete composition. |
| `SuiteMember` | Skill with `generation_id`, `artifact_id`, `skill_id`, directory, role, responsibilities and optional `pinned_version`. |
| `SuiteDependency` | Directed edge `from_skill_id -> to_skill_id` with type (`required`/`optional`), version constraint and reason. |
| `SuiteContract` | Shared contract with input/output fields, producers and consumers. |
| `SuiteInterface` | Typed relationship between two members (`input`, `output`, `file`, `convention`) and optional contract. |
| `SuiteConvention` | Suite rule (`naming`, `language`, `output_format`, `required_sections`) with severity. |
| `SuiteVersion` | Immutable snapshot of a complete definition. |
| `SuiteReview` | Result of a joint validation with verdict and findings. |
| `SuiteImpactReport` | Classification, affected dependents, touched contracts/conventions and simulated verdict. |
| `SuiteChangeSet` | Coordinated set of changes with status and before/after versions per skill. |

Skill identifiers are validated as portable `kebab-case`. A member without
`pinned_version` uses the artifact's current version; with a pin, validation
checks that the version exists.

## Persistence

Migration **7** adds, without modifying migrations 1-6:

- `skill_suites`: canonical JSON definition, version, status and dates.
- `skill_suite_versions`: immutable suite versions.
- `skill_suite_reviews`: joint validations.
- `skill_suite_impacts`: impact reports.
- `skill_suite_changes`: change sets and their status.

The definition is stored as canonical JSON validated by Pydantic. A suite
version is never overwritten: editing, reverting or applying a change creates a
new version. Reverting restores the composition as a new version and keeps all
previous history.

The suite session is independent: it does not use `SessionKind` or create
interview rows. The suite domain references generations and artifacts from
Skill Architect and proposals from Skill Optimizer.

## Joint validation

`application/suite/analysis.py` orchestrates joint validation and impact;
`analysis_rules.py` contains the rules for contracts, conventions,
responsibilities, text dependencies and security propagation. Each skill's
individual linter is also applied:

| Group | Checks |
|---|---|
| Suite | Member limit, portable IDs, ID collision, declared directory, member without artifact, nonexistent pin. |
| Graph | Edges from/to nonexistent members, canonical cycles, orphan members, high in-degree, dependency limit, version constraints. |
| Contracts | Nonexistent producers/consumers, contract without producer or consumer, duplicate names, input fields not declared by the producer, contract consumed without a producer. |
| Interfaces | Nonexistent source/target and referenced contract that does not exist. |
| Conventions | `kebab-case`, language (`es`/`en`), output format and required sections. |
| Responsibilities | Member without responsibilities and overlap by similarity. |
| Text dependencies | `@skill` or `references/skill/` references without a declared dependency and declared dependencies that are not used. |
| Security | Propagation of risk findings to members that depend on the affected skill. |

The verdict (`ready`, `warnings`, `blocked`) is always computed by code from
the severity of findings; AI never issues or lowers it.

## Impact and compatibility

Impact is computed over **accepted proposals** from Skill Optimizer. For each
change:

1. The proposal is applied in memory to obtain the new files.
2. `SKILL.md` is compared: disappearance, name, description and deleted files.
3. Contracts where the member is a producer are checked: a consumed output that
   disappears is an error.
4. Touched contracts and conventions are recorded.
5. The entire suite is revalidated with the simulated changes.

Deterministic classification:

- `compatible`: no findings or regression.
- `potentially_incompatible`: warnings exist (metadata, deleted files or
  revalidation with more warnings).
- `incompatible`: errors exist, proposals cannot be applied or revalidation
  worsens the verdict to `blocked`.

Potentially incompatible or incompatible changes require explicit confirmation;
a revalidation regression requires additional regression confirmation. AI may
add bounded semantic findings, but the final classification remains
deterministic.

## Coordinated changes

A `SuiteChangeSet` groups one or more members with their accepted proposals.
Application is all-or-nothing:

1. It checks that the suite has not changed since the analysis.
2. New versions of each skill are saved and their generations are updated.
3. The suite is updated with the new pins and a new version.
4. The suite version is recorded and proposals are marked as applied.
5. If any step fails, already saved skill versions are reverted and the change
   set is left `failed` with the error.

Startup recovery reconciles change sets in `applying` status: it attempts to
revert each previous version and marks them as failed. Reverting a suite does
not delete versions or proposals: it creates a new version with the restored
composition.

## Export

Export writes to a temporary directory and then publishes:

```text
<destination>/
  <skill-id>/
    SKILL.md
    references/...
    templates/...
    scripts/...
  pse-suite.json
```

`pse-suite.json` is a PSE manifest outside the skills (`format:
pse-suite-manifest`, format version, suite, members with version and hashes,
dependencies, contracts, interfaces and conventions). It does not install or
register skills in OpenCode. The destination must be a directory, not a symlink,
and its parent must exist. If the destination already exists, `overwrite` is
required; publishing uses a temporary backup and restores the destination if
writing fails.

`verify_export` checks the existence and SHA-256 of each file, detects invalid
or missing manifests and compares the exported suite version. The round-trip is
covered by tests.

## TUI

`Skill Suite Management` is accessible from the main menu:

- Suite list, creation and opening the workspace.
- Workspace with members, graph, JSON definition, last validation and impact.
- `V` validate, `A` add member, `E` edit JSON definition, `I` impact,
  `C` prepare change set, `Ctrl+S` apply, `X` export, `R` revert,
  `H` history and `Esc` back.
- JSON editor for members, dependencies, contracts, interfaces and conventions;
  it validates the schema before saving.
- Long-running operations show an activity indicator and domain errors in
  Spanish.

## Security and limits

- Skill content is always treated as data and never executed.
- Secrets are masked in the UI, logs, working SQLite and context sent to the
  provider; the import report shows an explicit warning.
- AI context is bounded by `suite_analysis_max_context_chars`, truncated per
  file and delimiters are escaped to reduce injection.
- AI cannot introduce nonexistent members, contracts or dependencies: its
  suggestions and findings are filtered against the real suite.
- Configurable limits: `suite_max_members`, `suite_max_dependencies`,
  `suite_high_in_degree` and `suite_responsibility_threshold`.

## Verification

- 502 tests on Python 3.11, 3.12, 3.13 and 3.14.
- 95% overall coverage.
- Corpus of defective suites (cycles, invalid IDs, broken contracts, unmet
  conventions, overlapping responsibilities) and one healthy suite.
- Tests for impact, coordinated change, rollback, reconciliation, export,
  verification and TUI.
- `ruff check`, `ruff format` and `mypy --strict` passing.
