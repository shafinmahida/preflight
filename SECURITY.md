# Security and privacy

Use a stable checkout you are allowed to inspect. For third-party repositories, run a trusted installation of Preflight from outside the target directory. Avoid installing code from an unreviewed checkout.

## What the checks read

- Guidance modes examine instruction filenames and byte prefixes. They report paths, selection and sizes without quoting the instructions.
- The documentation scan reads local Markdown and package manifests. Findings can contain file paths, link destinations, import paths and script names. Redact them before sharing logs.
- The scanner does not fetch URLs, install dependencies, run project scripts or load configuration from the project. It skips linked subtrees and special files in recursive scans. Explicit project roots are resolved first.

Preflight cannot isolate hostile code, guarantee safety during concurrent filesystem changes, find secrets or prove that an agent will obey instructions. The per-file limits do not bound total CPU or memory for a very large checkout. Use an isolated runner with resource limits for untrusted inputs.

## Report a concern

Use **Security → Report a vulnerability** on GitHub when available. Otherwise open a minimal issue requesting a private contact method. Keep sensitive details, reproduction payloads, credentials and client files out of public issues.
