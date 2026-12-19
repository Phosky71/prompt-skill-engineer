# Project Knowledge

**English** | [Español](es/PROJECT_KNOWLEDGE.md)


Project Knowledge turns the project into persistent memory of objectives,
requirements, constraints, decisions, documentation, and risks. Knowledge
is **local-first**, versioned, and always treated as **untrusted data**:
it is never executed and can only reach a provider via a context package
previewed and approved by the user.

```text
Knowledge entries (versioned Markdown + SQLite metadata)
  -> deterministic search (FTS5 or fallback)
  -> explainable selection per task
  -> context package with preview, budget, and hash
  -> explicit approval
  -> send to provider + auditable log
  -> reviewable proposals, analyses, and export
```

## Model

| Entity | Purpose |
|---|---|
| `KnowledgeTypeDefinition` | Configurable types as data: objective, requirement, constraint, architectural decision, documentation, glossary, risk, and open question. |
| `KnowledgeEntry` | Project entry with stable key, type, title, tags, status, validity, origin, source, hash, artifact, and version. |
| `KnowledgeEntryVersion` | Metadata snapshot of each edit; the content lives in the `ArtifactStore`. |
| `KnowledgeLink` | Validated link from an entry to a prompt, skill, suite, session, artifact, or another entry. |
| `KnowledgeRelation` | Relation between entries: replaces, contradicts, depends on, or derives from. |
| `KnowledgeProjectProfile` | Project state (active, archived, deleted) and context policy. |
| `KnowledgeContextPolicy` | Allowed types, inclusion of inferred/secret entries, character/token budget, and `never_send` mode. |
| `KnowledgeContextPackage` | Curated knowledge entries or a read-only project scan with source metadata, exact version/scan hash, masked text, package hash, budget, and status. |
| `KnowledgeSendLog` | Audit of each send: provider, model, purpose, package hash, scan hash when present, size, entries, and result. |
| `KnowledgeImportJob` | Document import with report, duplicates, and recovery. |
| `KnowledgeProposal` | Reviewable creation or update proposal, with justification, diff, and status. |
| `KnowledgeAnalysis` | Deterministic + AI findings, severity, origin, and score. |

### States and transitions

- `confirmed`: only the user can confirm an entry.
- `inferred`: preloaded or proposed knowledge; it never becomes
  confirmed on its own.
- `pending`: incomplete information.
- A confirmed entry is not automatically downgraded.
- `current` / `possibly_obsolete` / `obsolete`: obsolescence is **marked** when
  the source changes, but it is never archived or rewritten on its own.
- `active` / `archived` / `deleted`: deletion is logical and preserves history.
- An edit creates a new version; reverting creates another version without
  destroying previous ones.

## Persistence and versioning

Migration **8** adds, without modifying earlier migrations:

- `knowledge_profiles`, `knowledge_types`.
- `knowledge_entries`, `knowledge_entry_versions`.
- `knowledge_links`, `knowledge_relations`, `knowledge_entity_links`.
- `knowledge_imports`.
- `knowledge_context_packages`, `knowledge_sends`, `knowledge_usages`,
  `knowledge_session_contexts`.
- `knowledge_proposals`, `knowledge_analyses`, `knowledge_search`.
- `interview_contradictions.knowledge_entry_id` to trace contradictions.

Migration **9** adds, without modifying earlier migrations, the project scan
source metadata columns `source_kind`, `source_label`, and `source_scan_hash`
on `knowledge_context_packages`, and `source_scan_hash` on `knowledge_sends`.

Each entry is stored as a regular Markdown file in the `ArtifactStore`
(`knowledge/<project>/<entry>.md`), with metadata and hashes in SQLite. Editing,
reverting, or accepting a proposal creates a new version of the artifact.
Integrity, diffing, and reversion reuse the machinery from earlier phases.

Titles, tags, details, indexes, and packages are stored **masked** if they
contain secrets. The original content remains in the local artifact so as not to
break the source; the UI and the provider only see the redacted version.

## Projects and entities

Projects can be created, listed, renamed, archived, and deleted. Deletion is
logical: it keeps the project row and does not delete shared prompts, skills, or
suites. Entities are associated through validated links, and a skill can belong
to multiple projects. The deletion policy is documented in ADR-038.

## Documentation import

Only `.md` and `.txt` are accepted from a chosen directory, with the same
defenses as skill import:

- symlink roots and files rejected/skipped;
- limits on files, bytes per file, total bytes, and depth;
- strict UTF-8, binary detection, and empty files;
- no *path traversal*; the original is not modified;
- report with accepted and skipped files and reasons;
- duplicates by SHA-256 hash;
- compensated interruption: entries created by an `applying` job are
  archived on reconciliation and the job becomes `failed`.

ZIP, URL, PDF, and other binaries are not accepted currently.

## Search and selection

Search uses FTS5 when the SQLite version supports it and a regular table with
`LIKE` + deterministic ranking when it does not. Both paths share the same
contract and tests. The index stores **masked text**, not secrets.

Ranking is explainable and deterministic: match in title, tags, and content,
type, status, validity, and a visible reason per entry. There are no
embeddings or external services. Results are paginated and bounded by
configuration.

## Context package and privacy barrier

A package contains:

- task, purpose, character budget, and approximate tokens
  (`(characters + 3) // 4`, with a minimum of 1);
- for curated knowledge: selected entries with their exact version and reason
  for inclusion;
- for project scans: `source_kind=project_scan`, the project label, the
  SHA-256 of the deterministic date-free `pse context` scan, and the exact
  budgeted scan text (no knowledge entries are created);
- masked content and hashes;
- summary of what was omitted by type, status, validity, secrets, scan rules,
  or budget.

Project scan packages reuse `application/context.py` (`build_project_context`
and `render_context`) with the same limits, default exclusions, root
`.gitignore` safe subset, secret-file exclusion, masking, symlink/junction
refusal, and no project code execution as `pse context`. The scan is always
date-free, labels the source deterministically from the folder name, and the
rendered package strictly respects both `budget_chars` and `budget_tokens`;
content beyond the budget is truncated with an explicit marker. The preview
shows the source label, scan hash, package hash, exact text, and omissions.

Mandatory flow:

1. A draft (`draft`) is built and the exact text that would be approved is shown.
2. Approval fixes `approved_hash`; if the text changes afterward, it is blocked.
3. Sending requires explicit confirmation, an approved package, an active project,
   and `never_send=False`.
4. Within Project Knowledge only `service_context` calls the provider. The sent
   text comes from the stored package and is not reconstructed. Orchestration
   flows (interviews, prompt/skill generation and review, skill optimization
   analysis) receive approved package text only through the context gate, which
   revalidates approval, hashes, project state, and `never_send` before every
   provider call.
5. Each attempt is logged in `knowledge_sends` with package hash, size,
   provider, model, purpose, scan hash when present, and result, without storing
   sensitive content, paths, or keys.
6. Analysis and proposal AI receives only the approved package.

The `fake` provider is likewise shown as the active local/simulated provider and
makes no network calls. An architecture test verifies that no other knowledge
module calls the model and that `exec`, `eval`, and subprocess are not used.

## Integration with flows

- Prompt and Skill interviews accept an approved package ID. When starting an
  interview, the package is attached before the first provider call, so the
  first turn already includes its exact approved text as delimited untrusted
  data. Curated knowledge packages also preload the specification as
  **inferred**, with `knowledge_entry_id` and a reference to the entry; the user
  confirms, edits, or rejects it. Project scan packages have no entries and add
  no inferred items.
- Contradictions between the confirmed specification and inferred knowledge
  are recorded as open contradictions from the interview specification, with a traceable
  `knowledge_entry_id`.
- Prompt and Skill generation and AI review include the session's approved
  package text as delimited untrusted data; each provider attempt is recorded
  in the metadata-only send log with the package/scan hashes and purpose.
- Generated artifacts store the package and entries used via
  `knowledge_usages`; the Prompt and Skill UI records this on generation.
- Skill Optimization imports can attach an approved package to the import
  session (including a package from the project where the scanned skill lives);
  its AI analysis includes that text and logs the send. Suite and Skill
  Optimization offer a visible approved-package field and record usage on
  apply/import.
- When a session closes, deterministic proposals can be generated from
  confirmed items; accepting a proposal creates/updates an entry. The AI
  variant also exists and uses an approved package.
- Results remain reproducible from metadata: the package stores project ID,
  source kind, label, scan hash, rendered/approved hash, and the send log
  records purpose and hashes per provider call.

## Analysis and proposals

Deterministic analysis detects confirmed contradictions, duplicates by
hash/similarity, vague entries, requirements without acceptance criteria,
decisions without alternatives/consequences, broken links, obsolescence, and
gaps in expected types. Optional AI adds findings with Pydantic, discards
nonexistent references, redacts secrets, and uses origin `ai`; the final score
is calculated by code.

Proposals are stored as `proposed`, accepted/rejected explicitly, and
write nothing until accepted. An application failure marks them `failed`.

## Export

Explicit export creates a directory with:

- one `.md` per entry with metadata header and content;
- `INDEX.md`;
- `knowledge-manifest.json` with hashes.

The destination cannot be a symlink or file; if it exists it requires `overwrite`.
Publishing uses temp + backup and round-trip SHA-256 verification. This format is
not automatically imported currently.

## Configuration

Main variables: `PSE_KNOWLEDGE_MAX_ENTRIES`,
`PSE_KNOWLEDGE_ENTRY_MAX_CHARS`, `PSE_KNOWLEDGE_IMPORT_MAX_FILES`,
`PSE_KNOWLEDGE_IMPORT_MAX_FILE_BYTES`, `PSE_KNOWLEDGE_IMPORT_MAX_TOTAL_BYTES`,
`PSE_KNOWLEDGE_IMPORT_MAX_DEPTH`, `PSE_KNOWLEDGE_CONTEXT_MAX_CHARS`,
`PSE_KNOWLEDGE_CONTEXT_MAX_TOKENS`, `PSE_KNOWLEDGE_CONTEXT_MAX_ENTRIES`,
`PSE_KNOWLEDGE_CONTEXT_ITEM_MAX_CHARS`,
`PSE_KNOWLEDGE_SEARCH_MAX_CANDIDATES`,
`PSE_KNOWLEDGE_DUPLICATE_SIMILARITY`, and `PSE_KNOWLEDGE_USE_FTS`.

## Limits

- No embeddings, vector databases, remote sync, or multiuser support.
- No ZIP/PDF/URL or automatic import of complete projects; project scan packages
  are explicit, previewed drafts and do not create knowledge entries.
- No sending knowledge or project context outside the approved package.
- Real Reflection Beam remains unverified without a key.
