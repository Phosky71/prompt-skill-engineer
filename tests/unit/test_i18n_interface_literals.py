"""Static guard against Spanish UI literals outside the locale catalogs.

Scope and documented limits:

* It scans string literals (constant and f-string segments) in
  ``src/pse/interface`` with the AST, ignoring docstrings and catalog keys.
* It catches Spanish accented characters and a curated list of Spanish UI
  words/phrases that previously lived in interface modules.
* It cannot prove that arbitrary runtime-generated text is translated, nor
  does it scan logs, comments, identifiers, CSS, or backend/application
  modules; those are covered by behavioural tests elsewhere.
* A small allowlist keeps protocol identifiers and technical strings that are
  identical in English and Spanish (for example ``Error:`` prefixes, widget
  ids, CSS selectors, and pseudo-words).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTERFACE_ROOT = PROJECT_ROOT / "src" / "pse" / "interface"

_SPANISH_ACCENTS = re.compile(r"[áéíóúüñÁÉÍÓÚÜÑ¿¡]")
_SPANISH_UI_WORDS = re.compile(
    r"\b("
    r"AVISO|OMITIDO|SEGURIDAD|Propuesta|Entrevistador|Directos|Indirectos|"
    r"Idioma|Proveedor|Modelo|Archivo|Nombre|Contenido|Tipo|Estado|"
    r"Configuración|Salir|Volver|Guardar|Crear|Editar|Eliminar|Nuevo|Nueva|"
    r"Disponible|Pendiente|Historial|Impacto|Miembros|Contrato|Contratos|"
    r"Paquete|Envíos|Política|Vigencia|Presupuesto|Revisar|Generar|Enviar|"
    r"Aceptar|Rechazar|Archivar|Validar|Siguiente|Anterior|Cancelar|"
    r"Reparar|Restaurar|Confirmar|Borrar|Añadir|Importar|Exportar|"
    r"de|del|la|las|los|el|en|con|sin|para|por|que|una|un|es|son"
    r")\b"
)
# Literals that are intentionally language-neutral or technical.
_ALLOWLIST = frozenset(
    {
        "Error: ",
        "Error: {}",
        "History & Versions error",
        "Unhandled PSE error",
        "global",
        "original",
        "INFO",
        "OK",
        "ERROR",
        "PSE doctor",
        "Python: {}",
        "Logs: {}",
        "{en,es}",
    }
)
_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")
_SELECTOR_PATTERN = re.compile(r"^[#.][a-zA-Z0-9_-]+$")
_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.:/-]*$")


def _docstring_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(
                node,
                (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
            )
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            ids.add(id(node.body[0].value))
    return ids


def _iter_interface_strings() -> list[tuple[str, int, str]]:
    rows: list[tuple[str, int, str]] = []
    for path in sorted(INTERFACE_ROOT.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        docstrings = _docstring_ids(tree)
        children: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                for value in node.values:
                    if isinstance(value, ast.Constant):
                        children.add(id(value))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in docstrings
                and id(node) not in children
            ):
                rows.append((path.relative_to(PROJECT_ROOT).as_posix(), node.lineno, node.value))
            elif isinstance(node, ast.JoinedStr) and id(node) not in docstrings:
                combined = "".join(
                    value.value
                    if isinstance(value, ast.Constant) and isinstance(value.value, str)
                    else " {} "
                    for value in node.values
                )
                rows.append((path.relative_to(PROJECT_ROOT).as_posix(), node.lineno, combined))
    return rows


def test_interface_literals_outside_catalogs_contain_no_spanish() -> None:
    violations: list[str] = []
    for path, line, value in _iter_interface_strings():
        if not value.strip() or value in _ALLOWLIST:
            continue
        if _KEY_PATTERN.match(value.strip()):
            continue
        if _SELECTOR_PATTERN.match(value.strip()):
            continue
        if "://" in value or value.startswith((".", "\\")):
            continue
        # Single technical identifiers without internal spaces are not prose.
        if " " not in value.strip() and _IDENTIFIER_PATTERN.match(value.strip()):
            # Still flag Spanish accented single words (e.g., a stray label).
            if _SPANISH_ACCENTS.search(value):
                violations.append(f"{path}:{line}: {value!r}")
            continue
        if _SPANISH_ACCENTS.search(value) or _SPANISH_UI_WORDS.search(value):
            violations.append(f"{path}:{line}: {value!r}")
    assert violations == [], "Spanish interface literals outside catalogs:\n" + "\n".join(
        violations
    )
