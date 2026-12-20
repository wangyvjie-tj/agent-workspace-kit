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

    def test_codex_override(self):
        home = self.root / "custom"
        home.mkdir()
        normal, override = home / "AGENTS.md", home / "AGENTS.override.md"
        normal.write_bytes(b"keep")
        for value, expected in [(b"  ", normal), (b"local", override)]:
            override.write_bytes(value)
            found = api["discover"]({"CODEX_HOME": str(home)}, self.root, False)
            self.assertEqual(Path(found["codex"]["rule"]), expected)
        self.assertEqual(api["paths"]("kimi", home)[0], normal)
        changes = api["plan"]({"codex": (override, home / "skills")})
        self.assertNotIn(normal, changes)
        self.assertTrue(changes[override][1].startswith(b"local"))

    def test_linked_override_refused(self):
        src = self.root / "note"
        src.write_bytes(b"outside")
        (self.root / "AGENTS.override.md").hardlink_to(src)
        with self.assertRaises(ValueError):
            api["paths"]("codex", self.root)

    def test_copilot_in_custom_vscode_install(self):
        folder = self.root / "custom editor/bin"
        (folder / "copilot-shim").mkdir(parents=True)
        shim = folder / "copilot-shim/copilot.exe"
        shim.touch()
        self.assertTrue(api["copilot_ide"]({}, str(folder / "code.cmd")))
        self.assertFalse(api["copilot_ide"]({}, None))
        self.assertFalse(api["copilot_ide"]({}, "relative/code.cmd"))

    def test_zcode_is_discovery_only(self):
        default = self.root / ".zcode"
        default.mkdir()
        for env, expected in [({}, default), ({"ZCODE_HOME": str(self.root)}, self.root)]:
            found = api["discover"](env, self.root, False)
            self.assertEqual(found["zcode"], {"evidence": ["config"], "config": str(expected)})
        self.assertNotIn("zcode", api["SUPPORTED"])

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
