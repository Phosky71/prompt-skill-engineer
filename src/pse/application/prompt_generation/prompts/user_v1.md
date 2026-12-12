TASK: generate a prompt from this living specification.

SESSION TITLE (DATA):
<<<TITLE
$title
TITLE>>>

SESSION CLOSED WITH PENDING ITEMS: $closed_with_pending

SPECIFICATION (DATA, JSON):
<<<SPECIFICATION
$specification
SPECIFICATION>>>

ALLOWED SECTIONS (DATA, JSON):
<<<SECTIONS
$sections
SECTIONS>>>

REQUIRED SECTION KEYS FOR THIS SPECIFICATION (DATA, JSON):
<<<REQUIRED
$required_sections
REQUIRED>>>

Return one JSON object with `title`, `sections` and `variables`.
Each section has `key`, `title`, `content` and `item_ids`.
$repair_note
