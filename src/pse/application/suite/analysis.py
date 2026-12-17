"""Deterministic suite orchestration, joint validation and impact."""

from __future__ import annotations

from collections.abc import Mapping

from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_optimizer.frontmatter import parse_frontmatter
from pse.application.skill_optimizer.quality import AnalysisLimits, analyze_skill_files
from pse.application.suite.analysis_rules import (
    _ID,
    _contracts,
    _conventions,
    _dependencies_text,
    _finding,
    _responsibilities,
    _security_propagation,
    version_satisfies,
)
from pse.application.suite.config import SuiteConfig
from pse.application.suite.graph import build_graph, direct, graph_findings_data
from pse.application.suite.ports import SuiteSkillSnapshot
from pse.domain.i18n import t
from pse.domain.prompt import FindingCategory, FindingSeverity
from pse.domain.skill import SkillFile
from pse.domain.suite import (
    SuiteDefinition,
    SuiteFinding,
    SuiteReview,
    SuiteVerdict,
)


def verdict_for(findings: tuple[SuiteFinding, ...]) -> SuiteVerdict:
    if any(item.severity is FindingSeverity.ERROR for item in findings):
        return SuiteVerdict.BLOCKED
    if any(item.severity is FindingSeverity.WARNING for item in findings):
        return SuiteVerdict.WARNINGS
    return SuiteVerdict.READY


def analyze_suite(
    definition: SuiteDefinition,
    snapshots: Mapping[str, SuiteSkillSnapshot],
    *,
    config: SuiteConfig | None = None,
    overrides: Mapping[str, tuple[SkillFile, ...]] | None = None,
) -> SuiteReview:
    config = config or SuiteConfig()
    findings: list[SuiteFinding] = []
    overrides = overrides or {}
    graph = build_graph([member.skill_id for member in definition.members], definition.dependencies)
    if len(definition.members) > config.max_members:
        findings.append(
            _finding(
                category=FindingCategory.SUITE,
                severity=FindingSeverity.ERROR,
                justification=t(
                    "extra3.application.suite.analysis.analyze_suite.001", p1=config.max_members
                ),
            )
        )
    seen_ids: dict[str, int] = {}
    for member in definition.members:
        seen_ids[member.skill_id] = seen_ids.get(member.skill_id, 0) + 1
        if not _ID.match(member.skill_id):
            findings.append(
                _finding(
                    category=FindingCategory.SUITE,
                    severity=FindingSeverity.ERROR,
                    member=member.skill_id,
                    justification=t("extra2.application.suite.analysis.analyze_suite.001"),
                )
            )
        if member.directory and member.directory != member.skill_id:
            findings.append(
                _finding(
                    category=FindingCategory.SUITE,
                    severity=FindingSeverity.WARNING,
                    member=member.skill_id,
                    justification=t("application.suite.analysis.analyze_suite.001"),
                )
            )
        snapshot = snapshots.get(member.skill_id)
        if snapshot is None:
            findings.append(
                _finding(
                    category=FindingCategory.SUITE,
                    severity=FindingSeverity.ERROR,
                    member=member.skill_id,
                    justification=t("application.suite.analysis.analyze_suite.002"),
                )
            )
            continue
        if (
            member.pinned_version is not None
            and member.pinned_version not in snapshot.available_versions
        ):
            findings.append(
                _finding(
                    category=FindingCategory.SUITE,
                    severity=FindingSeverity.ERROR,
                    member=member.skill_id,
                    justification=t(
                        "application.suite.analysis.analyze_suite.003", p1=member.pinned_version
                    ),
                )
            )
    for skill_id, count in seen_ids.items():
        if count > 1:
            findings.append(
                _finding(
                    category=FindingCategory.SUITE,
                    severity=FindingSeverity.ERROR,
                    member=skill_id,
                    justification=t("application.suite.analysis.analyze_suite.004"),
                )
            )
    cycle_list, _missing, nodes = graph_findings_data(graph, definition.dependencies)
    member_ids = {member.skill_id for member in definition.members}
    for dependency in definition.dependencies:
        if dependency.from_skill_id not in member_ids:
            findings.append(
                _finding(
                    category=FindingCategory.DEPENDENCY,
                    severity=FindingSeverity.ERROR,
                    member=dependency.from_skill_id,
                    justification=t("extra2.application.suite.analysis.analyze_suite.002"),
                )
            )
        if dependency.to_skill_id not in member_ids:
            findings.append(
                _finding(
                    category=FindingCategory.DEPENDENCY,
                    severity=FindingSeverity.ERROR,
                    member=dependency.to_skill_id,
                    justification=t("extra4.application.suite.analysis.analyze_suite.001"),
                )
            )
    for cycle in cycle_list:
        findings.append(
            _finding(
                category=FindingCategory.DEPENDENCY,
                severity=FindingSeverity.ERROR,
                section="graph",
                excerpt=" -> ".join(cycle),
                justification=t("extra3.application.suite.analysis.analyze_suite.002"),
            )
        )
    for node in nodes:
        if len(direct(graph, node, reverse=True)) >= config.high_in_degree:
            findings.append(
                _finding(
                    category=FindingCategory.DEPENDENCY,
                    severity=FindingSeverity.WARNING,
                    member=node,
                    justification=t("application.suite.analysis.analyze_suite.005"),
                )
            )
        if not graph.get(node) and not direct(graph, node, reverse=True):
            findings.append(
                _finding(
                    category=FindingCategory.DEPENDENCY,
                    severity=FindingSeverity.INFO,
                    member=node,
                    justification=t("application.suite.analysis.analyze_suite.006"),
                )
            )
    for dependency in definition.dependencies:
        snapshot = snapshots.get(dependency.to_skill_id)
        if snapshot is not None and not version_satisfies(
            snapshot.member.pinned_version or snapshot.artifact_version,
            dependency.version_constraint,
        ):
            findings.append(
                _finding(
                    category=FindingCategory.DEPENDENCY,
                    severity=FindingSeverity.ERROR,
                    member=dependency.to_skill_id,
                    justification=(
                        t(
                            "application.suite.analysis.analyze_suite.007",
                            p1=dependency.version_constraint,
                        )
                    ),
                )
            )
    findings.extend(_contracts(definition, snapshots))
    findings.extend(_responsibilities(definition, config))
    findings.extend(_conventions(definition, snapshots))
    findings.extend(_dependencies_text(definition, snapshots))
    if len(definition.dependencies) > config.max_dependencies:
        findings.append(
            _finding(
                category=FindingCategory.DEPENDENCY,
                severity=FindingSeverity.ERROR,
                justification=t(
                    "extra3.application.suite.analysis.analyze_suite.003",
                    p1=config.max_dependencies,
                ),
            )
        )
    individual: list[SuiteFinding] = []
    for skill_id, snapshot in snapshots.items():
        files = overrides.get(skill_id, snapshot.files)
        frontmatter = parse_frontmatter(
            next((file.content for file in files if file.path == "SKILL.md"), "")
        )
        for finding in analyze_skill_files(
            files,
            limits=AnalysisLimits(),
            skill_id=skill_id,
            name=frontmatter.name or skill_id,
            description=frontmatter.description,
        ):
            individual.append(
                _finding(
                    category=finding.category,
                    severity=finding.severity,
                    member=skill_id,
                    section=finding.section,
                    excerpt=finding.excerpt,
                    justification=finding.justification,
                )
            )
    findings.extend(individual)
    findings.extend(_security_propagation(snapshots, tuple(individual), graph))
    normalized = tuple(findings)
    return SuiteReview(
        suite_id=definition.id,
        suite_version=definition.version,
        verdict=verdict_for(normalized),
        findings=normalized,
    )


def impact_classification(
    old_files: tuple[SkillFile, ...],
    new_files: tuple[SkillFile, ...],
    definition: SuiteDefinition,
    member_id: str,
) -> tuple[str, tuple[str, ...], tuple[str, ...], list[SuiteFinding]]:
    """Return classification, contracts touched, conventions touched, findings."""
    from pse.domain.suite import SuiteImpactClassification

    findings: list[SuiteFinding] = []
    contracts: set[str] = set()
    conventions: set[str] = set()
    old_skill = next((file for file in old_files if file.path == "SKILL.md"), None)
    new_skill = next((file for file in new_files if file.path == "SKILL.md"), None)
    if old_skill is None or new_skill is None:
        findings.append(
            _finding(
                category=FindingCategory.IMPACT,
                severity=FindingSeverity.ERROR,
                member=member_id,
                justification=t("extra3.application.suite.analysis.impact_classification.001"),
            )
        )
        return (
            SuiteImpactClassification.INCOMPATIBLE.value,
            tuple(),
            tuple(),
            findings,
        )
    old_front = parse_frontmatter(old_skill.content)
    new_front = parse_frontmatter(new_skill.content)
    if old_front.name and old_front.name != new_front.name:
        findings.append(
            _finding(
                category=FindingCategory.IMPACT,
                severity=FindingSeverity.WARNING,
                member=member_id,
                section="frontmatter",
                justification=t("application.suite.analysis.impact_classification.001"),
            )
        )
    if old_front.description != new_front.description:
        findings.append(
            _finding(
                category=FindingCategory.IMPACT,
                severity=FindingSeverity.WARNING,
                member=member_id,
                section="frontmatter",
                justification=t("application.suite.analysis.impact_classification.002"),
            )
        )
    old_paths = {file.path for file in old_files}
    new_paths = {file.path for file in new_files}
    if old_paths - new_paths:
        findings.append(
            _finding(
                category=FindingCategory.IMPACT,
                severity=FindingSeverity.WARNING,
                member=member_id,
                section="files",
                excerpt=", ".join(sorted(old_paths - new_paths)),
                justification=t("application.suite.analysis.impact_classification.003"),
            )
        )
    old_sections = parse_skill_sections(old_skill.content)
    new_sections = parse_skill_sections(new_skill.content)
    old_outputs = old_sections.get("outputs", "").casefold()
    new_outputs = new_sections.get("outputs", "").casefold()
    for contract in definition.contracts:
        if member_id in contract.producers:
            contracts.add(contract.name)
            for field in contract.output_fields:
                if field.casefold() in old_outputs and field.casefold() not in new_outputs:
                    findings.append(
                        _finding(
                            category=FindingCategory.CONTRACT,
                            severity=FindingSeverity.ERROR,
                            member=member_id,
                            contract=contract.name,
                            excerpt=field,
                            justification=t(
                                "extra2.application.suite.analysis.impact_classification.001"
                            ),
                        )
                    )
    for convention in definition.conventions:
        conventions.add(convention.key)
    classification = SuiteImpactClassification.COMPATIBLE
    if any(item.severity is FindingSeverity.ERROR for item in findings):
        classification = SuiteImpactClassification.INCOMPATIBLE
    elif findings:
        classification = SuiteImpactClassification.POTENTIALLY_INCOMPATIBLE
    return classification.value, tuple(sorted(contracts)), tuple(sorted(conventions)), findings


__all__ = [
    "analyze_suite",
    "impact_classification",
    "verdict_for",
    "version_satisfies",
]
