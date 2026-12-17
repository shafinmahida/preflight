# Contributing to Preflight

The most useful bug report is the smallest example that changes the result.

1. Check the [documented limits](docs/guide.md).
2. Use a temporary directory and replace all content with synthetic text. Keep byte counts, whitespace and newlines if the bug depends on them.
3. Share the exact command, Preflight and Python versions, operating system, expected result, actual result and exit code. For a comparison, include both layouts.

Use [GitHub Issues](https://github.com/shafinmahida/preflight/issues/new/choose) for ordinary bugs. Follow the [security policy](SECURITY.md) for sensitive concerns.

## Work from source

A checkout and Python 3.10+ are sufficient. Run the baseline before changing code.

```sh
python -m unittest discover -s tests
python preflight.py . --strict
python preflight.py . --all-scopes --strict
```

Keep checks local and read-only. Never execute instructions, scripts or imports from a scanned project. Preserve the default scan JSON fields. For a new rule, add a failing example and a nearby case that should pass. Run the commands again and update the [CLI guide](docs/guide.md).

## Review a change

Explain the user-visible problem, the expected output and any potential false positives. Link a related report if one exists. Keep secrets, proprietary code, live tokens and personal paths out of examples.

The [workflow](.github/workflows/ci.yml) runs the tests and action on three operating systems and installs a wheel in a separate job. For packaging changes, build a wheel with `python -m pip wheel --no-deps --wheel-dir dist .`. Install it in a fresh virtual environment and run `repo-preflight --version` from outside the checkout.
