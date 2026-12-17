# Roadmap

Current behavior is documented in the [CLI guide](docs/guide.md). These proposals need testing and user feedback.

| Question | How to evaluate it |
| --- | --- |
| Which Markdown constructs still cause false positives? | Turn small, redacted examples into paired pass and fail tests, starting with multiline links and nested lists. |
| Where do modeled results diverge from actual Codex sessions? | Compare synthetic layouts against specific Codex versions and report configuration differences separately. |
| How should intentional override replacements be reviewed? | Test a narrowly scoped exception against both deliberate substitutions and accidental loss in sibling directories. |

[Share a reproduction](CONTRIBUTING.md) if one of these affects your project.
