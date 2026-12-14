"""Versioned, idempotent SQLite migrations.

Each migration runs inside one immediate transaction together with its row in
``schema_migrations``. A failure rolls the whole migration back.
"""

from __future__ import annotations

from dataclasses import dataclass

from pse.domain.errors import MigrationError, PSEError
from pse.domain.models import utc_now
from pse.infrastructure.database.connection import Database

MIGRATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TEXT NOT NULL
)
"""


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    description: str
    statements: tuple[str, ...]


MIGRATIONS: tuple[Migration, ...] = (
    Migration(
        version=1,
        description="initial metadata schema",
        statements=(
            """
            CREATE TABLE projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE sessions (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('active', 'paused', 'completed', 'archived')
                ),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_sessions_project_id ON sessions(project_id)",
            """
            CREATE TABLE artifacts (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                session_id TEXT REFERENCES sessions(id) ON DELETE SET NULL,
                kind TEXT NOT NULL CHECK (
                    kind IN ('prompt', 'skill', 'skill_suite', 'knowledge_note', 'other')
                ),
                title TEXT NOT NULL,
                relative_path TEXT NOT NULL,
                current_version INTEGER NOT NULL DEFAULT 0 CHECK (current_version >= 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (project_id, relative_path)
            )
            """,
            "CREATE INDEX idx_artifacts_project_id ON artifacts(project_id)",
            "CREATE INDEX idx_artifacts_session_id ON artifacts(session_id)",
            """
            CREATE TABLE artifact_versions (
                id TEXT PRIMARY KEY,
                artifact_id TEXT NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
                version_number INTEGER NOT NULL CHECK (version_number > 0),
                relative_path TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE (artifact_id, version_number)
            )
            """,
            ("CREATE INDEX idx_artifact_versions_artifact_id ON artifact_versions(artifact_id)"),
        ),
    ),
    Migration(
        version=2,
        description="artifact version metadata and session specifications",
        statements=(
            "ALTER TABLE artifact_versions ADD COLUMN size_bytes INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE artifact_versions ADD COLUMN author TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE artifact_versions ADD COLUMN origin TEXT NOT NULL DEFAULT 'user'",
            """
            CREATE TABLE session_specifications (
                session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
        ),
    ),
    Migration(
        version=3,
        description="adaptive prompt interview turns, questions and contradictions",
        statements=(
            """
            CREATE TABLE interview_sessions (
                session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
                initial_idea TEXT NOT NULL,
                closure_reason TEXT NOT NULL DEFAULT '',
                specification_artifact_id TEXT REFERENCES artifacts(id) ON DELETE SET NULL,
                last_turn_sequence INTEGER NOT NULL DEFAULT 0 CHECK (last_turn_sequence >= 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE interview_turns (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                sequence INTEGER NOT NULL CHECK (sequence > 0),
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                action TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('completed', 'failed')),
                content TEXT NOT NULL DEFAULT '',
                changes_json TEXT NOT NULL DEFAULT '[]',
                provider TEXT,
                model TEXT,
                request_id TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                error_message TEXT,
                related_user_turn_id TEXT REFERENCES interview_turns(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL,
                UNIQUE (session_id, sequence)
            )
            """,
            "CREATE INDEX idx_interview_turns_session ON interview_turns(session_id, sequence)",
            """
            CREATE TABLE interview_questions (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                dimension TEXT NOT NULL,
                text TEXT NOT NULL,
                rationale TEXT,
                priority INTEGER NOT NULL DEFAULT 50 CHECK (priority >= 0 AND priority <= 100),
                status TEXT NOT NULL CHECK (
                    status IN ('open', 'asked', 'answered', 'discarded')
                ),
                source_turn_id TEXT REFERENCES interview_turns(id) ON DELETE SET NULL,
                answered_turn_id TEXT REFERENCES interview_turns(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_interview_questions_session ON interview_questions(session_id)",
            """
            CREATE TABLE interview_contradictions (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                dimension TEXT NOT NULL,
                item_ids_json TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('open', 'resolved', 'dismissed')
                ),
                resolution TEXT,
                source_turn_id TEXT REFERENCES interview_turns(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_interview_contradictions_session "
            "ON interview_contradictions(session_id)",
        ),
    ),
    Migration(
        version=4,
        description="prompt generations, reviews, proposals and optimization iterations",
        statements=(
            """
            CREATE TABLE prompt_generations (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                artifact_id TEXT REFERENCES artifacts(id) ON DELETE SET NULL,
                artifact_version INTEGER,
                status TEXT NOT NULL CHECK (status IN ('pending', 'generated', 'failed')),
                template_version TEXT NOT NULL,
                provider TEXT,
                model TEXT,
                request_id TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                spec_snapshot_hash TEXT NOT NULL,
                sections_json TEXT NOT NULL DEFAULT '[]',
                variables_json TEXT NOT NULL DEFAULT '[]',
                content_hash TEXT,
                expected_content_hash TEXT,
                error_message TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_prompt_generations_session "
            "ON prompt_generations(session_id, created_at)",
            """
            CREATE TABLE prompt_reviews (
                id TEXT PRIMARY KEY,
                generation_id TEXT NOT NULL
                    REFERENCES prompt_generations(id) ON DELETE CASCADE,
                findings_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_prompt_reviews_generation "
            "ON prompt_reviews(generation_id, created_at)",
            """
            CREATE TABLE prompt_proposals (
                id TEXT PRIMARY KEY,
                generation_id TEXT NOT NULL
                    REFERENCES prompt_generations(id) ON DELETE CASCADE,
                report_id TEXT NOT NULL REFERENCES prompt_reviews(id) ON DELETE CASCADE,
                finding_ids_json TEXT NOT NULL DEFAULT '[]',
                section TEXT NOT NULL,
                original_text TEXT NOT NULL,
                proposed_text TEXT NOT NULL,
                justification TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('proposed', 'accepted', 'rejected', 'obsolete', 'applied')
                ),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_prompt_proposals_generation "
            "ON prompt_proposals(generation_id, created_at)",
            """
            CREATE TABLE prompt_iterations (
                id TEXT PRIMARY KEY,
                generation_id TEXT NOT NULL
                    REFERENCES prompt_generations(id) ON DELETE CASCADE,
                number INTEGER NOT NULL CHECK (number > 0),
                status TEXT NOT NULL CHECK (status IN ('pending', 'applied', 'failed')),
                proposal_ids_json TEXT NOT NULL DEFAULT '[]',
                applied_version INTEGER,
                expected_content_hash TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (generation_id, number)
            )
            """,
            "CREATE INDEX idx_prompt_iterations_generation "
            "ON prompt_iterations(generation_id, number)",
        ),
    ),
    Migration(
        version=5,
        description="skill architect sessions, generations, reviews and proposals",
        statements=(
            "ALTER TABLE sessions ADD COLUMN kind TEXT NOT NULL DEFAULT 'prompt' "
            "CHECK (kind IN ('prompt', 'skill'))",
            """
            CREATE TABLE skill_generations (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                artifact_id TEXT REFERENCES artifacts(id) ON DELETE SET NULL,
                artifact_version INTEGER,
                status TEXT NOT NULL CHECK (status IN ('pending', 'generated', 'failed')),
                template_version TEXT NOT NULL,
                skill_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                sections_json TEXT NOT NULL DEFAULT '[]',
                files_json TEXT NOT NULL DEFAULT '[]',
                spec_snapshot_hash TEXT NOT NULL,
                content_hash TEXT,
                expected_content_hash TEXT,
                provider TEXT,
                model TEXT,
                request_id TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                error_message TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_generations_session "
            "ON skill_generations(session_id, created_at)",
            """
            CREATE TABLE skill_reviews (
                id TEXT PRIMARY KEY,
                generation_id TEXT NOT NULL
                    REFERENCES skill_generations(id) ON DELETE CASCADE,
                findings_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_reviews_generation ON skill_reviews(generation_id, created_at)",
            """
            CREATE TABLE skill_proposals (
                id TEXT PRIMARY KEY,
                generation_id TEXT NOT NULL
                    REFERENCES skill_generations(id) ON DELETE CASCADE,
                report_id TEXT NOT NULL REFERENCES skill_reviews(id) ON DELETE CASCADE,
                finding_ids_json TEXT NOT NULL DEFAULT '[]',
                section TEXT NOT NULL,
                original_text TEXT NOT NULL,
                proposed_text TEXT NOT NULL,
                justification TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('proposed', 'accepted', 'rejected', 'obsolete', 'applied')
                ),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_proposals_generation "
            "ON skill_proposals(generation_id, created_at)",
            """
            CREATE TABLE skill_iterations (
                id TEXT PRIMARY KEY,
                generation_id TEXT NOT NULL
                    REFERENCES skill_generations(id) ON DELETE CASCADE,
                number INTEGER NOT NULL CHECK (number > 0),
                status TEXT NOT NULL CHECK (status IN ('pending', 'applied', 'failed')),
                proposal_ids_json TEXT NOT NULL DEFAULT '[]',
                applied_version INTEGER,
                expected_content_hash TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (generation_id, number)
            )
            """,
            "CREATE INDEX idx_skill_iterations_generation "
            "ON skill_iterations(generation_id, number)",
        ),
    ),
    Migration(
        version=6,
        description="skill optimizer imports, analyses and proposal safeguards",
        statements=(
            "ALTER TABLE sessions ADD COLUMN role TEXT NOT NULL DEFAULT 'interview' "
            "CHECK (role IN ('interview', 'skill_optimization'))",
            """
            CREATE TABLE skill_imports (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                generation_id TEXT NOT NULL
                    REFERENCES skill_generations(id) ON DELETE CASCADE,
                artifact_id TEXT REFERENCES artifacts(id) ON DELETE CASCADE,
                source_path TEXT NOT NULL,
                source_label TEXT NOT NULL,
                source_hash TEXT NOT NULL,
                format TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('pending', 'completed', 'partial', 'failed')
                ),
                report_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_imports_session ON skill_imports(session_id, created_at)",
            "CREATE INDEX idx_skill_imports_source_hash ON skill_imports(source_hash)",
            """
            CREATE TABLE skill_analyses (
                id TEXT PRIMARY KEY,
                import_id TEXT NOT NULL REFERENCES skill_imports(id) ON DELETE CASCADE,
                generation_id TEXT NOT NULL
                    REFERENCES skill_generations(id) ON DELETE CASCADE,
                review_id TEXT REFERENCES skill_reviews(id) ON DELETE SET NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('pending', 'completed', 'failed')
                ),
                input_hash TEXT NOT NULL,
                provider TEXT,
                model TEXT,
                request_id TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                error_message TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_analyses_import ON skill_analyses(import_id, created_at)",
            "ALTER TABLE skill_proposals ADD COLUMN category TEXT",
            "ALTER TABLE skill_proposals ADD COLUMN impact TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE skill_proposals ADD COLUMN risk TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE skill_proposals ADD COLUMN requires_confirmation INTEGER "
            "NOT NULL DEFAULT 0",
            "ALTER TABLE skill_proposals ADD COLUMN behavior_change INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE skill_proposals ADD COLUMN decision_confirmed INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE skill_proposals ADD COLUMN base_content_hash TEXT",
        ),
    ),
    Migration(
        version=7,
        description="skill suites, immutable suite versions, reviews, impacts and change sets",
        statements=(
            """
            CREATE TABLE skill_suites (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL CHECK (version > 0),
                status TEXT NOT NULL CHECK (
                    status IN ('draft', 'active', 'archived')
                ),
                definition_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_suites_updated ON skill_suites(updated_at)",
            """
            CREATE TABLE skill_suite_versions (
                id TEXT PRIMARY KEY,
                suite_id TEXT NOT NULL REFERENCES skill_suites(id) ON DELETE CASCADE,
                version INTEGER NOT NULL CHECK (version > 0),
                definition_json TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE (suite_id, version)
            )
            """,
            "CREATE INDEX idx_skill_suite_versions_suite "
            "ON skill_suite_versions(suite_id, version)",
            """
            CREATE TABLE skill_suite_reviews (
                id TEXT PRIMARY KEY,
                suite_id TEXT NOT NULL REFERENCES skill_suites(id) ON DELETE CASCADE,
                suite_version INTEGER NOT NULL CHECK (suite_version > 0),
                verdict TEXT NOT NULL CHECK (
                    verdict IN ('ready', 'warnings', 'blocked')
                ),
                findings_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_suite_reviews_suite "
            "ON skill_suite_reviews(suite_id, suite_version)",
            """
            CREATE TABLE skill_suite_impacts (
                id TEXT PRIMARY KEY,
                suite_id TEXT NOT NULL REFERENCES skill_suites(id) ON DELETE CASCADE,
                suite_version INTEGER NOT NULL CHECK (suite_version > 0),
                report_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_suite_impacts_suite "
            "ON skill_suite_impacts(suite_id, suite_version)",
            """
            CREATE TABLE skill_suite_changes (
                id TEXT PRIMARY KEY,
                suite_id TEXT NOT NULL REFERENCES skill_suites(id) ON DELETE CASCADE,
                base_suite_version INTEGER NOT NULL CHECK (base_suite_version > 0),
                target_suite_version INTEGER,
                items_json TEXT NOT NULL DEFAULT '[]',
                impact_json TEXT,
                status TEXT NOT NULL CHECK (
                    status IN (
                        'proposed', 'accepted', 'applying', 'applied',
                        'failed', 'reverted'
                    )
                ),
                error_message TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_skill_suite_changes_suite "
            "ON skill_suite_changes(suite_id, created_at)",
        ),
    ),
)

LATEST_SCHEMA_VERSION = MIGRATIONS[-1].version


async def apply_migrations(database: Database) -> int:
    """Apply pending migrations and return the current schema version."""
    try:
        async with database.transaction():
            await database.execute(MIGRATIONS_TABLE)
            rows = await database.fetch_all(
                "SELECT version FROM schema_migrations ORDER BY version"
            )
            applied = [int(row["version"]) for row in rows]
            if applied != list(range(1, len(applied) + 1)):
                raise MigrationError(
                    f"schema_migrations contains gaps or unexpected versions: {applied}"
                )
            if applied and applied[-1] > LATEST_SCHEMA_VERSION:
                raise MigrationError(
                    "The database schema is newer than this PSE build "
                    f"({applied[-1]} > {LATEST_SCHEMA_VERSION})"
                )
            current = applied[-1] if applied else 0
            for migration in MIGRATIONS:
                if migration.version <= current:
                    continue
                await database.execute_script(migration.statements)
                await database.execute(
                    "INSERT INTO schema_migrations (version, description, applied_at) "
                    "VALUES (?, ?, ?)",
                    (migration.version, migration.description, utc_now().isoformat()),
                )
                current = migration.version
            return current
    except MigrationError:
        raise
    except PSEError as exc:
        raise MigrationError(f"Database migration failed: {exc}") from exc
    except Exception as exc:
        raise MigrationError(f"Database migration failed: {exc}") from exc
