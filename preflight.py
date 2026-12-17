"""Local repository readiness checks; no network or script execution."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import unquote

def scan(root):
    root = Path(root).resolve()
    findings = []
    def add(path, code, severity, detail):
        findings.append(dict(path=str(path.relative_to(root)), code=code,
                             severity=severity, detail=detail))
    for path in sorted(root.glob("*.md")):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            add(path, "unreadable", "error", "Cannot read Markdown")
            continue
        for target in re.findall(r"\]\(([^)\s]+)\)", content):
            target = target.strip("<>")
            if re.match(r"(?i)^(file:|[a-z]:[\\/])", target):
                add(path, "machine-link", "error", target)
            elif not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:|^//|^#", target):
                local = unquote(target.split("#", 1)[0])
                candidate = (root / local.lstrip("/") if local.startswith("/") else path.parent / local).resolve()
                if not candidate.is_relative_to(root):
                    add(path, "outside-root", "error", target)
                elif not candidate.exists():
                    add(path, "missing-link", "error", target)
    manifest = root / "package.json"
    if manifest.is_file() and not manifest.is_symlink():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object")
        except (OSError, UnicodeError, ValueError):
            add(manifest, "invalid-manifest", "error", "Expected readable JSON object")
    for name in ("README.md", "LICENSE", "CONTRIBUTING.md", "AGENTS.md"):
        if not (root / name).is_file():
            add(root / name, "missing-guidance", "warning", name + " is absent")
    return findings

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(args.root)
    if not root.is_dir():
        parser.error("root must be an existing directory")
    findings = scan(root)
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        for f in findings:
            print(f"{f['severity']}: {f['path']}: {f['code']}: {f['detail']}")
        print(f"{len(findings)} finding(s)")
    return int(any(f["severity"] == "error" for f in findings))

if __name__ == "__main__":
    raise SystemExit(main())
