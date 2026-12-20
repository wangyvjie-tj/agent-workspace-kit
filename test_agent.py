import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import agent


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "稿件.txt"
        self.file.write_bytes(b"abc")

    def test_content_and_scope(self):
        start = agent.scan(self.root)
        self.file.write_bytes(b"def")
        (self.root / "out").mkdir()
        (self.root / "out/report").touch()
        (self.root / "outside").touch()
        changes = agent.compare(start, agent.scan(self.root), ["out"])
        self.assertEqual({x["path"] for x in changes if x["outside"]},
                         {"稿件.txt", "outside"})
        self.assertIn("modified", {x["change"] for x in changes})

    def test_deleted(self):
        start = agent.scan(self.root)
        self.file.unlink()
        self.assertEqual(agent.compare(start, agent.scan(self.root), ["."])[0]["change"], "deleted")

    def test_invalid_scope(self):
        for x in ("../bad", "/root", "C:/test", "", "a/../b", "*", "a//b"):
            with self.assertRaises(ValueError, msg=x):
                agent.scope(x)

    def run_cli(self, *args, stdin=""):
        return subprocess.run([sys.executable, "-I", "-B", str(Path(agent.__file__)),
                               str(self.root), *args], text=True, capture_output=True,
                              encoding="utf8", input=stdin)

    def test_check_private(self):
        (self.root / ".env").write_bytes(b"PRIVATE_EXAMPLE")
        result = self.run_cli("--json")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("PRIVATE_EXAMPLE", result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["sensitive"], 1)
        self.assertEqual(len(list(self.root.iterdir())), 2)

    def test_review_clean(self):
        result = self.run_cli("--review", "--allow", ".", "--json", stdin="\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["changes"], [])

    def test_no_confirmation(self):
        self.assertEqual(self.run_cli("--review", "--allow", ".").returncode, 2)

    def test_brief(self):
        result = self.run_cli("--brief", "--allow", "docs", "--allow", "src")
        self.assertEqual(result.returncode, 0)
        self.assertIn("docs", result.stdout)
        self.assertIn("128", result.stdout)
        self.assertIn("src", result.stdout)

    def test_hardlink(self):
        (self.root / "alias").hardlink_to(self.file)
        self.assertGreaterEqual(agent.scan(self.root)["skipped"], 2)

    def test_rules(self):
        (self.root / "CLAUDE.md").touch()
        (self.root / "AGENTS.md").touch()
        self.assertEqual(len(json.loads(self.run_cli("--json").stdout)["rules"]), 2)
