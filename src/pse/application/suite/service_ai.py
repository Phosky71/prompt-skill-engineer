"""Optional AI suggestions, suite review and semantic impact."""

from __future__ import annotations

import json
from collections.abc import Mapping
from string import Template
from uuid import UUID, uuid4

from pydantic import ValidationError

from pse.application.suite.analysis import analyze_suite, verdict_for
from pse.application.suite.ports import SuiteSkillSnapshot
from pse.application.suite.schemas import (
    ContractSuggestion,
    InterfaceSuggestion,
    SuiteImpactOutput,
    SuiteReviewOutput,
    SuiteSuggestionOutput,
)
from pse.application.suite.service_base import SuiteServiceBase
from pse.domain.errors import SuiteError
from pse.domain.prompt import FindingCategory, FindingSeverity, FindingSource
from pse.domain.redaction import redact_text
from pse.domain.suite import (
    SuiteChangeItem,
    SuiteDefinition,
    SuiteFinding,
    SuiteImpactReport,
    SuiteReview,
)


class SuiteAIOperations(SuiteServiceBase):
    async def suggest_structure(self, suite_id: UUID) -> SuiteSuggestionOutput:
        suite = await self.get_suite(suite_id)
        snapshots = await self.snapshots(suite)
        context = self._context(suite, snapshots)
        system = Template(self._templates.suggestion_system).safe_substitute()
        user = Template(self._templates.suggestion_user).safe_substitute(
            suite_context=self._context_payload(context)
        )
        response = await self._call_model(system, user)
        try:
            output = SuiteSuggestionOutput.model_validate_json(response.content)
        except (ValidationError, ValueError) as error:
            raise SuiteError("Suite suggestion output was invalid") from error
        members = {member.skill_id for member in suite.members}
        contracts = {contract.name for contract in suite.contracts}
        dependencies = tuple(
            item
            for item in output.dependencies
            if item.from_skill_id in members
            and item.to_skill_id in members
            and item.from_skill_id != item.to_skill_id
        )
        suggested_contracts: tuple[ContractSuggestion, ...] = tuple(
            item
            for item in output.contracts
            if set(item.producers) <= members and set(item.consumers) <= members
        )
        interfaces: tuple[InterfaceSuggestion, ...] = tuple(
            item
            for item in output.interfaces
            if item.from_skill_id in members
            and item.to_skill_id in members
            and item.from_skill_id != item.to_skill_id
            and (
                not item.contract_name
                or item.contract_name in contracts | {c.name for c in suggested_contracts}
            )
        )
        return SuiteSuggestionOutput(
            dependencies=dependencies,
            contracts=suggested_contracts,
            interfaces=interfaces,
        )

    async def review_suite(self, suite_id: UUID) -> SuiteReview:
        suite = await self.get_suite(suite_id)
        snapshots = await self.snapshots(suite)
        deterministic = analyze_suite(suite, snapshots, config=self._config)
        if self._model is None:
            await self._repos.reviews.add(deterministic)
            return deterministic
        context = self._context(suite, snapshots)
        system = Template(self._templates.review_system).safe_substitute()
        user = Template(self._templates.suggestion_user).safe_substitute(
            suite_context=self._context_payload(context)
        )
        response = await self._call_model(system, user)
        try:
            output = SuiteReviewOutput.model_validate_json(response.content)
        except (ValidationError, ValueError) as error:
            raise SuiteError("Suite review output was invalid") from error
        findings = list(deterministic.findings)
        known = {
            (
                item.category.value,
                item.member_skill_id,
                item.contract_name,
                item.justification.casefold(),
            )
            for item in findings
        }
        members = {member.skill_id for member in suite.members}
        contracts = {contract.name for contract in suite.contracts}
        for draft in output.findings:
            if draft.member_skill_id and draft.member_skill_id not in members:
                continue
            if draft.contract_name and draft.contract_name not in contracts:
                continue
            try:
                category = FindingCategory(draft.category)
                severity = FindingSeverity(draft.severity)
            except ValueError:
                continue
            key = (
                category.value,
                draft.member_skill_id,
                draft.contract_name,
                draft.justification.casefold(),
            )
            if key in known:
                continue
            known.add(key)
            findings.append(
                SuiteFinding(
                    category=category,
                    severity=severity,
                    source=FindingSource.AI,
                    member_skill_id=draft.member_skill_id,
                    contract_name=draft.contract_name,
                    section=redact_text(draft.section),
                    excerpt=redact_text(draft.excerpt),
                    justification=redact_text(draft.justification),
                )
            )
        review = deterministic.model_copy(
            update={
                "id": deterministic.id,
                "findings": tuple(findings),
                "verdict": verdict_for(tuple(findings)),
            }
        )
        await self._repos.reviews.add(review)
        return review

    async def semantic_impact(
        self, suite_id: UUID, items: tuple[SuiteChangeItem, ...]
    ) -> SuiteImpactReport:
        impact = await self.analyze_impact(suite_id, items)
        if self._model is None:
            return impact
        suite = await self.get_suite(suite_id)
        snapshots = await self.snapshots(suite)
        context = {
            "suite": suite.model_dump(mode="json"),
            "changed": [item.model_dump(mode="json") for item in items],
            "members": {
                key: [
                    {"path": file.path, "content": redact_text(file.content)[:4_000]}
                    for file in snapshot.files
                ]
                for key, snapshot in snapshots.items()
            },
        }
        system = Template(self._templates.impact_system).safe_substitute()
        user = Template(self._templates.suggestion_user).safe_substitute(
            suite_context=self._context_payload(context)
        )
        response = await self._call_model(system, user)
        try:
            output = SuiteImpactOutput.model_validate_json(response.content)
        except (ValidationError, ValueError) as error:
            raise SuiteError("Suite impact output was invalid") from error
        members = {member.skill_id for member in suite.members}
        contracts = {contract.name for contract in suite.contracts}
        extra: list[SuiteFinding] = []
        for draft in output.findings:
            if draft.member_skill_id and draft.member_skill_id not in members:
                continue
            if draft.contract_name and draft.contract_name not in contracts:
                continue
            try:
                category = FindingCategory(draft.category)
                severity = FindingSeverity(draft.severity)
            except ValueError:
                continue
            extra.append(
                SuiteFinding(
                    category=category,
                    severity=severity,
                    source=FindingSource.AI,
                    member_skill_id=draft.member_skill_id,
                    contract_name=draft.contract_name,
                    section=redact_text(draft.section),
                    excerpt=redact_text(draft.excerpt),
                    justification=redact_text(draft.justification),
                )
            )
        updated = impact.model_copy(
            update={
                "id": uuid4(),
                "findings": (*impact.findings, *extra),
                "summary": redact_text(output.summary) or impact.summary,
            }
        )
        await self._repos.impacts.add(updated)
        return updated

    @staticmethod
    def _context(
        suite: SuiteDefinition, snapshots: Mapping[str, SuiteSkillSnapshot]
    ) -> dict[str, object]:
        return {
            "suite": suite.model_dump(mode="json"),
            "members": {
                key: {
                    "responsibilities": list(snapshot.member.responsibilities),
                    "provides": list(snapshot.member.provides),
                    "consumes": list(snapshot.member.consumes),
                    "files": [
                        {
                            "path": file.path,
                            "content": redact_text(file.content)[:2_000],
                        }
                        for file in snapshot.files
                    ],
                }
                for key, snapshot in snapshots.items()
            },
        }

    @staticmethod
    def _escape(value: str) -> str:
        return value.replace("<<<", "< < <").replace(">>>", "> > >")

    def _context_payload(self, context: Mapping[str, object]) -> str:
        text = self._escape(json.dumps(context, ensure_ascii=False))
        return text[: self._config.max_context_chars]


__all__ = ["SuiteAIOperations"]
