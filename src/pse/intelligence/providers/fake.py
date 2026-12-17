"""Deterministic fake provider and scripted interview responses."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence

from pse.domain.i18n import t
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage

FAKE_MODEL = "fake-deterministic"
INTERVIEW_MARKER = "PSE_INTERVIEW"
GENERATION_MARKER = "PSE_PROMPT_GENERATOR"
REVIEW_MARKER = "PSE_PROMPT_REVIEWER"
SKILL_INTERVIEW_MARKER = "PSE_SKILL_INTERVIEW"
SKILL_GENERATION_MARKER = "PSE_SKILL_GENERATOR"
SKILL_REVIEW_MARKER = "PSE_SKILL_REVIEWER"
SKILL_OPTIMIZER_MARKER = "PSE_SKILL_OPTIMIZER_ANALYZER"
SUITE_SUGGESTER_MARKER = "PSE_SUITE_SUGGESTER"
SUITE_REVIEWER_MARKER = "PSE_SUITE_REVIEWER"
SUITE_IMPACT_MARKER = "PSE_SUITE_IMPACT"
KNOWLEDGE_ANALYST_MARKER = "PSE_KNOWLEDGE_ANALYST"
KNOWLEDGE_ADVISOR_MARKER = "PSE_KNOWLEDGE_ADVISOR"


def _default_interview_outputs() -> tuple[dict[str, object], ...]:
    return (
        {
            "analysis": t("fake.interview.analysis.001"),
            "updates": [],
            "contradictions": [],
            "questions": [
                {
                    "dimension": "audience",
                    "text": t("fake.interview.question.audience"),
                    "rationale": t("fake.interview.rationale.audience"),
                    "priority": 90,
                }
            ],
            "sufficiency_suggested": False,
        },
        {
            "analysis": t("fake.interview.analysis.002"),
            "updates": [
                {
                    "dimension": "audience",
                    "statement": t("fake.interview.statement.audience"),
                    "status": "inferred",
                    "confidence": 0.35,
                },
                {
                    "dimension": "inputs",
                    "statement": t("fake.interview.statement.inputs"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "outputs",
                    "statement": t("fake.interview.statement.outputs"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "constraints",
                    "statement": t("fake.interview.statement.constraints"),
                    "status": "inferred",
                    "confidence": 0.45,
                },
                {
                    "dimension": "quality",
                    "statement": t("fake.interview.statement.quality"),
                    "status": "inferred",
                    "confidence": 0.5,
                },
            ],
            "contradictions": [],
            "questions": [
                {
                    "dimension": "tone",
                    "text": t("fake.interview.question.tone"),
                    "rationale": t("fake.interview.rationale.tone"),
                    "priority": 50,
                }
            ],
            "sufficiency_suggested": False,
        },
        {
            "analysis": t("fake.interview.analysis.003"),
            "updates": [
                {
                    "dimension": "tone",
                    "statement": t("fake.interview.statement.tone"),
                    "status": "inferred",
                    "confidence": 0.5,
                },
                {
                    "dimension": "examples",
                    "statement": t("fake.interview.statement.examples"),
                    "status": "inferred",
                    "confidence": 0.3,
                },
            ],
            "contradictions": [],
            "questions": [],
            "sufficiency_suggested": True,
        },
    )


def default_interview_script() -> tuple[str, ...]:
    return tuple(json.dumps(output, ensure_ascii=False) for output in _default_interview_outputs())


def _default_skill_interview_outputs() -> tuple[dict[str, object], ...]:
    return (
        {
            "analysis": t("fake.skill_interview.analysis.001"),
            "updates": [],
            "contradictions": [],
            "questions": [
                {
                    "dimension": "responsibilities",
                    "text": t("fake.skill_interview.question.responsibilities"),
                    "rationale": t("fake.skill_interview.rationale.responsibilities"),
                    "priority": 90,
                }
            ],
            "sufficiency_suggested": False,
        },
        {
            "analysis": t("fake.skill_interview.analysis.002"),
            "updates": [
                {
                    "dimension": "responsibilities",
                    "statement": t("fake.skill_interview.statement.responsibilities"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "scope",
                    "statement": t("fake.skill_interview.statement.scope"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "triggers",
                    "statement": t("fake.skill_interview.statement.triggers"),
                    "status": "inferred",
                    "confidence": 0.5,
                },
                {
                    "dimension": "inputs",
                    "statement": t("fake.skill_interview.statement.inputs"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "outputs",
                    "statement": t("fake.skill_interview.statement.outputs"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "tools",
                    "statement": t("fake.skill_interview.statement.tools"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "constraints",
                    "statement": t("fake.skill_interview.statement.constraints"),
                    "status": "inferred",
                    "confidence": 0.5,
                },
                {
                    "dimension": "dependencies",
                    "statement": t("fake.skill_interview.statement.dependencies"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
                {
                    "dimension": "quality",
                    "statement": t("fake.skill_interview.statement.quality"),
                    "status": "inferred",
                    "confidence": 0.5,
                },
                {
                    "dimension": "risks",
                    "statement": t("fake.skill_interview.statement.risks"),
                    "status": "inferred",
                    "confidence": 0.4,
                },
            ],
            "contradictions": [],
            "questions": [],
            "sufficiency_suggested": True,
        },
    )


def default_skill_interview_script() -> tuple[str, ...]:
    return tuple(
        json.dumps(output, ensure_ascii=False) for output in _default_skill_interview_outputs()
    )


def __getattr__(name: str) -> object:
    if name == "DEFAULT_INTERVIEW_SCRIPT":
        return default_interview_script()
    if name == "DEFAULT_SKILL_INTERVIEW_SCRIPT":
        return default_skill_interview_script()
    raise AttributeError(name)


class FakeProvider:
    """Return predictable text without network access.

    With a script, each completion returns the next scripted item. The default
    script is used only when the system prompt carries the interview marker.
    """

    def __init__(
        self,
        config: ProviderConfig,
        *,
        script: Sequence[str] | None = None,
        scripts: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        self._model = config.model or FAKE_MODEL
        self._script = tuple(script) if script is not None else None
        self._scripts = {marker: tuple(values) for marker, values in (scripts or {}).items()}
        self._script_index = 0

    @property
    def provider_id(self) -> str:
        return "fake"

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del timeout_seconds  # The fake provider never blocks.
        last_message = request.messages[-1]
        system_text = request.messages[0].content if request.messages else ""
        content = self._next_content(system_text, last_message.content)
        fingerprint = hashlib.sha256(
            json.dumps(
                request.model_dump(mode="json"),
                sort_keys=True,
                ensure_ascii=True,
            ).encode("utf-8")
        ).hexdigest()[:24]
        prompt_tokens = sum(len(message.content.split()) for message in request.messages)
        completion_tokens = max(1, len(content.split()))
        return ChatResponse(
            content=content,
            provider="fake",
            model=request.model or self._model,
            request_id=f"fake-{fingerprint}",
            finish_reason="stop",
            reasoning_content=t("fake.reasoning_content"),
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                reasoning_tokens=0,
            ),
        )

    def _next_content(self, system_text: str, last_content: str) -> str:
        marker = next(
            (
                item
                for item in (
                    KNOWLEDGE_ANALYST_MARKER,
                    KNOWLEDGE_ADVISOR_MARKER,
                    SUITE_SUGGESTER_MARKER,
                    SUITE_REVIEWER_MARKER,
                    SUITE_IMPACT_MARKER,
                    SKILL_OPTIMIZER_MARKER,
                    SKILL_GENERATION_MARKER,
                    SKILL_REVIEW_MARKER,
                    SKILL_INTERVIEW_MARKER,
                    GENERATION_MARKER,
                    REVIEW_MARKER,
                    INTERVIEW_MARKER,
                )
                if item in system_text
            ),
            "",
        )
        scenario = self._scripts.get(marker)
        if scenario:
            content = scenario[self._script_index % len(scenario)]
            self._script_index += 1
            return content
        if self._script is not None and self._script:
            content = self._script[self._script_index % len(self._script)]
            self._script_index += 1
            return content
        if marker in {SUITE_SUGGESTER_MARKER, SUITE_REVIEWER_MARKER, SUITE_IMPACT_MARKER}:
            self._script_index += 1
            if marker == SUITE_SUGGESTER_MARKER:
                return json.dumps({"dependencies": [], "contracts": [], "interfaces": []})
            if marker == SUITE_REVIEWER_MARKER:
                return json.dumps({"findings": []})
            return json.dumps({"findings": [], "summary": t("fake.suite_impact_summary")})
        if marker == KNOWLEDGE_ANALYST_MARKER:
            self._script_index += 1
            return json.dumps({"findings": []})
        if marker == KNOWLEDGE_ADVISOR_MARKER:
            self._script_index += 1
            return json.dumps({"proposals": []})
        if marker == SKILL_OPTIMIZER_MARKER:
            self._script_index += 1
            return _default_optimizer_analysis(last_content)
        if marker == SKILL_GENERATION_MARKER:
            self._script_index += 1
            return _default_skill_generation(last_content)
        if marker == SKILL_REVIEW_MARKER:
            self._script_index += 1
            return _default_skill_review(last_content)
        if marker == SKILL_INTERVIEW_MARKER:
            script = default_skill_interview_script()
            index = min(self._script_index, len(script) - 1)
            self._script_index += 1
            return script[index]
        if marker == GENERATION_MARKER:
            self._script_index += 1
            return _default_generation(last_content)
        if marker == REVIEW_MARKER:
            self._script_index += 1
            return _default_review(last_content)
        if marker == INTERVIEW_MARKER:
            script = default_interview_script()
            index = min(self._script_index, len(script) - 1)
            self._script_index += 1
            return script[index]
        return f"[fake] {last_content}"

    async def aclose(self) -> None:
        return None


def create_fake_provider(config: ProviderConfig) -> FakeProvider:
    return FakeProvider(config)


def _extract(user_prompt: str, marker: str) -> str:
    pattern = rf"<<<{marker}\n(.*?)\n{marker}>>>"
    match = re.search(pattern, user_prompt, re.DOTALL)
    return match.group(1) if match else ""


def _default_generation(user_prompt: str) -> str:
    raw = _extract(user_prompt, "SPECIFICATION")
    try:
        spec = json.loads(raw) if raw else {"items": []}
    except json.JSONDecodeError:
        spec = {"items": []}
    items = [item for item in spec.get("items", []) if isinstance(item, dict)]
    by_dimension: dict[str, list[dict[str, object]]] = {}
    for item in items:
        if item.get("status") != "confirmed":
            continue
        by_dimension.setdefault(str(item.get("dimension", "general")), []).append(item)
    sections: list[dict[str, object]] = []

    def add(key: str, title: str, dimensions: tuple[str, ...], text: str) -> None:
        selected = [item for dimension in dimensions for item in by_dimension.get(dimension, [])]
        if not selected:
            return
        sections.append(
            {
                "key": key,
                "title": title,
                "content": text + " ".join(str(item.get("statement", "")) for item in selected),
                "item_ids": [str(item["id"]) for item in selected],
            }
        )

    all_ids = [str(item["id"]) for item in items if "id" in item]
    add(
        "role",
        t("prompt.section.role.title"),
        ("objective",),
        t("fake.generation.role_prefix"),
    )
    add(
        "context",
        t("prompt.section.context.title"),
        ("audience",),
        t("fake.generation.context_prefix"),
    )
    add(
        "objective",
        t("prompt.section.objective.title"),
        ("objective",),
        t("fake.generation.objective_prefix"),
    )
    add("inputs", t("prompt.section.inputs.title"), ("inputs",), t("fake.generation.inputs_prefix"))
    add(
        "instructions",
        t("prompt.section.instructions.title"),
        ("objective", "constraints"),
        t("fake.generation.instructions_prefix"),
    )
    add(
        "output_format",
        t("prompt.section.output_format.title"),
        ("outputs",),
        t("fake.generation.output_format_prefix"),
    )
    add(
        "constraints",
        t("prompt.section.constraints.title"),
        ("constraints",),
        t("fake.generation.constraints_prefix"),
    )
    add(
        "quality_criteria",
        t("prompt.section.quality_criteria.title"),
        ("quality",),
        t("fake.generation.quality_prefix"),
    )
    add(
        "examples",
        t("prompt.section.examples.title"),
        ("examples",),
        t("fake.generation.examples_prefix"),
    )
    if not sections:
        sections.append(
            {
                "key": "role",
                "title": t("prompt.section.role.title"),
                "content": t("fake.generation.role_fallback"),
                "item_ids": all_ids[:1],
            }
        )
    return json.dumps(
        {
            "title": t("fake.generation.title"),
            "sections": sections,
            "variables": [],
        },
        ensure_ascii=False,
    )


def _default_review(user_prompt: str) -> str:
    raw = _extract(user_prompt, "PROMPT_SECTIONS")
    try:
        sections = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        sections = []
    target = next(
        (section for section in sections if section.get("key") == "instructions"),
        sections[0] if sections else None,
    )
    if not isinstance(target, dict):
        return json.dumps({"findings": []})
    content = str(target.get("content", "")).strip()
    if not content:
        return json.dumps({"findings": []})
    excerpt = content.splitlines()[0][:300]
    return json.dumps(
        {
            "findings": [
                {
                    "category": "weak_instruction",
                    "severity": "warning",
                    "section": str(target.get("key", "instructions")),
                    "excerpt": excerpt,
                    "justification": t("fake.review.justification"),
                    "proposed_text": excerpt + t("fake.review.proposed_suffix"),
                }
            ]
        },
        ensure_ascii=False,
    )


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return (slug or t("fake.skill.generated_slug"))[:64].strip("-")


def _default_skill_generation(user_prompt: str) -> str:
    raw = _extract(user_prompt, "SPECIFICATION")
    try:
        spec = json.loads(raw) if raw else {"items": []}
    except json.JSONDecodeError:
        spec = {"items": []}
    items = [item for item in spec.get("items", []) if isinstance(item, dict)]
    by_dimension: dict[str, list[dict[str, object]]] = {}
    for item in items:
        if item.get("status") == "confirmed":
            by_dimension.setdefault(str(item.get("dimension", "general")), []).append(item)
    title = _extract(user_prompt, "TITLE").strip() or t("fake.skill.title")
    skill_id = _slug(title)
    labels = (
        ("purpose", ("purpose",), "skill.section.purpose.title"),
        ("responsibilities", ("responsibilities",), "skill.section.responsibilities.title"),
        ("scope", ("scope",), "skill.section.scope.title"),
        ("triggers", ("triggers",), "skill.section.triggers.title"),
        (
            "instructions",
            ("responsibilities", "scope", "triggers"),
            "skill.section.instructions.title",
        ),
        ("inputs", ("inputs",), "skill.section.inputs.title"),
        ("outputs", ("outputs",), "skill.section.outputs.title"),
        ("tools", ("tools",), "skill.section.tools.title"),
        ("constraints", ("constraints",), "skill.section.constraints.title"),
        ("dependencies", ("dependencies",), "skill.section.dependencies.title"),
        ("examples", ("examples",), "skill.section.examples.title"),
        ("quality_criteria", ("quality",), "skill.section.quality_criteria.title"),
        ("risks", ("risks",), "skill.section.risks.title"),
    )
    sections: list[dict[str, object]] = []
    for key, dimensions, title_key in labels:
        selected = [item for dimension in dimensions for item in by_dimension.get(dimension, [])]
        if not selected:
            continue
        label = t(title_key)
        sections.append(
            {
                "key": key,
                "title": label,
                "content": f"{label}: "
                + " ".join(str(item.get("statement", "")) for item in selected),
                "item_ids": [str(item["id"]) for item in selected if "id" in item],
            }
        )
    description = t("fake.skill.description", p1=title)
    return json.dumps(
        {
            "skill_id": skill_id,
            "name": title,
            "description": description,
            "sections": sections,
            "resources": [
                {
                    "path": "references/notes.md",
                    "content": t("fake.skill.resource_content"),
                    "kind": "reference",
                }
            ],
        },
        ensure_ascii=False,
    )


def _default_skill_review(user_prompt: str) -> str:
    raw = _extract(user_prompt, "FILES")
    try:
        files = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        files = []
    target = next(
        (
            file
            for file in files
            if isinstance(file, dict)
            and str(file.get("path")) == "SKILL.md"
            and str(file.get("content", "")).strip()
        ),
        None,
    )
    if not isinstance(target, dict):
        return json.dumps({"findings": []})
    content = str(target.get("content", ""))
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    excerpt = lines[2] if len(lines) > 2 else lines[0]
    excerpt = excerpt[:300]
    return json.dumps(
        {
            "findings": [
                {
                    "category": "weak_instruction",
                    "severity": "warning",
                    "section": "SKILL.md",
                    "excerpt": excerpt,
                    "justification": t("fake.review.justification"),
                    "proposed_text": excerpt + t("fake.skill_review.proposed_suffix"),
                }
            ]
        },
        ensure_ascii=False,
    )


def _default_optimizer_analysis(user_prompt: str) -> str:
    raw = _extract(user_prompt, "UNTRUSTED_SKILL_DATA")
    try:
        files = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        files = []
    skill = next(
        (item for item in files if isinstance(item, dict) and str(item.get("path")) == "SKILL.md"),
        None,
    )
    findings: list[dict[str, object]] = []
    if isinstance(skill, dict):
        content = str(skill.get("content", ""))
        lines = content.splitlines()
        start = 0
        if lines and lines[0].strip() == "---":
            for index in range(1, len(lines)):
                if lines[index].strip() == "---":
                    start = index + 1
                    break
        candidates = [
            line.strip()
            for line in lines[start:]
            if len(line.strip()) >= 30
            and not line.lstrip().startswith(("#", "-", "---"))
            and "no " not in line.casefold()
            and "nunca" not in line.casefold()
            and "never" not in line.casefold()
        ]
        if candidates:
            excerpt = candidates[0]
            findings.append(
                {
                    "category": "weak_instruction",
                    "severity": "warning",
                    "file": "SKILL.md",
                    "section": "",
                    "excerpt": excerpt,
                    "justification": t("fake.review.justification"),
                    "proposed_text": excerpt + t("fake.optimizer.proposed_suffix"),
                    "impact": t("fake.optimizer.impact"),
                    "risk": t("fake.optimizer.risk"),
                }
            )
        ambiguous = t("fake.optimizer.ambiguous_phrase")
        if ambiguous in content.casefold():
            line = next(line.strip() for line in lines if ambiguous in line.casefold())
            findings.append(
                {
                    "category": "ambiguity",
                    "severity": "warning",
                    "file": "SKILL.md",
                    "section": "",
                    "excerpt": line,
                    "justification": t("fake.optimizer.ambiguity_justification", p1=ambiguous),
                    "proposed_text": line.replace(
                        ambiguous, t("fake.optimizer.ambiguous_replacement")
                    ),
                    "impact": t("fake.optimizer.ambiguity_impact"),
                    "risk": t("fake.optimizer.low_risk"),
                }
            )
    return json.dumps({"findings": findings}, ensure_ascii=False)
