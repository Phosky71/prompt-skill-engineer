"""Deterministic contract, convention and graph rules for suites."""

from __future__ import annotations

import difflib
import re
from collections.abc import Mapping
from uuid import uuid4

from pse.application.suite.config import SuiteConfig
from pse.application.suite.graph import transitive
from pse.application.suite.ports import SuiteSkillSnapshot
from pse.domain.i18n import t
from pse.domain.prompt import FindingCategory, FindingSeverity, FindingSource
from pse.domain.suite import (
    SuiteContract,
    SuiteDefinition,
    SuiteFinding,
)

_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_REF_SKILL = re.compile(r"@([a-z0-9]+(?:-[a-z0-9]+)*)\b")
_REF_PATH = re.compile(r"(?:references|skills)/([a-z0-9]+(?:-[a-z0-9]+)*)/")
_VERSION = re.compile(r"^(>=|<=|==|>|<|\^)?(\d+)$")
_SPANISH = {"que", "para", "con", "como", "cuando", "debe", "revisa", "archivo", "datos"}
_ENGLISH = {"the", "and", "with", "when", "should", "review", "file", "data"}


def _finding(
    *,
    category: FindingCategory,
    severity: FindingSeverity,
    justification: str,
    member: str = "",
    contract: str = "",
    section: str = "",
    excerpt: str = "",
    source: FindingSource = FindingSource.DETERMINISTIC,
) -> SuiteFinding:
    return SuiteFinding(
        id=uuid4(),
        category=category,
        severity=severity,
        source=source,
        member_skill_id=member[:64],
        contract_name=contract[:120],
        section=section[:120],
        excerpt=excerpt[:20_000],
        justification=justification[:20_000],
    )


def version_satisfies(version: int | None, constraint: str) -> bool:
    if not constraint.strip() or version is None:
        return True
    match = _VERSION.match(constraint.strip())
    if match is None:
        return True
    operator = match.group(1) or "=="
    expected = int(match.group(2))
    return {
        "==": version == expected,
        ">=": version >= expected,
        "<=": version <= expected,
        ">": version > expected,
        "<": version < expected,
        "^": version >= expected,
    }[operator]


def _contracts(
    definition: SuiteDefinition, snapshots: Mapping[str, SuiteSkillSnapshot]
) -> list[SuiteFinding]:
    findings: list[SuiteFinding] = []
    by_name: dict[str, list[SuiteContract]] = {}
    for contract in definition.contracts:
        by_name.setdefault(contract.name, []).append(contract)
        for producer in contract.producers:
            if producer not in snapshots:
                findings.append(
                    _finding(
                        category=FindingCategory.CONTRACT,
                        severity=FindingSeverity.ERROR,
                        member=producer,
                        contract=contract.name,
                        justification=t("application.suite.analysis_rules._contracts.001"),
                    )
                )
        for consumer in contract.consumers:
            if consumer not in snapshots:
                findings.append(
                    _finding(
                        category=FindingCategory.CONTRACT,
                        severity=FindingSeverity.ERROR,
                        member=consumer,
                        contract=contract.name,
                        justification=t("application.suite.analysis_rules._contracts.002"),
                    )
                )
        if not contract.producers:
            findings.append(
                _finding(
                    category=FindingCategory.CONTRACT,
                    severity=FindingSeverity.WARNING,
                    contract=contract.name,
                    justification=t("extra3.application.suite.analysis_rules._contracts.001"),
                )
            )
        if not contract.consumers:
            findings.append(
                _finding(
                    category=FindingCategory.CONTRACT,
                    severity=FindingSeverity.WARNING,
                    contract=contract.name,
                    justification=t("extra3.application.suite.analysis_rules._contracts.002"),
                )
            )
        if contract.input_fields and contract.output_fields:
            for consumer in contract.consumers:
                selected_producer = next(
                    (item for item in contract.producers if item in snapshots), None
                )
                if selected_producer is None:
                    continue
                snapshot = snapshots[selected_producer]
                outputs = "\n".join(file.content for file in snapshot.files)
                missing = [
                    field
                    for field in contract.input_fields
                    if field.casefold() not in outputs.casefold()
                ]
                if missing:
                    findings.append(
                        _finding(
                            category=FindingCategory.CONTRACT,
                            severity=FindingSeverity.ERROR,
                            member=consumer,
                            contract=contract.name,
                            justification=(
                                t(
                                    "application.suite.analysis_rules._contracts.003",
                                    p1=", ".join(missing),
                                )
                            ),
                        )
                    )
    for name, contracts in by_name.items():
        if len(contracts) > 1:
            findings.append(
                _finding(
                    category=FindingCategory.CONTRACT,
                    severity=FindingSeverity.ERROR,
                    contract=name,
                    justification=t("extra3.application.suite.analysis_rules._contracts.003"),
                )
            )
    contract_names = {contract.name for contract in definition.contracts}
    for interface in definition.interfaces:
        if interface.from_skill_id not in snapshots:
            findings.append(
                _finding(
                    category=FindingCategory.CONTRACT,
                    severity=FindingSeverity.ERROR,
                    member=interface.from_skill_id,
                    justification=t("extra3.application.suite.analysis_rules._contracts.004"),
                )
            )
        if interface.to_skill_id not in snapshots:
            findings.append(
                _finding(
                    category=FindingCategory.CONTRACT,
                    severity=FindingSeverity.ERROR,
                    member=interface.to_skill_id,
                    justification=t("extra3.application.suite.analysis_rules._contracts.005"),
                )
            )
        if interface.contract_name and interface.contract_name not in contract_names:
            findings.append(
                _finding(
                    category=FindingCategory.CONTRACT,
                    severity=FindingSeverity.ERROR,
                    member=interface.from_skill_id,
                    contract=interface.contract_name,
                    justification=t("extra.application.suite.analysis_rules._contracts.001"),
                )
            )
    for contract in definition.contracts:
        if contract.consumers and not contract.producers:
            findings.append(
                _finding(
                    category=FindingCategory.CONTRACT,
                    severity=FindingSeverity.ERROR,
                    contract=contract.name,
                    justification=t("application.suite.analysis_rules._contracts.004"),
                )
            )
    return findings


def _responsibilities(definition: SuiteDefinition, config: SuiteConfig) -> list[SuiteFinding]:
    findings: list[SuiteFinding] = []
    members = definition.members
    for member in members:
        if not member.responsibilities:
            findings.append(
                _finding(
                    category=FindingCategory.RESPONSIBILITY,
                    severity=FindingSeverity.INFO,
                    member=member.skill_id,
                    justification=t(
                        "extra3.application.suite.analysis_rules._responsibilities.001"
                    ),
                )
            )
    for index, first in enumerate(members):
        for second in members[index + 1 :]:
            for left in first.responsibilities:
                for right in second.responsibilities:
                    ratio = difflib.SequenceMatcher(None, left.casefold(), right.casefold()).ratio()
                    if ratio >= config.responsibility_threshold:
                        findings.append(
                            _finding(
                                category=FindingCategory.RESPONSIBILITY,
                                severity=FindingSeverity.WARNING,
                                member=second.skill_id,
                                excerpt=right[:200],
                                justification=(
                                    t(
                                        "extra3.application.suite.analysis_rules._responsibilities.002",
                                        p1=first.skill_id,
                                        p2=ratio,
                                    )
                                ),
                            )
                        )
    return findings


def _conventions(
    definition: SuiteDefinition,
    snapshots: Mapping[str, SuiteSkillSnapshot],
) -> list[SuiteFinding]:
    findings: list[SuiteFinding] = []
    for convention in definition.conventions:
        rule = convention.rule.casefold()
        if rule == "naming" and convention.value.casefold() == "kebab-case":
            for member in definition.members:
                if not _ID.match(member.skill_id):
                    findings.append(
                        _finding(
                            category=FindingCategory.CONVENTION,
                            severity=convention.severity,
                            member=member.skill_id,
                            section=convention.key,
                            justification=t(
                                "extra.application.suite.analysis_rules._conventions.001"
                            ),
                        )
                    )
        elif rule == "language":
            for skill_id, snapshot in snapshots.items():
                text = " ".join(file.content for file in snapshot.files).casefold()
                words = set(re.findall(r"[a-záéíóúñ]+", text))
                if convention.value.casefold().startswith("en"):
                    score = len(words & _ENGLISH)
                    target = t("application.suite.analysis_rules._conventions.001")
                else:
                    score = len(words & _SPANISH)
                    target = t("application.suite.analysis_rules._conventions.002")
                if score == 0 and words:
                    findings.append(
                        _finding(
                            category=FindingCategory.CONVENTION,
                            severity=convention.severity,
                            member=skill_id,
                            section=convention.key,
                            justification=t(
                                "extra.application.suite.analysis_rules._conventions.002", p1=target
                            ),
                        )
                    )
        elif rule == "output_format":
            needle = convention.value.casefold()
            for skill_id, snapshot in snapshots.items():
                text = " ".join(file.content for file in snapshot.files).casefold()
                if needle and needle not in text:
                    findings.append(
                        _finding(
                            category=FindingCategory.CONVENTION,
                            severity=convention.severity,
                            member=skill_id,
                            section=convention.key,
                            justification=(
                                t(
                                    "application.suite.analysis_rules._conventions.003",
                                    p1=convention.value,
                                )
                            ),
                        )
                    )
        elif rule == "required_sections":
            required = [item.strip() for item in convention.value.split(",") if item.strip()]
            for skill_id, snapshot in snapshots.items():
                headings = {
                    line[3:].strip().casefold()
                    for file in snapshot.files
                    if file.path == "SKILL.md"
                    for line in file.content.splitlines()
                    if line.startswith("## ")
                }
                missing = [item for item in required if item.casefold() not in headings]
                for item in missing:
                    findings.append(
                        _finding(
                            category=FindingCategory.CONVENTION,
                            severity=convention.severity,
                            member=skill_id,
                            section=convention.key,
                            justification=t(
                                "application.suite.analysis_rules._conventions.004", p1=item
                            ),
                        )
                    )
    return findings


def _dependencies_text(
    definition: SuiteDefinition, snapshots: Mapping[str, SuiteSkillSnapshot]
) -> list[SuiteFinding]:
    findings: list[SuiteFinding] = []
    declared = {(item.from_skill_id, item.to_skill_id) for item in definition.dependencies}
    referenced: set[tuple[str, str]] = set()
    for skill_id, snapshot in snapshots.items():
        text = "\n".join(file.content for file in snapshot.files)
        for match in (*_REF_SKILL.findall(text), *_REF_PATH.findall(text)):
            if match == skill_id or match not in snapshots:
                continue
            referenced.add((skill_id, match))
            if (skill_id, match) not in declared:
                findings.append(
                    _finding(
                        category=FindingCategory.DEPENDENCY,
                        severity=FindingSeverity.WARNING,
                        member=skill_id,
                        excerpt=f"@{match}",
                        justification=(
                            t("application.suite.analysis_rules._dependencies_text.001", p1=match)
                        ),
                    )
                )
        for dependency in definition.dependencies:
            if dependency.from_skill_id == skill_id:
                if dependency.to_skill_id not in text:
                    findings.append(
                        _finding(
                            category=FindingCategory.DEPENDENCY,
                            severity=FindingSeverity.INFO,
                            member=skill_id,
                            excerpt=dependency.to_skill_id,
                            justification=t(
                                "application.suite.analysis_rules._dependencies_text.002"
                            ),
                        )
                    )
    return findings


def _security_propagation(
    snapshots: Mapping[str, SuiteSkillSnapshot],
    findings: tuple[SuiteFinding, ...],
    graph: dict[str, set[str]],
) -> list[SuiteFinding]:
    result: list[SuiteFinding] = []
    risky = {
        item.member_skill_id
        for item in findings
        if item.category is FindingCategory.SECURITY and item.severity is not FindingSeverity.INFO
    }
    for member in risky:
        for dependent in transitive(graph, member, reverse=True):
            result.append(
                _finding(
                    category=FindingCategory.SECURITY,
                    severity=FindingSeverity.WARNING,
                    member=dependent,
                    justification=(
                        t("application.suite.analysis_rules._security_propagation.001", p1=member)
                    ),
                )
            )
    return result


__all__ = [
    "_ID",
    "_contracts",
    "_conventions",
    "_dependencies_text",
    "_finding",
    "_responsibilities",
    "_security_propagation",
    "version_satisfies",
]
