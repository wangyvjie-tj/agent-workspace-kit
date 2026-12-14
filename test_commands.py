from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Commands(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", "-B",
                               str(Path(__file__).with_name("agent-kit.py")), *args],
                              capture_output=True, encoding="utf8")

    def test_migration_standalone(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            root = Path(folder)
            src, dst, backup = root / "from", root / "to", root / "backup"
            src.mkdir()
            (src / "note").write_bytes(b"demo")
            argv = ["migrate", str(src), str(dst), "--include", "note"]
            self.assertEqual(self.cli(*argv).returncode, 0)
            self.assertFalse(dst.exists())
            result = self.cli(*argv, "--apply", "--backup", str(backup))
            self.assertEqual(result.returncode, 0, result.stderr)
            checked = self.cli("verify", "--manifest-only", str(backup))
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertTrue((src / "note").exists())

    def test_protect_backup(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            root = Path(folder)
            src, dst = root / "from", root / "to"
            src.mkdir()
            (src / "note").write_bytes(b"demo")
            result = self.cli("migrate", str(src), str(dst), "--include", "note",
                              "--apply", "--backup", str(src / "backup"))
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(dst.exists())
