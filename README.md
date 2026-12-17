# Preflight

[![Tests](https://github.com/shafinmahida/preflight/actions/workflows/ci.yml/badge.svg)](https://github.com/shafinmahida/preflight/actions/workflows/ci.yml)

A local, dependency-free repository readiness checker for maintainers and coding agents.

Detects machine-specific Markdown links, missing local link targets, malformed package manifests and missing contributor or agent guidance. Never uploads source code or executes repository scripts.

## Quick start

Requires Python 3.10+.

```sh
git clone https://github.com/shafinmahida/preflight.git
cd preflight
python preflight.py /path/to/repository
python preflight.py /path/to/repository --json
python -m unittest discover -s tests
```

Exit codes: 0 = no errors, 1 = error findings, 2 = invalid input. Warnings are advisory. Checks nested Markdown and root package.json; skips common dependency/build directories, symlinked files and Markdown over 2 MB; external URLs and anchor fragments are not validated. Markdown detection is heuristic, not a complete parser.

## Status

Early-stage project. External adoption has not yet been established. Contributions and reproducible bug reports are welcome.

See [contributing](CONTRIBUTING.md) and [agent guidance](AGENTS.md).

## Example

A link such as `[guide](file:///C:/project/guide.md)` works only on its author's machine. Preflight reports it as `machine-link`. Replace it with a relative link to a tracked document.

## License

[Apache 2.0](LICENSE).
