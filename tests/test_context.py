"""Project instruction order and visibility across two checkouts."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from preflight_repo import compare, trace
from preflight_repo.context import missing


class ProjectTrace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "web/ui").mkdir(parents=True)
        self.guide = self.root / "AGENTS.md"
        self.child = self.root / "web/AGENTS.md"
        self.guide.write_bytes(b"abc\n")
        self.child.write_bytes(b"123\n456\n")

    def test_root_to_working_directory(self):
        (self.root / "web/ui/AGENTS.md").write_bytes(b"leaf")
        self.assertEqual([s.path for s in trace(self.root, "web/ui").sources],
                         ["AGENTS.md", "web/AGENTS.md", "web/ui/AGENTS.md"])
        self.assertEqual([s.path for s in trace(self.root).sources], ["AGENTS.md"])

    def test_shadow_is_local(self):
        (self.root / "web/AGENTS.override.md").write_bytes(b"xyz")
        result = trace(self.root, "web/ui")
        self.assertEqual(result.used, 7)
        self.assertEqual(result.sources[-1].state, "shadowed")
        self.assertEqual(result.sources[-1].hidden_by, "web/AGENTS.override.md")
        self.assertEqual(missing(result, ["AGENTS.md", "web/AGENTS.md"]), ["web/AGENTS.md"])

    def test_empty_override_claims_directory_but_no_budget(self):
        (self.root / "AGENTS.override.md").write_bytes(b" \n")
        result = trace(self.root, "web", budget=8)
        self.assertEqual([s.state for s in result.sources], ["empty", "shadowed", "loaded"])
        self.assertEqual(result.used, 8)

    def test_fallback_order_and_deduplication(self):
        for name in ["TEAM.md", "RULES.md"]:
            (self.root / "web/ui" / name).write_bytes(b"x")
        result = trace(self.root, "web/ui", fallbacks=("RULES.md", "TEAM.md", "RULES.md"))
        self.assertEqual(result.sources[2].path, "web/ui/RULES.md")
        self.assertEqual(result.sources[3].state, "shadowed")
        self.assertEqual(len(result.sources), 4)

    def test_bytes_and_crlf(self):
        self.guide.write_bytes("é\r\n".encode())
        result = trace(self.root, "web", budget=8)
        self.assertEqual(result.used, 8)
        self.assertEqual(result.sources[0].loaded, 4)
        self.assertEqual(result.sources[1].first_cut_line, 2)

    def test_mid_character_cut(self):
        self.guide.write_bytes("☕".encode())
        source = trace(self.root, budget=2).sources[0]
        self.assertEqual((source.state, source.loaded, source.first_cut_line),
                         ("truncated", 2, 1))

    def test_no_read_at_zero_budget(self):
        with patch.object(Path, "open", side_effect=AssertionError):
            result = trace(self.root, "web", budget=0)
        self.assertEqual(result.used, 0)
        self.assertTrue(all(s.state == "skipped" for s in result.sources))

    def test_exact_fit(self):
        result = trace(self.root, "web", budget=12)
        self.assertEqual(result.used, 12)
        self.assertEqual(result.sources[1].state, "loaded")
        self.assertIsNone(result.sources[1].first_cut_line)

    def test_parent_can_consume_everything(self):
        result = trace(self.root, "web", budget=4)
        self.assertEqual([s.state for s in result.sources], ["loaded", "skipped"])

    def test_truncated_whitespace(self):
        self.guide.write_bytes(b"          later")
        result = trace(self.root, "web", budget=8)
        self.assertEqual([s.loaded for s in result.sources], [0, 8])

    def test_scoped_directory_escape_is_an_input_error(self):
        for invalid in ["", "..", "../escape", "/absolute", "web/../../x",
                        "AGENTS.md", "web/missing", "C:/Windows", r"\\server\share"]:
            with self.subTest(path=invalid), self.assertRaises(ValueError):
                trace(self.root, invalid)

    def test_bad_budget_and_filename(self):
        for invalid in [-1, 2_000_001]:
            with self.assertRaises(ValueError):
                trace(self.root, budget=invalid)
        for invalid in ["../TEAM", "private/key.md", "..", ".", "", "C:foo", r"..\secret"]:
            with self.assertRaises(ValueError):
                trace(self.root, fallbacks=(invalid,))

    def test_inherited_loss_without_a_child_edit(self):
        before = trace(self.root, "web", budget=14)
        self.guide.write_bytes(b"more text")
        after = trace(self.root, "web", budget=14)
        self.assertEqual([c["path"] for c in compare(before, after) if c["loss"]],
                         ["web/AGENTS.md"])
        self.assertFalse(any(c["loss"] for c in compare(after, before)))

    def test_edit_fits_without_regression(self):
        before = trace(self.root)
        self.guide.write_bytes(b"x")
        self.assertFalse(compare(before, trace(self.root))[0]["loss"])

    def test_override_hides_old_source(self):
        before = trace(self.root)
        (self.root / "AGENTS.override.md").write_bytes(b"other")
        self.assertEqual([c["after"] for c in compare(before, trace(self.root)) if c["loss"]],
                         ["shadowed"])

    def test_file_disappears(self):
        before = trace(self.root, "web")
        self.child.unlink()
        self.assertTrue(compare(before, trace(self.root, "web"))[0]["loss"])

    def test_incomparable_results(self):
        with self.assertRaises(ValueError):
            compare(trace(self.root), trace(self.root, "web"))

    def test_symlink_does_not_fall_through(self):
        link = self.root / "AGENTS.override.md"
        try:
            link.symlink_to(self.guide)
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaises(ValueError):
            trace(self.root)

    def test_does_not_read_instruction_body_into_report(self):
        self.guide.write_bytes(b"EXAMPLE_PRIVATE_BODY")
        self.assertNotIn("EXAMPLE_PRIVATE_BODY", str(trace(self.root).report()))
