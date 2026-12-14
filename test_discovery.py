import json
import runpy
import tempfile
import unittest
from pathlib import Path

api = runpy.run_path(str(Path(__file__).with_name("agent-kit.py")))


class Discovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_no_app_claim(self):
        (self.root / ".gemini").mkdir()
        found = api["discover"]({}, self.root, False)
        self.assertEqual(found["gemini"]["evidence"], ["config"])
        self.assertNotIn("rule", found["gemini"])

    def test_opencode(self):
        (self.root / ".opencode/skills").mkdir(parents=True)
        (self.root / "AGENTS.md").touch()
        cfg = self.root / "cfg"
        cfg.mkdir()
        data = {"instructions": [(self.root / "AGENTS.md").as_posix()],
                "skills": [(self.root / ".opencode/skills").as_posix()]}
        (cfg / "opencode.jsonc").write_text(json.dumps(data), encoding="utf8")
        self.assertEqual(api["paths"]("opencode", cfg)[0], self.root / "AGENTS.md")

    def test_changed_output(self):
        dest = self.root / "note"
        backup = self.root / "backup"
        api["apply"]({dest: (None, b"a")}, backup)
        self.assertEqual(api["verify_manifest"](backup), 1)
        dest.write_bytes(b"b")
        with self.assertRaises(ValueError):
            api["verify_manifest"](backup)

    def test_rules_keep_bom(self):
        source = b"\xef\xbb\xbflocal\r\n"
        result = api["managed"](source)
        self.assertTrue(result.startswith(source))
        self.assertEqual(api["managed"](result), result)
