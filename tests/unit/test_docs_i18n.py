from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCS = PROJECT_ROOT / "docs"
SPANISH_DOCS = DOCS / "es"
INTERNAL_DOCS = {
    "CHANGELOG.md",
    "DECISIONS.md",
    "github-metadata.md",
    "ORCHESTRATOR_GUIDE.md",
    "PENDING.md",
    "QUALITY_GATES.md",
    "RELEASE.md",
    "ROADMAP.md",
    "project-state.md",
}


def _strip_fenced_code(text: str) -> str:
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return "\n".join(lines)


def _slug(heading: str) -> str:
    heading = heading.strip().lower().replace("`", "")
    result: list[str] = []
    for character in heading:
        if character.isalnum() or character in "-_":
            result.append(character)
        elif character == " ":
            result.append("-")
    return "".join(result)


def _anchors(path: Path) -> set[str]:
    text = _strip_fenced_code(path.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    anchors: set[str] = set()
    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if not match:
            continue
        base = _slug(match.group(2))
        count = counts.get(base, 0)
        counts[base] = count + 1
        anchors.add(base if count == 0 else f"{base}-{count}")
    return anchors


def test_english_and_spanish_documentation_are_complete_and_linked() -> None:
    english = sorted(path.name for path in DOCS.glob("*.md"))
    spanish = sorted(path.name for path in SPANISH_DOCS.glob("*.md"))
    assert "USAGE_GUIDE.md" in english
    assert "USAGE_GUIDE.md" in spanish
    assert not (DOCS / "GUIA_USO.md").exists()
    assert not (SPANISH_DOCS / "GUIA_USO.md").exists()
    assert english == spanish
    for name in english:
        en_text = (DOCS / name).read_text(encoding="utf-8")
        es_text = (SPANISH_DOCS / name).read_text(encoding="utf-8")
        en_head = "\n".join(en_text.splitlines()[:6])
        es_head = "\n".join(es_text.splitlines()[:6])
        assert f"[Español](es/{name})" in en_head, name
        assert f"[English](../{name})" in es_head, name
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    readme_es = (PROJECT_ROOT / "README.es.md").read_text(encoding="utf-8")
    readme_head = "\n".join(readme.splitlines()[:5])
    readme_es_head = "\n".join(readme_es.splitlines()[:5])
    assert "[Español](README.es.md)" in readme_head
    assert "[English](README.md)" in readme_es_head
    assert "local-first prompt orchestrator for the terminal" in readme
    assert "orquestador local-first de prompts para la terminal" in readme_es


def test_readme_is_english_primary_and_links_the_user_guide() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    readme_es = (PROJECT_ROOT / "README.es.md").read_text(encoding="utf-8")
    readme_head = "\n".join(readme.splitlines()[:6])
    readme_es_head = "\n".join(readme_es.splitlines()[:6])
    assert "**English** | [Español](README.es.md)" in readme_head
    assert "[English](README.md) | **Español**" in readme_es_head
    assert "docs/USER_GUIDE.md" in readme
    assert "docs/es/USER_GUIDE.md" in readme_es

    user_guide = DOCS / "USER_GUIDE.md"
    spanish_user_guide = SPANISH_DOCS / "USER_GUIDE.md"
    assert user_guide.is_file()
    assert spanish_user_guide.is_file()
    assert "[Español](es/USER_GUIDE.md)" in "\n".join(
        user_guide.read_text(encoding="utf-8").splitlines()[:6]
    )
    assert "[English](../USER_GUIDE.md)" in "\n".join(
        spanish_user_guide.read_text(encoding="utf-8").splitlines()[:6]
    )


def test_github_metadata_description_and_topics_are_coherent() -> None:
    metadata_en = (DOCS / "github-metadata.md").read_text(encoding="utf-8")
    metadata_es = (SPANISH_DOCS / "github-metadata.md").read_text(encoding="utf-8")
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8").lower()

    description_en_match = re.search(
        r"(?ms)^## [^\n]*(?:description|descripción)[^\n]*\n\n```text\n(.*?)\n```",
        metadata_en,
        re.IGNORECASE,
    )
    description_es_match = re.search(
        r"(?ms)^## [^\n]*(?:description|descripción)[^\n]*\n\n```text\n(.*?)\n```",
        metadata_es,
        re.IGNORECASE,
    )
    assert description_en_match is not None
    assert description_es_match is not None
    description_en = description_en_match.group(1).strip()
    description_es = description_es_match.group(1).strip()
    assert 0 < len(description_en) < 350
    assert description_en == description_es
    assert "\n" not in description_en
    for term in ("local-first", "terminal", "prompt", "skill", "suite", "knowledge", "sqlite"):
        assert term in description_en.lower()
        assert term in readme

    topics_en_match = re.search(r"(?ms)^## Topics[^\n]*\n\n```text\n(.*?)\n```", metadata_en)
    topics_es_match = re.search(r"(?ms)^## Topics[^\n]*\n\n```text\n(.*?)\n```", metadata_es)
    assert topics_en_match is not None
    assert topics_es_match is not None
    topics = [line.strip() for line in topics_en_match.group(1).splitlines() if line.strip()]
    assert topics == [
        line.strip() for line in topics_es_match.group(1).splitlines() if line.strip()
    ]
    assert 1 <= len(topics) <= 20
    assert len(topics) == len(set(topics))
    for topic in topics:
        assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", topic), topic
    assert {
        "prompt-engineering",
        "skills",
        "terminal-ui",
        "local-first",
        "sqlite",
        "cli",
    }.issubset(topics)


def test_internal_documents_are_marked_as_internal() -> None:
    for name in INTERNAL_DOCS:
        en_text = (DOCS / name).read_text(encoding="utf-8")
        es_text = (SPANISH_DOCS / name).read_text(encoding="utf-8")
        assert "Internal document" in en_text, name
        assert "Documento interno" in es_text, name


def test_relative_markdown_links_and_anchors_are_not_broken() -> None:
    files = [PROJECT_ROOT / "README.md", PROJECT_ROOT / "README.es.md"]
    files.extend(sorted(DOCS.rglob("*.md")))
    anchor_cache = {path.resolve(): _anchors(path) for path in files}
    violations: list[str] = []
    for path in files:
        text = _strip_fenced_code(path.read_text(encoding="utf-8"))
        for match in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", text):
            target = match.group(1).strip()
            if (
                not target
                or target.startswith(("http://", "https://", "mailto:", "<"))
                or "{" in target
                or "<" in target
            ):
                continue
            path_part, _, anchor = target.partition("#")
            destination = (path.parent / path_part).resolve() if path_part else path.resolve()
            if not destination.exists():
                violations.append(f"{path.relative_to(PROJECT_ROOT)} -> {target} (missing file)")
                continue
            if anchor and destination in anchor_cache:
                normalized = anchor.lower()
                if normalized not in anchor_cache[destination]:
                    violations.append(
                        f"{path.relative_to(PROJECT_ROOT)} -> {target} (missing anchor)"
                    )
    assert violations == [], "Broken documentation links:\n" + "\n".join(violations)


def test_current_docs_reflect_public_release_and_manual_dependency_updates() -> None:
    assert not (PROJECT_ROOT / ".github" / "dependabot.yml").exists()

    state_en = (DOCS / "project-state.md").read_text(encoding="utf-8")
    state_es = (SPANISH_DOCS / "project-state.md").read_text(encoding="utf-8")
    public_url = "https://github.com/Phosky71/prompt-skill-engineer"
    assert public_url in state_en
    assert public_url in state_es
    assert "Phase 15" in state_en and "0.12.0" in state_en
    assert "Fase 15" in state_es and "0.12.0" in state_es
    for stale in ("private remote on Gitea", "no public URL", "switch to public visibility"):
        assert stale not in state_en
    for stale in ("remoto privado en Gitea", "sin URL pública", "cambiar la visibilidad"):
        assert stale not in state_es

    pending_en = (DOCS / "PENDING.md").read_text(encoding="utf-8")
    pending_es = (SPANISH_DOCS / "PENDING.md").read_text(encoding="utf-8")
    assert "Context sending consent" in pending_en
    assert "Consentimiento de envío de contexto" in pending_es
    for text in (pending_en, pending_es):
        assert "150" in text and "cancelled" in text
        assert "No consent for sending context" not in text
        assert "Sin consentimiento de envío de contexto" not in text

    roadmap_en = (DOCS / "ROADMAP.md").read_text(encoding="utf-8")
    roadmap_es = (SPANISH_DOCS / "ROADMAP.md").read_text(encoding="utf-8")
    assert "Phase 15" in roadmap_en and "0.12.0" in roadmap_en
    assert "Fase 15" in roadmap_es and "0.12.0" in roadmap_es
    for text in (roadmap_en, roadmap_es):
        assert "cancelled" in text
        assert "queued" not in text.lower()
        assert "en cola" not in text.lower()

    metadata_en = (DOCS / "github-metadata.md").read_text(encoding="utf-8")
    metadata_es = (SPANISH_DOCS / "github-metadata.md").read_text(encoding="utf-8")
    assert "Dependabot configuration updates those pins weekly" not in metadata_en
    assert "Dependabot actualiza esos pins semanalmente" not in metadata_es
    assert "visibility is changed" not in metadata_en
    assert "cambie la visibilidad" not in metadata_es
    normalized_en = " ".join(metadata_en.split())
    normalized_es = " ".join(metadata_es.split())
    assert "manually with `uv`" in normalized_en
    assert "CI dependency audit" in normalized_en
    assert "manualmente con `uv`" in normalized_es
    assert "auditoría de dependencias de la CI" in normalized_es

    dependencies_en = (DOCS / "DEPENDENCIES.md").read_text(encoding="utf-8")
    dependencies_es = (SPANISH_DOCS / "DEPENDENCIES.md").read_text(encoding="utf-8")
    assert "manually with `uv`" in " ".join(dependencies_en.split())
    assert "pip-audit" in dependencies_en
    assert "manualmente con `uv`" in " ".join(dependencies_es.split())
    assert "pip-audit" in dependencies_es


def test_public_docs_do_not_expose_private_infrastructure_or_internal_flows() -> None:
    forbidden_terms = (
        "gitea",
        "github" + "-archive",
        "operia" + "systems-runner",
        "operia" + "-trusted",
        "workflow" + "_dispatch",
        "ubuntu-latest",
        "private remote repository",
        "repositorio remoto privado",
    )
    forbidden = re.compile(
        "|".join(re.escape(term) for term in forbidden_terms) + r"|ses_[A-Za-z0-9]{6,}",
        re.IGNORECASE,
    )
    public = [
        PROJECT_ROOT / "README.md",
        PROJECT_ROOT / "README.es.md",
        *sorted(path for path in DOCS.glob("*.md") if path.name not in INTERNAL_DOCS),
        *sorted(path for path in SPANISH_DOCS.glob("*.md") if path.name not in INTERNAL_DOCS),
    ]
    violations: list[str] = []
    for path in public:
        text = _strip_fenced_code(path.read_text(encoding="utf-8"))
        for match in forbidden.finditer(text):
            violations.append(f"{path.relative_to(PROJECT_ROOT)}: {match.group(0)}")
    assert violations == [], "Internal infrastructure terms in public docs:\n" + "\n".join(
        violations
    )
