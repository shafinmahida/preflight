"""Check a repository or trace the project instructions seen from a directory."""

from __future__ import annotations

import argparse
import json
import os

from . import __version__
from .checks import check
from .context import DEFAULT_BUDGET, compare, missing, trace, validate
from .paths import PathProblem, checked_root, local_path
from .scopes import discover, present


def _display(value: str) -> str:
    # Avoid terminal controls and line breaks in untrusted paths and link destinations.
    return json.dumps(value, ensure_ascii=True)[1:-1].replace("\\\\", "\\")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", nargs="?", default=".", help="project root (default: .)")
    parser.add_argument("--version", action="version", version=f"repo-preflight {__version__}")
    parser.add_argument("--json", action="store_true", help="print machine-readable results")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                        help="skip a root-relative path pattern during scans (repeatable)")
    group = parser.add_argument_group("Codex project guidance")
    mode = group.add_mutually_exclusive_group()
    mode.add_argument("--explain", metavar="DIR", help="trace a root-relative working directory")
    mode.add_argument("--all-scopes", action="store_true",
                      help="find each directory with project instructions in either tree")
    group.add_argument("--budget", type=int, metavar="BYTES",
                       help=f"cumulative limit (default: {DEFAULT_BUDGET})")
    group.add_argument("--fallback", action="append", default=[], metavar="NAME",
                       help="extra candidate filename in priority order (repeatable)")
    group.add_argument("--require", action="append", default=[], metavar="FILE",
                       help="fail unless this root-relative file loads in full (repeatable)")
    group.add_argument("--compare", metavar="BASE",
                       help="fail on lost coverage compared with another checkout")
    return parser


def _requirements(root, args):
    required = []
    for path in args.require:
        try:
            relative = local_path(root, root, path.replace(os.sep, "/")).relative_to(root)
        except PathProblem as exc:
            if exc.code == "missing-link":
                required.append(path)
                continue
            raise ValueError("required files must be local project paths") from exc
        required.append(relative.as_posix())
    return required


def _report(root, directory, baseline, args) -> dict:
    budget = DEFAULT_BUDGET if args.budget is None else args.budget
    fallbacks = tuple(args.fallback)
    result = trace(root, directory, budget=budget, fallbacks=fallbacks)
    changes = []
    if baseline is not None:
        before = trace(baseline, directory, budget=budget, fallbacks=fallbacks)
        changes = compare(before, result)
    unmet = missing(result, _requirements(root, args))
    warning = not result.used or any(
        s.state in {"truncated", "skipped", "empty"} for s in result.sources
    )
    failed = bool(unmet) or any(c["loss"] for c in changes) or (args.strict and warning)
    return {**result.report(), "changes": changes, "unmet": unmet, "failed": failed}


def _show(report: dict):
    print(f"Project guidance for {_display(report['directory'])}")
    for item in report["sources"]:
        label = f"{item['loaded']}/{item['size']} B" if not item["hidden_by"] else (
            f"by {_display(item['hidden_by'])}"
        )
        if item["first_cut_line"]:
            label += f", cut at line {item['first_cut_line']}"
        print(f"  {item['state']:10} {_display(item['path'])}  ({label})")
    print(f"{report['used']}/{report['budget']} bytes used, {report['remaining']} left")
    if not report["used"]:
        print("No project instructions loaded.")
    for change in report["changes"]:
        kind = "LOSS" if change["loss"] else "change"
        print(f"{kind}  {_display(change['path'])}  "
              f"{change['before']} ({change['before_bytes']} B) -> "
              f"{change['after']} ({change['after_bytes']} B)")
    for filename in report["unmet"]:
        print(f"Required file did not load in full: {_display(filename)}")


def _explain(args) -> int:
    root = checked_root(args.root)
    base = checked_root(args.compare) if args.compare is not None else None
    if not args.all_scopes:
        result = _report(root, args.explain.replace(os.sep, "/"), base, args)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _show(result)
        return int(result["failed"])

    # Validate options even for a project without any instruction files.
    fallbacks = tuple(args.fallback)
    validate(DEFAULT_BUDGET if args.budget is None else args.budget, fallbacks)
    directories = discover(root, fallbacks)
    if base is not None:
        directories.update(discover(base, fallbacks))
    reports, removed = [], []
    for directory in sorted(directories):
        if not present(root, directory):
            removed.append(directory)
            continue
        baseline = base if base and present(base, directory) else None
        reports.append(_report(root, directory, baseline, args))
    failed = any(r["failed"] for r in reports) or (args.strict and not reports)
    if args.json:
        print(json.dumps({"reports": reports, "removed_directories": removed,
                          "failed": failed}, indent=2))
    else:
        for report in reports:
            _show(report)
        for directory in removed:
            print(f"Directory removed: {_display(directory)}")
        print(f"{len(reports)} scopes checked, {sum(r['failed'] for r in reports)} failed")
        if not reports:
            print("No instruction files found.")
    return int(failed)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.explain is not None or args.all_scopes:
            if args.all_scopes and args.require:
                parser.error("--require needs one --explain DIR")
            if args.exclude:
                parser.error("--exclude only applies to documentation scans")
            return _explain(args)
        if args.budget is not None or args.require or args.compare is not None or args.fallback:
            parser.error("--budget, --fallback, --require and --compare need a guidance mode")
        findings = check(args.root, exclude=tuple(args.exclude))
        if args.json:
            print(json.dumps([f.record() for f in findings], indent=2))
        else:
            for item in findings:
                location = _display(item.path) + (f":{item.line}" if item.line else "")
                print(f"{item.severity}: {location}: {item.code}: {_display(item.detail)}")
            print(f"{len(findings)} finding(s)")
        return int(any(args.strict or item.severity == "error" for item in findings))
    except ValueError as error:
        parser.error(str(error))
    except OSError:
        parser.error("cannot read project files, check paths and permissions")


if __name__ == "__main__":
    raise SystemExit(main())
