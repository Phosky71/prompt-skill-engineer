"""Configuration limits for Project Knowledge."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class KnowledgeConfig:
    language: str = "en"
    max_entries_per_project: int = 5_000
    max_entry_content_chars: int = 200_000
    max_import_files: int = 50
    max_import_file_bytes: int = 1_000_000
    max_import_total_bytes: int = 10_000_000
    max_import_depth: int = 4
    default_budget_chars: int = 12_000
    default_budget_tokens: int = 3_000
    max_context_entries: int = 50
    max_context_item_chars: int = 4_000
    max_search_candidates: int = 5_000
    duplicate_similarity: float = 0.9
    use_fts: bool = True
    max_ai_repair_attempts: int = 1


__all__ = ["KnowledgeConfig"]
