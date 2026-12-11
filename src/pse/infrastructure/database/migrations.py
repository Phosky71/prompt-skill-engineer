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
