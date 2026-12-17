import tempfile
import unittest
from pathlib import Path
from preflight import scan

class ScanTests(unittest.TestCase):
    def test_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("[bad](file:///C:/docs.md) [missing](absent.md) [ok](README.md) [web](https://example.org)")
            codes = [f["code"] for f in scan(root)]
            self.assertEqual(codes.count("machine-link"), 1)
            self.assertEqual(codes.count("missing-link"), 1)

    def test_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text("[]")
            self.assertIn("invalid-manifest", [f["code"] for f in scan(root)])

    def test_outside(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("[outside](../outside.md)")
            self.assertIn("outside-root", [f["code"] for f in scan(root)])
