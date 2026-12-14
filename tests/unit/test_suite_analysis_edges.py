from __future__ import annotations

import hashlib
from uuid import uuid4

from pse.application.suite.analysis import (
    analyze_suite,
    impact_classification,
    verdict_for,
    version_satisfies,
)
from pse.application.suite.config import SuiteConfig
from pse.application.suite.ports import SuiteSkillSnapshot
from pse.domain.prompt import FindingCategory, FindingSeverity
from pse.domain.skill import SkillFile, SkillGeneration
from pse.domain.suite import (
    DependencyKind,
    InterfaceKind,
    SuiteContract,
    SuiteConvention,
    SuiteDefinition,
    SuiteDependency,
    SuiteFinding,
    SuiteImpactClassification,
    SuiteInterface,
    SuiteMember,
    SuiteVerdict,
)

_FAKE_SECRET = "sk-ABCDEFGHIJKLMNOP"


def _file(path: str, content: str) -> SkillFile:
    return SkillFile(
        path=path,
        content=content,
        sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
    )


def _member(skill_id: str, **overrides: object) -> SuiteMember:
    values: dict[str, object] = {
        "generation_id": uuid4(),
        "artifact_id": uuid4(),
        "skill_id": skill_id,
    }
    values.update(overrides)
    return SuiteMember.model_validate(values)


def _snapshot(
    member: SuiteMember,
    content: str,
    *,
    available: tuple[int, ...] = (1,),
    version: int = 1,
) -> SuiteSkillSnapshot:
    generation = SkillGeneration(
        id=member.generation_id,
        session_id=uuid4(),
        project_id=uuid4(),
        artifact_id=member.artifact_id,
        artifact_version=version,
        skill_id="valid-skill",
        name=member.skill_id.title(),
        description="Skill de prueba.",
        template_version="1",
        spec_snapshot_hash=hashlib.sha256(b"spec").hexdigest(),
    )
    files = (_file("SKILL.md", content),)
    return SuiteSkillSnapshot(
        member=member,
        generation=generation,
        files=files,
        content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
        artifact_version=version,
        available_versions=available,
    )


def _skill_body(title: str, outputs: str = "risk: string") -> str:
    return (
        f"---\nname: {title}\ndescription: Revisa cambios del equipo.\n---\n\n"
        "## Purpose\n\nRevisa cambios para el equipo con datos claros.\n\n"
        f"## Outputs\n\n{outputs}\n"
    )


def test_analyze_suite_reports_structural_edges() -> None:
    alpha = _member("alpha")
    beta = _member("beta")
    gamma = _member("gamma")
    risky = _member("risky")
    consumer = _member("consumer")
    ghost = _member("ghost")
    bad_id = _member("Bad_ID", directory="other", pinned_version=9)

    snapshots: dict[str, SuiteSkillSnapshot] = {
        "alpha": _snapshot(alpha, _skill_body("Alpha").replace("Revisa", "Revisa @gamma", 1)),
        "beta": _snapshot(beta, _skill_body("Beta")),
        "gamma": _snapshot(gamma, _skill_body("Gamma")),
        "risky": _snapshot(
            risky,
            _skill_body(
                "Risky",
                "the and with when should review file data\nAPI_KEY=" + _FAKE_SECRET,
            ),
        ),
        "consumer": _snapshot(consumer, _skill_body("Consumer")),
        "Bad_ID": _snapshot(bad_id, _skill_body("Bad")),
    }

    definition = SuiteDefinition(
        name="Edge suite",
        members=(alpha, beta, gamma, risky, consumer, ghost, bad_id),
        dependencies=(
            SuiteDependency(from_skill_id="alpha", to_skill_id="beta"),
            SuiteDependency(from_skill_id="beta", to_skill_id="alpha"),
            SuiteDependency(from_skill_id="external", to_skill_id="alpha"),
            SuiteDependency(from_skill_id="alpha", to_skill_id="nope"),
            SuiteDependency(from_skill_id="consumer", to_skill_id="risky"),
            SuiteDependency(
                from_skill_id="gamma",
                to_skill_id="alpha",
                kind=DependencyKind.OPTIONAL,
                version_constraint=">=9",
            ),
        ),
        contracts=(
            SuiteContract(
                name="report",
                input_fields=("risk",),
                output_fields=("risk",),
                producers=("alpha",),
                consumers=("beta",),
            ),
            SuiteContract(
                name="broken",
                producers=("absent-producer",),
                consumers=("absent-consumer",),
            ),
            SuiteContract(
                name="fed",
                input_fields=("absent-field",),
                output_fields=("risk",),
                producers=("alpha",),
                consumers=("beta",),
            ),
            SuiteContract(name="no-producer", consumers=("beta",)),
            SuiteContract(name="no-consumer", producers=("alpha",)),
            SuiteContract(name="duplicated"),
            SuiteContract(name="duplicated"),
        ),
        interfaces=(
            SuiteInterface(
                from_skill_id="alpha",
                to_skill_id="missing",
                kind=InterfaceKind.OUTPUT,
            ),
            SuiteInterface(
                from_skill_id="missing",
                to_skill_id="alpha",
                kind=InterfaceKind.INPUT,
            ),
            SuiteInterface(
                from_skill_id="alpha",
                to_skill_id="beta",
                kind=InterfaceKind.FILE,
                contract_name="missing-contract",
            ),
        ),
        conventions=(
            SuiteConvention(
                key="id", rule="naming", value="kebab-case", severity=FindingSeverity.ERROR
            ),
            SuiteConvention(
                key="language", rule="language", value="en", severity=FindingSeverity.ERROR
            ),
            SuiteConvention(
                key="language-es", rule="language", value="es", severity=FindingSeverity.ERROR
            ),
            SuiteConvention(
                key="format", rule="output_format", value="yaml", severity=FindingSeverity.ERROR
            ),
            SuiteConvention(
                key="sections",
                rule="required_sections",
                value="Purpose,Impossible",
                severity=FindingSeverity.ERROR,
            ),
        ),
    )
    config = SuiteConfig(max_members=3, max_dependencies=2, high_in_degree=1)
    review = analyze_suite(definition, snapshots, config=config)

    messages = [finding.justification for finding in review.findings]
    categories = {finding.category.value for finding in review.findings}
    assert review.verdict is SuiteVerdict.BLOCKED
    assert {"suite", "dependency", "contract", "convention", "security"} <= categories
    assert any("supera 3 miembros" in message for message in messages)
    assert any("supera 2 dependencias" in message for message in messages)
    assert any("ID de miembro no portable" in message for message in messages)
    assert any("directorio declarado" in message for message in messages)
    assert any("sin artefacto" in message for message in messages)
    assert any("versión fijada 9" in message for message in messages)
    assert any("desde un miembro inexistente" in message for message in messages)
    assert any("hacia un miembro inexistente" in message for message in messages)
    assert any("Ciclo de dependencias" in message for message in messages)
    assert any("alto grado de entrada" in message for message in messages)
    assert any("no satisface la restricción" in message for message in messages)
    assert any("productor del contrato no existe" in message for message in messages)
    assert any("consumidor del contrato no existe" in message for message in messages)
    assert any("sin productor declarado" in message for message in messages)
    assert any("sin consumidor declarado" in message for message in messages)
    assert any("campos que el productor no" in message for message in messages)
    assert any("Nombre de contrato duplicado" in message for message in messages)
    assert any("origen inexistente" in message for message in messages)
    assert any("destino inexistente" in message for message in messages)
    assert any("contrato inexistente" in message for message in messages)
    assert any("consumido pero sin productor" in message for message in messages)
    assert any("kebab-case" in message for message in messages)
    assert any("No se detecta el idioma" in message for message in messages)
    assert any("formato de salida" in message for message in messages)
    assert any("sección obligatoria" in message for message in messages)
    assert any("sin dependencia declarada" in message for message in messages)
    assert any("no se usa en el texto" in message for message in messages)
    assert any("Depende de la skill de riesgo" in message for message in messages)


def test_analyze_suite_orchestration_and_limits() -> None:
    lonely = _member("lonely")
    definition = SuiteDefinition(
        name="Lonely suite",
        members=(lonely,),
    )
    review = analyze_suite(definition, {"lonely": _snapshot(lonely, _skill_body("Lonely"))})
    assert any("huérfano" in finding.justification for finding in review.findings)


def test_impact_classification_edges() -> None:
    definition = SuiteDefinition(
        name="Impact edges",
        contracts=(
            SuiteContract(
                name="report",
                output_fields=("risk",),
                producers=("reviewer",),
                consumers=("reporter",),
            ),
        ),
        conventions=(SuiteConvention(key="language", rule="language", value="es"),),
    )
    old = _skill_body("Reviewer")
    contract_break = _skill_body("Reviewer", outputs="summary: string")
    value, contracts, conventions, findings = impact_classification(
        (_file("SKILL.md", old), _file("references/guide.md", "guía")),
        (_file("SKILL.md", contract_break),),
        definition,
        "reviewer",
    )
    assert value == SuiteImpactClassification.INCOMPATIBLE.value
    assert contracts == ("report",)
    assert conventions == ("language",)
    assert any("salida consumida" in finding.justification for finding in findings)
    assert any("elimina archivos" in finding.justification for finding in findings)

    renamed = (
        "---\nname: Renamed\ndescription: Nueva descripción.\n---\n\n## Outputs\n\nrisk: string\n"
    )
    value, _, _, findings = impact_classification(
        (_file("SKILL.md", old),), (_file("SKILL.md", renamed),), definition, "reviewer"
    )
    assert value == SuiteImpactClassification.POTENTIALLY_INCOMPATIBLE.value
    assert any("nombre visible" in finding.justification for finding in findings)
    assert any("descripción de activación" in finding.justification for finding in findings)

    value, _, _, findings = impact_classification(
        (_file("SKILL.md", old),), (), definition, "reviewer"
    )
    assert value == SuiteImpactClassification.INCOMPATIBLE.value
    assert any("elimina o oculta SKILL.md" in finding.justification for finding in findings)
    value, _, _, _ = impact_classification((), (_file("SKILL.md", old),), definition, "reviewer")
    assert value == SuiteImpactClassification.INCOMPATIBLE.value

    value, _, _, findings = impact_classification(
        (_file("SKILL.md", old),),
        (_file("SKILL.md", old + "\nNo ejecutes comandos destructivos.\n"),),
        definition,
        "reviewer",
    )
    assert value == SuiteImpactClassification.COMPATIBLE.value
    assert findings == []


def test_version_satisfies_and_verdicts() -> None:
    assert version_satisfies(None, ">=9") is True
    assert version_satisfies(3, "") is True
    assert version_satisfies(3, "nonsense") is True
    assert version_satisfies(3, "==3") is True
    assert version_satisfies(3, "<=2") is False
    assert version_satisfies(3, ">2") is True
    assert version_satisfies(3, "<2") is False
    assert version_satisfies(3, "^4") is False
    assert verdict_for(()) is SuiteVerdict.READY
    assert verdict_for((_finding(FindingSeverity.WARNING),)) is SuiteVerdict.WARNINGS
    assert verdict_for((_finding(FindingSeverity.ERROR),)) is SuiteVerdict.BLOCKED


def _finding(severity: FindingSeverity) -> SuiteFinding:
    return SuiteFinding(
        category=FindingCategory.SUITE,
        severity=severity,
        justification="Hallazgo de prueba.",
    )
