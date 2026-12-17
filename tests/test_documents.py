import json
import os
from pathlib import Path
import tempfile
import unittest

from preflight_repo import scan
from preflight_repo.checks import check


class DocumentChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ["README.md", "LICENSE", "CONTRIBUTING.md", "AGENTS.md"]:
            self.put(name, "Synthetic document\n")

    def put(self, name, contents):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents.encode() if isinstance(contents, str) else contents)

    def codes(self, **opts):
        return [f["code"] for f in scan(self.root, **opts)]

    def test_readme_example_next_to_real_link(self):
        self.put("README.md", "Example `[guide](file:///C:/project/guide.md)`\n"
                 "More ``[x](nope)`` and [real](other.md)")
        findings = check(self.root)
        self.assertEqual([(f.code, f.line, f.detail) for f in findings],
                         [("missing-link", 2, "other.md")])

    def test_fences_with_different_widths(self):
        self.put("d.md", "~~~~md\n[x](bad)\n~~~\n[x](bad)\n~~~~~\n"
                 "[x](absent)\n```\n[x](ignored)")
        self.assertEqual(self.codes(), ["missing-link"])

    def test_multiline_comments(self):
        self.put("d.md", "<!-- [x](none)\n[x](none2) -->[doc](README.md)")
        self.assertEqual(self.codes(), [])

    def test_comment_marker_inside_code_does_not_hide_next_link(self):
        self.put("README.md", "Use `<!--` to start a comment. [example](bad.md)")
        self.assertEqual(self.codes(), ["missing-link"])

    def test_only_real_destination_pairs_and_nested_images(self):
        self.put("guide.md", r"](x) \[literal](y) [![item](missing.png)](missing.md)")
        self.assertEqual([f["detail"] for f in scan(self.root)], ["missing.md", "missing.png"])

    def test_nested_parentheses_spaces_queries_and_anchors(self):
        self.put("docs/a (1).md", "")
        self.put("docs/index.md", r"""
[one](<a (1).md> "label")
[two](a%20(1).md?raw=true#here)
[three](a%20\(1\).md)
[four](/README.md)
![img](../README.md 'sample')
[five](#anchor) [six](?query)
[seven](../) [eight](http://localhost/file)
[badge](//cdn.example.org/img)
""")
        self.assertEqual(self.codes(), [])

    def test_references_use_the_document_directory(self):
        self.put("docs/index.md", "[ok]: ../LICENSE\n[bad]: missing 'title'")
        self.assertEqual(self.codes(), ["missing-link"])

    def test_windows_and_percent_encoded_paths(self):
        self.put("guide.md", r"[a](C:\example\folder) [b](file://host/abc) "
                 r"[c](%2E%2E/outside) [d](%43%3A%2Fguide) [e](%00)")
        self.assertCountEqual(self.codes(), ["machine-link"] * 3 + ["outside-root", "invalid-path"])

    def test_bad_encoding_does_not_stop_other_checks(self):
        self.put("README.md", b"\xff")
        self.put("guide.md", "[x](%FF)")
        self.assertCountEqual(self.codes(), ["unreadable", "invalid-path"])

    def test_excluded_subtrees(self):
        for base in ["dist", ".git", ".venv", "vendor", "cache/auto", "docs", "temp"]:
            self.put(base + "/index.md", "[x](gone)")
        self.assertEqual(self.codes(exclude=("cache/*", "temp")), ["missing-link"])

    def test_limits(self):
        self.put("README.md", b"A" * 2_000_001)
        self.put("package.json", b" " * 2_000_000 + b"{}")
        self.assertCountEqual(self.codes(), ["large-document", "invalid-manifest"])

    def test_bad_manifests(self):
        for value in ["[]", "{", "null", '{"k": NaN}', '{"x": 1, "x": 2}',
                      '{"scripts": []}', '{"scripts": {"ok": null}}', "[" * 2000]:
            with self.subTest(value=value[:20]):
                self.put("web/package.json", value)
                self.assertEqual(self.codes(), ["invalid-manifest"])

    def test_nearest_manifest_and_command_subset(self):
        self.put("package.json", '{"scripts":{"test":"exit 1"}}')
        self.put("ui/package.json", '{"scripts":{"lint":"exit 1"}}')
        self.put("ui/src/AGENTS.md",
                 "Run `npm run test`, then `pnpm run lint`\n"
                 "```sh\n$ bun run lint\nyarn run lint -- --fix\n```\n"
                 "Skip `npm run build --workspace x` and `npm run $VAR`.")
        findings = check(self.root)
        self.assertEqual(len(findings), 1)
        self.assertEqual((findings[0].severity, findings[0].code), ("warning", "missing-script"))
        self.assertIn("ui/package.json", findings[0].detail)

    def test_no_manifest_is_not_a_script_error(self):
        self.put("AGENTS.md", "Use `npm run lint`.")
        self.assertFalse(self.codes())

    def test_no_script_execution_or_writes(self):
        sentinel = self.root / "executed"
        script = f'python -c "open({str(sentinel)!r},\'w\')"'
        self.put("package.json", json.dumps({"scripts": {"test": script, "prepare": script}}))
        self.put("AGENTS.md", "Run `npm run test`.")
        before = {p: p.read_bytes() for p in self.root.iterdir()}
        self.assertEqual(self.codes(), [])
        self.assertFalse(sentinel.exists())
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})

    def test_claude_direct_imports(self):
        self.put("Design Docs/style.md", "ok")
        self.put("CLAUDE.md", r"""
- Include @Design\ Docs/style.md
- Read @no/file.md.
- Email person@example.md and ignore `@untracked.md`
- Outside @../secret.md
""")
        self.assertCountEqual(self.codes(), ["missing-import", "outside-root"])

    def test_import_cycle(self):
        self.put("CLAUDE.md", "@web/CLAUDE.md")
        self.put("web/CLAUDE.md", "@../CLAUDE.md")
        self.assertEqual(self.codes(), ["import-cycle"])

    def test_alternative_guidance_names(self):
        for old, new in [("LICENSE", "LICENSE.txt"), ("README.md", "README.rst"),
                         ("AGENTS.md", "AGENTS.override.md"),
                         ("CONTRIBUTING.md", ".github/CONTRIBUTING.md")]:
            (self.root / old).unlink()
            self.put(new, "ok")
        self.assertEqual(self.codes(), [])

    def test_links_are_not_traversed(self):
        with tempfile.TemporaryDirectory() as outside:
            (Path(outside) / "secret.md").write_bytes(b"[x](not-scanned)")
            try:
                (self.root / "dir").symlink_to(outside, target_is_directory=True)
                (self.root / "loop").symlink_to("loop")
            except OSError as error:
                self.skipTest(str(error))
            self.put("README.md", "[doc](dir/secret.md) [loop](loop)")
            self.assertEqual(self.codes(), ["skipped-link", "skipped-link"])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX FIFO")
    def test_special_files_are_not_read(self):
        os.mkfifo(self.root / "note.md")
        self.put("README.md", "[note](note.md)")
        self.assertEqual(self.codes(), ["skipped-link"])

    def test_json_contract_and_stable_order(self):
        self.put("z.md", "[x](bad)")
        self.put("a.md", "[y](other)")
        results = scan(self.root)
        self.assertEqual(results, scan(self.root))
        self.assertEqual([f["path"] for f in results], ["a.md", "z.md"])
        self.assertEqual(set(results[0]), {"path", "code", "severity", "detail"})
