# CLI guide

Run `python preflight.py --help` from a source checkout. After `python -m pip install .` in a virtual environment, `repo-preflight` and `python -m preflight_repo` expose the same interface.

## Choose a check

| Question | Command |
| --- | --- |
| Which files load if I start in `api`? | `repo-preflight . --explain api` |
| Is a particular rule file fully available? | `repo-preflight . --explain api --require api/AGENTS.md` |
| Could the proposed change hide a guide? | `repo-preflight candidate --all-scopes --compare baseline` |
| What if our configured limit or fallback order differs? | `repo-preflight . --explain api --budget 65536 --fallback TEAM.md --fallback RULES.md` |
| Are local links and guidance references intact? | `repo-preflight . --exclude 'docs/generated/*' --strict` |

The first positional argument is the project root and defaults to the current directory. Both checkouts are resolved from the calling directory. Use root-relative paths for `--explain` and `--require`. The latter is repeatable.

## How project coverage works

1. Supply the same project root Codex would use. Preflight walks the path from there to the launch directory, including both endpoints.
2. At each directory the first regular file wins, in order of `AGENTS.override.md`, `AGENTS.md`, then any `--fallback` filenames in the order supplied. The other candidates in that directory are shadowed.
3. Start with a single shared budget of 32,768 bytes. Read at most the remaining bytes from each selected file. Whitespace-only prefixes contribute zero. A blank override can still shadow its sibling.
4. Count bytes as stored, including CRLF line endings. A cutoff may split a UTF-8 character. The first cut line is one plus the number of LF bytes in the prefix.

The budget can be 0 through 2,000,000 bytes. Pass the value of your `project_doc_max_bytes` explicitly if it differs. Use plain filenames for `--fallback`. Preflight refuses linked or special guidance files and paths outside the project.

| State | What to check |
| --- | --- |
| `loaded` | All bytes fit. Review the actual wording separately. |
| `shadowed` | Look at `hidden_by` to find the higher-priority file. |
| `empty` | A selected file contains only whitespace or zero bytes. |
| `truncated` | The file extends beyond the remaining budget. Check `first_cut_line`. |
| `skipped` | An earlier file used the budget or it was set to zero. |
| `absent` | A file exists on only one side of a comparison. |

### Comparing changes

`--compare` flags an instruction file that previously contributed bytes and now contributes none, a complete file that becomes partial, or a partial file whose loaded prefix shrinks further. A shorter edit that still loads in full passes. Replacing a guide with a higher-priority file is a change worth reviewing even if deliberate. A newly added partial guide can be caught with `--strict`.

`--all-scopes` finds directories containing candidate files in either checkout. This covers every point where inherited instructions can change, subject to the exclusions below. Removing a guide from a surviving directory counts as lost coverage. Removing the entire directory is listed separately. New directories have no earlier coverage to lose. Use `--explain` to check a particular path that exists on both sides, including a directory without its own file.

### What this models

The model follows the [Codex guide](https://developers.openai.com/codex/guides/agents-md/) and [project instruction loader](https://github.com/openai/codex/blob/6917ab0a79a48140416f18268e0221dd44b5cd62/codex-rs/core/src/agents_md.rs). Reports about [cumulative limits](https://github.com/openai/codex/issues/37956) and [empty overrides](https://github.com/openai/codex/issues/54755) illustrate the failure modes.

Preflight assumes a single trusted local project with the supplied root and options. It does not load global instructions, parse Codex configuration, infer nested repository boundaries, emulate sandboxes or consult an agent. Coverage measures file selection and byte counts. Equal-length edits, rule conflicts and behavior at runtime need separate review.

## Documentation scan

Omit both guidance modes to scan local Markdown and `package.json` files.

| Finding | Trigger and possible fix |
| --- | --- |
| `machine-link`, `outside-root`, `invalid-path` | Use a project-relative destination and check escaping and encoding. |
| `missing-link` | Check the file or directory relative to the document. A leading slash starts at the project root. |
| `missing-import`, `import-cycle` | Check direct `@path.md` references in `CLAUDE.md`. Break cycles among scanned `CLAUDE.md` files. |
| `invalid-manifest` | Provide a UTF-8 JSON object with unique keys and string-valued entries in `scripts`. |
| `missing-script` | Check the closest scanned package manifest or clarify the working directory. This is a warning. |
| `missing-guidance` | Check root README, license, contribution instructions and project guidance. This is a warning. |
| `unreadable`, `large-document`, `skipped-link` | Check access, encoding, size or linked files. The last two are warnings. |

The link scanner handles common single-line Markdown links, images, reference definitions, angle brackets, balanced parentheses, escapes and percent-encoding. It ignores inline code, fenced examples, comments, remote URLs, queries and fragments. It does not validate headings, HTML links, rendered site routes or every CommonMark construct.

In `AGENTS.md`, `AGENTS.override.md` and `CLAUDE.md`, a standalone `npm run lint` in inline code or a shell fence is checked against the nearest scanned `package.json`. The same form works with pnpm, Yarn and Bun. Shell expansion, chained commands and workspace routing are out of scope. Without a manifest there is no script warning. Claude import checks cover direct Markdown paths and escaped spaces. They do not expand arbitrary imported documents or personal settings.

### File selection

Both recursive modes skip dependency, build and metadata directories named `.git`, `.hg`, `.svn`, `.tox`, `.nox`, `.venv`, `venv`, `node_modules`, `dist`, `build`, `vendor`, `__pycache__`, `.next`, `.cache` or `target`. They do not consult `.gitignore`. Use `--explain` for an explicit scope inside a normally skipped folder.

For documentation scans, repeat `--exclude` with case-sensitive shell patterns matched against full root-relative paths using forward slashes. A star can match slashes. Excluding a directory prunes its contents. Link targets and root guidance presence can still be checked. Markdown above 2,000,000 bytes produces a warning. Oversized manifests produce an error.

## Output and automation

- **0** means the selected checks passed. Warnings are allowed unless `--strict` is set.
- **1** means a scan error, coverage loss, unmet requirement or strict-mode warning. For guidance, strict mode rejects no usable guidance, empty winners, truncation or skipped files. Shadowing alone is allowed.
- **2** means an invalid request or a check that could not run. Diagnostics go to standard error.

`--json` preserves the scan array with `path`, `code`, `severity` and `detail`. Text output includes source line numbers where available. A single guidance report contains `directory`, `budget`, `used`, `remaining`, `sources`, `changes`, `unmet` and `failed`. Each change identifies the two states, loaded byte counts and a `loss` flag. An inventory wraps these reports in `reports` alongside `removed_directories` and an overall `failed` flag.

The original `from preflight import scan` works in a source checkout. Installed packages expose `from preflight_repo import scan, trace, compare`. See [tests](../tests/test_context.py) for concrete return values.

[Back to Preflight](../README.md) · [GitHub Action](action.md) · [Validation](validation.md)
