"""Filesystem boundaries shared by the scanner and the instruction trace."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

MAX_BYTES = 2_000_000
IGNORED = frozenset({
    ".git", ".hg", ".svn", ".tox", ".nox", ".venv", "venv", "node_modules",
    "dist", "build", "vendor", "__pycache__", ".next", ".cache", "target",
})


class PathProblem(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def kind(path: Path) -> str:
    """Inspect one entry whose parent was already checked. Never follow it."""
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return "missing"
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        return "link"  # Includes Windows junctions and other reparse points.
    if stat.S_ISDIR(info.st_mode):
        return "dir"
    if stat.S_ISREG(info.st_mode):
        return "file"
    return "special"


def checked_root(directory: str | Path) -> Path:
    try:
        root = Path(directory).resolve(strict=True)
        if kind(root) == "dir":
            return root
    except (OSError, RuntimeError, ValueError):
        pass
    raise ValueError("expected an accessible project directory")


def safe_name(name: str) -> bool:
    if not name or name in {".", ".."} or any(c in name for c in "/\\:\x00"):
        return False
    if os.name == "nt":
        if name.endswith((" ", ".")) or re.match(
            r"(?i)^(?:aux|con|prn|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³]) *(?:\.|$)", name
        ):
            return False
    return True


def local_path(root: Path, base: Path, name: str, *, repo_absolute: bool = False) -> Path:
    """Resolve slash-separated paths in order, checking parents before probing children."""
    if name.startswith(("//", "\\", "~/")) or re.match(r"(?i)^(?:file:|[a-z]:)", name):
        raise PathProblem("machine-link")
    if name.startswith("/"):
        if not repo_absolute:
            raise PathProblem("outside-root")
        base = root
    current = base
    previous = "dir"
    for component in name.split("/"):
        if not component:
            continue
        if previous != "dir":
            raise PathProblem("missing-link")
        if component == ".":
            continue
        if component == "..":
            if current == root:
                raise PathProblem("outside-root")
            current = current.parent
            continue
        if not safe_name(component):
            raise PathProblem("invalid-path")
        current = current / component
        previous = kind(current)
        if previous in {"link", "special"}:
            raise PathProblem("skipped-link")
    if name.endswith("/") and previous == "file":
        raise PathProblem("missing-link")
    return current


def read_text(path: Path) -> str:
    """Caller is responsible for checking the path is a regular file."""
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise PathProblem("large-document")
    return data.decode("utf-8-sig")
