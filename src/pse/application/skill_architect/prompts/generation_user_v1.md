<!-- version: 1 -->
TASK: generate a portable skill.

SESSION TITLE (DATA):
<<<TITLE
$title
TITLE>>>

CLOSED WITH PENDING: $closed_with_pending

SPECIFICATION (DATA, JSON):
<<<SPECIFICATION
$specification
SPECIFICATION>>>

ALLOWED SECTIONS (DATA, JSON):
<<<SECTIONS
$sections
SECTIONS>>>

REQUIRED SECTION KEYS (DATA, JSON):
<<<REQUIRED
$required_sections
REQUIRED>>>

Return one JSON object with `skill_id`, `name`, `description`, `sections` and
`resources`.
$repair_note
