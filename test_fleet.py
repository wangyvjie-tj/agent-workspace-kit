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

    def test_public_only_first_run(self):
        # A fresh client can have a config root without a skills directory.
        rule, skills = self.b / "AGENTS.md", self.b / "new-skills"
        clients = {"demo": (rule, skills)}
        changes = api["plan"](clients)
        self.assertEqual(set(changes), {rule, skills / "find-skills/SKILL.md",
                                        skills / "agent-workspace-kit/SKILL.md"})
        self.assertFalse(skills.exists())
        api["apply"](changes, self.root / "backup")
        self.assertEqual(api["plan"](clients), {})
        self.assertIn("128", rule.read_text("utf8"))
        self.assertIn("128", (skills / "agent-workspace-kit/SKILL.md").read_text("utf8"))
        self.assertTrue(api["doctor"](clients)["demo"]["entry_skills"])

    def test_exclusion_hides_source_and_target(self):
        source = self.a / "skills"
        (self.s / "notes.txt").write_bytes(b"local")
        public = source / "shared"
        public.mkdir()
        (public / "SKILL.md").write_bytes(b"OK")
        skip = ["EXAMPLE"]
        changes = api["plan"](self.clients, source, skip)
        self.assertIn(self.b / "skills/shared/SKILL.md", changes)
        self.assertFalse(any("example" in p.parts for p in changes))
        api["apply"](changes, self.root / "backup")
        existing = self.b / "skills/example"
        existing.mkdir()
        (existing / "SKILL.md").write_bytes(b"local")
        for src in (source, None):
            report = api["doctor"](self.clients, src, skip)["demo"]
            self.assertEqual(report["missing"], [])
            self.assertNotIn("example", str(report))
        self.assertEqual(api["plan"](self.clients, source, skip), {})
        self.assertEqual((existing / "SKILL.md").read_bytes(), b"local")

    def test_exclude_only_source_skill(self):
        source = self.a / "skills"
        changes = api["plan"](self.clients, source, ["example"])
        self.assertEqual(changes, api["plan"](self.clients))
        report = api["doctor"](self.clients, source, ["example"])["demo"]
        self.assertIsNone(report["top_level_names"])

    def test_invalid_exclusions(self):
        for key in ("find-skills", "agent-workspace-kit", "", "../example", "*"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                api["plan"](self.clients, self.a / "skills", [key])

    def test_misspelled_exclusion_stops_sync(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            api["plan"](self.clients, self.a / "skills", ["exampel"])

    def test_empty_source_rejected_in_checks(self):
        with self.assertRaises(ValueError):
            api["doctor"](self.clients, self.b / "skills")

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
