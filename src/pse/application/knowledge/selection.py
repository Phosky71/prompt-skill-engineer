"""Deterministic knowledge ranking, context budgets and untrusted rendering."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from uuid import UUID

from pse.application.knowledge.config import KnowledgeConfig
from pse.application.knowledge.security import redact_knowledge
from pse.domain.i18n import t
from pse.domain.knowledge import (
    KnowledgeContextItem,
    KnowledgeContextPolicy,
    KnowledgeEntry,
    KnowledgeEntryState,
    KnowledgeEntryStatus,
    KnowledgeFreshness,
)

_TOKEN = re.compile(r"[a-z0-9áéíóúñü]+", re.IGNORECASE)
_STOPWORDS = frozenset(
    {
        "a",
        "al",
        "algo",
        "como",
        "con",
        "de",
        "del",
        "el",
        "en",
        "es",
        "esta",
        "este",
        "for",
        "la",
        "las",
        "lo",
        "los",
        "más",
        "o",
        "para",
        "por",
        "que",
        "se",
        "su",
        "the",
        "to",
        "un",
        "una",
        "y",
    }
)
_TYPE_WEIGHT = {
    "constraint": 3.0,
    "architecture-decision": 3.0,
    "requirement": 2.5,
    "objective": 2.0,
    "risk": 1.8,
    "glossary": 1.4,
    "documentation": 1.0,
    "open-question": 0.8,
}
_STATE_WEIGHT = {
    KnowledgeEntryState.CONFIRMED: 3.0,
    KnowledgeEntryState.INFERRED: 1.5,
    KnowledgeEntryState.PENDING: 0.5,
}
_FRESHNESS_WEIGHT = {
    KnowledgeFreshness.CURRENT: 2.0,
    KnowledgeFreshness.POSSIBLY_OBSOLETE: -2.0,
    KnowledgeFreshness.OBSOLETE: -5.0,
}
_RENDER_PREFIX = "PSE_KNOWLEDGE_ENTRY"


@dataclass(frozen=True, slots=True)
class KnowledgeCandidate:
    entry: KnowledgeEntry
    content: str


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    candidate: KnowledgeCandidate
    score: float
    matched: tuple[str, ...]
    reason: str


def tokens_for(value: str) -> tuple[str, ...]:
    """Tokenise once, lower-case and remove tiny stop words deterministically."""
    tokens = {
        match.group(0).casefold()
        for match in _TOKEN.finditer(value)
        if len(match.group(0)) >= 2 and match.group(0).casefold() not in _STOPWORDS
    }
    return tuple(sorted(tokens))


def rank_candidate(candidate: KnowledgeCandidate, query_tokens: tuple[str, ...]) -> RankedCandidate:
    entry = candidate.entry
    title_tokens = set(tokens_for(entry.title))
    tag_tokens = set(tokens_for(" ".join(entry.tags)))
    content_tokens = set(tokens_for(candidate.content))
    matched = tuple(
        token for token in query_tokens if token in title_tokens | tag_tokens | content_tokens
    )
    score = (
        _STATE_WEIGHT[entry.state]
        + _FRESHNESS_WEIGHT[entry.freshness]
        + _TYPE_WEIGHT.get(entry.type_key, 1.0)
    )
    for token in query_tokens:
        if token in title_tokens:
            score += 8.0
        if token in tag_tokens:
            score += 6.0
        if token in content_tokens:
            score += 3.0
    reasons = [
        t("knowledge.selection.reason.type", p1=entry.type_key),
        t("knowledge.selection.reason.state", p1=entry.state.value),
        t("knowledge.selection.reason.freshness", p1=entry.freshness.value),
    ]
    if matched:
        reasons.append(
            t("extra3.application.knowledge.selection.rank_candidate.001") + ", ".join(matched)
        )
    else:
        reasons.append(t("extra3.application.knowledge.selection.rank_candidate.002"))
    if entry.has_secrets:
        reasons.append(t("knowledge.selection.reason.masked_secrets"))
    return RankedCandidate(
        candidate=candidate, score=score, matched=matched, reason="; ".join(reasons)
    )


def rank_candidates(
    candidates: tuple[KnowledgeCandidate, ...], task: str
) -> tuple[RankedCandidate, ...]:
    query = tokens_for(task)
    ranked = [rank_candidate(candidate, query) for candidate in candidates]
    ranked.sort(
        key=lambda item: (
            -item.score,
            -item.candidate.entry.updated_at.timestamp(),
            str(item.candidate.entry.id),
        )
    )
    return tuple(ranked)


def _escape_untrusted(value: str) -> str:
    return (
        value.replace("<<<", "< < <")
        .replace(">>>", "> > >")
        .replace(_RENDER_PREFIX, "PSE KNOWLEDGE ENTRY")
    )


def render_context_package(task: str, items: tuple[KnowledgeContextItem, ...]) -> str:
    """Render approved masked knowledge as delimited untrusted data."""
    lines = [
        t("knowledge.context.header"),
        t("knowledge.context.untrusted_notice"),
        t("knowledge.context.task", p1=_escape_untrusted(task)),
        "",
    ]
    for item in items:
        lines.extend(
            (
                f"<<<{_RENDER_PREFIX} id={item.entry_id} version={item.entry_version} "
                f"type={item.type_key} state={item.state.value}>>>",
                _escape_untrusted(item.title),
                _escape_untrusted(item.masked_content),
                f"<<<END_{_RENDER_PREFIX}>>>",
                "",
            )
        )
    return "\n".join(lines).rstrip() + "\n"


def content_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def build_context_items(
    *,
    task: str,
    candidates: tuple[KnowledgeCandidate, ...],
    policy: KnowledgeContextPolicy,
    config: KnowledgeConfig,
) -> tuple[tuple[KnowledgeContextItem, ...], str, str]:
    """Select and render entries within a hard character/token budget.

    Returns items, omitted summary and rendered text. Entries with secrets are
    excluded unless the project policy explicitly includes them; when included,
    their masked content is the only text that can reach the package.
    """
    allowed = set(policy.allowed_types)
    eligible: list[KnowledgeCandidate] = []
    omitted: list[str] = []
    for candidate in candidates:
        entry = candidate.entry
        if entry.status is not KnowledgeEntryStatus.ACTIVE:
            omitted.append(t("knowledge.selection.omitted.archived", p1=entry.stable_key))
            continue
        if entry.type_key not in allowed:
            omitted.append(t("knowledge.selection.omitted.type_excluded", p1=entry.stable_key))
            continue
        if entry.state is KnowledgeEntryState.INFERRED and not policy.include_inferred:
            omitted.append(t("knowledge.selection.omitted.inferred_excluded", p1=entry.stable_key))
            continue
        if entry.freshness is KnowledgeFreshness.OBSOLETE:
            omitted.append(t("knowledge.selection.omitted.obsolete", p1=entry.stable_key))
            continue
        if entry.freshness is KnowledgeFreshness.POSSIBLY_OBSOLETE:
            omitted.append(t("knowledge.selection.omitted.possibly_obsolete", p1=entry.stable_key))
            continue
        if entry.has_secrets and not policy.include_secrets:
            omitted.append(t("knowledge.selection.omitted.contains_secrets", p1=entry.stable_key))
            continue
        eligible.append(candidate)
    ranked = rank_candidates(tuple(eligible), task)
    items: list[KnowledgeContextItem] = []
    chars = 0
    tokens = 0
    for ranked_item in ranked:
        if len(items) >= config.max_context_entries:
            omitted.append(
                t(
                    "application.knowledge.selection.build_context_items.001",
                    p1=ranked_item.candidate.entry.stable_key,
                )
            )
            continue
        masked = redact_knowledge(ranked_item.candidate.content)
        if len(masked) > config.max_context_item_chars:
            masked = masked[: config.max_context_item_chars] + t(
                "extra3.application.knowledge.selection.build_context_items.001"
            )
        item_chars = len(masked)
        item_tokens = max(1, (item_chars + 3) // 4)
        if chars + item_chars > policy.budget_chars or tokens + item_tokens > policy.budget_tokens:
            omitted.append(
                t(
                    "knowledge.selection.omitted.budget_exceeded",
                    p1=ranked_item.candidate.entry.stable_key,
                )
            )
            continue
        chars += item_chars
        tokens += item_tokens
        entry = ranked_item.candidate.entry
        items.append(
            KnowledgeContextItem(
                entry_id=entry.id,
                entry_version=entry.artifact_version,
                stable_key=entry.stable_key,
                title=redact_knowledge(entry.title),
                type_key=entry.type_key,
                state=entry.state,
                freshness=entry.freshness,
                reason=ranked_item.reason,
                masked_content=masked,
                content_chars=item_chars,
                estimated_tokens=item_tokens,
                has_secrets=entry.has_secrets,
            )
        )
    omitted_summary = "; ".join(omitted[:50])
    rendered = render_context_package(task, tuple(items))
    return tuple(items), omitted_summary, rendered


def context_entry_ids(items: tuple[KnowledgeContextItem, ...]) -> tuple[UUID, ...]:
    return tuple(item.entry_id for item in items)


__all__ = [
    "KnowledgeCandidate",
    "RankedCandidate",
    "build_context_items",
    "content_hash",
    "context_entry_ids",
    "rank_candidate",
    "rank_candidates",
    "render_context_package",
    "tokens_for",
]
