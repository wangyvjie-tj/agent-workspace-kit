import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import kit


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "测试 空间"

    def test_preview(self):
        kit.setup(self.root, False)
        self.assertFalse(self.root.exists())

    def test_repeat_and_audit(self):
        kit.setup(self.root, True)
        self.assertTrue(kit.audit(self.root))
        rules = self.root / "AGENTS.md"
        self.assertIn("128", rules.read_text(encoding="utf8"))
        rules.write_text("custom", encoding="utf8")
        kit.setup(self.root, True)
        self.assertEqual(rules.read_text(encoding="utf8"), "custom")
        (self.root / "outputs").rmdir()
        self.assertFalse(kit.audit(self.root))

    def test_bad_paths(self):
        for s in ["C:\\bad", "D:\\", "relative", r"D:\a\..\b",
                  r"\\host\share\bad", r"D:\temp:stream", r"D:\bad."]:
            with self.subTest(s=s), self.assertRaises(ValueError):
                kit.validate(Path(s))

    def test_existing_data(self):
        self.root.mkdir()
        (self.root / "original").touch()
        with self.assertRaises(ValueError):
            kit.setup(self.root, True)
        self.assertFalse((self.root / "projects").exists())

    def test_junction(self):
        kit.setup(self.root, True)
        link = self.root / "outputs"
        link.rmdir()
        subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(link),
                        str(self.root / "projects")], check=True)
        try:
            with self.assertRaises(ValueError):
                kit.audit(self.root)
        finally:
            link.rmdir()

    def test_launch(self):
        kit.setup(self.root, True)
        exe = self.root / "Kimi Code.exe"
        exe.touch()
        with patch("kit.subprocess.Popen") as start:
            kit.launch(self.root, exe)
            args, kw = start.call_args
            self.assertEqual(kw["env"]["KIMI_CODE_HOME"], str(self.root / ".kimi-code"))
            self.assertIn("--user-data-dir=" + str(self.root / "runtime/profile"), args[0])
            self.assertEqual(kw["cwd"], self.root / "projects")


if __name__ == "__main__":
    unittest.main()
