import runpy
import tempfile
import unittest
from pathlib import Path

api = runpy.run_path(str(Path(__file__).with_name("agent-kit.py")))


class CredentialTests(unittest.TestCase):
    def test_binary_boundary(self):
        self.assertFalse(api["suspicious"](b"OTTOglyph-mask-" + b"a" * 2000))

    def test_offline_fixture(self):
        self.assertFalse(api["suspicious"](b'{"OPENAI_API_KEY": "offline-test-value"}'))

    def test_stop(self):
        self.assertTrue(api["suspicious"](b'sk-' + b"x" * 40))
        self.assertTrue(api["suspicious"](b'api_key="' + b"z" * 25 + b'"'))

    def test_linked_file(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            p = Path(tmp) / "x"
            p.touch()
            (p.parent / "alias").hardlink_to(p)
            with self.assertRaises(ValueError):
                api["safe"](p, True)
