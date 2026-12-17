# Product brief

**English** | [Español](es/PRODUCT_BRIEF.md)


## Vision
PSE is a local TUI application that turns incomplete ideas into well-specified, maintainable instruction artifacts: prompts, skills, and skill suites.

It is not just a prompt generator. It is an environment for engineering and maintaining instructions for AI systems.

## Users and problem
The user may have a vague initial intent, an existing skill, or a complete suite. They need to turn it into explicit specifications, identify gaps and contradictions, generate or improve artifacts, and preserve context across sessions.

## Main modes
1. Prompt Architect: interviews and generates structured prompts.
2. Skill Architect: designs a skill from scratch.
3. Skill Optimizer: analyzes and proposes improvements to an existing skill.
4. Skill Suite Architect: manages a set of related skills, their contracts, and dependencies.
5. Project Knowledge: maintains documentation, decisions, and constraints associated with a project.
6. History & Versions: queries changes, compares versions, and allows reverting changes.

## Interview experience
- Adaptive conversation, not a rigid form.
- The AI asks only when the answer can materially change the result.
- Maintain a living specification and show what is confirmed, inferred, pending, or in conflict.
- The user can pause and resume without losing context.
- The system must distinguish facts provided by the user from model inferences.

## Suites
A suite is a first-class entity. It can contain skills, shared contracts, conventions, dependencies, constraints, and validation policies.
A modification must generate an impact analysis: direct and indirect dependencies, possible incompatibilities, and affected tests.
Approval of a suite modification must consider the whole set, not just the modified file.

## UX principles
- Keyboard navigation and clear menus.
- Rich terminal interface via Textual.
- Visible statuses and long-running operations.
- Explicit confirmations for destructive operations or applying changes.
- Do not lose work on unexpected closure: incremental persistence.
- Reasonable accessibility: visible shortcuts and not relying exclusively on color.

## Out of scope for the first increment
- Complex autonomous agents.
- Automatic mass editing of suites.
- Cloud sync or web service.
- Multi-user collaboration.
- Arbitrary execution of code included in skills.
