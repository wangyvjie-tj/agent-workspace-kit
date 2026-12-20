import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Start(unittest.TestCase):
    def test_local_catalog(self):
        folder = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            root = Path(tmp)
            for name in ("review", "draw"):
                skill = root / ".agents" / "skills" / name
                skill.mkdir(parents=True)
                (skill / "SKILL.md").write_text("DO_NOT_ECHO", encoding="utf8")
            (root / "tests").mkdir()
            (root / "tests" / "test_math.py").touch()
            (root / "README.md").touch()
            (root / "AGENTS.override.md").touch()
            result = subprocess.run([sys.executable, "-I", "-B", str(folder / "agent.py"),
                                     str(root), "--start", "--json"], capture_output=True,
                                    encoding="utf8")
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["skills"], [".agents/skills/draw", ".agents/skills/review"])
            self.assertEqual(data["test_candidates"], 1)
            self.assertIn("README.md", data["evidence"])
            self.assertIn("AGENTS.override.md", data["rules"])
            self.assertIn("128", data["prompt"])
            self.assertNotIn("DO_NOT_ECHO", result.stdout)
            self.assertEqual(data["metadata"], data["files"])

    def test_no_skills(self):
        folder = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            result = subprocess.run([sys.executable, "-I", "-B", str(folder / "agent.py"),
                                     tmp, "--start"], capture_output=True, encoding="utf8")
            self.assertEqual(result.returncode, 0)
            self.assertIn("find-skills", result.stdout)
            self.assertIn("未发现", result.stdout)
