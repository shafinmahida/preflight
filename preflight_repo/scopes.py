"""Discover directory-specific project instructions in one or two checkouts."""

from __future__ import annotations

import os
from pathlib import Path

from .context import BUILTINS
from .paths import IGNORED, PathProblem, kind, local_path


def discover(root: Path, fallbacks: tuple[str, ...]) -> set[str]:
    """Find the directories where inherited guidance can change."""
    names = {os.path.normcase(name) for name in (*BUILTINS, *fallbacks)}
    result = set()

    def failed(error: OSError):
        raise error  # Never claim a complete inventory after a failed directory listing.

    for directory, dirs, files in os.walk(root, onerror=failed, followlinks=False):
        folder = Path(directory)
        if names.intersection(map(os.path.normcase, files + dirs)):
            result.add(folder.relative_to(root).as_posix())
        dirs[:] = [name for name in dirs if name not in IGNORED
                   and kind(folder / name) == "dir"]
    return result


def present(root: Path, directory: str) -> bool:
    try:
        return kind(local_path(root, root, directory)) == "dir"
    except PathProblem as exc:
        if exc.code == "missing-link":
            return False
        raise ValueError("cannot compare a linked or unsupported directory") from exc
