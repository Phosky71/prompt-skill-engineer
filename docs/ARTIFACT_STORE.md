# Versioned artifact store

**English** | [Español](es/ARTIFACT_STORE.md)


`ArtifactStore` lives in `src/pse/application/artifacts.py`. It is an application service independent of SQLite and Textual: it receives the repository ports, a `TransactionManager`, and the artifacts directory.

## On-disk layout

```text
artifacts_dir/
├── prompts/demo.md                 # current canonical file (plain text)
├── skills/demo/SKILL.md
└── .pse/
    ├── history/<artifact_id>/v000001-<version_id>.md   # immutable snapshots
    ├── tmp/                                           # private temporary files
    ├── pending/<version_id>.json                     # write journals
    └── orphans/                                       # unregistered files, quarantine
```

- The canonical file is the readable, exportable artifact the user sees.
- Each version keeps an immutable snapshot; history is never rewritten.
- Snapshots use the hash and the version identifier in the name.
- `.pse/` is reserved; the user path validator rejects it.
- SQLite stores `relative_path`, `content_hash`, `size_bytes`, `created_at`, `author`, `origin`, and `note` (reason).

## Application API

| Operation | Behavior |
|---|---|
| `create_artifact(...)` | Creates the artifact and version 1; rejects an occupied path |
| `save_version(...)` | Verifies the current version and the canonical file, and adds the next version |
| `read_version(...)` | Verifies snapshot, hash, and size before returning the text |
| `get_current(...)` | Verifies the current snapshot and the canonical file |
| `list_versions(...)` | Page of versions, no mutations |
| `diff_versions(...)` | `difflib.unified_diff`, read-only |
| `revert_version(...)` | Reads the source version and **creates a new** one with the same content; the note indicates the source version |
| `adopt_external_changes(...)` | Registers an explicit external edit as a new version, preserving history |
| `verify_artifact(...)` | Verifies all snapshots and the current file |
| `reconcile()` | Repairs or rolls back journals and cleans temporary files; runs at startup |

## Atomic writing

Order of a write (`create` or `save_version`):

1. The SHA-256 and size of the UTF-8 content are computed.
2. The snapshot and canonical file are written to `.pse/tmp`, with `flush` and `fsync`.
3. A journal is written to `.pse/pending`, also atomically.
4. The immutable snapshot is published with `os.replace`.
5. A SQLite transaction is opened: the version is inserted and the artifact's `current_version`/`updated_at` are updated.
6. The canonical file is published with `os.replace`.
7. The journal is deleted.

Consequences:

- If it fails before the commit, the snapshot, temporary files, and journal are deleted; the previous canonical file **is not touched**.
- If the process is interrupted after the commit but before publishing the canonical file, the journal and the temporary file allow the publication to be completed in `reconcile()`.
- If the commit succeeds but publishing the canonical file fails in the same process, the journal is kept and the operation remains pending recovery; the next startup completes it or reports an integrity issue.
- A snapshot published before the commit without a row in SQLite is deleted if its hash matches; a file not registered in `.pse/history` is moved to quarantine (`orphans`) instead of being silently deleted.
- An old canonical file is not deleted during a failure rollback; the only publication of the canonical file happens after the commit.

The SQLite transaction and the journal are not a perfect distributed transaction, but the protocol guarantees a recoverable, verifiable state at startup. The decision is recorded in ADR-014.

## Integrity

Each read verifies:

- file existence;
- declared size;
- declared SHA-256;
- UTF-8 decoding for the text.

A discrepancy raises `ArtifactIntegrityError`, which is shown in the TUI with a comprehensible message and logged. A file modified externally is never overwritten: `save_version` first verifies the current version and the canonical file.

## Path safety

`ArtifactPathResolver` validates all segments and resolves the result with `Path.resolve()` before checking that it remains within the root. The following are rejected:

- absolute paths, `..`, backslashes, and drive prefixes;
- `.pse` as the first segment for user paths;
- control characters and `< > : " | ? *`;
- segments ending in a dot or a space;
- reserved Windows names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`…`LPT9`);
- symbolic links that resolve outside the root.

Tests cover malicious relative paths, reserved names, and symlink escape.

## History & Versions in the TUI

`HistoryScreen` lists paginated artifacts (`N`/`P`); `ArtifactVersionsScreen` lists versions; `VersionContentScreen` shows the verified content; `VersionDiffScreen` shows the diff against the previous version. It is read-only and uses `Esc` to go back. Integrity errors open `ErrorScreen` with an option to go back.

Reverting from the UI was not implemented currently; the operation exists and is tested in `ArtifactStore.revert_version`, and remains recorded as pending UI work. Adopting a manual edit of the prompt uses `adopt_external_changes`, which requires the content to differ from the current version and creates a new user version.

## Known limitations

- UTF-8 text only; binaries, attachments, and huge files are not optimized yet.
- The lock is process-level; a concurrent edit from another process is detected by hash/constraint, not coordinated with a distributed lock.
- Internal journals and snapshots are not a substitute for an external audit system.
- Physical deletion of metadata exists in low-level repositories, but `ArtifactStore` and the UI do not delete versions or history.
