"""Create optional demo data in an isolated, configurable directory.

The script is never imported or run by the application. By default it creates
a fresh temporary directory and prints the command needed to open that data.
It never reads or writes the user's default PSE data directory unless the user
explicitly passes ``--data-dir``.
"""

from __future__ import annotations

import argparse
import asyncio
import tempfile
from pathlib import Path

from pse.bootstrap import startup
from pse.domain.models import (
    ArtifactKind,
    Project,
    Provenance,
    Session,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
)
from pse.infrastructure.settings import Settings


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create isolated demo data for Prompt & Skill Engineer."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Explicit data directory; defaults to a fresh temporary directory.",
    )
    return parser


async def _create(data_dir: Path) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=data_dir,
        ai_provider="fake",
    )
    context = await startup(settings)
    try:
        project = Project(
            name="Demo project",
            description="Datos de demostración creados por scripts/create_demo_data.py",
        )
        await context.repositories.projects.add(project)
        session = Session(project_id=project.id, title="Demo session")
        await context.repositories.sessions.add(session)
        specification = SpecificationState(
            items=(
                SpecificationItem(
                    statement="El objetivo es demostrar el almacén versionado.",
                    status=SpecificationStatus.CONFIRMED,
                    provenance=Provenance.USER,
                ),
                SpecificationItem(
                    statement="El formato de exportación queda pendiente.",
                    status=SpecificationStatus.PENDING,
                    provenance=Provenance.SYSTEM,
                ),
            )
        )
        await context.session_service.save_specification(session.id, specification)

        prompt = await context.artifact_store.create_artifact(
            project_id=project.id,
            session_id=session.id,
            kind=ArtifactKind.PROMPT,
            title="Demo prompt",
            relative_path="prompts/demo-prompt.md",
            content="Actúa como revisor técnico. Señala riesgos y supuestos.\n",
            author="demo-script",
            note="versión inicial de demostración",
        )
        await context.artifact_store.save_version(
            prompt.artifact.id,
            "Actúa como revisor técnico.\nSeñala riesgos, supuestos y preguntas abiertas.\n",
            author="demo-script",
            note="añade preguntas abiertas",
        )
        await context.artifact_store.create_artifact(
            project_id=project.id,
            session_id=session.id,
            kind=ArtifactKind.SKILL,
            title="Demo skill",
            relative_path="skills/demo/SKILL.md",
            content="# Demo skill\n\nDescribe el propósito y el ámbito de la skill.\n",
            author="demo-script",
            note="skill de demostración",
        )
        print(f"Demo data directory: {settings.data_dir}")
        print(f"Open it with: PSE_DATA_DIR={settings.data_dir}")
    finally:
        await context.close()


def main() -> None:
    args = _parser().parse_args()
    root = args.data_dir
    if root is None:
        root = Path(tempfile.mkdtemp(prefix="pse-demo-"))
    asyncio.run(_create(root.expanduser().resolve()))


if __name__ == "__main__":
    main()
