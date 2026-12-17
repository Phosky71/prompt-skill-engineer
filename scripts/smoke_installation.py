"""Smoke test for an installed PSE package.

Run this file with a Python environment where PSE is installed, from outside the
repository. It checks the version, packaged resources, prompt templates, the
Textual stylesheet, migrations and a full read/write startup cycle.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import fields
from importlib import resources
from pathlib import Path

from pse import __version__
from pse.application.interview.prompt_loader import load_interview_prompts
from pse.application.knowledge.prompt_loader import load_knowledge_templates
from pse.application.prompt_generation.prompt_loader import load_prompt_templates
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_optimizer.prompt_loader import load_optimizer_templates
from pse.application.suite.prompt_loader import load_suite_templates
from pse.domain.i18n import load_catalog
from pse.infrastructure.database.migrations import LATEST_SCHEMA_VERSION
from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp


def _check_templates() -> int:
    loaders = (
        load_interview_prompts,
        load_prompt_templates,
        load_skill_templates,
        load_optimizer_templates,
        load_suite_templates,
        load_knowledge_templates,
    )
    for loader in loaders:
        templates = loader()
        assert templates.version, f"{loader.__name__} returned no version"
        for item in fields(templates):
            value = getattr(templates, item.name)
            if isinstance(value, str):
                assert value.strip(), f"{loader.__name__}.{item.name} is empty"
    return len(loaders)


def _check_stylesheet() -> int:
    text = resources.files("pse.interface").joinpath("app.tcss").read_text(encoding="utf-8")
    assert text.strip(), "app.tcss is empty"
    assert PSEApp.CSS_PATH == "app.tcss"
    return len(text)


def _check_locales() -> int:
    english = load_catalog("en")
    spanish = load_catalog("es")
    assert english, "English catalog is empty"
    assert set(english) == set(spanish), "English and Spanish catalogs are not in parity"
    return len(english)


async def _run(data_dir: Path) -> tuple[int, int]:
    settings = Settings(_env_file=None, data_dir=data_dir, ai_provider="fake")
    app = PSEApp(settings)
    async with app.run_test(size=(100, 30)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=20)
        await pilot.pause()
        assert app.context is not None, "the application did not start"
        schema = app.context.schema_version
        await pilot.press("q")
    return schema, LATEST_SCHEMA_VERSION


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    arguments = parser.parse_args(argv)
    templates = _check_templates()
    css_chars = _check_stylesheet()
    _check_locales()
    schema, latest = asyncio.run(_run(arguments.data_dir))
    assert schema == latest, f"schema {schema} != {latest}"
    print(
        f"SMOKE OK version={__version__} python={sys.version.split()[0]} "
        f"schema={schema} templates={templates} css_chars={css_chars}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
