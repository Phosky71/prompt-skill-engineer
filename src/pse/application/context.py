"""Read-only project context generation for ``pse context``.

The scanner treats every project file as inert text data. It never imports or
executes project code, never uses the network, and never calls an AI provider.
Only the explicitly requested ``--output`` file may be created by this module.
"""

from __future__ import annotations

import fnmatch
import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from pse.application.knowledge.security import redact_knowledge
from pse.application.paths import resolve_inside_root
from pse.application.skill_optimizer.importer import ImportLimits
from pse.domain.errors import (
    ContextError,
    ContextNotDirectoryError,
    ContextOutputExistsError,
    ContextOutputWriteError,
    ContextPathNotFoundError,
    ContextPermissionError,
)
from pse.domain.i18n import t
from pse.domain.paths import FORBIDDEN_CHARACTERS, RESERVED_SEGMENTS

DEFAULT_CONTEXT_LIMITS = ImportLimits()
_BINARY_SAMPLE_BYTES = 8_192
_GITIGNORE_MAX_BYTES = 64 * 1024
_MAX_RELATIVE_PATH_LENGTH = 1_000
_MAX_NAME_LENGTH = 255
_MAX_CONTROL_RATIO = 0.30

_SECRET_DIR_NAMES = frozenset({".ssh", ".aws", ".gnupg"})
_SECRET_FILE_NAMES = frozenset(
    {
        ".netrc",
        "_netrc",
        ".npmrc",
        ".pypirc",
        ".git-credentials",
        ".htpasswd",
        "credentials",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "secrets.toml",
    }
)
_SECRET_FILE_PREFIXES = ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "id_xmss")
_SECRET_FILE_SUFFIXES = frozenset(
    {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".kdbx", ".ppk", ".gpg"}
)

_DEFAULT_EXCLUDED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        "dist",
        "build",
        "target",
        "coverage",
        "htmlcov",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        ".cache",
        ".next",
        ".nuxt",
        ".eggs",
        ".gradle",
        ".terraform",
        "bin",
        "obj",
    }
)
_DEFAULT_EXCLUDED_NAMES = frozenset({".coverage", ".ds_store", "thumbs.db", "coverage.xml"})
_DEFAULT_EXCLUDED_SUFFIXES = frozenset(
    {
        ".log",
        ".pyc",
        ".pyo",
        ".pyd",
        ".tmp",
        ".swp",
        ".swo",
        ".sqlite",
        ".sqlite3",
        ".sqlite3-wal",
        ".sqlite3-shm",
        ".db",
    }
)

_ROOT_PRIORITY_NAMES = frozenset(
    {
        "pyproject.toml",
        "package.json",
        "cargo.toml",
        "go.mod",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "makefile",
        "dockerfile",
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
        "requirements.txt",
        "setup.py",
        "setup.cfg",
        "tsconfig.json",
        "composer.json",
        "gemfile",
        "mix.exs",
        "pubspec.yaml",
        "cmakelists.txt",
        "justfile",
    }
)
_ENTRYPOINT_STEMS = frozenset(
    {
        "main",
        "app",
        "cli",
        "__main__",
        "index",
        "server",
        "manage",
        "entrypoint",
        "run",
        "wsgi",
        "asgi",
    }
)
_EXTENSION_LANGUAGES = {
    ".py": "python",
    ".md": "markdown",
    ".markdown": "markdown",
    ".toml": "toml",
    ".json": "json",
    ".jsonc": "jsonc",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".txt": "text",
    ".rst": "rst",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".ps1": "powershell",
    ".bat": "batch",
    ".cmd": "batch",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "jsx",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".css": "css",
    ".scss": "scss",
    ".html": "html",
    ".htm": "html",
    ".xml": "xml",
    ".svg": "xml",
    ".sql": "sql",
    ".ini": "ini",
    ".cfg": "ini",
    ".csv": "csv",
    ".tsv": "tsv",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".hpp": "cpp",
    ".rb": "ruby",
    ".php": "php",
    ".lua": "lua",
    ".swift": "swift",
    ".cs": "csharp",
    ".gradle": "groovy",
    ".properties": "properties",
    ".lock": "text",
}
_FILENAME_LANGUAGES = {
    "dockerfile": "dockerfile",
    "makefile": "makefile",
    "justfile": "makefile",
    "cmakelists.txt": "cmake",
    ".gitignore": "gitignore",
    ".dockerignore": "gitignore",
    ".editorconfig": "ini",
}


@dataclass(frozen=True, slots=True)
class ContextOptions:
    """Options for a single context generation run."""

    limits: ImportLimits = DEFAULT_CONTEXT_LIMITS
    include: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    tree_only: bool = False
    no_tree: bool = False
    include_date: bool = True
    project_label: str | None = None

    def __post_init__(self) -> None:
        if self.tree_only and self.no_tree:
            raise ValueError("tree_only and no_tree are mutually exclusive")
        normalised_include: list[str] = []
        for pattern in self.include:
            text = _normalise_pattern(pattern)
            if text:
                normalised_include.append(text)
        normalised_exclude: list[str] = []
        for pattern in self.exclude:
            text = _normalise_pattern(pattern)
            if text:
                normalised_exclude.append(text)
        object.__setattr__(self, "include", tuple(normalised_include))
        object.__setattr__(self, "exclude", tuple(normalised_exclude))


@dataclass(frozen=True, slots=True)
class ContextFile:
    """One text file included in the generated context."""

    relative_path: str
    language: str
    content: str
    truncated: bool
    original_size: int
    included_size: int
    masked: bool


@dataclass(frozen=True, slots=True)
class OmittedEntry:
    """A file or directory skipped from the context, with its reason."""

    relative_path: str
    reason: str
    is_directory: bool = False


@dataclass(frozen=True, slots=True)
class ContextResult:
    """Deterministic scan result rendered as Markdown."""

    project_label: str
    generated_at: str | None
    files: tuple[ContextFile, ...]
    omitted: tuple[OmittedEntry, ...]
    masked_paths: tuple[str, ...]
    limits: ImportLimits
    include: tuple[str, ...]
    exclude: tuple[str, ...]
    tree_only: bool
    no_tree: bool
    gitignore_status: str
    scan_truncated: bool


@dataclass(frozen=True, slots=True)
class _Candidate:
    relative: str
    path: Path
    size: int
    sort_key: tuple[int, int, str, str]


@dataclass(frozen=True, slots=True)
class _GitignoreRule:
    pattern: str
    directory_only: bool
    relative_pattern: bool

    def matches(self, relative: str, name: str, *, is_directory: bool) -> bool:
        if self.directory_only and not is_directory:
            return False
        if self.relative_pattern:
            return fnmatch.fnmatchcase(relative, self.pattern)
        return fnmatch.fnmatchcase(name, self.pattern)


class _TreeDir:
    __slots__ = ("children",)

    def __init__(self) -> None:
        self.children: dict[str, _TreeDir | None] = {}


def _normalise_pattern(pattern: str) -> str:
    text = pattern.replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    return text


def _is_secret_name(name: str, *, is_directory: bool) -> bool:
    folded = name.casefold()
    if is_directory:
        return folded in _SECRET_DIR_NAMES
    if folded == ".env" or folded.startswith(".env.") or folded == ".envrc":
        return True
    if folded in _SECRET_FILE_NAMES or folded.startswith(_SECRET_FILE_PREFIXES):
        return True
    if folded.startswith("credentials."):
        return True
    return PurePosixPath(folded).suffix in _SECRET_FILE_SUFFIXES


def _is_default_excluded_dir(name: str) -> bool:
    folded = name.casefold()
    return (
        folded in _DEFAULT_EXCLUDED_DIRS
        or folded.startswith(".venv")
        or folded.endswith(".egg-info")
    )


def _is_default_excluded_file(name: str) -> bool:
    folded = name.casefold()
    if folded in _DEFAULT_EXCLUDED_NAMES:
        return True
    return PurePosixPath(folded).suffix in _DEFAULT_EXCLUDED_SUFFIXES


def _matches_pattern(patterns: tuple[str, ...], relative: str, name: str) -> bool:
    for pattern in patterns:
        if fnmatch.fnmatchcase(relative, pattern):
            return True
        if "/" not in pattern and fnmatch.fnmatchcase(name, pattern):
            return True
    return False


def _gitignore_matches(
    rules: tuple[_GitignoreRule, ...], relative: str, name: str, *, is_directory: bool
) -> bool:
    return any(rule.matches(relative, name, is_directory=is_directory) for rule in rules)


def _unsafe_segment(name: str) -> str | None:
    if not name or name in {".", ".."}:
        return t("application.context._unsafe_segment.001")
    if len(name) > _MAX_NAME_LENGTH:
        return t("extra4.application.context._unsafe_segment.001")
    if any(ord(character) < 32 for character in name):
        return t("extra3.application.context._unsafe_segment.001")
    if "/" in name or "\\" in name:
        return t("extra3.application.context._unsafe_segment.002")
    if any(character in FORBIDDEN_CHARACTERS for character in name):
        return t("extra4.application.context._unsafe_segment.002")
    if name.endswith((".", " ")):
        return t("extra4.application.context._unsafe_segment.003")
    if name.split(".", 1)[0].upper() in RESERVED_SEGMENTS:
        return t("extra3.application.context._unsafe_segment.003")
    return None


def _safe_flag(check: Callable[[], bool]) -> bool:
    try:
        return bool(check())
    except OSError:
        return False


def _is_link_like(path: Path, entry: os.DirEntry[str] | None = None) -> bool:
    if entry is not None and _safe_flag(entry.is_symlink):
        return True
    if _safe_flag(path.is_symlink):
        return True
    try:
        info = path.stat(follow_symlinks=False)
    except OSError:
        return False
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    reparse_point = int(getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0) or 0)
    return bool(reparse_point and (attributes & reparse_point))


def _read_bounded(path: Path, limit: int) -> bytes:
    if limit <= 0:
        return b""
    with path.open("rb") as handle:
        return handle.read(limit)


def _looks_binary(sample: bytes) -> bool:
    if not sample:
        return False
    if b"\x00" in sample:
        return True
    control = sum(1 for byte in sample if byte < 9 or 13 < byte < 32)
    return control / len(sample) > _MAX_CONTROL_RATIO


def _parse_gitignore(root: Path) -> tuple[tuple[_GitignoreRule, ...], str]:
    path = root / ".gitignore"
    if _is_link_like(path):
        return (), t("extra4.application.context._parse_gitignore.001")
    try:
        if not path.exists():
            return (), t("extra4.application.context._parse_gitignore.002")
        if not path.is_file():
            return (), t("extra.application.context._parse_gitignore.001")
        data = _read_bounded(path, _GITIGNORE_MAX_BYTES + 1)
    except PermissionError:
        return (), t("extra4.application.context._parse_gitignore.003")
    except OSError:
        return (), t("extra.application.context._parse_gitignore.002")
    if len(data) > _GITIGNORE_MAX_BYTES:
        return (), t("extra4.application.context._parse_gitignore.004")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return (), t("application.context._parse_gitignore.001")
    rules: list[_GitignoreRule] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if (
            stripped.startswith("!")
            or "**" in stripped
            or "[" in stripped
            or "]" in stripped
            or "\\" in stripped
            or "\x00" in stripped
        ):
            return (), t("extra.application.context._parse_gitignore.003")
        anchored = stripped.startswith("/")
        pattern = stripped[1:] if anchored else stripped
        directory_only = pattern.endswith("/")
        pattern = pattern.rstrip("/")
        if not pattern:
            continue
        if pattern.startswith("/"):
            return (), t("extra.application.context._parse_gitignore.004")
        rules.append(
            _GitignoreRule(
                pattern=pattern,
                directory_only=directory_only,
                relative_pattern=anchored or "/" in pattern,
            )
        )
    return tuple(rules), t("extra5.application.context._parse_gitignore.001", p1=len(rules))


def _priority_key(parts: tuple[str, ...]) -> tuple[int, int, str, str]:
    relative = "/".join(parts)
    folded_parts = tuple(part.casefold() for part in parts)
    name = folded_parts[-1]
    tier = 4
    if len(parts) == 1 and name.startswith("readme"):
        tier = 0
    elif len(parts) == 1 and name in _ROOT_PRIORITY_NAMES:
        tier = 1
    elif folded_parts[0] in {"docs", "doc", "documentation"} or (
        len(parts) == 1
        and (name.endswith((".md", ".rst")) or name in {"license", "license.md", "license.txt"})
    ):
        tier = 2
    elif PurePosixPath(name).stem in _ENTRYPOINT_STEMS:
        tier = 3
    return (tier, len(parts), relative.casefold(), relative)


def _language_for(name: str) -> str:
    folded = name.casefold()
    if folded in _FILENAME_LANGUAGES:
        return _FILENAME_LANGUAGES[folded]
    return _EXTENSION_LANGUAGES.get(PurePosixPath(folded).suffix, "text")


def _fence_for(content: str) -> str:
    longest = 0
    current = 0
    for character in content:
        if character == "`":
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return "`" * max(3, longest + 1)


def _project_label(root: Path) -> str:
    try:
        cwd = Path.cwd().resolve()
        relative = root.relative_to(cwd)
    except (OSError, ValueError):
        return root.name or "."
    if relative == Path("."):
        return "."
    return relative.as_posix()


def resolve_project_root(raw_path: str | Path) -> Path:
    """Validate that *raw_path* is an existing readable directory."""
    try:
        raw = Path(raw_path).expanduser()
    except (TypeError, ValueError) as exc:
        raise ContextPathNotFoundError(f"Invalid project path: {raw_path}") from exc
    try:
        info = os.stat(raw)
    except FileNotFoundError as exc:
        raise ContextPathNotFoundError(f"Project path does not exist: {raw}") from exc
    except NotADirectoryError as exc:
        raise ContextNotDirectoryError(f"Project path is not a directory: {raw}") from exc
    except PermissionError as exc:
        raise ContextPermissionError(f"Cannot access project path: {raw}") from exc
    except (OSError, ValueError) as exc:
        raise ContextError(f"Could not access project path: {raw}") from exc
    if not stat.S_ISDIR(info.st_mode):
        raise ContextNotDirectoryError(f"Project path is not a directory: {raw}")
    try:
        root = raw.resolve(strict=True)
    except FileNotFoundError as exc:
        raise ContextPathNotFoundError(f"Project path does not exist: {raw}") from exc
    except PermissionError as exc:
        raise ContextPermissionError(f"Cannot resolve project path: {raw}") from exc
    except OSError as exc:
        raise ContextError(f"Could not resolve project path: {raw}") from exc
    if not root.is_dir():
        raise ContextNotDirectoryError(f"Project path is not a directory: {raw}")
    return root


class _ContextScanner:
    def __init__(self, root: Path, options: ContextOptions, now: datetime | None) -> None:
        self.root = root
        self.options = options
        self.now = now
        self._candidates: list[_Candidate] = []
        self._omitted: list[OmittedEntry] = []
        self._files: list[ContextFile] = []
        self._masked: list[str] = []
        self._visited_dirs: set[Path] = set()
        self._gitignore_rules, self._gitignore_status = _parse_gitignore(root)
        self._scan_limit = max(1_000, options.limits.max_files * 10)
        self._inspected = 0
        self._scan_truncated = False
        self._scan_stopped = False

    def scan(self) -> ContextResult:
        self._walk(self.root, (), 0)
        self._process_candidates()
        omitted = tuple(
            sorted(
                self._omitted,
                key=lambda item: (
                    item.relative_path.casefold(),
                    item.relative_path,
                    item.is_directory,
                ),
            )
        )
        masked_paths = tuple(sorted(self._masked, key=lambda value: (value.casefold(), value)))
        generated_at: str | None = None
        if self.options.include_date:
            now = self.now or datetime.now(UTC)
            generated_at = (
                now.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            )
        return ContextResult(
            project_label=(
                self.options.project_label
                if self.options.project_label is not None
                else _project_label(self.root)
            ),
            generated_at=generated_at,
            files=tuple(self._files),
            omitted=omitted,
            masked_paths=masked_paths,
            limits=self.options.limits,
            include=self.options.include,
            exclude=self.options.exclude,
            tree_only=self.options.tree_only,
            no_tree=self.options.no_tree,
            gitignore_status=self._gitignore_status,
            scan_truncated=self._scan_truncated,
        )

    def _omit(self, parts: tuple[str, ...], reason: str, *, is_directory: bool = False) -> None:
        self._omitted.append(OmittedEntry("/".join(parts), reason, is_directory=is_directory))

    def _walk(self, directory: Path, parts: tuple[str, ...], depth: int) -> None:
        if self._scan_stopped:
            return
        if parts and depth > self.options.limits.max_depth:
            self._omit(
                parts,
                t(
                    "application.context._ContextScanner._walk.001",
                    p1=self.options.limits.max_depth,
                ),
                is_directory=True,
            )
            return
        if parts:
            try:
                resolved_dir = resolve_inside_root(self.root, directory)
            except OSError:
                self._omit(
                    parts,
                    t("extra.application.context._ContextScanner._walk.001"),
                    is_directory=True,
                )
                return
        else:
            resolved_dir = self.root
        if resolved_dir is None:
            self._omit(parts, t("application.context._ContextScanner._walk.002"), is_directory=True)
            return
        if resolved_dir in self._visited_dirs:
            self._omit(
                parts, t("extra4.application.context._ContextScanner._walk.001"), is_directory=True
            )
            return
        self._visited_dirs.add(resolved_dir)
        try:
            with os.scandir(directory) as iterator:
                entries = sorted(iterator, key=lambda entry: (entry.name.casefold(), entry.name))
        except PermissionError as exc:
            if not parts:
                raise ContextPermissionError(f"Cannot read project directory: {directory}") from exc
            self._omit(
                parts, t("extra4.application.context._ContextScanner._walk.002"), is_directory=True
            )
            return
        except OSError as exc:
            if not parts:
                raise ContextPermissionError(f"Cannot read project directory: {directory}") from exc
            self._omit(
                parts, t("extra.application.context._ContextScanner._walk.002"), is_directory=True
            )
            return
        for entry in entries:
            if self._scan_stopped:
                break
            self._inspected += 1
            if self._inspected > self._scan_limit:
                self._scan_truncated = True
                self._scan_stopped = True
                self._omitted.append(
                    OmittedEntry(
                        t("extra3.application.context._ContextScanner._walk.001"),
                        t("application.context._ContextScanner._walk.003"),
                    )
                )
                break
            self._inspect_entry(entry, parts)

    def _inspect_entry(self, entry: os.DirEntry[str], parent_parts: tuple[str, ...]) -> None:
        name = entry.name
        parts = (*parent_parts, name)
        relative = "/".join(parts)
        unsafe = _unsafe_segment(name)
        if unsafe is not None:
            self._omitted.append(
                OmittedEntry(
                    relative,
                    t("extra5.application.context._ContextScanner._inspect_entry.001", p1=unsafe),
                )
            )
            return
        if len(relative) > _MAX_RELATIVE_PATH_LENGTH:
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra4.application.context._ContextScanner._inspect_entry.001")
                )
            )
            return
        child = self.root.joinpath(*parts)
        if _is_link_like(child, entry):
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra4.application.context._ContextScanner._inspect_entry.002")
                )
            )
            return
        try:
            is_dir = entry.is_dir(follow_symlinks=False)
            is_file = entry.is_file(follow_symlinks=False)
        except OSError:
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra.application.context._ContextScanner._inspect_entry.001")
                )
            )
            return
        if is_dir:
            self._inspect_directory(child, parts, relative, name)
            return
        if not is_file:
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra.application.context._ContextScanner._inspect_entry.002")
                )
            )
            return
        self._inspect_file(child, relative, name)

    def _inspect_directory(
        self, child: Path, parts: tuple[str, ...], relative: str, name: str
    ) -> None:
        if _is_secret_name(name, is_directory=True):
            self._omit(
                parts,
                t("extra4.application.context._ContextScanner._inspect_directory.001"),
                is_directory=True,
            )
            return
        if _is_default_excluded_dir(name):
            self._omit(
                parts,
                t("application.context._ContextScanner._inspect_directory.001"),
                is_directory=True,
            )
            return
        if _matches_pattern(self.options.exclude, relative, name):
            self._omit(parts, "excluido (--exclude)", is_directory=True)
            return
        if _gitignore_matches(self._gitignore_rules, relative, name, is_directory=True):
            self._omit(
                parts,
                t("extra4.application.context._ContextScanner._inspect_directory.002"),
                is_directory=True,
            )
            return
        self._walk(child, parts, len(parts))

    def _inspect_file(self, child: Path, relative: str, name: str) -> None:
        if _is_secret_name(name, is_directory=False):
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra3.application.context._ContextScanner._inspect_file.001")
                )
            )
            return
        if _is_default_excluded_file(name):
            self._omitted.append(
                OmittedEntry(relative, t("application.context._ContextScanner._inspect_file.001"))
            )
            return
        if _matches_pattern(self.options.exclude, relative, name):
            self._omitted.append(OmittedEntry(relative, "excluido (--exclude)"))
            return
        if _gitignore_matches(self._gitignore_rules, relative, name, is_directory=False):
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra4.application.context._ContextScanner._inspect_file.001")
                )
            )
            return
        if self.options.include and not _matches_pattern(self.options.include, relative, name):
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra.application.context._ContextScanner._inspect_file.001")
                )
            )
            return
        try:
            info = child.stat(follow_symlinks=False)
        except OSError:
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra.application.context._ContextScanner._inspect_file.002")
                )
            )
            return
        if not stat.S_ISREG(info.st_mode):
            self._omitted.append(
                OmittedEntry(
                    relative, t("extra.application.context._ContextScanner._inspect_file.003")
                )
            )
            return
        size = max(int(info.st_size), 0)
        if size > self.options.limits.max_file_bytes:
            limit = self.options.limits.max_file_bytes
            self._omitted.append(
                OmittedEntry(
                    relative,
                    t("application.context._ContextScanner._inspect_file.002", p1=size, p2=limit),
                )
            )
            return
        self._candidates.append(
            _Candidate(
                relative=relative,
                path=child,
                size=size,
                sort_key=_priority_key(tuple(relative.split("/"))),
            )
        )

    def _process_candidates(self) -> None:
        limits = self.options.limits
        remaining = limits.max_total_bytes
        included = 0
        for candidate in sorted(self._candidates, key=lambda item: item.sort_key):
            if included >= limits.max_files:
                self._omitted.append(
                    OmittedEntry(
                        candidate.relative,
                        t(
                            "application.context._ContextScanner._process_candidates.001",
                            p1=limits.max_files,
                        ),
                    )
                )
                continue
            if remaining <= 0:
                self._omitted.append(
                    OmittedEntry(
                        candidate.relative,
                        t(
                            "application.context._ContextScanner._process_candidates.002",
                            p1=limits.max_total_bytes,
                        ),
                    )
                )
                continue
            try:
                resolved = resolve_inside_root(self.root, candidate.path)
            except OSError:
                self._omitted.append(
                    OmittedEntry(
                        candidate.relative,
                        t("extra.application.context._ContextScanner._process_candidates.001"),
                    )
                )
                continue
            if resolved is None:
                self._omitted.append(
                    OmittedEntry(
                        candidate.relative,
                        t("application.context._ContextScanner._process_candidates.003"),
                    )
                )
                continue
            sample_limit = min(candidate.size, _BINARY_SAMPLE_BYTES)
            try:
                with resolved.open("rb") as handle:
                    sample = handle.read(sample_limit)
            except PermissionError:
                self._omitted.append(
                    OmittedEntry(
                        candidate.relative,
                        t("extra4.application.context._ContextScanner._process_candidates.001"),
                    )
                )
                continue
            except OSError:
                self._omitted.append(
                    OmittedEntry(
                        candidate.relative,
                        t("extra.application.context._ContextScanner._process_candidates.002"),
                    )
                )
                continue
            if _looks_binary(sample):
                self._omitted.append(OmittedEntry(candidate.relative, "binario"))
                continue
            truncated = candidate.size > remaining
            read_limit = remaining if truncated else candidate.size
            if candidate.size <= _BINARY_SAMPLE_BYTES and len(sample) >= read_limit:
                data = sample[:read_limit]
            else:
                try:
                    data = _read_bounded(resolved, read_limit)
                except PermissionError:
                    self._omitted.append(
                        OmittedEntry(
                            candidate.relative,
                            t("extra4.application.context._ContextScanner._process_candidates.002"),
                        )
                    )
                    continue
                except OSError:
                    self._omitted.append(
                        OmittedEntry(
                            candidate.relative,
                            t("extra.application.context._ContextScanner._process_candidates.003"),
                        )
                    )
                    continue
            text = data.decode("utf-8-sig", errors="replace")
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            masked_text = redact_knowledge(text)
            was_masked = masked_text != text
            if was_masked:
                self._masked.append(candidate.relative)
            self._files.append(
                ContextFile(
                    relative_path=candidate.relative,
                    language=_language_for(candidate.relative.rsplit("/", 1)[-1]),
                    content=masked_text,
                    truncated=truncated,
                    original_size=candidate.size,
                    included_size=len(data),
                    masked=was_masked,
                )
            )
            remaining -= len(data)
            included += 1


def build_project_context(
    path: str | Path,
    *,
    options: ContextOptions | None = None,
    now: datetime | None = None,
) -> ContextResult:
    """Scan a project read-only and return deterministic context data."""
    root = resolve_project_root(path)
    scanner = _ContextScanner(root, options or ContextOptions(), now)
    return scanner.scan()


def _render_tree(label: str, relative_paths: list[str]) -> list[str]:
    tree = _TreeDir()
    for relative in relative_paths:
        parts = relative.split("/")
        node = tree
        for part in parts[:-1]:
            key = part + "/"
            child = node.children.get(key)
            if child is None:
                child = _TreeDir()
                node.children[key] = child
            node = child
        node.children[parts[-1]] = None
    lines = ["./" if label == "." else label.rstrip("/") + "/"]

    def emit(node: _TreeDir, prefix: str) -> None:
        items = sorted(
            node.children.items(),
            key=lambda item: (item[1] is None, item[0].casefold(), item[0]),
        )
        for index, (name, child) in enumerate(items):
            last = index == len(items) - 1
            lines.append(prefix + ("└── " if last else "├── ") + name)
            if child is not None:
                emit(child, prefix + ("    " if last else "│   "))

    emit(tree, "")
    return lines


def render_context(result: ContextResult) -> str:
    """Render a scan result as deterministic Markdown (except the date)."""
    chunks: list[str] = []

    def line(text: str = "") -> None:
        chunks.append(text + "\n")

    line(t("extra3.application.context.render_context.001"))
    line()
    line(t("context.render.project", p1=result.project_label))
    if result.generated_at is not None:
        line(t("context.render.date", p1=result.generated_at))
    omitted_files = sum(1 for item in result.omitted if not item.is_directory)
    omitted_dirs = sum(1 for item in result.omitted if item.is_directory)
    truncated = sum(1 for item in result.files if item.truncated)
    masked = sum(1 for item in result.files if item.masked)
    line(t("extra5.application.context.render_context.001", p1=len(result.files)))
    line(t("extra5.application.context.render_context.002", p1=omitted_files))
    line(t("extra5.application.context.render_context.003", p1=omitted_dirs))
    line(t("extra5.application.context.render_context.004", p1=truncated))
    line(t("extra3.application.context.render_context.002", p1=masked))
    limits = result.limits
    line(
        t(
            "application.context.render_context.001",
            p1=limits.max_files,
            p2=limits.max_total_bytes,
            p3=limits.max_file_bytes,
            p4=limits.max_depth,
        )
    )
    include = ", ".join(f"`{pattern}`" for pattern in result.include) or t(
        "extra4.application.context.render_context.001"
    )
    exclude = ", ".join(f"`{pattern}`" for pattern in result.exclude) or t(
        "extra4.application.context.render_context.002"
    )
    line(t("extra5.application.context.render_context.005", p1=include))
    line(t("extra5.application.context.render_context.006", p1=exclude))
    line(f"- **.gitignore:** {result.gitignore_status}")
    line(
        t(
            "application.context.render_context.002",
            p1=(
                t("context.render.tree.omitted_no_tree")
                if result.no_tree
                else t("context.render.tree.included")
            ),
        )
    )
    line(
        t(
            "extra5.application.context.render_context.007",
            p1=(
                t("context.render.contents.omitted_tree_only")
                if result.tree_only
                else t("context.render.contents.included")
            ),
        )
    )
    if result.scan_truncated:
        line(t("application.context.render_context.003"))
    line()
    if not result.no_tree:
        line(t("application.context.render_context.004"))
        line()
        line("```text")
        for tree_line in _render_tree(
            result.project_label, [file.relative_path for file in result.files]
        ):
            line(tree_line)
        line("```")
        line()
    line(t("extra4.application.context.render_context.003"))
    line()
    if result.omitted:
        for item in result.omitted:
            suffix = "/" if item.is_directory and not item.relative_path.endswith("/") else ""
            line(f"- `{item.relative_path}{suffix}` — {item.reason}")
    else:
        line(t("extra4.application.context.render_context.004"))
    line()
    line(t("extra4.application.context.render_context.005"))
    line()
    if result.masked_paths:
        for path in result.masked_paths:
            line(f"- `{path}`")
    else:
        line(t("extra4.application.context.render_context.006"))
    line()
    if not result.tree_only:
        line(t("extra4.application.context.render_context.007"))
        line()
        if not result.files:
            line(t("extra4.application.context.render_context.008"))
        else:
            for file in result.files:
                heading = f"### `{file.relative_path}`"
                notes: list[str] = []
                if file.masked:
                    notes.append(t("extra4.application.context.render_context.009"))
                if file.truncated:
                    notes.append(
                        t(
                            "extra3.application.context.render_context.003",
                            p1=file.included_size,
                            p2=file.original_size,
                        )
                    )
                if notes:
                    heading += f" ({'; '.join(notes)})"
                line(heading)
                line()
                fence = _fence_for(file.content)
                line(f"{fence}{file.language}")
                if file.content:
                    chunks.append(file.content)
                    if not file.content.endswith("\n"):
                        chunks.append("\n")
                line(fence)
                line()
    output = "".join(chunks)
    return output.rstrip("\n") + "\n"


def validate_output_target(path: Path, *, force: bool) -> None:
    """Validate the output path before generating or writing context."""
    try:
        exists = path.exists() or path.is_symlink()
    except OSError as exc:
        raise ContextOutputWriteError(f"Cannot inspect output path: {path}") from exc
    if not exists:
        return
    if not force:
        raise ContextOutputExistsError(f"Output path already exists: {path}")
    if path.is_symlink():
        raise ContextOutputWriteError(f"Output path cannot be a symlink: {path}")
    if path.is_dir():
        raise ContextOutputWriteError(f"Output path is a directory: {path}")


def write_context_output(path: Path, markdown: str, *, force: bool) -> None:
    """Write Markdown to *path*, refusing to overwrite unless *force* is set."""
    validate_output_target(path, force=force)
    mode = "w" if force else "x"
    try:
        with path.open(mode, encoding="utf-8", newline="\n") as handle:
            handle.write(markdown)
    except FileExistsError as exc:
        raise ContextOutputExistsError(f"Output path already exists: {path}") from exc
    except PermissionError as exc:
        raise ContextPermissionError(f"Cannot write output path: {path}") from exc
    except OSError as exc:
        raise ContextOutputWriteError(f"Could not write output path: {path}") from exc


__all__ = [
    "ContextFile",
    "ContextOptions",
    "ContextResult",
    "DEFAULT_CONTEXT_LIMITS",
    "OmittedEntry",
    "build_project_context",
    "render_context",
    "resolve_project_root",
    "validate_output_target",
    "write_context_output",
]
