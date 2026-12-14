"""End-to-end exercise with a real process and an isolated temporary project."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Flow(unittest.TestCase):
    def test_report_and_exit_code(self):
        folder = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            root = Path(tmp)
            (root / "out").mkdir()
            (root / "original").write_bytes(b"one")
            cmd = [sys.executable, "-I", "-B", str(folder / "agent.py"),
                   tmp, "--review", "--allow", "out", "--json"]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, encoding="utf8") as proc:
                self.assertIn("Enter", proc.stderr.readline())
                (root / "out" / "report.md").touch()
                (root / "original").write_bytes(b"two")
                stdout, err = proc.communicate("\n", timeout=10)
                self.assertEqual(proc.returncode, 1, err)
                report = json.loads(stdout)
                self.assertEqual(report["outside"], 1)
                self.assertEqual(len(report["changes"]), 2)
                self.assertNotIn("two", stdout)

    def test_ignore_and_link(self):
        import agent
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / ".git" / "config").touch()
            target = root / "data"
            target.mkdir()
            link = root / "alias"
            if sys.platform == "win32":
                subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(link), str(target)],
                               check=True, stdout=subprocess.DEVNULL)
            else:
                link.symlink_to(target, target_is_directory=True)
            try:
                state = agent.scan(root)
                self.assertEqual(state["ignored"], 1)
                self.assertEqual(state["skipped"], 1)
                self.assertEqual(state["files"], {})
            finally:
                if sys.platform == "win32":
                    link.rmdir()
                else:
                    link.unlink()
