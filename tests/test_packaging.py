from __future__ import annotations

import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest
from hatchling.build import build_sdist, build_wheel

import pse

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _build_from_project_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(PROJECT_ROOT)


def _expected_resources() -> set[str]:
    package = Path(pse.__file__).parent
    resources = {
        path.relative_to(package).as_posix()
        for path in package.rglob("*")
        if path.is_file() and path.suffix in {".md", ".tcss", ".json", ".sql"}
    }
    assert resources, "the package must contain runtime resources"
    return resources


def _forbidden(name: str) -> bool:
    lowered = name.lower()
    return any(
        marker in lowered
        for marker in ("__pycache__", ".pyc", ".sqlite", ".db", ".coverage", ".log")
    )


def test_wheel_contains_every_runtime_resource(tmp_path: Path) -> None:
    wheel_name = build_wheel(str(tmp_path))
    wheel = tmp_path / wheel_name
    assert wheel.is_file()
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        metadata_name = next(name for name in names if name.endswith(".dist-info/METADATA"))
        metadata = archive.read(metadata_name).decode("utf-8")
        entry_points = archive.read(
            next(name for name in names if name.endswith(".dist-info/entry_points.txt"))
        ).decode("utf-8")
    packaged = {
        name.removeprefix("pse/")
        for name in names
        if name.startswith("pse/") and not name.endswith("/")
    }
    missing = _expected_resources() - packaged
    assert missing == set(), f"resources missing from the wheel: {sorted(missing)}"
    assert "pse/py.typed" in names
    assert "pse/locales/en.json" in names
    assert "pse/locales/es.json" in names
    assert not [name for name in names if _forbidden(name)]
    assert f"Version: {pse.__version__}" in metadata
    assert "Requires-Python: >=3.11" in metadata
    assert "pse = pse.interface.app:main" in entry_points
    assert any(name.endswith(".dist-info/licenses/LICENSE") for name in names), (
        "LICENSE must be shipped inside wheel metadata"
    )
    assert "License-Expression: MIT" in metadata
    assert "License-File: LICENSE" in metadata
    assert "Classifier: License ::" not in metadata


def test_sdist_contains_sources_and_no_build_junk(tmp_path: Path) -> None:
    sdist_name = build_sdist(str(tmp_path))
    archive_path = tmp_path / sdist_name
    assert archive_path.is_file()
    with tarfile.open(archive_path) as archive:
        names = archive.getnames()
    root = sdist_name.removesuffix(".tar.gz")
    relative = {name.removeprefix(f"{root}/") for name in names}
    for resource in _expected_resources():
        assert f"src/pse/{resource}" in relative
    assert "pyproject.toml" in relative
    assert "README.md" in relative
    assert "README.es.md" in relative
    assert "LICENSE" in relative
    assert ".gitea/workflows/ci.yml" in relative
    assert "docs/CLI.md" in relative
    assert "docs/USAGE_GUIDE.md" in relative
    assert "docs/PROVIDERS.md" in relative
    assert "docs/RELEASE_NOTES_0.11.0.md" in relative
    assert "docs/es/USAGE_GUIDE.md" in relative
    assert "docs/es/CLI.md" in relative
    assert "MIT License" in (PROJECT_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert not [name for name in names if _forbidden(name)]
    assert "dist/" not in relative


def test_version_has_a_single_source() -> None:
    pyproject = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = pyproject["project"]
    assert project["dynamic"] == ["version"]
    assert "version" not in project
    assert pyproject["tool"]["hatch"]["version"]["path"] == "src/pse/__init__.py"
    assert pse.__version__ == "0.11.0"


def test_package_metadata_matches_runtime_version() -> None:
    from importlib.metadata import version

    assert version("prompt-skill-engineer") == pse.__version__
