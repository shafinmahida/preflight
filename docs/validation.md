# Replaying changes in project instructions

A useful coverage check needs to handle both sides of a boundary. If the parent grows and every rule still fits, the check should pass. Once a nested rule is cut off, it should identify the affected file.

## A real edit with two different budgets

In [vercel/ai, commit 9ac7137](https://github.com/vercel/ai/commit/9ac71377d3c8589d6b57a1f11e87c3ab2f8e8264), the root `AGENTS.md` grew by 560 bytes. The [docs guide](https://github.com/vercel/ai/blob/9ac71377d3c8589d6b57a1f11e87c3ab2f8e8264/apps/docs/AGENTS.md) stayed byte-for-byte identical. We checked those files against the [parent revision](https://github.com/vercel/ai/tree/8e609bb730a08095a79ec409f88ce566ab476ef2) with `apps/docs` as the launch directory.

| Measurement | Parent | Edited |
| --- | ---: | ---: |
| Root file | 17,153 B | 17,713 B |
| Docs file | 3,584 B | 3,584 B |
| Total | 20,737 B | 21,297 B |
| Docs bytes loaded at 32,768 B | 3,584 | 3,584 |
| Docs bytes loaded at 21,000 B | 3,584 | 3,287 |

**The default comparison passes.** At the smaller limit the docs file loses 297 bytes, beginning on line 53. We chose 21,000 bytes to exercise the boundary. The example makes no claim about Vercel’s configuration or a defect in the AI SDK.

### Reproduce the comparison

The [small offline example](../README.md#the-change-a-diff-misses) requires only Python. For this optional replay, start at the Preflight checkout root with Bash, Git and curl. The download step fetches four Markdown files from pinned revisions into a temporary directory. The commands verify Git blob IDs before reading the files with Preflight.

```bash
(
  set -eu
  work=$(mktemp -d)
  trap 'rm -rf -- "$work"' EXIT
  fetch_pair() {
    folder="$work/$1"
    url="https://raw.githubusercontent.com/vercel/ai/$2"
    mkdir -p "$folder/apps/docs"
    curl -fsSL "$url/AGENTS.md" -o "$folder/AGENTS.md"
    curl -fsSL "$url/apps/docs/AGENTS.md" -o "$folder/apps/docs/AGENTS.md"
    test "$(git hash-object --no-filters "$folder/AGENTS.md")" = "$3"
    test "$(git hash-object --no-filters "$folder/apps/docs/AGENTS.md")" = c428e1fa12f54bea02801b98af06134807c00f7b
  }
  fetch_pair before 8e609bb730a08095a79ec409f88ce566ab476ef2 f50c14eae62d49c287d157b67fa9f7d5099020b6
  fetch_pair after 9ac71377d3c8589d6b57a1f11e87c3ab2f8e8264 d9d761268d4dadad414b2b05ed9057a417631751
  args=("$work/after" --explain apps/docs --compare "$work/before")
  python preflight.py "${args[@]}"
  status=0
  python preflight.py "${args[@]}" --budget 21000 || status=$?
  test "$status" = 1
)
```

The stress run includes this line.

```text
LOSS  apps/docs/AGENTS.md  loaded (3584 B) -> truncated (3287 B)
```

## Additional public layouts

We also checked the following project guidance files at pinned Git revisions. The figures count only the selected files on each path, with the default 32,768-byte limit. A new launch directory always starts with a fresh budget.

| Public snapshot | Launch directory | Loaded | Remaining |
| --- | --- | ---: | ---: |
| [agentsmd/agents.md](https://github.com/agentsmd/agents.md/tree/d001185d792eb6402a58e4cbef1c228b309ec25d) | `.` | 2,031 | 30,737 |
| [openai/openai-agents-python](https://github.com/openai/openai-agents-python/tree/bbd14130480597d42f2e64c7cab10ddc4c2cbe3c) | `.` | 16,627 | 16,141 |
| [openai/openai-agents-js](https://github.com/openai/openai-agents-js/tree/92f775a3747aeae55f228903700a067b376b5b8b) | `.` | 23,928 | 8,840 |
| [openai/codex](https://github.com/openai/codex/tree/83086188ae0614bd882818ff1aa23f3194962012) | `codex-rs/exec-server/src/sandbox_integrity` | 2,721 | 30,047 |
| [openai/codex](https://github.com/openai/codex/tree/83086188ae0614bd882818ff1aa23f3194962012) | `codex-rs/tui/src/bottom_pane` | 564 | 32,204 |
| [vercel/ai](https://github.com/vercel/ai/tree/a32f3bdae5379c4939a747f5ff2a3cb42ce38d7d) | `apps/playground` | 18,392 | 14,376 |
| [vercel/ai](https://github.com/vercel/ai/tree/a32f3bdae5379c4939a747f5ff2a3cb42ce38d7d) | `packages/ai` | 18,796 | 13,972 |

To verify a row, use a checkout at the linked revision with original line endings and run `python preflight.py /path/to/checkout --explain DIRECTORY --json`. Compare `used` and `remaining` with the table.

Only public instruction files were sampled. No project code was run and no live agent was queried. These are compatibility examples. They provide no evidence of adoption or endorsement by the projects.

## Regression suite

Run `python -m unittest discover -s tests -v` from this repository. The offline suite covers the [selection model](../tests/test_context.py), [document parser](../tests/test_documents.py), [CLI and exit codes](../tests/test_cli.py) and [original scan interface](../tests/test_preflight.py). [CI](https://github.com/shafinmahida/preflight/actions/workflows/ci.yml) tests Linux, macOS and Windows, including a separate wheel installation job. Platform-specific filesystem tests may be skipped where unavailable.

[Back to Preflight](../README.md)
