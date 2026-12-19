from __future__ import annotations

import ast
from pathlib import Path

import pse

FORBIDDEN_BY_LAYER = {
    "domain": {
        "textual",
        "sqlite3",
        "aiosqlite",
        "httpx",
        "pydantic_settings",
        "pse.application",
        "pse.infrastructure",
        "pse.intelligence",
        "pse.interface",
    },
    "application": {
        "textual",
        "sqlite3",
        "aiosqlite",
        "httpx",
        "pydantic_settings",
        "pse.infrastructure",
        "pse.interface",
        "pse.intelligence",
    },
    "intelligence": {
        "textual",
        "sqlite3",
        "aiosqlite",
        "pse.infrastructure",
        "pse.interface",
    },
}


def _top_level_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    return imports


def test_domain_application_and_intelligence_respect_dependencies() -> None:
    package_root = Path(pse.__file__).parent
    violations: list[str] = []
    for layer, forbidden in FORBIDDEN_BY_LAYER.items():
        layer_root = package_root / layer
        for file in layer_root.rglob("*.py"):
            imported = _top_level_imports(file)
            bad = imported & forbidden
            if bad:
                violations.append(f"{file}: {sorted(bad)}")
    assert violations == []


def test_domain_does_not_import_infrastructure_or_ui() -> None:
    package_root = Path(pse.__file__).parent
    for file in (package_root / "domain").rglob("*.py"):
        imported = _top_level_imports(file)
        assert not any(name.startswith("pse.") and name != "pse.domain" for name in imported)


def test_skill_pipelines_never_execute_generated_or_imported_content() -> None:
    package_root = Path(pse.__file__).parent / "application" / "skill_optimizer"
    dangerous_calls = {"exec", "eval", "compile", "__import__"}
    dangerous_attrs = {"system", "popen", "Popen", "run", "call", "check_output"}
    violations: list[str] = []
    for file in package_root.rglob("*.py"):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                alias.name == "subprocess" for alias in node.names
            ):
                violations.append(f"{file}: subprocess import")
            if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                violations.append(f"{file}: subprocess import")
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in dangerous_calls:
                    violations.append(f"{file}: {node.func.id} call")
                if isinstance(node.func, ast.Attribute) and node.func.attr in dangerous_attrs:
                    violations.append(f"{file}: .{node.func.attr} call")
    assert violations == []

    package_root = Path(pse.__file__).parent / "application" / "skill_architect"
    dangerous_calls = {"exec", "eval", "compile", "__import__"}
    dangerous_attrs = {"system", "popen", "Popen", "run", "call", "check_output"}
    violations: list[str] = []
    for file in package_root.rglob("*.py"):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                alias.name == "subprocess" for alias in node.names
            ):
                violations.append(f"{file}: subprocess import")
            if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                violations.append(f"{file}: subprocess import")
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in dangerous_calls:
                    violations.append(f"{file}: {node.func.id} call")
                if isinstance(node.func, ast.Attribute) and node.func.attr in dangerous_attrs:
                    violations.append(f"{file}: .{node.func.attr} call")
    assert violations == []


def test_knowledge_content_is_never_executed_and_only_context_service_calls_model() -> None:
    package_root = Path(pse.__file__).parent / "application" / "knowledge"
    dangerous_calls = {"exec", "eval", "compile", "__import__"}
    dangerous_attrs = {"system", "popen", "Popen", "run", "call", "check_output"}
    violations: list[str] = []
    for file in package_root.rglob("*.py"):
        source = file.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                alias.name == "subprocess" for alias in node.names
            ):
                violations.append(f"{file}: subprocess import")
            if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                violations.append(f"{file}: subprocess import")
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in dangerous_calls:
                    violations.append(f"{file}: {node.func.id} call")
                if isinstance(node.func, ast.Attribute) and node.func.attr in dangerous_attrs:
                    violations.append(f"{file}: .{node.func.attr} call")
        if file.name != "service_context.py" and "self._call_model(" in source:
            violations.append(f"{file}: provider call outside the context privacy gate")
    assert violations == []


def test_no_dynamic_execution_shells_or_unsafe_deserialisation_in_src() -> None:
    package_root = Path(pse.__file__).parent
    dangerous_names = {"eval", "exec", "compile", "__import__"}
    dangerous_attrs = {"system", "popen", "Popen"}
    forbidden_modules = {"subprocess", "pickle", "marshal", "shelve"}
    violations: list[str] = []
    for file in package_root.rglob("*.py"):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in forbidden_modules:
                        violations.append(f"{file}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in forbidden_modules:
                    violations.append(f"{file}: from {node.module}")
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in dangerous_names:
                    violations.append(f"{file}: {node.func.id}()")
                if isinstance(node.func, ast.Attribute) and node.func.attr in dangerous_attrs:
                    violations.append(f"{file}: .{node.func.attr}()")
    assert violations == []


def test_context_command_has_no_network_provider_or_execution_imports() -> None:
    package_root = Path(pse.__file__).parent
    files = (
        package_root / "application" / "context.py",
        package_root / "application" / "context_package.py",
        package_root / "interface" / "cli_context.py",
    )
    forbidden_prefixes = (
        "httpx",
        "http",
        "socket",
        "ssl",
        "urllib",
        "subprocess",
        "pse.intelligence",
        "pse.infrastructure",
        "pse.bootstrap",
        "pse.interface",
        "textual",
    )
    for file in files:
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden_prefixes), (
                        f"{file}: forbidden import {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden_prefixes), (
                    f"{file}: forbidden import from {node.module}"
                )
