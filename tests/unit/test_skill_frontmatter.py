from __future__ import annotations

from pse.application.skill_optimizer.frontmatter import parse_frontmatter


def test_frontmatter_parses_quoted_plain_and_optional_fields() -> None:
    parsed = parse_frontmatter(
        '---\nname: "Quoted skill"\ndescription: Plain description\n'
        "metadata:\n  opencode/autoinvoke: false\n---\nBody\n"
    )
    assert parsed.has_block is True
    assert parsed.name == "Quoted skill"
    assert parsed.description == "Plain description"
    assert parsed.body.strip() == "Body"
    assert parsed.error == ""


def test_frontmatter_handles_missing_malformed_and_single_quotes() -> None:
    no_block = parse_frontmatter("# Skill\n\nBody")
    assert no_block.has_block is False
    assert no_block.body == "# Skill\n\nBody"
    unclosed = parse_frontmatter("---\nname: X\nBody")
    assert "cierre" in unclosed.error
    invalid = parse_frontmatter('---\nname: "unterminated\n---\nBody')
    assert "inválido" in invalid.error
    single = parse_frontmatter("---\nname: 'Single'\n---\n")
    assert single.name == "Single"
    metadata = parse_frontmatter("---\nmetadata.opencode: x\nunknown: y\n---\n")
    assert "metadata.opencode" in metadata.metadata_keys
