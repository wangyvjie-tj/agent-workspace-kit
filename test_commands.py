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

    def test_refresh_selected_only(self):
        api = runpy.run_path(str(Path(__file__).with_name("agent-kit.py")))
        main = api["main"]
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            root = Path(folder)
            src, dst = root / "from", root / "to"
            for d in (src, dst):
                (d / "skills/example").mkdir(parents=True)
                (d / "skills/example/SKILL.md").write_bytes(b"old")
            (src / "skills/example/SKILL.md").write_bytes(b"new")
            (src / "skills/example/helper.py").touch()
            (src / "AGENTS.md").write_bytes(
                b"source only\n<!-- local-docs:begin -->\nshared\n<!-- local-docs:end -->")
            rule = dst / "CLAUDE.md"
            rule.write_bytes(b"local\r\n")
            found = {name: {"rule": str(path), "skills": str(path.parent / "skills")}
                     for name, path in [("codex", src / "AGENTS.md"), ("claude", rule)]}

            def run(*args):
                argv = ["agent-kit.py", "refresh", "--source", "codex", "--targets", "claude",
                        "--skill", "example", "--block", "local-docs", *args]
                out = StringIO()
                with patch.dict(main.__globals__, discover=lambda: found), patch.object(sys, "argv", argv):
                    with redirect_stdout(out):
                        self.assertEqual(main(), 0)
                return out.getvalue()

            self.assertIn("Files 2 ", run())
            self.assertEqual(rule.read_bytes(), b"local\r\n")
            self.assertIn("Verified writes 2", run("--apply", "--backup", str(root / "backup")))
            self.assertEqual(api["verify_manifest"](root / "backup"), 2)
            self.assertTrue(rule.read_bytes().startswith(b"local\r\n"))
            self.assertIn(b"shared", rule.read_bytes())
            self.assertNotIn(b"source only", rule.read_bytes())
            self.assertEqual((dst / "skills/example/SKILL.md").read_bytes(), b"new")
            self.assertFalse((dst / "skills/example/helper.py").exists())
            self.assertFalse((dst / "skills/find-skills").exists())
            self.assertIn("Files 0 ", run())
            for key in ("unknown", "../example", ".system", "x/y"):
                with self.assertRaises(ValueError):
                    run("--skill", key)
            rule.write_bytes(b"<!-- local-docs:begin -->")
            with self.assertRaises(ValueError):
                run()

    def test_refresh_block_boundaries(self):
        block = runpy.run_path(str(Path(__file__).with_name("agent-kit.py")))["refresh_block"]
        src = b"<!-- notes:begin -->new<!-- notes:end -->"
        old = b"one\n<!-- notes:begin -->old<!-- notes:end -->\ntwo"
        self.assertEqual(block(src, old, "notes"), b"one\n" + src + b"\ntwo")
        for bad in (b"", src + src, b"<!-- notes:end --><!-- notes:begin -->"):
            with self.assertRaises(ValueError):
                block(bad, old, "notes")

    def test_refresh_rejects_nested_and_unbalanced_blocks(self):
        block = runpy.run_path(str(Path(__file__).with_name("agent-kit.py")))["refresh_block"]
        src = b"<!-- notes:begin -->new<!-- notes:end -->"
        other = b"<!-- other:begin -->keep<!-- other:end -->"
        self.assertEqual(block(src, other, "notes"), other + b"\n\n" + src + b"\n")
        for bad in (b"<!-- outer:begin -->" + src + b"<!-- outer:end -->",
                    b"<!-- outer:begin -->orphan", b"<!-- outer:end -->",
                    b"<!-- outer:begin --><!-- wrong:end -->"):
            with self.subTest(target=bad), self.assertRaises(ValueError):
                block(src, bad, "notes")
            with self.subTest(source=bad), self.assertRaises(ValueError):
                block(bad if src in bad else src + bad, b"", "notes")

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
