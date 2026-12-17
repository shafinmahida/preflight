"""Exercise the real command from a different working directory."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "preflight.py"
BEFORE = ROOT / "examples/before"
AFTER = ROOT / "examples/after"


class CommandLine(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)

    def invoke(self, *args, exit_code=0):
        result = subprocess.run(
            [sys.executable, "-E", "-s", "-B", str(ENTRY), *map(str, args)],
            cwd=self.cwd, text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, exit_code, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        if exit_code == 2:
            self.assertIn("error:", result.stderr)
        else:
            self.assertEqual(result.stderr, "")
        return result.stdout

    def test_example_loss_is_actionable(self):
        out = self.invoke(AFTER, "--explain", "api", "--budget", 128, "--compare", BEFORE,
                          exit_code=1)
        self.assertIn("LOSS  api/AGENTS.md", out)
        self.assertIn("cut at line 2", out)

    def test_example_json_has_no_instruction_text(self):
        out = self.invoke(AFTER, "--explain", "api", "--budget", 128, "--compare", BEFORE,
                          "--require", "api/AGENTS.md", "--json", exit_code=1)
        self.assertNotIn("production tokens", out)
        doc = json.loads(out)
        self.assertEqual(doc["remaining"], 0)
        self.assertEqual(doc["unmet"], ["api/AGENTS.md"])
        self.assertTrue(doc["failed"])
        losses = [item for item in doc["changes"] if item["loss"]]
        self.assertEqual(len(losses), 1)
        self.assertEqual(losses[0]["before_bytes"] - losses[0]["after_bytes"], 61)

    def test_recovered_by_shortening_parent(self):
        out = self.invoke(BEFORE, "--explain", "api", "--budget", 128, "--compare", AFTER,
                          "--require", "api/AGENTS.md", "--require", "./AGENTS.md",
                          "--strict", "--json")
        self.assertFalse(json.loads(out)["failed"])

    def test_partial_by_itself_is_informational(self):
        args = [AFTER, "--explain", "api", "--budget", 128]
        self.assertIn("truncated", self.invoke(*args))
        self.invoke(*args, "--strict", exit_code=1)

    def test_missing_requirement_and_absent_parent_are_findings(self):
        out = self.invoke("--explain=.", "--require=TEAM.md", "--require=api/AGENTS.md",
                          "--json", exit_code=1)
        self.assertEqual(json.loads(out)["unmet"], ["TEAM.md", "api/AGENTS.md"])

    def test_warnings_can_fail_ci(self):
        doc = json.loads(self.invoke("--json"))
        self.assertEqual(len(doc), 4)
        self.assertTrue(all(f["severity"] == "warning" for f in doc))
        self.invoke("--strict", exit_code=1)
        self.invoke("--explain", ".", "--strict", exit_code=1)

    def test_treat_input_as_data(self):
        (self.cwd / "README.md").write_bytes(b"[hi](ab\x1b[31m.md)")
        out = self.invoke(exit_code=1)
        self.assertNotIn("\x1b", out)
        self.assertIn("README.md:1:", out)

    def test_exclusion_only_applies_to_scan(self):
        (self.cwd / "note.md").write_bytes(b"[see](absent.md)")
        self.invoke("--exclude", "*.md")
        self.invoke("--explain", ".", "--exclude", "*.md", exit_code=2)

    def test_reject_invalid_combinations_and_paths(self):
        for args in [["missing"], ["--budget", 12], ["--compare", BEFORE],
                     ["--explain", ".", "--budget", -1], ["--explain", "../"],
                     ["--explain", ".", "--fallback", "../README.md"],
                     ["--explain", ".", "--require", "../a"],
                     [AFTER, "--explain", "api", "--compare", self.cwd]]:
            with self.subTest(args=args):
                self.invoke(*args, exit_code=2)

    def test_explicit_fallback(self):
        (self.cwd / "TEAM.md").write_bytes(b"placeholder")
        self.invoke("--explain", ".", "--fallback", "TEAM.md", "--require", "TEAM.md")

    def test_version(self):
        from preflight_repo import __version__
        self.assertEqual(self.invoke("--version").strip(), f"repo-preflight {__version__}")

    def test_finds_affected_directories_without_naming_them(self):
        result = json.loads(self.invoke(AFTER, "--all-scopes", "--compare", BEFORE,
                                        "--budget", 128, "--json", exit_code=1))
        self.assertEqual([r["directory"] for r in result["reports"] if r["failed"]], ["api"])
        self.assertTrue(result["failed"])

    def test_removal_in_a_surviving_directory_is_a_loss(self):
        (self.cwd / "api").mkdir()
        (self.cwd / "AGENTS.md").write_bytes(b"new root")
        result = json.loads(self.invoke("--all-scopes", "--compare", BEFORE,
                                        "--json", exit_code=1))
        self.assertEqual(result["removed_directories"], [])
        changes = result["reports"][1]["changes"]
        self.assertEqual([c["after"] for c in changes if c["loss"]], ["absent"])

    def test_deleted_directory_is_reported_separately(self):
        (self.cwd / "AGENTS.md").write_bytes(b"new root")
        result = json.loads(self.invoke("--all-scopes", "--compare", BEFORE, "--json"))
        self.assertEqual(result["removed_directories"], ["api"])
        self.assertFalse(result["failed"])

    def test_added_directories_ignored_dependencies_and_fallback(self):
        for name in ["web", "node_modules/pkg", "a/ui"]:
            folder = self.cwd / name
            folder.mkdir(parents=True)
            (folder / "TEAM.md").write_bytes(b"team rules")
        (self.cwd / "AGENTS.md").write_bytes(b"root rules")
        (self.cwd / "api").mkdir()
        (self.cwd / "api/AGENTS.md").write_bytes(b"api rules")
        result = json.loads(self.invoke("--all-scopes", "--fallback", "TEAM.md",
                                        "--compare", BEFORE, "--json"))
        self.assertEqual([r["directory"] for r in result["reports"]], [".", "a/ui", "api", "web"])

    def test_no_scopes_and_invalid_parameters(self):
        self.assertEqual(json.loads(self.invoke("--all-scopes", "--json"))["reports"], [])
        self.invoke("--all-scopes", "--strict", exit_code=1)
        for args in [["--require", "AGENTS.md"], ["--fallback", "../x"], ["--budget", -1],
                     ["--explain", "."]]:
            self.invoke("--all-scopes", *args, exit_code=2)
