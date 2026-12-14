from __future__ import annotations

import time
from uuid import uuid4

import pytest

from pse.application.knowledge.ports import KnowledgeRepositories
from pse.application.suite.analysis import analyze_suite
from pse.domain.knowledge import DEFAULT_KNOWLEDGE_TYPES
from pse.domain.suite import SuiteDefinition, SuiteDependency, SuiteMember
from pse.infrastructure.database import Database

ARTIFACTS = 5_000
KNOWLEDGE_ENTRIES = 2_000
SUITE_MEMBERS = 500
SUITE_DEPENDENCIES = 400

INSERT_BUDGET_SECONDS = 15.0
QUERY_BUDGET_SECONDS = 2.0
SUITE_BUDGET_SECONDS = 2.0


def _rows() -> tuple[
    list[tuple[object, ...]],
    list[tuple[object, ...]],
    list[tuple[object, ...]],
    list[tuple[object, ...]],
]:
    project = "00000000-0000-0000-0000-000000000001"
    now = "2026-01-01T00:00:00+00:00"
    artifacts: list[tuple[object, ...]] = []
    versions: list[tuple[object, ...]] = []
    entries: list[tuple[object, ...]] = []
    search: list[tuple[object, ...]] = []
    for index in range(ARTIFACTS):
        artifact_id = f"00000000-0000-0000-0001-{index:012d}"
        relative = f"prompts/volume-{index}.md"
        artifacts.append(
            (artifact_id, project, None, "prompt", f"Prompt {index}", relative, 1, now, now)
        )
        versions.append(
            (
                f"00000000-0000-0000-0002-{index:012d}",
                artifact_id,
                1,
                relative,
                "a" * 64,
                10,
                "user",
                "user",
                "",
                now,
            )
        )
        if index < KNOWLEDGE_ENTRIES:
            entry_id = f"00000000-0000-0000-0003-{index:012d}"
            title = f"Entrada {index}"
            content = f"contenido compartido terminovalido {index}"
            entries.append(
                (
                    entry_id,
                    project,
                    f"entry-{index}",
                    "objective",
                    title,
                    "[]",
                    "confirmed",
                    "active",
                    "user",
                    "",
                    None,
                    "b" * 64,
                    artifact_id,
                    1,
                    "current",
                    "",
                    0,
                    "{}",
                    now,
                    now,
                )
            )
            search.append((entry_id, project, title, content, "[]", now))
    return artifacts, versions, entries, search


@pytest.mark.asyncio
async def test_volume_queries_stay_within_documented_budgets(
    database: Database, knowledge_repositories: KnowledgeRepositories
) -> None:
    await knowledge_repositories.types.ensure(DEFAULT_KNOWLEDGE_TYPES)
    project_id = uuid4()
    await database.execute(
        "INSERT INTO projects (id, name, description, created_at, updated_at) "
        "VALUES (?, 'Volumen', '', '2026-01-01', '2026-01-01')",
        (str(project_id),),
    )
    artifacts, versions, entries, search = _rows()
    project = str(project_id)
    artifacts = [(row[0], project, *row[2:]) for row in artifacts]
    versions = [(row[0], row[1], *row[2:]) for row in versions]
    entries = [(row[0], project, *row[2:]) for row in entries]
    search = [(row[0], project, *row[2:]) for row in search]

    started = time.perf_counter()
    async with database.transaction():
        await database.execute_many(
            "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            artifacts,
        )
        await database.execute_many(
            "INSERT INTO artifact_versions (id, artifact_id, version_number, relative_path, "
            "content_hash, size_bytes, author, origin, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            versions,
        )
        await database.execute_many(
            "INSERT INTO knowledge_entries (id, project_id, stable_key, type_key, title, "
            "tags_json, state, status, origin, source_ref, source_hash, content_hash, "
            "artifact_id, artifact_version, freshness, freshness_reason, has_secrets, "
            "details_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            entries,
        )
        await database.execute_many(
            "INSERT INTO knowledge_search (entry_id, project_id, title, content, tags, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            search,
        )
    insert_seconds = time.perf_counter() - started
    assert insert_seconds < INSERT_BUDGET_SECONDS, f"bulk insert took {insert_seconds:.2f}s"

    started = time.perf_counter()
    page = await database.fetch_all(
        "SELECT id FROM artifacts ORDER BY created_at, id LIMIT 50 OFFSET 2500"
    )
    assert len(page) == 50
    list_seconds = time.perf_counter() - started
    assert list_seconds < QUERY_BUDGET_SECONDS, f"artifact page took {list_seconds:.2f}s"

    started = time.perf_counter()
    entries_page = await knowledge_repositories.entries.list_for_project(
        project_id, limit=100, offset=1_000
    )
    assert len(entries_page.items) == 100
    entries_seconds = time.perf_counter() - started
    assert entries_seconds < QUERY_BUDGET_SECONDS, f"knowledge page took {entries_seconds:.2f}s"

    started = time.perf_counter()
    matches = await knowledge_repositories.search.search_like(
        project_id, ("terminovalido",), limit=5_000
    )
    assert len(matches) == KNOWLEDGE_ENTRIES
    search_seconds = time.perf_counter() - started
    assert search_seconds < QUERY_BUDGET_SECONDS, f"fallback search took {search_seconds:.2f}s"

    members = tuple(
        SuiteMember(
            generation_id=uuid4(),
            artifact_id=uuid4(),
            skill_id=f"skill-{index:03d}",
        )
        for index in range(SUITE_MEMBERS)
    )
    dependencies = tuple(
        SuiteDependency(
            from_skill_id=f"skill-{index:03d}",
            to_skill_id=f"skill-{(index + 1) % SUITE_MEMBERS:03d}",
        )
        for index in range(SUITE_DEPENDENCIES)
    )
    definition = SuiteDefinition(
        name="Suite de volumen",
        members=members,
        dependencies=dependencies,
    )
    started = time.perf_counter()
    review = analyze_suite(definition, {})
    suite_seconds = time.perf_counter() - started
    assert review.findings
    assert suite_seconds < SUITE_BUDGET_SECONDS, f"suite analysis took {suite_seconds:.2f}s"
