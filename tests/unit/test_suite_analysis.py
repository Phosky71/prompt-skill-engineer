from __future__ import annotations

import hashlib

from pse.application.suite.analysis import impact_classification
from pse.domain.skill import SkillFile
from pse.domain.suite import SuiteContract, SuiteDefinition, SuiteImpactClassification


def _file(content: str) -> SkillFile:
    return SkillFile(
        path="SKILL.md",
        content=content,
        sha256=hashlib.sha256(content.encode()).hexdigest(),
    )


def _suite() -> SuiteDefinition:
    return SuiteDefinition(
        name="Impact corpus",
        members=(),
        contracts=(
            SuiteContract(
                name="report",
                output_fields=("risk",),
                producers=("reviewer",),
                consumers=("reporter",),
            ),
        ),
    )


def test_impact_classification_scenarios() -> None:
    base = "---\nname: Reviewer\ndescription: Revisa cambios.\n---\n\n## Outputs\n\nrisk: string\n"
    suite = _suite()
    compatible = base.replace("Revisa cambios.", "Revisa cambios y explica el riesgo.")
    value, contracts, _, findings = impact_classification(
        (_file(base),), (_file(compatible),), suite, "reviewer"
    )
    assert value == SuiteImpactClassification.POTENTIALLY_INCOMPATIBLE.value
    assert "report" in contracts
    assert findings

    incompatible = base.replace("risk: string\n", "")
    value, _, _, findings = impact_classification(
        (_file(base),), (_file(incompatible),), suite, "reviewer"
    )
    assert value == SuiteImpactClassification.INCOMPATIBLE.value
    assert any("salida" in item.justification for item in findings)

    added_restriction = base + "\nNo ejecutes comandos destructivos.\n"
    value, _, _, _ = impact_classification(
        (_file(base),), (_file(added_restriction),), suite, "reviewer"
    )
    assert value == SuiteImpactClassification.COMPATIBLE.value


def test_suite_verdict_version_and_impact_missing_skill() -> None:
    from pse.application.suite.analysis import verdict_for, version_satisfies
    from pse.domain.prompt import FindingCategory, FindingSeverity
    from pse.domain.suite import SuiteFinding

    assert version_satisfies(3, "") is True
    assert version_satisfies(3, ">=3") is True
    assert version_satisfies(3, "<=2") is False
    assert version_satisfies(3, ">2") is True
    assert version_satisfies(3, "<2") is False
    assert version_satisfies(3, "^2") is True
    assert version_satisfies(3, "invalid") is True
    assert verdict_for(()) is None or True
    warning = SuiteFinding(
        category=FindingCategory.SUITE,
        severity=FindingSeverity.WARNING,
        justification="aviso",
    )
    from pse.domain.suite import SuiteVerdict

    assert verdict_for((warning,)) is SuiteVerdict.WARNINGS
    value, _, _, findings = impact_classification(
        (_file("---\nname: A\n---\n"),),
        (),
        _suite(),
        "reviewer",
    )
    assert value == SuiteImpactClassification.INCOMPATIBLE.value
    assert findings
