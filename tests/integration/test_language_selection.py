from __future__ import annotations

import asyncio
import json
from argparse import Namespace
from pathlib import Path

import pytest
from textual.binding import Binding
from textual.widgets import ListView, Static

from pse.application.prompt_generation.linter import lint_prompt
from pse.application.skill_optimizer.quality import AnalysisLimits, analyze_skill_files
from pse.domain.errors import ConfigurationError
from pse.domain.i18n import set_language, t
from pse.domain.models import SpecificationState
from pse.domain.prompt import FindingCategory
from pse.infrastructure.provider_profile import (
    ProviderProfile,
    load_provider_profile,
    provider_profile_path,
    save_provider_profile,
)
from pse.infrastructure.settings import Settings, load_settings
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import INTERVIEW_MARKER, FakeProvider
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole
from pse.interface import app as app_module
from pse.interface.cli_language import run_language_command
from pse.interface.localized import LocalizedScreen, localize_bindings
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.settings import SettingsScreen


def _invoke(
    argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> tuple[int, str, str]:
    with pytest.raises(SystemExit) as raised:
        app_module.main(argv)
    captured = capsys.readouterr()
    return int(raised.value.code or 0), captured.out, captured.err


def _write_project(root: Path) -> None:
    root.mkdir()
    (root / "README.md").write_text("# Demo\n", encoding="utf-8")
    (root / "app.py").write_text("print('hola')\n", encoding="utf-8")
    (root / ".env").write_text("PSE_AI_API_KEY=sk-should-not-leak\n", encoding="utf-8")


def test_cli_help_defaults_to_english_and_follows_language_option(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PSE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("PSE_LANGUAGE", raising=False)

    code, out, err = _invoke(["--help"], capsys)
    assert code == 0 and err == ""
    assert "Prompt & Skill Engineer, local terminal application." in out
    assert "Interface language (en or es)." in out
    assert "--language {en,es}" in out
    assert "language" in out

    code, out, _ = _invoke(["--language", "es", "--help"], capsys)
    assert code == 0
    assert "aplicación local de terminal" in out
    assert "Idioma de la interfaz (en o es)." in out

    code, out, _ = _invoke(["context", "--help", "--language", "es"], capsys)
    assert code == 0
    assert "Idioma de la interfaz" in out

    monkeypatch.setenv("PSE_LANGUAGE", "es")
    code, out, _ = _invoke(["--help"], capsys)
    assert code == 0
    assert "aplicación local de terminal" in out


def test_language_command_persists_and_respects_precedence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = tmp_path / "data"
    monkeypatch.setenv("PSE_DATA_DIR", str(data_dir))
    monkeypatch.delenv("PSE_LANGUAGE", raising=False)

    code, out, err = _invoke(["--data-dir", str(data_dir), "language", "show"], capsys)
    assert code == 0 and err == ""
    assert "Language: en" in out

    code, out, _ = _invoke(
        ["--data-dir", str(data_dir), "language", "set", "es"],
        capsys,
    )
    assert code == 0
    assert "Language set: es" in out
    profile_path = provider_profile_path(data_dir)
    raw = profile_path.read_text(encoding="utf-8")
    assert json.loads(raw)["language"] == "es"
    assert "key" not in raw.casefold()
    assert load_provider_profile(data_dir).language == "es"

    code, out, _ = _invoke(["--data-dir", str(data_dir), "language", "show"], capsys)
    assert code == 0
    assert "Idioma: es" in out

    code, out, _ = _invoke(
        ["--data-dir", str(data_dir), "--language", "en", "language", "show"],
        capsys,
    )
    assert code == 0
    assert "Language: en" in out
    assert load_provider_profile(data_dir).language == "es"

    monkeypatch.setenv("PSE_LANGUAGE", "en")
    code, out, _ = _invoke(["--data-dir", str(data_dir), "language", "show"], capsys)
    assert code == 0
    assert "Language: en" in out
    monkeypatch.delenv("PSE_LANGUAGE")

    save_provider_profile(
        data_dir,
        ProviderProfile(
            provider="openai_compatible",
            base_url="https://api.example.test/v1",
            model="model-a",
            approved_hosts=["api.example.test"],
        ),
    )
    code, _, _ = _invoke(["--data-dir", str(data_dir), "language", "set", "es"], capsys)
    assert code == 0
    loaded = load_provider_profile(data_dir)
    assert loaded.language == "es"
    assert loaded.provider == "openai_compatible"
    assert loaded.base_url == "https://api.example.test/v1"
    assert loaded.model == "model-a"
    assert loaded.approved_hosts == ["api.example.test"]


def test_invalid_language_errors_do_not_change_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = tmp_path / "data"
    monkeypatch.setenv("PSE_DATA_DIR", str(data_dir))
    monkeypatch.delenv("PSE_LANGUAGE", raising=False)
    save_provider_profile(data_dir, ProviderProfile(provider="fake", language="es"))

    code, _, err = _invoke(
        ["--data-dir", str(data_dir), "--language", "fr", "language", "show"],
        capsys,
    )
    assert code == 2
    assert "fr" in err and ("Unsupported language" in err or "Idioma no admitido" in err)
    assert load_provider_profile(data_dir).language == "es"

    code, _, err = _invoke(
        ["--data-dir", str(data_dir), "language", "set", "fr"],
        capsys,
    )
    assert code == 2
    assert "fr" in err
    assert load_provider_profile(data_dir).language == "es"

    monkeypatch.setenv("PSE_LANGUAGE", "fr")
    code, _, err = _invoke(["--data-dir", str(data_dir), "language", "show"], capsys)
    assert code == 2
    assert "fr" in err
    assert load_provider_profile(data_dir).language == "es"

    monkeypatch.delenv("PSE_LANGUAGE")
    provider_profile_path(data_dir).write_text('{"language": "fr"}', encoding="utf-8")
    with pytest.raises(ConfigurationError, match="perfil|profile"):
        load_provider_profile(data_dir)
    with pytest.raises(ConfigurationError):
        load_settings(data_dir=data_dir)


def test_context_is_deterministic_bilingual_and_respects_language_sources(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = tmp_path / "data"
    project = tmp_path / "project"
    _write_project(project)
    monkeypatch.setenv("PSE_DATA_DIR", str(data_dir))
    monkeypatch.delenv("PSE_LANGUAGE", raising=False)

    code, first, _ = _invoke(
        ["--data-dir", str(data_dir), "--language", "en", "context", "--no-date", str(project)],
        capsys,
    )
    assert code == 0
    code, second, _ = _invoke(
        ["--data-dir", str(data_dir), "--language", "en", "context", "--no-date", str(project)],
        capsys,
    )
    assert code == 0 and first == second
    assert first.startswith("# Project context\n")
    assert "- **Project:** `project`" in first
    assert "- **Included files:**" in first
    assert "sk-should-not-leak" not in first

    code, spanish, _ = _invoke(
        ["--data-dir", str(data_dir), "context", "--language", "es", "--no-date", str(project)],
        capsys,
    )
    assert code == 0
    assert spanish.startswith("# Contexto del proyecto\n")
    assert "- **Proyecto:** `project`" in spanish
    assert "- **Archivos incluidos:**" in spanish
    assert spanish != first

    monkeypatch.setenv("PSE_LANGUAGE", "es")
    code, env_out, _ = _invoke(
        ["--data-dir", str(data_dir), "context", "--no-date", str(project)],
        capsys,
    )
    assert code == 0 and env_out == spanish
    monkeypatch.delenv("PSE_LANGUAGE")

    save_provider_profile(data_dir, ProviderProfile(provider="fake", language="es"))
    code, persisted, _ = _invoke(
        ["--data-dir", str(data_dir), "context", "--no-date", str(project)],
        capsys,
    )
    assert code == 0 and persisted == spanish

    code, overridden, _ = _invoke(
        ["--data-dir", str(data_dir), "--language", "en", "context", "--no-date", str(project)],
        capsys,
    )
    assert code == 0 and overridden == first

    monkeypatch.setenv("PSE_LANGUAGE", "fr")
    code, _, err = _invoke(
        ["--data-dir", str(data_dir), "context", "--no-date", str(project)],
        capsys,
    )
    assert code == 2
    assert "fr" in err
    monkeypatch.delenv("PSE_LANGUAGE")

    provider_profile_path(data_dir).write_text('{"language": "fr"}', encoding="utf-8")
    code, fallback, _ = _invoke(
        ["--data-dir", str(data_dir), "context", "--no-date", str(project)],
        capsys,
    )
    assert code == 0
    assert fallback == first


def test_settings_language_precedence_and_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data_dir = tmp_path / "data"
    monkeypatch.setenv("PSE_DATA_DIR", str(data_dir))
    monkeypatch.delenv("PSE_LANGUAGE", raising=False)

    default = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake")
    assert default.language == "en"
    assert dict(default.public_summary())["Language"] == "en"

    spanish = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake", language="es")
    set_language("es")
    assert dict(spanish.public_summary())["Idioma"] == "es"
    set_language("en")
    assert dict(spanish.public_summary())["Language"] == "es"

    monkeypatch.setenv("PSE_LANGUAGE", "es")
    from_env = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake")
    assert from_env.language == "es"
    explicit = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake", language="en")
    assert explicit.language == "en"
    monkeypatch.delenv("PSE_LANGUAGE")

    save_provider_profile(data_dir, ProviderProfile(provider="fake", language="es"))
    from_profile = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake")
    assert from_profile.language == "es"

    toml_file = tmp_path / "pse.toml"
    toml_file.write_text('language = "en"\n', encoding="utf-8")
    monkeypatch.setenv("PSE_CONFIG_FILE", str(toml_file))
    from_toml = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake")
    assert from_toml.language == "en"
    monkeypatch.setenv("PSE_LANGUAGE", "es")
    env_beats_toml = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake")
    assert env_beats_toml.language == "es"
    monkeypatch.delenv("PSE_LANGUAGE")
    monkeypatch.delenv("PSE_CONFIG_FILE")

    monkeypatch.setenv("PSE_LANGUAGE", "fr")
    with pytest.raises(ConfigurationError, match="fr"):
        load_settings(data_dir=data_dir)
    with pytest.raises(ValueError):
        ProviderProfile(provider="fake", language="fr")


@pytest.mark.asyncio
async def test_fake_provider_linters_and_settings_follow_language() -> None:
    set_language("en")
    expected_english = t("fake.interview.question.audience")
    provider = FakeProvider(ProviderConfig(name="fake"))
    request = ChatRequest(
        messages=(
            ChatMessage(role=ChatRole.SYSTEM, content=INTERVIEW_MARKER),
            ChatMessage(role=ChatRole.USER, content="Hi"),
        )
    )
    english = json.loads((await provider.complete(request)).content)
    set_language("es")
    expected_spanish = t("fake.interview.question.audience")
    provider_es = FakeProvider(ProviderConfig(name="fake"))
    spanish = json.loads((await provider_es.complete(request)).content)
    assert english["questions"][0]["text"] == expected_english
    assert spanish["questions"][0]["text"] == expected_spanish
    assert english["questions"][0]["text"] != spanish["questions"][0]["text"]

    state = SpecificationState(items=())
    set_language("en")
    english_findings = lint_prompt(
        content="Do not include examples.\nInclude examples.",
        state=state,
        sections=(),
        variables=(),
        required_sections=(),
        max_chars=10_000,
        max_section_chars=1_000,
    )
    english_contradiction = [
        finding for finding in english_findings if finding.category is FindingCategory.CONTRADICTION
    ]
    assert english_contradiction
    assert english_contradiction[0].justification == t("prompt.linter.contradiction")
    set_language("es")
    spanish_findings = lint_prompt(
        content="No incluyas ejemplos.\nIncluye ejemplos.",
        state=state,
        sections=(),
        variables=(),
        required_sections=(),
        max_chars=10_000,
        max_section_chars=1_000,
    )
    spanish_contradiction = [
        finding for finding in spanish_findings if finding.category is FindingCategory.CONTRADICTION
    ]
    assert spanish_contradiction
    assert spanish_contradiction[0].justification == t("prompt.linter.contradiction")
    assert spanish_contradiction[0].justification == "Instrucciones potencialmente contradictorias."

    set_language("en")
    english_quality = analyze_skill_files(
        (),
        limits=AnalysisLimits(),
        skill_id="demo",
        name="Demo",
        description="A valid description",
    )
    assert english_quality[0].justification == t("quality.missing_skill_md")
    set_language("es")
    spanish_quality = analyze_skill_files(
        (),
        limits=AnalysisLimits(),
        skill_id="demo",
        name="Demo",
        description="A valid description",
    )
    assert spanish_quality[0].justification == t("quality.missing_skill_md")
    assert spanish_quality[0].justification == "Falta SKILL.md."


def test_localized_screen_translates_bindings_per_instance() -> None:
    class _SampleScreen(LocalizedScreen[None]):
        BINDINGS = [Binding("a", "accept", "binding.accept")]

    set_language("en")
    english = _SampleScreen()
    assert english._bindings.key_to_bindings["a"][0].description == "Accept"
    set_language("es")
    spanish = _SampleScreen()
    assert spanish._bindings.key_to_bindings["a"][0].description == "Aceptar"
    assert _SampleScreen.BINDINGS[0].description == "binding.accept"
    assert localize_bindings(None) is None


def test_language_command_direct_error_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", ai_provider="fake")
    set_language("en")
    assert run_language_command(settings, Namespace(language_command="show")) == 0
    assert "Language: en" in capsys.readouterr().out
    assert (
        run_language_command(settings, Namespace(language_command="set", language_code="fr")) == 2
    )
    assert "fr" in capsys.readouterr().err
    assert run_language_command(settings, Namespace(language_command="bogus")) == 2
    assert "unrecognized language subcommand" in capsys.readouterr().err.lower()

    def _fail(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise ConfigurationError("boom")

    monkeypatch.setattr("pse.interface.cli_language.save_provider_profile", _fail)
    assert (
        run_language_command(settings, Namespace(language_command="set", language_code="es")) == 1
    )
    assert "Could not save the language" in capsys.readouterr().err


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("code", "available", "hint_word", "settings_row", "back_label"),
    [
        ("en", "available", "Navigate", "Language: en", "Back"),
        ("es", "disponible", "Navegar", "Idioma: es", "Volver"),
    ],
)
async def test_tui_headless_menu_and_settings_in_both_languages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    code: str,
    available: str,
    hint_word: str,
    settings_row: str,
    back_label: str,
) -> None:
    monkeypatch.setenv("PSE_LANGUAGE", code)
    set_language(code)
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / f"data-{code}",
        ai_provider="fake",
        language=code,
    )
    app = app_module.PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        escape_bindings = app._bindings.key_to_bindings["escape"]
        assert escape_bindings[0].description == back_label
        assert isinstance(app.screen, MainMenuScreen)
        menu = app.screen.query_one("#main-menu", ListView)
        labels = [str(item.query_one("Label").renderable) for item in menu.children]
        assert labels[0] == f"Prompt Engineering · {available}"
        hints = app.screen.query_one("#key-hints", Static)
        assert hint_word in str(hints.renderable)
        for _ in range(6):
            await pilot.press("down")
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, SettingsScreen)
        body = app.screen.query_one("#settings-body", Static).renderable.plain
        assert settings_row in body
        await pilot.press("escape")
        await pilot.pause()
        await pilot.press("q")
    assert app.context is not None
    assert app.context.database.is_closed is True
