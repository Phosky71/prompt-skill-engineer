"""Text replacement over a composite skill without losing unknown content."""

from __future__ import annotations

import hashlib

from pse.application.skill_architect.linter import parse_skill_sections
from pse.domain.errors import PromptValidationError
from pse.domain.i18n import t
from pse.domain.prompt import PromptProposal
from pse.domain.skill import SkillFile, SkillGeneration, SkillSection


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def apply_skill_replacements(
    generation: SkillGeneration, proposals: list[PromptProposal]
) -> tuple[tuple[SkillFile, ...], tuple[SkillSection, ...]]:
    """Replace exact snippets in their target file, preserving all other bytes."""
    contents = {file.path: file.content for file in generation.files}
    kinds = {file.path: file.kind for file in generation.files}
    section_keys = {section.key for section in generation.sections}
    for proposal in proposals:
        target = proposal.section
        if target in section_keys and target not in contents:
            target = "SKILL.md"
        if target not in contents:
            raise PromptValidationError(
                t("extra3.application.skill_architect.replacements.apply_skill_replacements.001")
            )
        content = contents[target]
        count = content.count(proposal.original_text)
        if count == 0:
            raise PromptValidationError(
                t("application.skill_architect.replacements.apply_skill_replacements.001")
            )
        if count > 1:
            raise PromptValidationError(
                t("extra3.application.skill_architect.replacements.apply_skill_replacements.002")
            )
        contents[target] = content.replace(proposal.original_text, proposal.proposed_text, 1)
    files = tuple(
        SkillFile(
            path=file.path,
            content=contents[file.path],
            sha256=_sha256(contents[file.path]),
            kind=kinds[file.path],
        )
        for file in generation.files
    )
    skill_md = next((content for path, content in contents.items() if path == "SKILL.md"), "")
    parsed = parse_skill_sections(skill_md)
    sections = tuple(
        section.model_copy(update={"content": parsed.get(section.key, section.content)})
        for section in generation.sections
    )
    return files, sections


__all__ = ["apply_skill_replacements"]
