from __future__ import annotations

import os
from pathlib import Path

import pytest

from pse.application import context as context_module
from pse.interface import app as app_module


def _write(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="\n")


def _run(args: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    with pytest.raises(SystemExit) as raised:
        app_module.main(args)
    captured = capsys.readouterr()
    assert isinstance(raised.value.code, int)
    return raised.value.code, captured.out, captured.err


def test_context_empty_project_defaults(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = tmp_path / "project"
    project.mkdir()
    code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "- **Proyecto:** `project`" in out
    assert "- **Fecha:**" not in out
    assert "- **Archivos incluidos:** 0" in out
    assert "- **Archivos omitidos:** 0" in out
    assert "- **Directorios omitidos:** 0" in out
    assert "- **Archivos truncados:** 0" in out
    assert "- **Archivos con secretos enmascarados:** 0" in out
    assert "- **Límites:** max-files=100, max-bytes=2000000" in out
    assert "- **.gitignore:** no presente" in out
    assert "```text\nproject/\n```" in out
    assert "## Archivos omitidos\n\n(ninguno)" in out
    assert "## Secretos enmascarados\n\n(ninguno)" in out
    assert "## Contenidos\n\n(ninguno)" in out
    assert out.endswith("\n")
    assert not out.endswith("\n\n")

    code, out, err = _run(["context", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "- **Fecha:** `" in out
    assert "Z`" in out


def test_context_small_project_exact_deterministic_output(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "README.md", "# Hola\n")
    _write(project / "notes.txt", "nota\n")
    _write(project / "src" / "main.py", 'print("ok")\n')
    options = context_module.ContextOptions(include_date=False)
    result = context_module.build_project_context(project, options=options)
    output = context_module.render_context(result)
    expected = "\n".join(
        [
            "# Contexto del proyecto",
            "",
            "- **Proyecto:** `project`",
            "- **Archivos incluidos:** 3",
            "- **Archivos omitidos:** 0",
            "- **Directorios omitidos:** 0",
            "- **Archivos truncados:** 0",
            "- **Archivos con secretos enmascarados:** 0",
            "- **Límites:** max-files=100, max-bytes=2000000, max-file-bytes=200000, max-depth=6",
            "- **Incluir:** (ninguno)",
            "- **Excluir:** (ninguno)",
            "- **.gitignore:** no presente",
            "- **Árbol:** incluido",
            "- **Contenidos:** incluidos",
            "",
            "## Árbol de directorios",
            "",
            "```text",
            "project/",
            "├── src/",
            "│   └── main.py",
            "├── notes.txt",
            "└── README.md",
            "```",
            "",
            "## Archivos omitidos",
            "",
            "(ninguno)",
            "",
            "## Secretos enmascarados",
            "",
            "(ninguno)",
            "",
            "## Contenidos",
            "",
            "### `README.md`",
            "",
            "```markdown",
            "# Hola",
            "```",
            "",
            "### `src/main.py`",
            "",
            "```python",
            'print("ok")',
            "```",
            "",
            "### `notes.txt`",
            "",
            "```text",
            "nota",
            "```",
            "",
        ]
    )
    assert output == expected


def test_context_idempotent_without_date(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "README.md", "# Demo\n")
    _write(project / "src" / "app.py", "value = 1\n")
    first = _run(["context", "--no-date", "project"], capsys)
    second = _run(["context", "--no-date", "project"], capsys)
    assert first[0] == second[0] == 0
    assert first[1] == second[1]


def test_context_max_files_prioritises_context_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "zzz.txt", "zzz\n")
    _write(project / "README.md", "# Readme\n")
    _write(project / "docs" / "guide.md", "guide\n")
    _write(project / "main.py", "print('main')\n")
    code, out, err = _run(["context", "--no-date", "--max-files", "2", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "- **Archivos incluidos:** 2" in out
    assert "- **Archivos omitidos:** 2" in out
    assert "### `README.md`" in out
    assert "### `docs/guide.md`" in out
    assert "### `main.py`" not in out
    assert "### `zzz.txt`" not in out
    assert out.index("### `README.md`") < out.index("### `docs/guide.md`")
    assert "`main.py` — límite alcanzado (máximo de archivos: 2)" in out
    assert "`zzz.txt` — límite alcanzado (máximo de archivos: 2)" in out


def test_context_byte_budget_truncates_and_marks_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "README.md", "1234567890")
    _write(project / "a.txt", "abcdefghij")
    _write(project / "z.txt", "zzzz")
    code, out, err = _run(["context", "--no-date", "--max-bytes", "15", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "- **Archivos incluidos:** 2" in out
    assert "- **Archivos omitidos:** 1" in out
    assert "- **Archivos truncados:** 1" in out
    assert "### `a.txt` (truncado: 5 de 10 bytes)" in out
    assert "abcde" in out
    assert "fghij" not in out
    assert "`z.txt` — límite alcanzado (presupuesto de bytes: 15)" in out
    assert "### `z.txt`" not in out


def test_context_max_file_bytes_and_depth_limits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "root.txt", "root\n")
    _write(project / "a" / "inside.txt", "inside\n")
    _write(project / "a" / "b" / "deep.txt", "deep\n")
    _write(project / "big.txt", "1234567890123456")
    code, out, err = _run(
        [
            "context",
            "--no-date",
            "--max-depth",
            "1",
            "--max-file-bytes",
            "15",
            "project",
        ],
        capsys,
    )
    assert code == 0
    assert err == ""
    assert "### `root.txt`" in out
    assert "### `a/inside.txt`" in out
    assert "deep.txt" not in out
    assert "`a/b/` — límite alcanzado (profundidad máxima: 1)" in out
    assert "`big.txt` — demasiado grande (16 bytes; máximo 15 bytes)" in out
    assert "### `big.txt`" not in out


def test_context_default_exclusions_and_simple_gitignore(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "keep.txt", "VISIBLE_KEEP\n")
    _write(project / ".gitignore", "ignored.txt\nskipdir/\n*.skip\n")
    _write(project / "ignored.txt", "GITIGNORE_IGNORED\n")
    _write(project / "skipdir" / "a.txt", "GITIGNORE_SKIPDIR\n")
    _write(project / "file.skip", "GITIGNORE_SKIPFILE\n")
    _write(project / ".git" / "config", "GIT_MARKER\n")
    _write(project / "node_modules" / "pkg" / "index.js", "NODE_MARKER\n")
    _write(project / ".venv" / "lib" / "x.py", "VENV_MARKER\n")
    _write(project / ".venv311" / "x.py", "VENV311_MARKER\n")
    _write(project / "__pycache__" / "x.pyc", b"PYCACHE_MARKER\x00")
    _write(project / "dist" / "app.js", "DIST_MARKER\n")
    _write(project / "build" / "app.js", "BUILD_MARKER\n")
    _write(project / ".pytest_cache" / "cache", "CACHE_MARKER\n")
    _write(project / "server.log", "LOG_MARKER\n")
    _write(project / "Thumbs.db", "THUMBS_MARKER\n")
    _write(project / "pkg.egg-info" / "PKG-INFO", "EGG_MARKER\n")
    code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "VISIBLE_KEEP" in out
    for marker in (
        "GITIGNORE_IGNORED",
        "GITIGNORE_SKIPDIR",
        "GITIGNORE_SKIPFILE",
        "GIT_MARKER",
        "NODE_MARKER",
        "VENV_MARKER",
        "VENV311_MARKER",
        "PYCACHE_MARKER",
        "DIST_MARKER",
        "BUILD_MARKER",
        "CACHE_MARKER",
        "LOG_MARKER",
        "THUMBS_MARKER",
        "EGG_MARKER",
    ):
        assert marker not in out
    assert "`ignored.txt` — excluido (.gitignore)" in out
    assert "`skipdir/` — excluido (.gitignore)" in out
    assert "`file.skip` — excluido (.gitignore)" in out
    assert "`.git/` — excluido (patrón por defecto)" in out
    assert "`node_modules/` — excluido (patrón por defecto)" in out
    assert "`.venv311/` — excluido (patrón por defecto)" in out
    assert "`server.log` — excluido (patrón por defecto)" in out
    assert ".gitignore:** interpretado (3 patrones)" in out


def test_context_unsupported_gitignore_is_not_faked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / ".gitignore", "!keep.txt\n")
    _write(project / "keep.txt", "KEEP_ME\n")
    code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    assert ".gitignore:** no interpretado (sintaxis no soportada)" in out
    assert "KEEP_ME" in out


def test_context_custom_include_and_exclude_patterns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "README.md", "README_MARKER\n")
    _write(project / "src" / "main.py", "MAIN_MARKER\n")
    _write(project / "src" / "util.py", "UTIL_MARKER\n")
    _write(project / "src" / "data.json", "DATA_MARKER\n")
    _write(project / "tests" / "test_main.py", "TEST_MARKER\n")
    _write(project / "docs" / "info.md", "DOCS_MARKER\n")
    code, out, err = _run(
        [
            "context",
            "--no-date",
            "--include",
            "*.py",
            "--exclude",
            "tests/*",
            "--exclude",
            "util.py",
            "--exclude",
            "docs",
            "project",
        ],
        capsys,
    )
    assert code == 0
    assert err == ""
    assert "MAIN_MARKER" in out
    assert "UTIL_MARKER" not in out
    assert "DATA_MARKER" not in out
    assert "README_MARKER" not in out
    assert "TEST_MARKER" not in out
    assert "`README.md` — excluido (no coincide con --include)" in out
    assert "`src/data.json` — excluido (no coincide con --include)" in out
    assert "`src/util.py` — excluido (--exclude)" in out
    assert "`tests/test_main.py` — excluido (--exclude)" in out
    assert "`docs/` — excluido (--exclude)" in out
    assert "DOCS_MARKER" not in out
    assert "- **Incluir:** `*.py`" in out
    assert "- **Excluir:** `tests/*`, `util.py`, `docs`" in out


def test_context_secrets_are_excluded_masked_and_never_shown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    env_value = "ENV_LEAK_VALUE_123"
    _write(project / ".env", f"PSE_AI_API_KEY={env_value}\n")
    _write(project / ".env.local", "LOCAL_ENV_LEAK\n")
    _write(project / ".env.example", "EXAMPLE_ENV_LEAK\n")
    _write(project / "server.pem", "PEM_LEAK\n")
    _write(project / "private.key", "KEY_LEAK\n")
    _write(project / "id_rsa", "RSA_LEAK\n")
    _write(project / "id_rsa.pub", "RSA_PUB_LEAK\n")
    _write(project / "credentials.json", "CREDENTIALS_LEAK\n")
    _write(project / ".netrc", "NETRC_LEAK\n")
    _write(project / ".ssh" / "id_ed25519", "SSH_LEAK\n")
    _write(
        project / "config.py",
        "\n".join(
            [
                'API_KEY = "sk-textsecret12345678"',
                'password = "hunter2password"',
                "Authorization: Bearer abcdefghijklmnop",
                "AWS_ACCESS_KEY_ID = AKIAABCDEFGHIJKLMNOP",
                "-----BEGIN PRIVATE KEY-----",
                "MIIEvPRIVATEBODYVALUE",
                "-----END PRIVATE KEY-----",
            ]
        )
        + "\n",
    )
    code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    for leaked in (
        env_value,
        "LOCAL_ENV_LEAK",
        "EXAMPLE_ENV_LEAK",
        "PEM_LEAK",
        "KEY_LEAK",
        "RSA_LEAK",
        "RSA_PUB_LEAK",
        "CREDENTIALS_LEAK",
        "NETRC_LEAK",
        "SSH_LEAK",
        "sk-textsecret12345678",
        "hunter2password",
        "abcdefghijklmnop",
        "AKIAABCDEFGHIJKLMNOP",
        "MIIEvPRIVATEBODYVALUE",
    ):
        assert leaked not in out
    for secret_file in (
        ".env",
        ".env.local",
        ".env.example",
        "server.pem",
        "private.key",
        "id_rsa",
        "id_rsa.pub",
        "credentials.json",
        ".netrc",
    ):
        assert f"`{secret_file}` — secreto (nombre de archivo sensible)" in out
    assert "`.ssh/` — secreto (directorio sensible)" in out
    assert "- `config.py`" in out
    assert "### `config.py` (secretos enmascarados)" in out
    assert "***" in out
    assert "- **Archivos con secretos enmascarados:** 1" in out

    code, out, err = _run(
        ["context", "--no-date", "--include", "*", "--include", ".env", "project"], capsys
    )
    assert code == 0
    assert err == ""
    assert env_value not in out
    assert "`.env` — secreto (nombre de archivo sensible)" in out

    code, out, err = _run(["context", "--include-secrets", "project"], capsys)
    assert code == 2
    assert out == ""
    assert "unrecognized arguments" in err


def test_context_symlink_outside_root_is_not_followed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    _write(outside / "outside.txt", "FUERA_SECRETO\n")
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "inside.txt", "DENTRO_OK\n")
    link = project / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        link.mkdir()
        original = context_module._is_link_like

        def fake_link_like(path: Path, entry: object = None) -> bool:
            if path == link:
                return True
            return original(path, entry)  # type: ignore[arg-type]

        monkeypatch.setattr(context_module, "_is_link_like", fake_link_like)
    code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "DENTRO_OK" in out
    assert "FUERA_SECRETO" not in out
    assert "outside.txt" not in out
    assert "`link` — symlink (no seguido)" in out


def test_context_spaces_unicode_and_absolute_paths(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyecto ñ con espacios"
    project.mkdir()
    _write(project / "README.md", "# Contexto ñandú\n")
    code, out, err = _run(["context", "--no-date", "proyecto ñ con espacios"], capsys)
    assert code == 0
    assert err == ""
    assert "- **Proyecto:** `proyecto ñ con espacios`" in out
    assert "Contexto ñandú" in out

    other = tmp_path / "otro"
    other.mkdir()
    monkeypatch.chdir(other)
    code, out, err = _run(["context", "--no-date", str(project)], capsys)
    assert code == 0
    assert err == ""
    assert f"- **Proyecto:** `{project.name}`" in out
    assert str(project) not in out
    assert "Contexto ñandú" in out

    monkeypatch.chdir(project)
    code, out, err = _run(["context", "--no-date"], capsys)
    assert code == 0
    assert err == ""
    assert "- **Proyecto:** `." in out
    assert "```text\n./" in out


def test_context_binary_huge_invalid_encoding_and_backtick_fences(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "image.bin", b"PNG\x00\x01\x02\x03")
    _write(project / "controls.dat", b"\x01\x02\x03\x04")
    _write(project / "huge.txt", "x" * 300_000)
    _write(project / "invalid.txt", b"caf\xe9 y \xff\n")
    _write(
        project / "snippet.md",
        "Inicio\n```python\nprint(1)\n```\nFin\n",
    )
    _write(project / "empty.txt", "")
    code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "`image.bin` — binario" in out
    assert "`controls.dat` — binario" in out
    assert "`huge.txt` — demasiado grande (300000 bytes; máximo 200000 bytes)" in out
    assert "### `image.bin`" not in out
    assert "### `huge.txt`" not in out
    assert "caf\ufffd y \ufffd" in out
    assert "### `invalid.txt`" in out
    assert "````markdown" in out
    assert "````\n" in out
    assert "```python\nprint(1)\n```" in out
    assert "### `empty.txt`" in out
    assert "```text\n```" in out


def test_context_output_file_force_and_encoding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "README.md", "# Hola\n")
    output = tmp_path / "salida con espacios.md"
    code, out, err = _run(["context", "--no-date", "-o", str(output), "project"], capsys)
    assert code == 0
    assert out == ""
    assert err == ""
    raw = output.read_bytes()
    assert b"\r\n" not in raw
    written = raw.decode("utf-8")
    assert written.startswith("# Contexto del proyecto\n")
    assert written.endswith("```\n")
    _, stdout_text, _ = _run(["context", "--no-date", "project"], capsys)
    assert written == stdout_text

    _write(project / "new.txt", "NUEVO\n")
    code, out, err = _run(["context", "--no-date", "-o", str(output), "project"], capsys)
    assert code == 6
    assert out == ""
    assert "ya existe" in err
    assert "Traceback" not in err
    assert "NUEVO" not in output.read_text(encoding="utf-8")

    code, out, err = _run(["context", "--no-date", "-o", str(output), "--force", "project"], capsys)
    assert code == 0
    assert out == ""
    assert err == ""
    assert "NUEVO" in output.read_text(encoding="utf-8")

    missing_parent = tmp_path / "missing" / "out.md"
    code, out, err = _run(["context", "--no-date", "-o", str(missing_parent), "project"], capsys)
    assert code == 7
    assert "Traceback" not in err


def test_context_error_codes_without_tracebacks(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "ok.txt", "ok\n")
    file_path = tmp_path / "file.txt"
    _write(file_path, "file\n")

    code, out, err = _run(["context", "missing"], capsys)
    assert code == 3
    assert out == ""
    assert "no existe" in err
    assert "Traceback" not in err

    code, out, err = _run(["context", str(file_path)], capsys)
    assert code == 4
    assert out == ""
    assert "no es un directorio" in err
    assert "Traceback" not in err

    original_scandir = os.scandir

    def deny_scandir(path: object) -> object:
        if Path(str(path)) == project:
            raise PermissionError("denied")
        return original_scandir(path)  # type: ignore[arg-type]

    with monkeypatch.context() as patch:
        patch.setattr(context_module.os, "scandir", deny_scandir)
        code, out, err = _run(["context", "project"], capsys)
    assert code == 5
    assert out == ""
    assert "permisos" in err
    assert "Traceback" not in err

    output = tmp_path / "denied.md"
    original_open = Path.open

    def deny_output_open(self: Path, mode: str = "r", *args: object, **kwargs: object) -> object:
        if self == output:
            raise PermissionError("denied")
        return original_open(self, mode, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", deny_output_open)
        code, out, err = _run(["context", "--no-date", "-o", str(output), "project"], capsys)
    assert code == 5
    assert out == ""
    assert "permisos" in err
    assert "Traceback" not in err


def test_context_does_not_use_settings_network_or_subprocess(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "evil.py", "raise RuntimeError('must not be imported')\n")
    _write(project / "README.md", "# Seguro\n")
    monkeypatch.setenv("PSE_AI_PROVIDER", "reflection")
    monkeypatch.setenv("PSE_AI_API_KEY", "sk-configured-but-unused")
    monkeypatch.setenv("PSE_CONFIG_FILE", str(tmp_path / "missing.toml"))
    calls: list[str] = []

    def fail(name: str) -> object:
        def raise_error(*args: object, **kwargs: object) -> object:
            del args, kwargs
            calls.append(name)
            raise AssertionError(f"unexpected call: {name}")

        return raise_error

    for target in (
        "socket.socket",
        "socket.create_connection",
        "httpx.Client",
        "subprocess.Popen",
        "os.system",
        "os.popen",
        "pse.bootstrap.startup",
        "pse.intelligence.providers.default_registry",
    ):
        monkeypatch.setattr(target, fail(target))
    monkeypatch.setattr(app_module, "load_settings", fail("load_settings"))
    code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    assert calls == []
    assert "raise RuntimeError" in out
    assert not (project / "marker").exists()


def test_context_is_read_only_and_continues_after_unreadable_items(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "README.md", "# Estable\n")
    _write(project / "blocked" / "secret.txt", "BLOCKED\n")
    _write(project / "unreadable.txt", "UNREADABLE\n")
    snapshot = {
        path.relative_to(project).as_posix(): path.read_bytes()
        for path in project.rglob("*")
        if path.is_file()
    }
    original_scandir = os.scandir

    def deny_blocked(path: object) -> object:
        if Path(str(path)).name == "blocked":
            raise PermissionError("denied")
        return original_scandir(path)  # type: ignore[arg-type]

    original_open = Path.open

    def deny_unreadable(self: Path, mode: str = "r", *args: object, **kwargs: object) -> object:
        if self.name == "unreadable.txt":
            raise PermissionError("denied")
        return original_open(self, mode, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(context_module.os, "scandir", deny_blocked)
        patch.setattr(Path, "open", deny_unreadable)
        code, out, err = _run(["context", "--no-date", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "# Estable" in out
    assert "`blocked/` — permisos insuficientes" in out
    assert "`unreadable.txt` — permisos insuficientes" in out
    after = {
        path.relative_to(project).as_posix(): path.read_bytes()
        for path in project.rglob("*")
        if path.is_file()
    }
    assert after == snapshot


def test_context_tree_only_no_tree_and_argument_validation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    _write(project / "README.md", "CONTENIDO_MARCADOR\n")
    code, out, err = _run(["context", "--no-date", "--tree-only", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "## Árbol de directorios" in out
    assert "## Contenidos" not in out
    assert "CONTENIDO_MARCADOR" not in out
    assert "- **Contenidos:** omitidos (--tree-only)" in out

    code, out, err = _run(["context", "--no-date", "--no-tree", "project"], capsys)
    assert code == 0
    assert err == ""
    assert "## Árbol de directorios" not in out
    assert "CONTENIDO_MARCADOR" in out
    assert "- **Árbol:** omitido (--no-tree)" in out

    code, out, err = _run(["context", "--tree-only", "--no-tree", "project"], capsys)
    assert code == 2
    assert out == ""
    assert "not allowed with argument" in err

    for bad_args in (
        ["--max-files", "0"],
        ["--max-bytes", "-1"],
        ["--max-file-bytes", "abc"],
        ["--max-depth", "0"],
        ["--include", "   "],
    ):
        code, out, err = _run(["context", *bad_args, "project"], capsys)
        assert code == 2
        assert out == ""
        assert "Traceback" not in err
