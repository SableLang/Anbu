"""tools/conformance/text/emoji_font.py and vertical_font.py, which make test
fonts. Nothing is downloaded."""

import contextlib
import importlib.util
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "tools" / "conformance" / "text"


def loaded(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestFonts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)

    def test_the_fonts_of_emoji_are_the_committed_ones_in_a_folder_it_makes(self):
        out = self.root / "a" / "b"
        done = subprocess.run([sys.executable, "-I", str(SCRIPTS / "emoji_font.py"), "--out", str(out)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)
        for name in ("AnbuTestEmoji.ttf", "AnbuTestSymbols.ttf"):
            self.assertEqual((out / name).read_bytes(), (ROOT / "tests" / "fonts" / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
