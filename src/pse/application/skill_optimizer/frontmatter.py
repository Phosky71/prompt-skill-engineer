"""Small, dependency-free parser for the OpenCode skill frontmatter subset."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from pse.domain.i18n import t

_MAX_FRONTMATTER_CHARS = 20_000
_KEY = r"[A-Za-z0-9_.-]+"


@dataclass(frozen=True, slots=True)
class Frontmatter:
    values: dict[str, str] = field(default_factory=dict)
    body: str = ""
    error: str = ""
    has_block: bool = False

    @property
    def name(self) -> str:
        return self.values.get("name", "").strip()

    @property
    def description(self) -> str:
        return self.values.get("description", "").strip()

    @property
    def metadata_keys(self) -> tuple[str, ...]:
        return tuple(
            key
            for key in self.values
            if key not in {"name", "description"} and key.startswith("metadata.")
        )


def parse_frontmatter(content: str) -> Frontmatter:
    """Parse top-level scalar keys; nested metadata is ignored as data."""
    lines = content.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return Frontmatter(body=content)
    closing: int | None = None
    consumed = len(lines[0])
    for index in range(1, len(lines)):
        line = lines[index]
        consumed += len(line)
        if consumed > _MAX_FRONTMATTER_CHARS:
            return Frontmatter(
                body=content,
                error=t("extra4.application.skill_optimizer.frontmatter.parse_frontmatter.001"),
            )
        if line.strip() == "---":
            closing = index
            break
    if closing is None:
        return Frontmatter(
            body=content,
            error=t("extra3.application.skill_optimizer.frontmatter.parse_frontmatter.001"),
        )
    values: dict[str, str] = {}
    for raw in lines[1:closing]:
        line = raw.rstrip("\r\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if not key or any(character.isspace() for character in key):
            continue
        raw_value = value.strip()
        if not raw_value:
            values[key] = ""
            continue
        if raw_value[0] in {'"', "'"}:
            try:
                if raw_value[0] == '"':
                    values[key] = str(json.loads(raw_value))
                else:
                    end = raw_value.rfind("'")
                    values[key] = raw_value[1:end] if end > 0 else raw_value
            except (json.JSONDecodeError, ValueError):
                return Frontmatter(
                    body="".join(lines[closing + 1 :]),
                    error=t(
                        "application.skill_optimizer.frontmatter.parse_frontmatter.001", p1=key
                    ),
                )
        else:
            values[key] = raw_value
    return Frontmatter(
        values=values,
        body="".join(lines[closing + 1 :]),
        has_block=True,
    )


__all__ = ["Frontmatter", "parse_frontmatter"]
