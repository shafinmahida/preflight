# Changes

## 0.2.0 · 18 December 2026

### Project instructions

- Trace project guide selection, override precedence, custom fallback names and the first line cut off by a shared byte limit.
- Discover instruction directories in two checkouts. Distinguish a deleted guide from an entire deleted folder.
- Fail a check when a named file is incomplete or an edit reduces coverage. See the [comparison example](README.md#the-change-a-diff-misses).

### Documentation checks

- Ignore Markdown examples inside inline code, fences and comments. This fixes a [failed check on Preflight’s own README](https://github.com/shafinmahida/preflight/actions/runs/50159328404).
- Check reference destinations, nested manifests, simple package commands and direct Claude imports. Add repeatable exclusions and strict mode.
- Keep the four existing JSON fields for scan findings. Text output includes line numbers where available.

### Distribution

Install the Python package from source, run it as a module or use the [GitHub Action](docs/action.md). The original `python preflight.py` entry point still works from a checkout. The scanner now lives in `preflight_repo/`, so copy the full project if installing manually.
