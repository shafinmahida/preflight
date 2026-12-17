"""Model project guidance for a single, explicit Codex launch directory."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from .paths import MAX_BYTES, PathProblem, checked_root, kind, local_path, safe_name

DEFAULT_BUDGET = 32 * 1024
BUILTINS = ("AGENTS.override.md", "AGENTS.md")


@dataclass(frozen=True)
class Source:
    path: str
    state: str
    size: int
    loaded: int = 0
    first_cut_line: int | None = None
    hidden_by: str | None = None


@dataclass(frozen=True)
class Trace:
    directory: str
    budget: int
    sources: list[Source]

    @property
    def used(self) -> int:
        return sum(s.loaded for s in self.sources)

    def report(self) -> dict:
        return {**asdict(self), "used": self.used, "remaining": self.budget - self.used}


def _source(path: Path, name: str, remaining: int, winner: str | None) -> Source:
    size = path.stat().st_size
    if winner:
        return Source(name, "shadowed", size, hidden_by=winner)
    if not remaining:
        return Source(name, "skipped", size, first_cut_line=1)
    with path.open("rb") as stream:
        prefix = stream.read(min(size, remaining))
    cut = len(prefix) < size
    line = prefix.count(b"\n") + 1 if cut else None
    # Project discovery selects a file *before* testing it for whitespace.
    # A blank prefix contributes nothing, even when a lower-priority file exists.
    if not prefix.decode("utf-8", errors="replace").strip():
        return Source(name, "truncated" if cut else "empty", size, first_cut_line=line)
    return Source(name, "truncated" if cut else "loaded", size, len(prefix), line)


def validate(budget: int, fallbacks: tuple[str, ...]):
    if not 0 <= budget <= MAX_BYTES:
        raise ValueError(f"budget must be between 0 and {MAX_BYTES} bytes")
    if not all(safe_name(name) for name in fallbacks):
        raise ValueError("fallbacks must be plain filenames")


def trace(
    root: str | Path, directory: str = ".", *,
    budget: int = DEFAULT_BUDGET, fallbacks: tuple[str, ...] = (),
) -> Trace:
    """Return path and byte metadata only. No global files or config are read."""
    root = checked_root(root)
    validate(budget, fallbacks)
    try:
        cwd = local_path(root, root, directory)
    except PathProblem as exc:
        raise ValueError("use a relative directory inside the project without symlinks") from exc
    if not directory or kind(cwd) != "dir":
        raise ValueError("the launch directory must exist in each project")
    relative = cwd.relative_to(root)
    entries = []
    remaining = budget
    names = tuple(dict.fromkeys((*BUILTINS, *fallbacks)))
    for folder in [*reversed(relative.parents), relative]:
        winner = None
        for name in names:
            path = root / folder / name
            entry_type = kind(path)
            if entry_type in {"link", "special"}:
                raise ValueError("cannot model linked or special instruction files")
            if entry_type != "file":
                continue
            filename = path.relative_to(root).as_posix()
            source = _source(path, filename, remaining, winner)
            entries.append(source)
            remaining -= source.loaded
            winner = winner or filename
    return Trace(relative.as_posix(), budget, entries)


def compare(before: Trace, after: Trace) -> list[dict]:
    """Compare file coverage. Rewriting a file to be shorter is fine if it still fits."""
    if (before.directory, before.budget) != (after.directory, after.budget):
        raise ValueError("trace directory and budget must match")
    old = {s.path: s for s in before.sources}
    new = {s.path: s for s in after.sources}
    changes = []
    for path in sorted(old.keys() | new.keys()):
        a = old.get(path, Source(path, "absent", 0))
        b = new.get(path, Source(path, "absent", 0))
        if a == b:
            continue
        loss = a.loaded > 0 and (
            not b.loaded or (b.state == "truncated" and
                             (a.state == "loaded" or b.loaded < a.loaded))
        )
        changes.append({
            "path": path, "before": a.state, "after": b.state,
            "before_bytes": a.loaded, "after_bytes": b.loaded, "loss": loss,
        })
    return changes


def missing(trace_result: Trace, required: list[str]) -> list[str]:
    complete = {s.path for s in trace_result.sources if s.state == "loaded"}
    return sorted(set(required) - complete)
