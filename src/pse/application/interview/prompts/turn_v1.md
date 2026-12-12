<!-- version: 1 -->
TURN: $turn_number
LANGUAGE: $language

INITIAL IDEA (DATA):
<<<IDEA
$idea
IDEA>>>

CURRENT SPECIFICATION (DATA, JSON):
<<<SPECIFICATION
$specification
SPECIFICATION>>>

ALLOWED DIMENSIONS (DATA, JSON):
<<<DIMENSIONS
$dimensions
DIMENSIONS>>>

RECENT INTERVIEW HISTORY (DATA; earlier turns may be omitted, but the current
confirmed specification above is always complete):
<<<HISTORY
$history
HISTORY>>>

OPEN QUESTIONS (DATA, JSON):
<<<OPEN_QUESTIONS
$open_questions
OPEN_QUESTIONS>>>

OPEN CONTRADICTIONS (DATA, JSON):
<<<OPEN_CONTRADICTIONS
$open_contradictions
OPEN_CONTRADICTIONS>>>

CURRENT USER MESSAGE (DATA):
<<<USER_MESSAGE
$user_message
USER_MESSAGE>>>

$repair_note

Return one JSON object with `analysis`, `updates`, `contradictions`, `questions` and
`sufficiency_suggested`. The application validates and applies it deterministically.
