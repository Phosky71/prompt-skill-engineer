from __future__ import annotations

from pse.domain.redaction import MASK, mask_secret, redact_text


def test_mask_secret_does_not_reveal_partial_values() -> None:
    assert mask_secret(None) == "(no configurada)"
    assert mask_secret("") == "(no configurada)"
    assert mask_secret("   ") == "(no configurada)"
    assert mask_secret("abcdef") == MASK
    assert "abc" not in mask_secret("abcdef")


def test_exact_secret_is_replaced() -> None:
    rendered = redact_text("failure with abc123 and abc123", ["abc123"])
    assert rendered == f"failure with {MASK} and {MASK}"


def test_common_credential_patterns_are_replaced() -> None:
    text = (
        "Authorization: Bearer sk-abcdefgh12345678 api_key=super-secret-token token:another-token"
    )
    rendered = redact_text(text)
    assert "sk-abcdefgh12345678" not in rendered
    assert "super-secret-token" not in rendered
    assert "another-token" not in rendered
    assert rendered.count(MASK) >= 3


def test_empty_secret_does_not_destroy_text() -> None:
    text = "A normal message with no credentials."
    assert redact_text(text, [""]) == text


def test_benign_text_is_untouched() -> None:
    text = "Skill creation is pending in phase 1."
    assert redact_text(text, ["phase-2-secret"]) == text
