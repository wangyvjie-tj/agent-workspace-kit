from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest


class Commands(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", "-B",
                               str(Path(__file__).with_name("agent-kit.py")), *args],
                              capture_output=True, encoding="utf8")

    def test_sync_then_verify_with_exclusion(self):
        main = runpy.run_path(str(Path(__file__).with_name("agent-kit.py")))["main"]
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            root = Path(folder)
            src, dst = root / "from", root / "to"
            dst.mkdir()
            for name in ("local-only", "shared"):
                (src / name).mkdir(parents=True)
                (src / name / "SKILL.md").write_bytes(b"example")
            found = {"claude": {"skills": str(src)},
                     "codex": {"rule": str(dst / "AGENTS.md"), "skills": str(dst / "skills"),
                               "evidence": ["config"]}}

            def run(action, *args):
                argv = ["agent-kit.py", action, "--targets", "codex", *args]
                out = StringIO()
                with patch.dict(main.__globals__, discover=lambda: found), patch.object(sys, "argv", argv):
                    with redirect_stdout(out):
                        self.assertEqual(main(), 0)
                self.assertNotIn("local-only", out.getvalue())
                return out.getvalue()

            self.assertIn("Files 3 ", run("sync"))
            self.assertFalse((dst / "skills").exists())
            opts = ["--source", "claude", "--exclude-skill", "local-only"]
            backup = str(root / "backup")
            run("sync", *opts, "--apply", "--backup", backup)
            self.assertFalse((dst / "skills/local-only").exists())
            self.assertTrue((dst / "skills/shared/SKILL.md").is_file())
            self.assertNotIn("local-only", (root / "backup/manifest.json").read_text("utf8"))
            run("doctor", *opts)
            run("verify", *opts, "--manifest", backup)
            self.assertIn("Files 0 ", run("sync", *opts))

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
