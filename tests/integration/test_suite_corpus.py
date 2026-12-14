from __future__ import annotations

from pathlib import Path

import pytest

from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.application.suite.service import SuiteArchitectService
from pse.domain.prompt import FindingSeverity
from pse.domain.suite import (
    DependencyKind,
    InterfaceKind,
    SuiteContract,
    SuiteConvention,
    SuiteDependency,
    SuiteInterface,
    SuiteStatus,
    SuiteVerdict,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


async def _suite_with_members(
    suite_service: SuiteArchitectService,
    optimizer: SkillOptimizerService,
    name: str,
    fixtures: tuple[str, ...],
):
    workspace = await suite_service.create_suite(name=name)
    for fixture in fixtures:
        imported = await optimizer.import_skill(FIXTURES / fixture, allow_duplicate=True)
        workspace = await suite_service.add_member(
            workspace.suite.id,
            generation_id=imported.generation_id,
            responsibilities=(f"Responsabilidad de {fixture}",),
        )
    return workspace


@pytest.mark.asyncio
async def test_suite_analysis_contract_interfaces_and_conventions(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    workspace = await _suite_with_members(
        suite_service,
        optimizer_service,
        "Analysis edges",
        ("good-skill", "ambiguous-skill"),
    )
    first, second = workspace.suite.members
    edge = workspace.suite.model_copy(
        update={
            "version": workspace.suite.version + 1,
            "contracts": (
                SuiteContract(
                    name="orphan-contract",
                    input_fields=("missing-field",),
                    output_fields=("summary",),
                    producers=(),
                    consumers=(),
                ),
            ),
            "interfaces": (
                SuiteInterface(
                    from_skill_id=first.skill_id,
                    to_skill_id="missing",
                    kind=InterfaceKind.OUTPUT,
                    contract_name="missing-contract",
                ),
            ),
            "conventions": (
                SuiteConvention(
                    key="format",
                    rule="output_format",
                    value="json",
                    severity=FindingSeverity.ERROR,
                ),
                SuiteConvention(
                    key="sections",
                    rule="required_sections",
                    value="Purpose,Missing section",
                    severity=FindingSeverity.ERROR,
                ),
            ),
            "dependencies": (
                SuiteDependency(
                    from_skill_id=second.skill_id,
                    to_skill_id=first.skill_id,
                    version_constraint=">=9",
                ),
            ),
        }
    )
    await suite_service.save_definition(
        edge.id,
        name=edge.name,
        description=edge.description,
        status=SuiteStatus.ACTIVE,
        members=edge.members,
        dependencies=edge.dependencies,
        contracts=edge.contracts,
        interfaces=edge.interfaces,
        conventions=edge.conventions,
    )
    review = await suite_service.validate_suite(edge.id)
    categories = {finding.category.value for finding in review.findings}
    assert "contract" in categories
    assert "convention" in categories
    assert any("productor" in finding.justification for finding in review.findings)
    assert any("contrato" in finding.justification.lower() for finding in review.findings)
    assert any("versión" in finding.justification for finding in review.findings)


@pytest.mark.asyncio
async def test_suite_corpus_detects_cycles_contracts_conventions_and_responsibilities(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    cycle_suite = await _suite_with_members(
        suite_service,
        optimizer_service,
        "Cycle suite",
        ("good-skill", "ambiguous-skill"),
    )
    first, second = (member.skill_id for member in cycle_suite.suite.members)
    cycle = cycle_suite.suite.model_copy(
        update={
            "version": cycle_suite.suite.version + 1,
            "dependencies": (
                SuiteDependency(from_skill_id=first, to_skill_id=second),
                SuiteDependency(from_skill_id=second, to_skill_id=first),
                SuiteDependency(
                    from_skill_id=first,
                    to_skill_id="missing-skill",
                    kind=DependencyKind.REQUIRED,
                ),
            ),
        }
    )
    await suite_service.save_definition(
        cycle.id,
        name=cycle.name,
        description=cycle.description,
        status=SuiteStatus.ACTIVE,
        members=cycle.members,
        dependencies=cycle.dependencies,
        contracts=cycle.contracts,
        interfaces=cycle.interfaces,
        conventions=cycle.conventions,
    )
    review = await suite_service.validate_suite(cycle.id)
    assert review.verdict is SuiteVerdict.BLOCKED
    assert any(item.category.value == "dependency" for item in review.findings)
    assert any("Ciclo" in item.justification for item in review.findings)

    contract_suite = await _suite_with_members(
        suite_service, optimizer_service, "Contract suite", ("good-skill",)
    )
    member = contract_suite.suite.members[0]
    broken = contract_suite.suite.model_copy(
        update={
            "version": contract_suite.suite.version + 1,
            "members": contract_suite.suite.members + (member,),
            "contracts": (
                SuiteContract(
                    name="report",
                    input_fields=("risk",),
                    output_fields=("summary",),
                    producers=(member.skill_id,),
                    consumers=("missing-consumer",),
                ),
            ),
        }
    )
    await suite_service.save_definition(
        broken.id,
        name=broken.name,
        description=broken.description,
        status=SuiteStatus.ACTIVE,
        members=broken.members,
        dependencies=broken.dependencies,
        contracts=broken.contracts,
        interfaces=broken.interfaces,
        conventions=broken.conventions,
    )
    review = await suite_service.validate_suite(broken.id)
    assert review.verdict is SuiteVerdict.BLOCKED
    assert any("consumidor" in item.justification for item in review.findings)
    assert any("duplicado" in item.justification for item in review.findings)

    convention_suite = await _suite_with_members(
        suite_service,
        optimizer_service,
        "Convention suite",
        ("good-skill", "misaligned-skill"),
    )
    first_member, second_member = convention_suite.suite.members
    convention = convention_suite.suite.model_copy(
        update={
            "version": convention_suite.suite.version + 1,
            "conventions": (
                SuiteConvention(
                    key="language",
                    rule="language",
                    value="en",
                    severity=FindingSeverity.ERROR,
                ),
            ),
            "members": (
                first_member.model_copy(update={"responsibilities": ("Revisar cambios",)}),
                second_member.model_copy(update={"responsibilities": ("Revisar cambios",)}),
            ),
        }
    )
    await suite_service.save_definition(
        convention.id,
        name=convention.name,
        description=convention.description,
        status=SuiteStatus.ACTIVE,
        members=convention.members,
        dependencies=convention.dependencies,
        contracts=convention.contracts,
        interfaces=convention.interfaces,
        conventions=convention.conventions,
    )
    review = await suite_service.validate_suite(convention.id)
    assert review.verdict is SuiteVerdict.BLOCKED
    assert any(item.category.value == "convention" for item in review.findings)
    assert any(item.category.value == "responsibility" for item in review.findings)

    healthy = await _suite_with_members(
        suite_service, optimizer_service, "Healthy suite", ("good-skill",)
    )
    review = await suite_service.validate_suite(healthy.suite.id)
    assert review.verdict is not SuiteVerdict.BLOCKED


@pytest.mark.asyncio
async def test_suite_analysis_edge_findings(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    workspace = await _suite_with_members(
        suite_service,
        optimizer_service,
        "Analysis edge findings",
        ("good-skill", "ambiguous-skill"),
    )
    first, second = workspace.suite.members
    edge = workspace.suite.model_copy(
        update={
            "version": workspace.suite.version + 1,
            "contracts": (
                SuiteContract(
                    name="duplicated",
                    input_fields=("missing-input",),
                    output_fields=("summary",),
                    producers=(first.skill_id,),
                    consumers=(second.skill_id,),
                ),
                SuiteContract(name="duplicated"),
                SuiteContract(name="no-producer", consumers=(second.skill_id,)),
            ),
            "interfaces": (
                SuiteInterface(
                    from_skill_id=first.skill_id,
                    to_skill_id=second.skill_id,
                    kind=InterfaceKind.OUTPUT,
                    contract_name="absent",
                ),
            ),
            "conventions": (
                SuiteConvention(
                    key="sections",
                    rule="required_sections",
                    value="Purpose,Impossible",
                    severity=FindingSeverity.ERROR,
                ),
                SuiteConvention(
                    key="language",
                    rule="language",
                    value="en",
                    severity=FindingSeverity.ERROR,
                ),
            ),
        }
    )
    await suite_service.save_definition(
        edge.id,
        name=edge.name,
        description=edge.description,
        status=SuiteStatus.ACTIVE,
        members=edge.members,
        dependencies=edge.dependencies,
        contracts=edge.contracts,
        interfaces=edge.interfaces,
        conventions=edge.conventions,
    )
    review = await suite_service.validate_suite(edge.id)
    assert review.verdict is SuiteVerdict.BLOCKED
    assert any("duplicado" in item.justification for item in review.findings)
    assert any("productor" in item.justification for item in review.findings)
    assert any("inexistente" in item.justification for item in review.findings)
