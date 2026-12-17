from __future__ import annotations

import ast
import logging
from pathlib import Path
from string import Formatter

import pytest

from pse.domain import i18n
from pse.domain.i18n import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    clear_catalog_cache,
    get_language,
    language_scope,
    load_catalog,
    normalize_language,
    set_language,
    t,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = PROJECT_ROOT / "src" / "pse"


def _placeholders(template: str) -> set[str]:
    fields: set[str] = set()
    for _literal, field, _spec, _conversion in Formatter().parse(template):
        if field is not None:
            fields.add(field)
    return fields


def test_english_is_the_default_language() -> None:
    assert DEFAULT_LANGUAGE == "en"
    assert SUPPORTED_LANGUAGES == ("en", "es")
    assert get_language() == "en"
    assert t("menu.status.available") == "available"


def test_language_selection_switches_runtime_text() -> None:
    assert set_language(" ES ") == "es"
    assert get_language() == "es"
    assert t("menu.status.available") == "disponible"
    assert t("common.yes") == "sí"
    assert set_language("en") == "en"
    assert t("menu.status.available") == "available"


def test_invalid_language_raises_clear_error_without_changing_state() -> None:
    set_language("en")
    with pytest.raises(ValueError, match="Unsupported language"):
        set_language("fr")
    assert get_language() == "en"

    set_language("es")
    with pytest.raises(ValueError, match="Idioma no admitido"):
        normalize_language("fr")
    assert get_language() == "es"

    with pytest.raises(ValueError):
        normalize_language(None)
    with pytest.raises(ValueError):
        normalize_language("")


def test_language_scope_restores_previous_language() -> None:
    set_language("en")
    with language_scope("es") as active:
        assert active == "es"
        assert get_language() == "es"
        assert t("menu.status.available") == "disponible"
    assert get_language() == "en"
    assert t("menu.status.available") == "available"


def test_catalogs_are_packaged_spanish_is_complete_and_parity_holds() -> None:
    english = load_catalog("en")
    spanish = load_catalog("es")
    assert english and spanish
    assert set(english) == set(spanish)
    assert len(english) > 1000
    for key, value in english.items():
        assert value.strip(), f"empty English value for {key}"
        assert spanish[key].strip(), f"empty Spanish value for {key}"
        assert _placeholders(value) == _placeholders(spanish[key]), key
    # load_catalog returns defensive copies, not the cached dict itself.
    copy = load_catalog("en")
    copy["sentinel"] = "changed"
    assert "sentinel" not in load_catalog("en")


def test_every_catalog_key_is_referenced_and_every_static_call_exists() -> None:
    catalogs = {code: load_catalog(code) for code in SUPPORTED_LANGUAGES}
    keys = set(catalogs["en"])
    literals: set[str] = set()
    calls: list[tuple[Path, int, str, set[str]]] = []
    for path in sorted(SOURCE_ROOT.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                literals.add(node.value)
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "t"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                supplied = {kw.arg for kw in node.keywords if kw.arg is not None}
                calls.append((path, node.lineno, node.args[0].value, supplied))
    orphans = sorted(keys - literals)
    assert orphans == [], f"catalog keys not referenced by source literals: {orphans}"
    for path, line, key, supplied in calls:
        assert key in keys, f"missing catalog key {key} at {path}:{line}"
        expected = _placeholders(catalogs["en"][key])
        assert expected == supplied, f"placeholder mismatch for {key} at {path}:{line}"
        assert expected == _placeholders(catalogs["es"][key])


def test_all_catalog_templates_format_with_their_declared_placeholders() -> None:
    for code in SUPPORTED_LANGUAGES:
        for key, template in load_catalog(code).items():
            fields = _placeholders(template)
            values = {field: 1.0 for field in fields}
            try:
                rendered = template.format(**values)
            except (ValueError, TypeError, KeyError) as exc:  # pragma: no cover - failure aid
                pytest.fail(f"{code} template {key} does not format: {exc}")
            assert isinstance(rendered, str)


def test_missing_spanish_translation_falls_back_to_english_without_logging_params(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "sk-super-secret-visible"
    catalogs = {
        "es": {"es.only": "Solo español"},
        "en": {"only.en": "Hello {p1}", "es.only": "Spanish only"},
    }
    monkeypatch.setattr(
        i18n, "_load_catalog_unchecked", lambda language: catalogs.get(language, {})
    )
    set_language("es")
    with caplog.at_level(logging.WARNING, logger="pse.domain.i18n"):
        assert t("only.en", p1=secret) == f"Hello {secret}"
        assert t("missing.everywhere", p1=secret) == "missing.everywhere"
    assert "only.en" in caplog.text
    assert "missing.everywhere" in caplog.text
    assert secret not in caplog.text


def test_format_errors_return_template_and_never_log_parameter_values(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "sk-parameter-secret"
    catalogs = {
        "en": {
            "needs.second": "Value {p1} {p2}",
            "bad.template": "Broken {p1",
            "escaped": 'Generate {{"status":"ok"}}.',
        },
        "es": {},
    }
    monkeypatch.setattr(
        i18n, "_load_catalog_unchecked", lambda language: catalogs.get(language, {})
    )
    with caplog.at_level(logging.WARNING, logger="pse.domain.i18n"):
        assert t("needs.second", p1=secret) == "Value {p1} {p2}"
        assert t("bad.template", p1=secret) == "Broken {p1"
    assert "needs.second" in caplog.text
    assert "bad.template" in caplog.text
    assert secret not in caplog.text
    assert t("escaped") == 'Generate {"status":"ok"}.'


def test_catalog_loader_handles_missing_corrupt_and_non_object_resources(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class MissingResource:
        def joinpath(self, name: str) -> MissingResource:
            del name
            return self

        def read_text(self, encoding: str = "utf-8") -> str:
            del encoding
            raise FileNotFoundError("missing")

    monkeypatch.setattr(i18n.resources, "files", lambda package: MissingResource())
    clear_catalog_cache()
    try:
        with caplog.at_level(logging.ERROR, logger="pse.domain.i18n"):
            assert i18n.load_catalog("es") == {}
        assert "Could not load message catalog" in caplog.text
    finally:
        clear_catalog_cache()

    class NonObjectResource(MissingResource):
        def read_text(self, encoding: str = "utf-8") -> str:
            del encoding
            return "[]"

    monkeypatch.setattr(i18n.resources, "files", lambda package: NonObjectResource())
    clear_catalog_cache()
    try:
        with caplog.at_level(logging.ERROR, logger="pse.domain.i18n"):
            assert i18n.load_catalog("es") == {}
        assert "not a JSON object" in caplog.text
    finally:
        clear_catalog_cache()

    class NumericValues(MissingResource):
        def read_text(self, encoding: str = "utf-8") -> str:
            del encoding
            return '{"a": 1}'

    monkeypatch.setattr(i18n.resources, "files", lambda package: NumericValues())
    clear_catalog_cache()
    try:
        assert i18n.load_catalog("es") == {"a": "1"}
    finally:
        clear_catalog_cache()


def test_t_handles_a_catalog_with_no_entries_for_language(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        i18n,
        "_load_catalog_unchecked",
        lambda language: {"en": {"hello": "Hello"}}.get(language, {}),
    )
    set_language("es")
    assert t("hello") == "Hello"
