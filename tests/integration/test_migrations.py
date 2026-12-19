from __future__ import annotations

from pathlib import Path

import pytest

from pse.domain.errors import MigrationError, PersistenceError
from pse.infrastructure.database import LATEST_SCHEMA_VERSION, Database, apply_migrations
from pse.infrastructure.database import migrations as migrations_module
from pse.infrastructure.database.migrations import Migration
from pse.infrastructure.settings import Settings


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data")


@pytest.mark.asyncio
async def test_migrations_from_empty_are_idempotent(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        assert await apply_migrations(db) == LATEST_SCHEMA_VERSION
        assert await apply_migrations(db) == LATEST_SCHEMA_VERSION

        rows = await db.fetch_all(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
        names = {str(row["name"]) for row in rows}
        assert {
            "projects",
            "sessions",
            "artifacts",
            "artifact_versions",
            "session_specifications",
            "interview_sessions",
            "interview_turns",
            "interview_questions",
            "interview_contradictions",
            "skill_imports",
            "skill_analyses",
        } <= names
        versions = await db.fetch_all("SELECT version FROM schema_migrations")
        assert [int(row["version"]) for row in versions] == list(
            range(1, LATEST_SCHEMA_VERSION + 1)
        )
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_foreign_keys_are_enabled(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        await apply_migrations(db)
        row = await db.fetch_one("PRAGMA foreign_keys")
        assert row is not None and int(row[0]) == 1
        with pytest.raises(PersistenceError):
            await db.execute(
                "INSERT INTO sessions "
                "(id, project_id, title, status, created_at, updated_at) "
                "VALUES ('s1', 'missing-project', 'x', 'active', '2024-01-01', '2024-01-01')"
            )
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_failed_migration_is_rolled_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        broken = (
            Migration(
                version=1,
                description="broken migration",
                statements=(
                    "CREATE TABLE should_not_survive (id TEXT PRIMARY KEY)",
                    "THIS IS NOT SQL",
                ),
            ),
        )
        monkeypatch.setattr(migrations_module, "MIGRATIONS", broken)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 1)

        with pytest.raises(MigrationError):
            await migrations_module.apply_migrations(db)

        row = await db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            ("should_not_survive",),
        )
        assert row is None
        control = await db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            ("schema_migrations",),
        )
        assert control is None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_gap_in_schema_migrations_is_rejected(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        await apply_migrations(db)
        await db.execute("DELETE FROM schema_migrations")
        await db.execute(
            "INSERT INTO schema_migrations (version, description, applied_at) "
            "VALUES (2, 'future gap', '2024-01-01T00:00:00+00:00')"
        )
        with pytest.raises(MigrationError, match="gaps"):
            await apply_migrations(db)
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_migration_from_phase_one_schema_preserves_data(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:1])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 1)
        assert await migrations_module.apply_migrations(db) == 1

        await db.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('p1', 'Phase one', '', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO sessions (id, project_id, title, status, created_at, updated_at) "
            "VALUES ('s1', 'p1', 'Session', 'active', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) "
            "VALUES ('a1', 'p1', 's1', 'prompt', 'Prompt', 'prompts/old.md', 1, "
            "'2024-01-01T00:00:00+00:00', '2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO artifact_versions "
            "(id, artifact_id, version_number, relative_path, content_hash, note, created_at) "
            "VALUES ('v1', 'a1', 1, 'prompts/old.md', ?, 'old', "
            "'2024-01-01T00:00:00+00:00')",
            ("a" * 64,),
        )

        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == original_latest

        project = await db.fetch_one("SELECT name FROM projects WHERE id = 'p1'")
        assert project is not None and project["name"] == "Phase one"
        version = await db.fetch_one(
            "SELECT version_number, size_bytes, author, origin "
            "FROM artifact_versions WHERE id = 'v1'"
        )
        assert version is not None
        assert version["version_number"] == 1
        assert version["size_bytes"] == 0
        assert version["author"] == ""
        assert version["origin"] == "user"
        spec_table = await db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name = 'session_specifications'"
        )
        assert spec_table is not None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_newer_schema_is_rejected(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        await apply_migrations(db)
        await db.execute(
            "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
            (LATEST_SCHEMA_VERSION + 1, "future", "2024-01-01T00:00:00+00:00"),
        )
        with pytest.raises(MigrationError, match="newer"):
            await apply_migrations(db)
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_migration_from_phase_two_preserves_specification_and_adds_interview(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:2])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 2)
        assert await migrations_module.apply_migrations(db) == 2
        await db.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('p1', 'Phase two', '', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO sessions (id, project_id, title, status, created_at, updated_at) "
            "VALUES ('s1', 'p1', 'Session', 'active', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO session_specifications (session_id, state_json, updated_at) "
            "VALUES ('s1', ?, '2024-01-01T00:00:00+00:00')",
            ('{"items":[]}',),
        )

        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == LATEST_SCHEMA_VERSION
        spec = await db.fetch_one(
            "SELECT state_json FROM session_specifications WHERE session_id = 's1'"
        )
        assert spec is not None and spec["state_json"] == '{"items":[]}'
        for table in (
            "interview_sessions",
            "interview_turns",
            "interview_questions",
            "interview_contradictions",
        ):
            row = await db.fetch_one(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
                (table,),
            )
            assert row is not None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_migration_from_phase_three_preserves_interview_and_adds_prompts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:3])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 3)
        assert await migrations_module.apply_migrations(db) == 3
        await db.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('p3', 'Phase three', '', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO sessions (id, project_id, title, status, created_at, updated_at) "
            "VALUES ('s3', 'p3', 'Interview', 'completed', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO interview_sessions "
            "(session_id, initial_idea, closure_reason, last_turn_sequence, "
            "created_at, updated_at) "
            "VALUES ('s3', 'Idea', 'sufficient', 2, '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )

        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == LATEST_SCHEMA_VERSION
        interview = await db.fetch_one(
            "SELECT initial_idea, closure_reason FROM interview_sessions WHERE session_id = 's3'"
        )
        assert interview is not None
        assert interview["initial_idea"] == "Idea"
        assert interview["closure_reason"] == "sufficient"
        for table in (
            "prompt_generations",
            "prompt_reviews",
            "prompt_proposals",
            "prompt_iterations",
        ):
            row = await db.fetch_one(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
                (table,),
            )
            assert row is not None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_migration_from_phase_four_preserves_prompt_data_and_adds_skills(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:4])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 4)
        assert await migrations_module.apply_migrations(db) == 4
        await db.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('p4', 'Phase four', '', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO sessions (id, project_id, title, status, created_at, updated_at) "
            "VALUES ('s4', 'p4', 'Prompt session', 'completed', "
            "'2024-01-01T00:00:00+00:00', '2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO session_specifications (session_id, state_json, updated_at) "
            "VALUES ('s4', '{\"items\":[]}', '2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO prompt_generations "
            "(id, session_id, project_id, status, template_version, spec_snapshot_hash, "
            "created_at, updated_at) "
            "VALUES ('g4', 's4', 'p4', 'generated', '1', ?, "
            "'2024-01-01T00:00:00+00:00', '2024-01-01T00:00:00+00:00')",
            ("a" * 64,),
        )

        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == LATEST_SCHEMA_VERSION
        session = await db.fetch_one("SELECT kind FROM sessions WHERE id = 's4'")
        assert session is not None and session["kind"] == "prompt"
        generation = await db.fetch_one("SELECT status FROM prompt_generations WHERE id = 'g4'")
        assert generation is not None and generation["status"] == "generated"
        for table in (
            "skill_generations",
            "skill_reviews",
            "skill_proposals",
            "skill_iterations",
        ):
            row = await db.fetch_one(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
                (table,),
            )
            assert row is not None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_migration_from_phase_five_preserves_skill_data_and_adds_optimizer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:5])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 5)
        assert await migrations_module.apply_migrations(db) == 5
        await db.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('p5', 'Phase five', '', '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO sessions (id, project_id, title, kind, status, created_at, updated_at) "
            "VALUES ('s5', 'p5', 'Skill session', 'skill', 'completed', "
            "'2024-01-01T00:00:00+00:00', '2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO skill_generations "
            "(id, session_id, project_id, status, template_version, skill_id, name, "
            "description, sections_json, files_json, spec_snapshot_hash, created_at, updated_at) "
            "VALUES ('g5', 's5', 'p5', 'generated', '1', 'phase-five', 'Phase five', "
            "'Descripción', '[]', '[]', ?, '2024-01-01T00:00:00+00:00', "
            "'2024-01-01T00:00:00+00:00')",
            ("b" * 64,),
        )
        await db.execute(
            "INSERT INTO skill_reviews (id, generation_id, findings_json, created_at) "
            "VALUES ('r5', 'g5', '[]', '2024-01-01T00:00:00+00:00')"
        )
        await db.execute(
            "INSERT INTO skill_proposals "
            "(id, generation_id, report_id, finding_ids_json, section, original_text, "
            "proposed_text, justification, status, created_at, updated_at) "
            "VALUES ('pr5', 'g5', 'r5', '[]', 'SKILL.md', 'a', 'b', 'just', 'proposed', "
            "'2024-01-01T00:00:00+00:00', '2024-01-01T00:00:00+00:00')"
        )
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == LATEST_SCHEMA_VERSION
        session = await db.fetch_one("SELECT kind, role FROM sessions WHERE id = 's5'")
        assert session is not None
        assert session["kind"] == "skill"
        assert session["role"] == "interview"
        proposal = await db.fetch_one(
            "SELECT status, requires_confirmation, decision_confirmed, category "
            "FROM skill_proposals WHERE id = 'pr5'"
        )
        assert proposal is not None
        assert proposal["status"] == "proposed"
        assert int(proposal["requires_confirmation"]) == 0
        assert int(proposal["decision_confirmed"]) == 0
        assert proposal["category"] is None
        tables = await db.fetch_all(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name IN ('skill_imports', 'skill_analyses')"
        )
        assert {str(row["name"]) for row in tables} == {"skill_imports", "skill_analyses"}
    finally:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        await db.close()


@pytest.mark.asyncio
async def test_migration_from_phase_six_adds_suite_tables(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:6])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 6)
        assert await migrations_module.apply_migrations(db) == 6
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == LATEST_SCHEMA_VERSION
        tables = await db.fetch_all(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name LIKE 'skill_suite%' ORDER BY name"
        )
        assert {str(row["name"]) for row in tables} == {
            "skill_suite_changes",
            "skill_suite_impacts",
            "skill_suite_reviews",
            "skill_suite_versions",
            "skill_suites",
        }
    finally:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        await db.close()


@pytest.mark.asyncio
async def test_migration_from_phase_seven_adds_knowledge_tables(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:7])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 7)
        assert await migrations_module.apply_migrations(db) == 7
        await db.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("00000000-0000-0000-0000-000000000001", "Fase 7", "", "2026-12-14", "2026-12-14"),
        )
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == LATEST_SCHEMA_VERSION
        project = await db.fetch_one(
            "SELECT name FROM projects WHERE id = ?",
            ("00000000-0000-0000-0000-000000000001",),
        )
        assert project is not None and project["name"] == "Fase 7"
        tables = await db.fetch_all(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name IN ('knowledge_entries', 'knowledge_entry_versions', "
            "'knowledge_context_packages', 'knowledge_sends', 'knowledge_search') "
            "ORDER BY name"
        )
        assert {str(row["name"]) for row in tables} == {
            "knowledge_context_packages",
            "knowledge_entries",
            "knowledge_entry_versions",
            "knowledge_search",
            "knowledge_sends",
        }
    finally:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        await db.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("source_version", list(range(1, LATEST_SCHEMA_VERSION + 1)))
async def test_migration_from_every_schema_preserves_seed_data(
    source_version: int,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations[:source_version])
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", source_version)
        assert await migrations_module.apply_migrations(db) == source_version

        await db.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('seed-project', 'Semilla', '', '2024-01-01', '2024-01-01')"
        )
        await db.execute(
            "INSERT INTO sessions (id, project_id, title, status, created_at, updated_at) "
            "VALUES ('seed-session', 'seed-project', 'Sesión', 'active', "
            "'2024-01-01', '2024-01-01')"
        )
        await db.execute(
            "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) "
            "VALUES ('seed-artifact', 'seed-project', 'seed-session', 'prompt', 'Semilla', "
            "'prompts/seed.md', 1, '2024-01-01', '2024-01-01')"
        )
        await db.execute(
            "INSERT INTO artifact_versions "
            "(id, artifact_id, version_number, relative_path, content_hash, note, created_at) "
            "VALUES ('seed-version', 'seed-artifact', 1, 'prompts/seed.md', ?, '', '2024-01-01')",
            ("a" * 64,),
        )

        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        assert await migrations_module.apply_migrations(db) == original_latest
        assert await migrations_module.apply_migrations(db) == original_latest

        project = await db.fetch_one("SELECT name FROM projects WHERE id = 'seed-project'")
        assert project is not None and project["name"] == "Semilla"
        artifact = await db.fetch_one(
            "SELECT current_version FROM artifacts WHERE id = 'seed-artifact'"
        )
        assert artifact is not None and int(artifact["current_version"]) == 1
        integrity = await db.fetch_one("PRAGMA integrity_check")
        assert integrity is not None and str(integrity[0]) == "ok"
        foreign = await db.fetch_all("PRAGMA foreign_key_check")
        assert foreign == []
        versions = await db.fetch_all("SELECT version FROM schema_migrations ORDER BY version")
        assert [int(row["version"]) for row in versions] == list(range(1, original_latest + 1))
    finally:
        monkeypatch.setattr(migrations_module, "MIGRATIONS", original_migrations)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", original_latest)
        await db.close()


@pytest.mark.asyncio
async def test_newer_schema_is_rejected_without_modifying_the_database(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        await apply_migrations(db)
        await db.execute(
            "INSERT INTO schema_migrations (version, description, applied_at) "
            "VALUES (?, 'future', '2024-01-01')",
            (LATEST_SCHEMA_VERSION + 1,),
        )
        before = settings.database_path.read_bytes()
        with pytest.raises(MigrationError, match="newer"):
            await apply_migrations(db)
        assert settings.database_path.read_bytes() == before
        rows = await db.fetch_all("SELECT version FROM schema_migrations ORDER BY version")
        assert int(rows[-1]["version"]) == LATEST_SCHEMA_VERSION + 1
    finally:
        await db.close()
