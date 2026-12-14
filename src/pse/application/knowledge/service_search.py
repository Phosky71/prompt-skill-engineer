"""Deterministic full-text search and explainable context selection."""

from __future__ import annotations

from uuid import UUID

from pse.application.knowledge.ports import KnowledgeEntryFilters
from pse.application.knowledge.selection import (
    KnowledgeCandidate,
    build_context_items,
    rank_candidates,
    tokens_for,
)
from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.application.pagination import Page
from pse.domain.knowledge import (
    KnowledgeContextItem,
    KnowledgeContextPolicy,
    KnowledgeEntry,
    KnowledgeEntryStatus,
)


def _matches_filters(entry: KnowledgeEntry, filters: KnowledgeEntryFilters) -> bool:
    if entry.status is KnowledgeEntryStatus.DELETED:
        return False
    if entry.status is KnowledgeEntryStatus.ARCHIVED and not filters.include_archived:
        return False
    if filters.type_key and entry.type_key != filters.type_key:
        return False
    if filters.tag and filters.tag.casefold() not in {tag.casefold() for tag in entry.tags}:
        return False
    if filters.state and entry.state.value != filters.state:
        return False
    if filters.freshness and entry.freshness.value != filters.freshness:
        return False
    if filters.origin and entry.origin.value != filters.origin:
        return False
    return True


class KnowledgeSearchOperations(KnowledgeServiceBase):
    async def search(
        self,
        project_id: UUID,
        query: str,
        *,
        filters: KnowledgeEntryFilters | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[KnowledgeEntry]:
        await self._project(project_id)
        filters = filters or KnowledgeEntryFilters()
        tokens = tokens_for(query)
        if not tokens:
            return await self._repos.entries.list_for_project(
                project_id,
                filters=filters,
                include_deleted=filters.include_archived,
                limit=limit,
                offset=offset,
            )
        if self._repos.search.fts_available:
            ids = await self._repos.search.search_fts(
                project_id, tokens, limit=self._config.max_search_candidates
            )
            if not ids:
                ids = await self._repos.search.search_like(
                    project_id, tokens, limit=self._config.max_search_candidates
                )
        else:
            ids = await self._repos.search.search_like(
                project_id, tokens, limit=self._config.max_search_candidates
            )
        entries = await self._repos.entries.list_by_ids(ids)
        texts = await self._repos.search.texts(ids)
        candidates: list[KnowledgeCandidate] = []
        for entry in entries:
            if entry.project_id != project_id or not _matches_filters(entry, filters):
                continue
            indexed = texts.get(entry.id)
            candidates.append(
                KnowledgeCandidate(entry=entry, content=indexed[1] if indexed else "")
            )
        ranked = rank_candidates(tuple(candidates), query)
        page_entries = tuple(item.candidate.entry for item in ranked[offset : offset + limit])
        return Page(
            items=page_entries, total=len(ranked), limit=max(1, limit), offset=max(0, offset)
        )

    async def ranked_candidates(
        self,
        project_id: UUID,
        task: str,
        *,
        filters: KnowledgeEntryFilters | None = None,
    ) -> tuple[KnowledgeCandidate, ...]:
        await self._project(project_id)
        filters = filters or KnowledgeEntryFilters()
        entries = await self._repos.entries.list_all(
            project_id,
            include_deleted=filters.include_archived,
            limit=self._config.max_search_candidates,
        )
        candidates: list[KnowledgeCandidate] = []
        for entry in entries:
            if not _matches_filters(entry, filters):
                continue
            candidates.append(KnowledgeCandidate(entry=entry, content=await self._content(entry)))
        return tuple(item.candidate for item in rank_candidates(tuple(candidates), task))

    async def select_context(
        self,
        project_id: UUID,
        task: str,
        *,
        policy: KnowledgeContextPolicy | None = None,
        entry_ids: tuple[UUID, ...] | None = None,
    ) -> tuple[tuple[KnowledgeContextItem, ...], str, str]:
        profile = await self.profile(project_id)
        chosen_policy = policy or profile.policy
        if entry_ids is not None:
            entries = await self._repos.entries.list_by_ids(entry_ids)
            candidates_list: list[KnowledgeCandidate] = []
            for entry in entries:
                if entry.project_id == project_id:
                    candidates_list.append(
                        KnowledgeCandidate(entry=entry, content=await self._content(entry))
                    )
            candidates = tuple(candidates_list)
        else:
            candidates = await self.ranked_candidates(project_id, task)
        items, omitted, rendered = build_context_items(
            task=task,
            candidates=candidates,
            policy=chosen_policy,
            config=self._config,
        )
        return items, omitted, rendered

    async def preview_rank(
        self, project_id: UUID, task: str
    ) -> tuple[tuple[KnowledgeEntry, str], ...]:
        candidates = await self.ranked_candidates(project_id, task)
        ranked = rank_candidates(candidates, task)
        return tuple((item.candidate.entry, item.reason) for item in ranked)


__all__ = ["KnowledgeSearchOperations"]
