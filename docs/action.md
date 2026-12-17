# Check project guidance on pull requests

Save this workflow as `.github/workflows/guidance.yml` in the project you maintain. It compares the proposed merge with the pull request’s exact base commit. Each checkout lives beside the other, so the scanner cannot mistake the baseline for a subproject.

```yaml
name: Project guidance
on: pull_request
permissions:
  contents: read

jobs:
  guidance:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          path: candidate
          persist-credentials: false
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          path: baseline
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: '3.12'
      - uses: shafinmahida/preflight@55cef8f68a14ea581383094a60f3479c6ef3d6e8
        with:
          root: candidate
          compare: baseline
          all-scopes: 'true'
```

The action exits 1 when an instruction file loses coverage. For example, a new override might intentionally replace an old guide. Review the replacement and the reported file before accepting that change. An unchanged, already truncated file is advisory by default.

## Protect one essential file

If the project must always load `api/AGENTS.md` in full, use one checkout and this step after Python setup. Omit `path: candidate` on the checkout so it lands in the workspace root.

```yaml
- uses: shafinmahida/preflight@55cef8f68a14ea581383094a60f3479c6ef3d6e8
  with:
    directory: api
    require: api/AGENTS.md
    strict: 'true'
```

## Inputs

| Input | Default | Meaning |
| --- | --- | --- |
| `root` | `.` | Checkout to inspect, relative to the workspace |
| `directory` | `.` | Launch directory relative to `root` |
| `all-scopes` | `'false'` | Discover directories in both trees. Omit `directory` and `require` in this mode. |
| `compare` | empty | Baseline checkout relative to the workspace |
| `budget` | `'32768'` | Byte budget applied separately to each launch directory |
| `require` | empty | One root-relative path that must load completely |
| `strict` | `'false'` | Also fail on empty, partially read or skipped instructions |

The [composite action](../action.yml) needs Bash and Python 3.10+. Workflow setup downloads the pinned actions, Python and your checkouts. The check itself reads local files and prints path and byte metadata. It never installs packages from either project. Avoid privileged triggers or secrets when reviewing third-party code.

For multiple required files, configured fallbacks, JSON output or the Markdown scan, use the [CLI](guide.md). The project’s own [CI workflow](../.github/workflows/ci.yml) exercises both action modes.
