import runpy
import tempfile
import unittest
from pathlib import Path

api = runpy.run_path(str(Path(__file__).with_name("agent-kit.py")))


class Fleet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a, self.b = [self.root / d for d in ("source", "target")]
        for d in (self.a, self.b):
            (d / "skills").mkdir(parents=True)
            (d / "AGENTS.md").write_bytes(b"local\r\n")
        self.s = self.a / "skills/example"
        self.s.mkdir()
        (self.s / "SKILL.md").write_bytes(b"example")
        self.clients = {"demo": (self.b / "AGENTS.md", self.b / "skills")}

    def plan(self):
        return api["plan"](self.clients, self.a / "skills")

    def test_sync(self):
        changes = self.plan()
        self.assertFalse((self.b / "skills/example").exists())
        backup = self.root / "backup"
        api["apply"](changes, backup)
        self.assertEqual(self.plan(), {})
        self.assertIn(b"local\r\n", (self.b / "AGENTS.md").read_bytes())
        self.assertEqual((self.b / "skills/example/SKILL.md").read_bytes(), b"example")
        self.assertTrue((backup / "manifest.json").is_file())

    def test_preserve_native(self):
        target = self.b / "skills/example"
        target.mkdir()
        (target / "SKILL.md").write_bytes(b"custom")
        self.assertNotIn(target / "SKILL.md", self.plan())

    def test_malformed(self):
        (self.b / "AGENTS.md").write_text(api["BEGIN"], encoding="utf8")
        with self.assertRaises(ValueError):
            self.plan()

    def test_skip_credentials(self):
        (self.s / ".env").touch()
        self.assertFalse(any(p.name == ".env" for p in self.plan()))

    def test_collision(self):
        changes = self.plan()
        (self.b / "AGENTS.md").write_bytes(b"new")
        with self.assertRaises(ValueError):
            api["apply"](changes, self.root / "backup")
        self.assertEqual((self.b / "AGENTS.md").read_bytes(), b"new")

    def test_migration(self):
        (self.a / "docs").mkdir()
        (self.a / "docs/a.md").write_bytes(b"copy")
        changes = api["migrate"](self.a, self.b, ["docs"])
        api["apply"](changes, self.root / "backup")
        self.assertEqual((self.b / "docs/a.md").read_bytes(), b"copy")
        with self.assertRaises(ValueError):
            api["migrate"](self.a, self.b, ["../file"])

    def test_discovery(self):
        self.assertIn("codex", api["discover"]({"CODEX_HOME": str(self.a)}, self.root, False))
