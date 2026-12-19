"""Deterministic plus AI-assisted analysis of imported skills."""

from __future__ import annotations

import json
import re
from string import Template
from uuid import UUID, uuid4

from pydantic import ValidationError

from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_optimizer.schemas import SkillAnalysisOutput
from pse.application.skill_optimizer.service_base import SkillOptimizerBase
from pse.domain.errors import PromptModelError, SkillImportError
from pse.domain.i18n import t
from pse.domain.models import utc_now
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
)
from pse.domain.redaction import redact_text
from pse.domain.skill import SkillGeneration
from pse.domain.skill_optimizer import SkillAnalysis, SkillAnalysisStatus


class SkillAnalysisOperations(SkillOptimizerBase):
    """Run and persist one unified analysis over the imported copy."""

    async def analyze(self, session_id: UUID, *, include_ai: bool = True) -> SkillAnalysis:
        context = await self._context(session_id)
        input_hash = context.current.version.content_hash
        analysis = SkillAnalysis(
            import_id=context.record.id,
            generation_id=context.generation.id,
            input_hash=input_hash,
        )
        await self._repos.analyses.add(analysis)
        findings = list(self._lint(context.generation))
        provider = model = request_id = None
        prompt_tokens = completion_tokens = total_tokens = None
        status = SkillAnalysisStatus.COMPLETED
        error_message: str | None = None
        if include_ai:
            if self._model is None:
                error_message = t(
                    "application.skill_optimizer.service_analysis.SkillAnalysisOperations.analyze.001"
                )
            else:
                try:
                    (
                        ai_findings,
                        discarded,
                        provider,
                        model,
                        request_id,
                        prompt_tokens,
                        completion_tokens,
                        total_tokens,
                    ) = await self._ai_analysis(context.generation)
                except PromptModelError as error:
                    status = SkillAnalysisStatus.FAILED
                    error_message = error.user_message
                else:
                    findings.extend(ai_findings)
                    if discarded:
                        findings.append(
                            PromptFinding(
                                report_id=ai_findings[0].report_id if ai_findings else uuid4(),
                                source=FindingSource.AI,
                                category=FindingCategory.STRUCTURE,
                                severity=FindingSeverity.INFO,
                                section="",
                                excerpt="",
                                justification=(
                                    t(
                                        "application.skill_optimizer.service_analysis.SkillAnalysisOperations.analyze.002",
                                        p1=discarded,
                                    )
                                ),
                            )
                        )
        merged = self._merge(tuple(findings))
        review = await self._skill_service._save_review(context.generation, merged)
        completed = analysis.model_copy(
            update={
                "status": status,
                "review_id": review.id,
                "provider": provider,
                "model": model,
                "request_id": request_id,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
                "error_message": error_message,
                "updated_at": utc_now(),
            }
        )
        await self._repos.analyses.update(completed)
        return completed

    async def _ai_analysis(
        self, generation: SkillGeneration
    ) -> tuple[
        tuple[PromptFinding, ...],
        int,
        str | None,
        str | None,
        str | None,
        int | None,
        int | None,
        int | None,
    ]:
        schema = json.dumps(SkillAnalysisOutput.model_json_schema(), ensure_ascii=False)
        system = Template(self._templates.analysis_system).safe_substitute(schema=schema)
        context, truncated = self._context_payload(
            generation.files, max_chars=self._config.max_context_chars
        )
        feedback = ""
        last_error = ""
        for _ in range(self._config.max_repair_attempts + 1):
            user = Template(self._templates.analysis_user).safe_substitute(
                skill_context=self._escape(context),
                skill_id=self._escape(generation.skill_id),
                truncated="yes" if truncated else "no",
                repair_note=(
                    "\nTHE PREVIOUS RESPONSE WAS REJECTED. Return valid JSON:\n"
                    f"{self._escape(feedback)}"
                    if feedback
                    else ""
                ),
            )
            response = await self._call_model(
                system,
                user,
                session_id=generation.session_id,
                purpose="skill_optimization",
            )
            try:
                output = SkillAnalysisOutput.model_validate_json(response.content)
                findings, discarded = self._validate_ai_findings(output, generation)
                return (
                    findings,
                    discarded,
                    response.provider,
                    response.model,
                    response.request_id,
                    response.prompt_tokens,
                    response.completion_tokens,
                    response.total_tokens,
                )
            except (ValidationError, ValueError, SkillImportError) as error:
                last_error = self._feedback(error)
                feedback = last_error
        raise PromptModelError(f"Skill analysis output failed validation: {last_error[:500]}")

    def _validate_ai_findings(
        self, output: SkillAnalysisOutput, generation: SkillGeneration
    ) -> tuple[tuple[PromptFinding, ...], int]:
        files = {file.path: file.content for file in generation.files}
        sections = parse_skill_sections(generation.skill_markdown)
        report_id = uuid4()
        findings: list[PromptFinding] = []
        discarded = 0
        for draft in output.findings:
            content = files.get(draft.file)
            if content is None or draft.excerpt not in content:
                discarded += 1
                continue
            if draft.line_start is not None:
                actual_line = content.count("\n", 0, content.index(draft.excerpt)) + 1
                if draft.line_start != actual_line:
                    discarded += 1
                    continue
            section = draft.section
            if section and section not in sections and section != draft.file:
                section = ""
            excerpt = redact_text(draft.excerpt)
            proposed = redact_text(draft.proposed_text) if draft.proposed_text is not None else None
            if proposed is not None and proposed.strip() == excerpt.strip():
                proposed = None
            if excerpt != draft.excerpt:
                proposed = None
            findings.append(
                PromptFinding(
                    report_id=report_id,
                    source=FindingSource.AI,
                    category=draft.category,
                    severity=draft.severity,
                    section=section[:80],
                    file_path=draft.file,
                    line_start=draft.line_start,
                    line_end=draft.line_end,
                    excerpt=excerpt,
                    justification=draft.justification,
                    proposed_text=proposed,
                    impact=draft.impact,
                    risk=draft.risk,
                    behavior_change=draft.behavior_change,
                )
            )
        return tuple(findings), discarded

    def _merge(self, findings: tuple[PromptFinding, ...]) -> tuple[PromptFinding, ...]:
        deterministic: dict[tuple[str, str, str], PromptFinding] = {}
        merged: list[PromptFinding] = []
        for finding in findings:
            key = self._finding_key(finding)
            if finding.source is FindingSource.DETERMINISTIC:
                if key in deterministic:
                    continue
                deterministic[key] = finding
                merged.append(finding)
        for finding in findings:
            if finding.source is not FindingSource.AI:
                continue
            key = self._finding_key(finding)
            existing = deterministic.get(key)
            if existing is None:
                deterministic[key] = finding
                merged.append(finding)
                continue
            if existing.proposed_text is None and finding.proposed_text is not None:
                replacement = existing.model_copy(
                    update={
                        "proposed_text": finding.proposed_text,
                        "impact": finding.impact or existing.impact,
                        "risk": finding.risk or existing.risk,
                        "behavior_change": (existing.behavior_change or finding.behavior_change),
                    }
                )
                index = merged.index(existing)
                merged[index] = replacement
                deterministic[key] = replacement
        return tuple(merged)

    @staticmethod
    def _finding_key(finding: PromptFinding) -> tuple[str, str, str]:
        excerpt = re.sub(r"\s+", " ", finding.excerpt.strip().casefold())[:300]
        return (finding.category.value, finding.file_path, excerpt)

    def _feedback(self, error: Exception) -> str:
        if isinstance(error, ValidationError):
            return "\n".join(
                f"{'.'.join(map(str, detail['loc']))}: {detail['msg']}"
                for detail in error.errors(include_url=False)
            )[:4_000]
        return str(error)[:4_000]


__all__ = ["SkillAnalysisOperations"]
