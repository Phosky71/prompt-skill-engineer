"""Pagination contract for repository and artifact listings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from pse.domain.errors import DomainValidationError

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

ItemT = TypeVar("ItemT")


@dataclass(frozen=True, slots=True)
class Page(Generic[ItemT]):
    """One bounded page plus the total number of matching rows."""

    items: tuple[ItemT, ...]
    total: int
    limit: int
    offset: int

    def __post_init__(self) -> None:
        if self.total < 0:
            raise ValueError("total must not be negative")
        if self.offset < 0 or self.limit < 1:
            raise ValueError("invalid page bounds")
        if len(self.items) > self.limit:
            raise ValueError("page contains more items than limit")

    @property
    def has_more(self) -> bool:
        return self.offset + len(self.items) < self.total

    @property
    def next_offset(self) -> int:
        return self.offset + len(self.items)


def normalize_pagination(limit: int, offset: int) -> tuple[int, int]:
    """Validate caller-supplied bounds before they reach SQL."""
    if limit < 1 or limit > MAX_PAGE_SIZE:
        raise DomainValidationError(f"limit must be between 1 and {MAX_PAGE_SIZE}, got {limit}")
    if offset < 0:
        raise DomainValidationError(f"offset must not be negative, got {offset}")
    return limit, offset
