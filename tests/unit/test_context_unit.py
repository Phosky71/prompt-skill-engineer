from __future__ import annotations

import argparse
import io
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from pse.application import context as context_module
from pse.application.context import (
    DEFAULT_CONTEXT_LIMITS,
    ContextOptions,
    _ContextScanner,
    _fence_for,
    _is_link_like,
    _language_for,
    _parse_gitignore,
    _priority_key,
    _read_bounded,
    _safe_flag,
    _unsafe_segment,
    build_project_context,
    render_context,
    resolve_project_root,
    validate_output_target,
    write_context_output,
)
from pse.application.knowledge.security import redact_knowledge
from pse.domain.errors import (
    ContextError,
    ContextNotDirectoryError,
    ContextOutputExistsError,
    ContextOutputWriteError,
    ContextPathNotFoundError,
    ContextPermissionError,
)
from pse.interface import cli_context


def test_context_defaults_match_import_limits() -> None:
    limits = DEFAULT_CONTEXT_LIMITS
    assert limits.max_files == 100
    assert limits.max_total_bytes == 2_000_000
    assert limits.max_file_bytes == 200_000
    assert limits.max_depth == 6


def test_context_options_normalise_patterns_and_reject_both_modes() -> None:
    options = ContextOptions(
        include=("./src/*.py", ".\\tests\\*.py", ""),
        exclude=("build\\", "  dist/  "),
        tree_only=False,
        no_tree=True,
    )
    assert options.include == ("src/*.py", "tests/*.py")
    assert options.exclude == ("build/", "dist/")
    with pytest.raises(ValueError, match="mutually exclusive"):
        ContextOptions(tree_only=True, no_tree=True)


def test_unsafe_segments_language_and_fences() -> None:
    assert _unsafe_segment("ok.md") is None
    assert "reservado" in (_unsafe_segment("CON.txt") or "")
    assert "control" in (_unsafe_segment("bad\x01.md") or "")
    assert "permitidos" in (_unsafe_segment("bad:name.md") or "")
    assert "punto o espacio" in (_unsafe_segment("trailing.") or "")
    assert "largo" in (_unsafe_segment("a" * 256) or "")
    assert "separadores" in (_unsafe_segment("../escape.txt") or "")
    assert _unsafe_segment("..") == "segmento vacío"
    assert _language_for("README.md") == "markdown"
    assert _language_for("Dockerfile") == "dockerfile"
    assert _language_for("unknown.xyz") == "text"
    assert _fence_for("plain text") == "```"
    assert _fence_for("code ``` here") == "````"
    assert _fence_for("code ```` here") == "`````"


def test_priority_key_orders_context_files() -> None:
    assert _priority_key(("README.md",))[0] == 0
    assert _priority_key(("pyproject.toml",))[0] == 1
    assert _priority_key(("docs", "guide.md"))[0] == 2
    assert _priority_key(("src", "main.py"))[0] == 3
    assert _priority_key(("zzz.bin",))[0] == 4


def test_full_private_key_block_is_redacted() -> None:
    block = "before\n-----BEGIN PRIVATE KEY-----\nMIIEvSECRETBODY\n-----END PRIVATE KEY-----\nafter"
    rendered = redact_knowledge(block)
    assert "MIIEvSECRETBODY" not in rendered
    assert "PRIVATE KEY" not in rendered
    assert rendered.startswith("before\n***\nafter")


def test_gitignore_parser_conservative_subset(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "plain"
    root.mkdir()
    assert _parse_gitignore(root) == ((), "no presente")

    (root / ".gitignore").write_text(
        "# comment\n\nignored.txt\nfolder/\n/docs/*.log\n", encoding="utf-8"
    )
    rules, status = _parse_gitignore(root)
    assert status == "interpretado (3 patrones)"
    assert len(rules) == 3
    assert rules[0].matches("sub/ignored.txt", "ignored.txt", is_directory=False)
    assert rules[1].matches("folder", "folder", is_directory=True)
    assert rules[2].matches("docs/a.log", "a.log", is_directory=False)

    (root / ".gitignore").write_text("/\n", encoding="utf-8")
    assert _parse_gitignore(root) == ((), "interpretado (0 patrones)")
    (root / ".gitignore").write_text("//double\n", encoding="utf-8")
    assert _parse_gitignore(root) == ((), "no interpretado (sintaxis no soportada)")

    (root / ".gitignore").write_text("!keep.txt\n", encoding="utf-8")
    assert _parse_gitignore(root) == ((), "no interpretado (sintaxis no soportada)")
    (root / ".gitignore").write_text("**/nested\n", encoding="utf-8")
    assert _parse_gitignore(root) == ((), "no interpretado (sintaxis no soportada)")
    (root / ".gitignore").write_text("a[bc]\n", encoding="utf-8")
    assert _parse_gitignore(root) == ((), "no interpretado (sintaxis no soportada)")
    (root / ".gitignore").write_text("bad\\escape\n", encoding="utf-8")
    assert _parse_gitignore(root) == ((), "no interpretado (sintaxis no soportada)")

    (root / ".gitignore").write_bytes(b"bad\xff\n")
    assert _parse_gitignore(root) == ((), "no interpretado (codificación no UTF-8)")
    (root / ".gitignore").write_bytes(b"x" * (64 * 1024 + 1))
    assert _parse_gitignore(root) == ((), "no interpretado (demasiado grande)")

    (root / ".gitignore").unlink()
    (root / ".gitignore").mkdir()
    assert _parse_gitignore(root) == ((), "no interpretado (no es un archivo regular)")
    (root / ".gitignore").rmdir()

    monkeypatch.setattr(context_module, "_is_link_like", lambda path, entry=None: True)
    assert _parse_gitignore(root) == ((), "no interpretado (symlink)")
    monkeypatch.undo()

    (root / ".gitignore").write_text("x\n", encoding="utf-8")

    def deny_read(path: Path, limit: int) -> bytes:
        del path, limit
        raise PermissionError("denied")

    monkeypatch.setattr(context_module, "_read_bounded", deny_read)
    assert _parse_gitignore(root) == ((), "no interpretado (permisos insuficientes)")

    def fail_read(path: Path, limit: int) -> bytes:
        del path, limit
        raise OSError("broken")

    monkeypatch.setattr(context_module, "_read_bounded", fail_read)
    assert _parse_gitignore(root) == ((), "no interpretado (no se pudo leer)")


def test_link_like_detects_symlink_and_windows_reparse_attribute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "data.txt"
    file_path.write_text("data", encoding="utf-8")
    assert _is_link_like(file_path) is False
    assert _is_link_like(tmp_path / "missing", SimpleNamespace(is_symlink=lambda: True))
    assert _safe_flag(lambda: (_ for _ in ()).throw(OSError("boom"))) is False
    assert _read_bounded(file_path, 0) == b""
    with monkeypatch.context() as patch:
        patch.setattr(Path, "is_symlink", lambda self: self == file_path)
        assert _is_link_like(file_path) is True

    original_stat = Path.stat

    def fake_stat(self: Path, *, follow_symlinks: bool = True) -> object:
        if self == file_path:
            real = original_stat(self, follow_symlinks=follow_symlinks)
            return SimpleNamespace(st_mode=real.st_mode, st_file_attributes=0x400)
        return original_stat(self, follow_symlinks=follow_symlinks)

    monkeypatch.setattr(Path, "stat", fake_stat)
    monkeypatch.setattr(
        context_module,
        "stat",
        SimpleNamespace(FILE_ATTRIBUTE_REPARSE_POINT=0x400, S_ISREG=stat.S_ISREG),
    )
    assert _is_link_like(file_path) is True


def test_stdout_utf8_reconfigures_and_writes() -> None:
    class FakeStream:
        def __init__(self) -> None:
            self.encoding = "cp1252"
            self.text = ""
            self.flushed = False

        def reconfigure(self, *, encoding: str, errors: str) -> None:
            self.encoding = encoding
            assert errors == "replace"

        def write(self, text: str) -> int:
            self.text += text
            return len(text)

        def flush(self) -> None:
            self.flushed = True

    stream = FakeStream()
    original = cli_context.sys.stdout
    cli_context.sys.stdout = stream  # type: ignore[assignment]
    try:
        cli_context.write_stdout_utf8("árbol ñ\n")
    finally:
        cli_context.sys.stdout = original
    assert stream.encoding == "utf-8"
    assert stream.text == "árbol ñ\n"
    assert stream.flushed is True


def test_stdout_utf8_falls_back_to_utf8_buffer_and_ascii() -> None:
    class BufferStream:
        def __init__(self) -> None:
            self.buffer = io.BytesIO()

        def reconfigure(self, *, encoding: str, errors: str) -> None:
            del encoding, errors
            raise ValueError("cannot reconfigure")

        def write(self, text: str) -> int:
            raise UnicodeEncodeError("ascii", text, 0, 1, "not encodable")

        def flush(self) -> None:
            return None

    buffered = BufferStream()
    original = cli_context.sys.stdout
    cli_context.sys.stdout = buffered  # type: ignore[assignment]
    try:
        cli_context.write_stdout_utf8("árbol\n")
    finally:
        cli_context.sys.stdout = original
    assert buffered.buffer.getvalue().decode("utf-8") == "árbol\n"

    class AsciiStream:
        def __init__(self) -> None:
            self.text = ""

        def write(self, text: str) -> int:
            if not text.isascii():
                raise UnicodeEncodeError("ascii", text, 0, 1, "not encodable")
            self.text += text
            return len(text)

        def flush(self) -> None:
            return None

    ascii_stream = AsciiStream()
    cli_context.sys.stdout = ascii_stream  # type: ignore[assignment]
    try:
        cli_context.write_stdout_utf8("árbol\n")
    finally:
        cli_context.sys.stdout = original
    assert ascii_stream.text == "\\xe1rbol\n"


def test_scanner_reports_scan_truncation(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "a.txt").write_text("a", encoding="utf-8")
    (project / "b.txt").write_text("b", encoding="utf-8")
    scanner = _ContextScanner(project, ContextOptions(include_date=False), None)
    scanner._scan_limit = 1
    result = scanner.scan()
    assert result.scan_truncated is True
    assert any(
        item.relative_path == "(resto del proyecto)" and "exploración" in item.reason
        for item in result.omitted
    )
    assert len(result.files) == 1
    assert "**Exploración:** truncada" in render_context(result)

    nested = tmp_path / "nested"
    (nested / "a").mkdir(parents=True)
    (nested / "a" / "x.txt").write_text("x", encoding="utf-8")
    (nested / "a" / "y.txt").write_text("y", encoding="utf-8")
    (nested / "b.txt").write_text("b", encoding="utf-8")
    nested_scanner = _ContextScanner(nested, ContextOptions(include_date=False), None)
    nested_scanner._scan_limit = 2
    nested_result = nested_scanner.scan()
    assert nested_result.scan_truncated is True
    nested_scanner._scan_stopped = True
    nested_scanner._walk(nested, (), 0)


def test_resolve_project_root_error_classification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    with pytest.raises(ContextPathNotFoundError):
        resolve_project_root(123)  # type: ignore[arg-type]

    for exception, expected in (
        (NotADirectoryError("nope"), ContextNotDirectoryError),
        (PermissionError("denied"), ContextPermissionError),
        (OSError("broken"), ContextError),
    ):

        def fake_stat(path: object, _exc: Exception = exception) -> object:
            del path
            raise _exc

        with monkeypatch.context() as patch:
            patch.setattr(context_module.os, "stat", fake_stat)
            with pytest.raises(expected):
                resolve_project_root(project)

    for exception, expected in (
        (FileNotFoundError("gone"), ContextPathNotFoundError),
        (PermissionError("denied"), ContextPermissionError),
        (OSError("broken"), ContextError),
    ):

        def fake_resolve(self: Path, *, strict: bool = False, _exc: Exception = exception) -> Path:
            del self, strict
            raise _exc

        with monkeypatch.context() as patch:
            patch.setattr(Path, "resolve", fake_resolve)
            with pytest.raises(expected):
                resolve_project_root(project)

    file_path = tmp_path / "file.txt"
    file_path.write_text("x", encoding="utf-8")
    original_stat = os_stat = context_module.os.stat

    def stat_directory(path: object, *args: object, **kwargs: object) -> object:
        return os_stat(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(context_module.os, "stat", stat_directory)
        patch.setattr(Path, "resolve", lambda self, strict=False: file_path)
        with pytest.raises(ContextNotDirectoryError):
            resolve_project_root(project)
    assert original_stat is not None


def test_scanner_handles_unsafe_long_and_nonregular_entries(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    scanner = _ContextScanner(project, ContextOptions(include_date=False), None)

    class FakeEntry:
        def __init__(self, name: str, *, is_dir: bool = False, is_file: bool = True) -> None:
            self.name = name
            self._is_dir = is_dir
            self._is_file = is_file

        def is_symlink(self) -> bool:
            return False

        def is_dir(self, *, follow_symlinks: bool = True) -> bool:
            del follow_symlinks
            if self.name == "boom":
                raise OSError("cannot inspect")
            return self._is_dir

        def is_file(self, *, follow_symlinks: bool = True) -> bool:
            del follow_symlinks
            return self._is_file

    scanner._inspect_entry(FakeEntry("CON"), ())  # type: ignore[arg-type]
    scanner._inspect_entry(FakeEntry("x"), tuple(["a" * 200] * 6))  # type: ignore[arg-type]
    scanner._inspect_entry(FakeEntry("boom"), ())  # type: ignore[arg-type]
    scanner._inspect_entry(FakeEntry("special", is_file=False), ())  # type: ignore[arg-type]
    reasons = {item.relative_path: item.reason for item in scanner._omitted}
    assert "reservado" in reasons["CON"]
    assert any(
        key.endswith("/x") and reason == "ruta demasiado larga" for key, reason in reasons.items()
    )
    assert reasons["boom"] == "no se pudo inspeccionar"
    assert reasons["special"] == "no es un archivo regular"


def test_scanner_directory_resolution_and_loop_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    for name in ("broken", "escape", "loop", "ok"):
        (project / name).mkdir()
        (project / name / "file.txt").write_text(name, encoding="utf-8")
    original_resolve = context_module.resolve_inside_root

    def fake_resolve(root: Path, candidate: Path) -> Path | None:
        if candidate.name == "broken":
            raise OSError("broken")
        if candidate.name == "escape":
            return None
        if candidate.name == "loop":
            return root.resolve()
        return original_resolve(root, candidate)

    original_scandir = context_module.os.scandir

    def fake_scandir(path: object) -> object:
        if Path(str(path)).name == "ok":
            raise OSError("cannot list")
        return original_scandir(path)  # type: ignore[arg-type]

    with monkeypatch.context() as patch:
        patch.setattr(context_module, "resolve_inside_root", fake_resolve)
        patch.setattr(context_module.os, "scandir", fake_scandir)
        result = build_project_context(project, options=ContextOptions(include_date=False))
    reasons = {item.relative_path: item.reason for item in result.omitted}
    assert reasons["broken"] == "no se pudo resolver el directorio"
    assert reasons["escape"] == "ruta fuera de la raíz"
    assert reasons["loop"] == "bucle detectado"
    assert reasons["ok"] == "no se pudo leer el directorio"
    assert not result.files

    def fail_root_scandir(path: object) -> object:
        del path
        raise OSError("root broken")

    with monkeypatch.context() as patch:
        patch.setattr(context_module.os, "scandir", fail_root_scandir)
        with pytest.raises(ContextPermissionError):
            build_project_context(project)


def test_scanner_file_error_and_candidate_error_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "badstat.txt").write_text("x", encoding="utf-8")
    (project / "notregular.txt").write_text("x", encoding="utf-8")
    (project / "ok.txt").write_text("ok", encoding="utf-8")
    original_stat = Path.stat

    def fake_stat(self: Path, *, follow_symlinks: bool = True) -> object:
        if self.name == "badstat.txt":
            raise OSError("cannot stat")
        if self.name == "notregular.txt":
            return SimpleNamespace(st_mode=0, st_size=0, st_file_attributes=0)
        return original_stat(self, follow_symlinks=follow_symlinks)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", fake_stat)
        result = build_project_context(project, options=ContextOptions(include_date=False))
    reasons = {item.relative_path: item.reason for item in result.omitted}
    assert reasons["badstat.txt"] == "no se pudo leer"
    assert reasons["notregular.txt"] == "no es un archivo regular"
    assert [item.relative_path for item in result.files] == ["ok.txt"]
    assert reasons["notregular.txt"] == "no es un archivo regular"

    big = tmp_path / "big_project"
    big.mkdir()
    (big / "data.txt").write_text("a" * 9_000, encoding="utf-8")

    def deny_read(path: Path, limit: int) -> bytes:
        del path, limit
        raise PermissionError("denied")

    with monkeypatch.context() as patch:
        patch.setattr(context_module, "_read_bounded", deny_read)
        denied = build_project_context(big, options=ContextOptions(include_date=False))
    assert denied.omitted[0].reason == "permisos insuficientes"

    def broken_read(path: Path, limit: int) -> bytes:
        del path, limit
        raise OSError("broken")

    with monkeypatch.context() as patch:
        patch.setattr(context_module, "_read_bounded", broken_read)
        broken = build_project_context(big, options=ContextOptions(include_date=False))
    assert broken.omitted[0].reason == "no se pudo leer"

    def broken_resolve(root: Path, candidate: Path) -> Path | None:
        del root, candidate
        raise OSError("broken")

    with monkeypatch.context() as patch:
        patch.setattr(context_module, "resolve_inside_root", broken_resolve)
        unresolved = build_project_context(project, options=ContextOptions(include_date=False))
    assert any(item.reason == "no se pudo resolver" for item in unresolved.omitted)

    def escaped_resolve(root: Path, candidate: Path) -> Path | None:
        del root, candidate
        return None

    with monkeypatch.context() as patch:
        patch.setattr(context_module, "resolve_inside_root", escaped_resolve)
        escaped = build_project_context(project, options=ContextOptions(include_date=False))
    assert any(item.reason == "ruta fuera de la raíz" for item in escaped.omitted)

    def broken_open(self: Path, mode: str = "r", *args: object, **kwargs: object) -> object:
        if self.name == "ok.txt":
            raise OSError("cannot open")
        return original_path_open(self, mode, *args, **kwargs)

    original_path_open = Path.open
    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", broken_open)
        unreadable = build_project_context(project, options=ContextOptions(include_date=False))
    assert any(
        item.relative_path == "ok.txt" and item.reason == "no se pudo leer"
        for item in unreadable.omitted
    )


def test_output_target_validation_and_write_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    existing = tmp_path / "existing.md"
    existing.write_text("old", encoding="utf-8")
    with pytest.raises(ContextOutputExistsError):
        validate_output_target(existing, force=False)
    validate_output_target(existing, force=True)

    directory = tmp_path / "folder"
    directory.mkdir()
    with pytest.raises(ContextOutputWriteError):
        validate_output_target(directory, force=True)

    original_is_symlink = Path.is_symlink

    def fake_is_symlink(self: Path) -> bool:
        if self == existing:
            return True
        return original_is_symlink(self)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "is_symlink", fake_is_symlink)
        with pytest.raises(ContextOutputWriteError):
            validate_output_target(existing, force=True)

    def fail_exists(self: Path) -> bool:
        del self
        raise OSError("cannot inspect")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "exists", fail_exists)
        with pytest.raises(ContextOutputWriteError):
            validate_output_target(tmp_path / "new.md", force=False)

    output = tmp_path / "race.md"

    def race_open(self: Path, mode: str = "r", *args: object, **kwargs: object) -> object:
        del self, mode, args, kwargs
        raise FileExistsError("appeared")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", race_open)
        with pytest.raises(ContextOutputExistsError):
            write_context_output(output, "content", force=False)


def test_cli_context_handles_option_and_io_errors(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = argparse.Namespace(
        path=Path("."),
        output=None,
        force=False,
        max_files=1,
        max_bytes=1,
        max_file_bytes=1,
        max_depth=1,
        include=None,
        exclude=None,
        tree_only=True,
        no_tree=True,
        no_date=True,
    )
    assert cli_context.run_context_command(arguments) == 2
    assert "opciones no válidas" in capsys.readouterr().err

    arguments.tree_only = False
    arguments.no_tree = False

    def fail_build(path: object, *, options: object = None, now: object = None) -> object:
        del path, options, now
        raise OSError("io broken")

    with monkeypatch.context() as patch:
        patch.setattr(cli_context, "build_project_context", fail_build)
        assert cli_context.run_context_command(arguments) == 7
    assert "Error de E/S" in capsys.readouterr().err
