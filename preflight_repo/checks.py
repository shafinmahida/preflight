"""Local documentation, package and instruction checks."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import re
from urllib.parse import unquote

from .markdown import destinations, lines
from .paths import IGNORED, PathProblem, checked_root, kind, local_path, read_text

_GUIDES = {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md"}
_IMPORT = re.compile(r"(?<!\S)@((?:\\ |[^\s`'\"])+?\.md)(?=\s|[.,)]?(?:\s|$))")
_COMMAND = re.compile(
    r"(?:\$\s+)?(?:npm|pnpm|yarn|bun)\s+run\s+([\w:.-]+)(?:\s+--(?:\s+.*)?)?"
)
_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_MACHINE = re.compile(r"(?i)^(?:file:|[a-z]:[\\/]|\\\\|~/)")


@dataclass(frozen=True)
class Finding:
    path: str
    code: str
    severity: str
    detail: str
    line: int = 0

    def record(self) -> dict[str, str]:
        # Preserve the original JSON array and field names.
        return {"path": self.path, "code": self.code,
                "severity": self.severity, "detail": self.detail}


def _unique(pairs: list) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate key")
    return fields


def _invalid_number(_: str) -> None:
    raise ValueError("non-standard JSON number")


def _scripts(path: Path) -> set[str]:
    data = json.loads(read_text(path), object_pairs_hook=_unique, parse_constant=_invalid_number)
    if not isinstance(data, dict):
        raise ValueError("object expected")
    scripts = data.get("scripts", {})
    if not isinstance(scripts, dict) or not all(isinstance(v, str) for v in scripts.values()):
        raise ValueError("invalid scripts")
    return set(scripts)


class Scanner:
    def __init__(self, root: Path, exclude: tuple[str, ...]):
        self.root = root
        self.exclude = exclude
        self.findings: list[Finding] = []
        self.packages: dict[Path, set[str] | None] = {}
        self.imports: dict[Path, list[tuple[Path, int]]] = {}

    def add(self, path: Path, code: str, detail: str, line: int = 0, *, warn=False):
        self.findings.append(Finding(
            str(path.relative_to(self.root)), code, "warning" if warn else "error", detail, line
        ))

    def ignored(self, path: Path) -> bool:
        rel = path.relative_to(self.root).as_posix()
        return any(fnmatchcase(rel, pattern) for pattern in self.exclude)

    def files(self) -> Iterator[Path]:
        def failed(error: OSError):
            self.add(Path(error.filename or self.root), "unreadable", "Cannot list directory")

        for directory, dirs, files in os.walk(self.root, onerror=failed, followlinks=False):
            base = Path(directory)
            dirs[:] = sorted(name for name in dirs if name not in IGNORED
                             and not self.ignored(base / name) and kind(base / name) == "dir")
            for name in sorted(files):
                if not (name.lower().endswith(".md") or name == "package.json"):
                    continue
                path = base / name
                if self.ignored(path):
                    continue
                if kind(path) == "file":
                    yield path
                elif name in _GUIDES or name == "package.json":
                    self.add(path, "skipped-link", "Linked or special file skipped", warn=True)
                    if name == "package.json":
                        self.packages[base] = None

    def check_manifest(self, path: Path):
        try:
            self.packages[path.parent] = _scripts(path)
        except (OSError, ValueError, RecursionError):
            self.packages[path.parent] = None
            self.add(path, "invalid-manifest",
                     "Expected a UTF-8 JSON object up to 2 MB with unique keys and string scripts")

    def check_command(self, path: Path, line: int, example: str):
        match = _COMMAND.fullmatch(example)
        if not match or match[1].startswith("-"):
            return
        for parent in path.parents:
            if parent in self.packages:
                scripts = self.packages[parent]
                if scripts is not None and match[1] not in scripts:
                    manifest = (parent / "package.json").relative_to(self.root).as_posix()
                    self.add(path, "missing-script", f"{match[1]} absent from {manifest}",
                             line, warn=True)
                break
            if parent == self.root:
                break

    def check_target(self, path: Path, line: int, target: str, *, imported=False):
        if not imported and not _MACHINE.match(target):
            if _SCHEME.match(target) or target.startswith(("//", "#", "?")):
                return
        try:
            if imported:
                name = target.replace("\\ ", " ")
            else:
                name = unquote(re.split(r"[?#]", target, maxsplit=1)[0], errors="strict")
            dest = local_path(self.root, path.parent, name, repo_absolute=not imported)
            if kind(dest) == "missing" or (imported and kind(dest) != "file"):
                raise PathProblem("missing-import" if imported else "missing-link")
            if imported:
                self.imports.setdefault(path, []).append((dest, line))
        except PathProblem as exc:
            code = "missing-import" if imported and exc.code == "missing-link" else exc.code
            self.add(path, code, target, line, warn=code == "skipped-link")
        except (OSError, UnicodeError, ValueError):
            self.add(path, "invalid-path", "Cannot inspect local destination", line)

    def check_document(self, path: Path):
        try:
            content = read_text(path)
        except PathProblem as exc:
            self.add(path, exc.code, "Skipped Markdown over 2 MB", warn=True)
            return
        except (OSError, UnicodeError):
            self.add(path, "unreadable", "Cannot read UTF-8 Markdown")
            return
        for number, prose, examples in lines(content):
            for target in destinations(prose):
                self.check_target(path, number, target)
            if path.name in _GUIDES:
                for example in examples:
                    self.check_command(path, number, example)
            if path.name == "CLAUDE.md":
                for match in _IMPORT.finditer(prose):
                    self.check_target(path, number, match[1], imported=True)

    def check_cycles(self):
        # Only follow imports declared in CLAUDE.md files already read by the scanner.
        # This never opens additional files on the strength of a reference.
        done = set()
        for start in self.imports:
            if start in done:
                continue
            active = {start}
            stack = [(start, iter(self.imports[start]))]
            while stack:
                path, edges = stack[-1]
                edge = next(edges, None)
                if edge is None:
                    done.add(path)
                    active.remove(path)
                    stack.pop()
                    continue
                dest, line = edge
                if dest in active:
                    self.add(path, "import-cycle", dest.relative_to(self.root).as_posix(), line)
                elif dest in self.imports and dest not in done:
                    active.add(dest)
                    stack.append((dest, iter(self.imports[dest])))

    def run(self) -> list[Finding]:
        docs = []
        for path in self.files():
            if path.name == "package.json":
                self.check_manifest(path)
            else:
                docs.append(path)
        for path in docs:
            self.check_document(path)
        self.check_cycles()
        for names in (("README.md", "README.rst", "README.txt", "README"),
                      ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"),
                      ("CONTRIBUTING.md", ".github/CONTRIBUTING.md"),
                      ("AGENTS.md", "AGENTS.override.md")):
            if not any(self.guide_exists(name) for name in names):
                self.add(self.root / names[0], "missing-guidance", names[0] + " is absent",
                         warn=True)
        return sorted(self.findings, key=lambda f: (f.path, f.line, f.code, f.detail))

    def guide_exists(self, name: str) -> bool:
        try:
            return kind(local_path(self.root, self.root, name)) == "file"
        except PathProblem:
            return False


def check(root: str | Path, *, exclude: tuple[str, ...] = ()) -> list[Finding]:
    return Scanner(checked_root(root), exclude).run()


def scan(root: str | Path, *, exclude: tuple[str, ...] = ()) -> list[dict[str, str]]:
    return [finding.record() for finding in check(root, exclude=exclude)]
