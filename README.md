# Preflight

[![Tests](https://github.com/shafinmahida/preflight/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shafinmahida/preflight/actions/workflows/ci.yml) · [CLI guide](docs/guide.md) · [GitHub Action](docs/action.md) · [Validation](docs/validation.md) · [Apache 2.0](LICENSE)

**Find the `AGENTS.md` instructions a pull request would cut off.** Preflight compares two checkouts, finds the affected folders and shows the first line that no longer fits in Codex’s project instruction budget.

It runs locally with Python 3.10+ and no runtime dependencies. No API key, agent session or network access is needed for the checks.

## The change a diff misses

Imagine adding a paragraph to the root guide. The [API team’s file](examples/after/api/AGENTS.md) is unchanged, but its second line tells contributors how to handle production tokens. Will that line still load?

The [before](examples/before/AGENTS.md) and [after](examples/after/AGENTS.md) examples use a **128-byte limit** so the effect fits on screen. The default is 32,768 bytes.

![The 35-byte root leaves room for all 82 API bytes. A 107-byte root leaves room for just 21.](docs/coverage.svg)

Try it from a checkout. The last command deliberately exits with status 1.

```sh
git clone https://github.com/shafinmahida/preflight.git
cd preflight
python preflight.py examples/after --all-scopes --compare examples/before --budget 128
```

The affected folder appears in the output.

```text
Project guidance for api
  loaded     AGENTS.md  (107/107 B)
  truncated  api/AGENTS.md  (21/82 B, cut at line 2)
128/128 bytes used, 0 left
change  AGENTS.md  loaded (35 B) -> loaded (107 B)
LOSS  api/AGENTS.md  loaded (82 B) -> truncated (21 B)
2 scopes checked, 1 failed
```

**Restore the missing line.** Shorten the root guide by 61 bytes, move unrelated rules closer to the teams that use them, or increase the configured limit. Check the shorter version with `python preflight.py examples/before --explain api --budget 128 --require api/AGENTS.md`. It exits 0.

## Check your project

From the Preflight checkout, install into a virtual environment with `python -m pip install .` or keep using `python preflight.py` directly. Run these examples from your own repository after installation.

```sh
# Find every directory that introduces local guidance.
repo-preflight . --all-scopes

# Show which guides apply when starting in packages/web.
repo-preflight . --explain packages/web --require packages/web/AGENTS.md

# Compare against another checkout of the same project.
repo-preflight . --all-scopes --compare ../base --json

# Check Markdown links, package scripts, CLAUDE.md imports and project files.
repo-preflight . --strict
```

The [pull request workflow](docs/action.md) checks two trees without executing their scripts. Use it to flag new losses even if the project already has some long guides.

## What the result means

Preflight models the project files selected from a specified root to a working directory. It identifies shadowed files, empty overrides, partial reads and skipped guides. A complete read cannot tell you whether a model will follow a rule. User-level instructions, trust settings and live sessions are outside the model.

[See how the model works](docs/guide.md) or [replay a real change in two public AI SDK snapshots](docs/validation.md). The latter includes a passing default run and a smaller-budget stress test.

## Development

Run `python -m unittest discover -s tests`. The suite uses synthetic projects and needs no network. For a false positive or missed check, please share a small, safe reproduction using the [contribution guide](CONTRIBUTING.md).

[Changes](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Security](SECURITY.md) · [Project instructions](AGENTS.md)
