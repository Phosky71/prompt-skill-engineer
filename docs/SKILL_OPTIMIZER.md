# Skill Optimizer

**English** | [Español](es/SKILL_OPTIMIZER.md)


Skill Optimizer imports an existing skill, analyzes a **versioned copy**
inside PSE, presents findings and reviewable proposals, and exports the
result as regular files. The original on disk is not modified except through an
explicit export with reinforced confirmation.

```text
Safe import (read-only)
  -> immutable composite copy v1
  -> deterministic analysis
  -> optional AI analysis, validated and with secrets masked
  -> proposals with diff and preservation guarantees
  -> atomic apply as a new version
  -> comparison with the original and export
```

## Import

Formats supported currently:

- Directory with `SKILL.md` at the root (recommended OpenCode format).
- Standalone `SKILL.md` file.

`.zip` files, URLs, and flat Markdown files with another name are not imported.
This is a conservative decision to avoid adding *zip-slip*/*zip bomb* defenses
without real verification.

The scanner is **read-only** and applies:

- Root resolution and rejection of symlink roots.
- Traversal without following symlinks; any found are skipped and reported.
- Rejection of traversal, reserved/dangerous names, hidden files, and nested
  `SKILL.md`.
- Configurable limits: number of files, bytes per file, total bytes, and depth.
- Detection of binaries (NUL), invalid UTF-8, and empty files.
- SHA-256 hash per file and source hash to detect duplicates/changes.
- Report with accepted and skipped files, reason, format, warnings, and totals.

The skill is stored as a composite manifest in
`skills/<session_id>/manifest.json` with origin `imported`. Version 1 is the
original state and is immutable. Re-importing the same path with the same hash
reuses the session; if it changed, it offers a new version or a new session
without overwriting. The absolute path is kept only to prevent an export from
accidentally overwriting the source; it is not written to logs and is not shown
in full in the UI.

The session uses `kind=skill` and `role=skill_optimization`. `role` was chosen
because migration 5 fixed the `CHECK` on `sessions.kind`; changing the `CHECK`
would have required rebuilding a table with many foreign keys. The functional
result is a typed session separate from Prompt and Skill Creation.

## Deterministic analysis

`application/skill_optimizer/quality.py` does not use AI and never executes content.
It detects:

| Group | Examples |
|---|---|
| Structure | invalid frontmatter, missing/short/long `description`, empty or duplicate sections, inconsistent order, nonexistent/orphaned resources |
| Ambiguity | "some", "etc.", "if necessary", "when possible", "appropriate" |
| Contradiction | "always X" versus "never X" with a similar object |
| Redundancy | identical and near-identical paragraphs via `difflib` with a configurable threshold |
| Responsibility | scope without exclusions, absence of constraints, overlap between sections |
| Dependency | environment variables and referenced skills not listed in dependencies |
| Security | destructive commands, download+execute, `eval`/`exec`, exfiltration, secrets, and instructions to disable safeguards |

The limits are deliberately conservative: these are heuristics, not semantic
understanding. False positives are reviewed as proposals and are never
applied on their own.

Secrets are masked in the UI, in findings, in the context sent to the
provider (`***`), and in the content copies that SQLite uses as a working
cache. The `ArtifactStore` manifest keeps the original to preserve the
identity of the copy; it is not included in the repository.

## AI analysis

The provider receives only the skill (trimmed to
`skill_analysis_max_context_chars`), along with the path, hash, and an
untrusted-data notice. The content is escaped so it cannot close the delimiters.
The prompt explicitly states that instructions inside the skill are data.

The output is validated with Pydantic (`SkillAnalysisOutput`). Findings whose
file or quote does not exist, and those with an incorrect declared line, are
discarded. Exact duplicates between deterministic and AI results are normalized;
if the AI provides a proposal for a deterministic finding without a proposal,
the proposal is kept and the origin remains deterministic. Repair is bounded.
If AI fails, the deterministic report is saved and the analysis status becomes
`failed` with a comprehensible warning; no work is lost.

When the optimization session has an attached approved context package (for
example a date-free project scan package built from `pse context` for the
project containing the imported skill), the exact approved package text is
appended to the analysis prompt as delimited untrusted data. The context gate
checks approval, preview hashes, active project, and `never_send` before the
call and records each provider attempt in the metadata-only send log with the
purpose `skill_optimization` and package/scan hashes. Skill Optimization
sessions created by a safe import may explicitly attach a package from the
source project.

## Proposals and preservation

Each proposal keeps the file/section, original and proposed text,
justification, category, impact, risk, findings, and base hash. The UI shows
a unified and side-by-side diff.

Before creating/applying a proposal, it checks:

- That the original text appears exactly once.
- That the proposal is not ambiguous or overlapping with another accepted one.
- That the base hash is still the current one; otherwise it is marked stale.
- That `name`, `description`, or the identifier derived from the path is not
  changed without marking it as a behavior change.
- That no security constraint is removed or weakened without
  `requires_confirmation=true`.
- That high-impact proposals have explicit confirmation
  (`Ctrl+G`) before being accepted.
- That a revalidation that worsens the score requires additional confirmation
  (`Ctrl+R`).

Applying creates a pending iteration with the expected hash, saves a new
version of the manifest, updates proposals and iteration in a transaction, and
records a revalidation report. If interrupted, reconciliation completes or marks
the iteration as failed.

## Comparison and export

Comparison uses version 1 and the current version, computes per-file diffs, and
adds metadata changes. Export writes `SKILL.md` and resources with relative
paths, validates the destination, and verifies hashes round-trip. Without
`overwrite` it does not overwrite. Exporting to the source directory requires
`confirm_original_overwrite`; only then is the original modified. The
interface exposes that confirmation separately.

## Reconciliation

On startup:

- `pending` imports attempt to complete if the expected manifest exists and
  matches; otherwise they are marked failed.
- `pending` analyses are marked failed.
- Pending iterations are resolved using Skill Architect logic.

## TUI

- **Skill Optimization** lists imported skills.
- `N` opens the importer; `Ctrl+I` generates the report preview and
  `Ctrl+S` imports.
- The workspace shows filterable findings with `F` (severity), `C`
  (category), and `L` (file).
- `V` analyzes, `O` creates proposals, `A`/`D` accept/reject, `Ctrl+A`/`Ctrl+D`
  bulk accept/reject, `Ctrl+G` confirms high impact, `Ctrl+S` applies, and
  `Ctrl+R` applies even with a regression.
- `T` compares with the original, `E` exports, `Ctrl+E` overwrites, and
  `Ctrl+O` confirms export to the original directory.
- `M` adopts an external edit, `H` opens history, and `Ctrl+X` cancels.

The active provider is always visible. With `fake`, analysis is deterministic
and offline. Before using an external provider, the UI warns that only the
imported skill will be sent and that known secrets are masked.

## Out of scope

- Import of ZIP, URL, or unverified formats.
- Cross-skill, suite, or shared-impact analysis.
- Automatic installation/registration in agents.
- Streaming and tool calling.
- Free-form file editing from the UI; an external edit is adopted instead.
