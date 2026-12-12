"""Render and parse the deliverable prompt Markdown."""

from __future__ import annotations

import re
from dataclasses import dataclass

from pse.application.prompt_generation.config import SectionDefinition
from pse.domain.prompt import PromptSection

_HEADING = re.compile(r"^##\s+(?P<title>.+?)\s*$")


@dataclass(frozen=True, slots=True)
class ParsedSection:
    key: str
    title: str
    content: str


def render_prompt(title: str, sections: tuple[PromptSection, ...]) -> str:
    blocks = [f"# {title.strip()}", ""]
    for section in sections:
        blocks.extend([f"## {section.title}", "", section.content.strip(), ""])
    return "\n".join(blocks).rstrip() + "\n"


def parse_sections(
    content: str, definitions: tuple[SectionDefinition, ...]
) -> tuple[ParsedSection, ...]:
    titles = {definition.title.casefold(): definition.key for definition in definitions}
    lines = content.splitlines()
    parsed: list[ParsedSection] = []
    index = 0
    while index < len(lines):
        match = _HEADING.match(lines[index])
        if match is None:
            index += 1
            continue
        title = match.group("title").strip()
        key = titles.get(title.casefold(), title.casefold().replace(" ", "_"))
        index += 1
        body: list[str] = []
        while index < len(lines) and _HEADING.match(lines[index]) is None:
            if lines[index].startswith("# "):
                break
            body.append(lines[index])
            index += 1
        parsed.append(
            ParsedSection(
                key=key,
                title=title,
                content="\n".join(body).strip(),
            )
        )
    return tuple(parsed)


def section_map(
    content: str, definitions: tuple[SectionDefinition, ...]
) -> dict[str, ParsedSection]:
    return {section.key: section for section in parse_sections(content, definitions)}


def replace_in_section(
    content: str,
    *,
    title: str,
    original: str,
    replacement: str,
) -> str:
    """Replace one exact occurrence inside the section identified by title."""
    heading = f"## {title}"
    start = content.find(heading)
    if start < 0:
        raise ValueError(f"section not found: {title}")
    body_start = content.find("\n", start)
    if body_start < 0:
        raise ValueError(f"section has no body: {title}")
    next_heading = content.find("\n## ", body_start + 1)
    body_end = len(content) if next_heading < 0 else next_heading + 1
    body = content[body_start + 1 : body_end]
    if body.count(original) != 1:
        raise ValueError("original text does not appear exactly once in the section")
    new_body = body.replace(original, replacement, 1)
    return content[: body_start + 1] + new_body + content[body_end:]
