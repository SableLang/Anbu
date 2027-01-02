"""Where each conformance script writes with no `--out`: a place found from
the script's own, whatever folder it is run from."""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import made_up_vixen  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "tools" / "conformance"


class DefaultOutput(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve()
        self.elsewhere = self.root / "elsewhere"
        self.elsewhere.mkdir()

    def test_the_python_scripts_say_a_whole_path(self):
        for script, place in {
            "layout/fetch.py": SCRIPTS / "data" / "layout",
            "scales/fetch.py": SCRIPTS / "data" / "scales",
            "tailwind/fetch.py": SCRIPTS / "data" / "tailwind",
            "styling/properties.py": ROOT / "tests" / "Styling" / "CssProperties.txt",
        }.items():
            with self.subTest(script):
                done = subprocess.run(
                    [sys.executable, "-I", str(SCRIPTS / script), "--help"],
                    cwd=self.elsewhere, env={**os.environ, "COLUMNS": "1000"}, capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(f"default: {place}", done.stdout)

    def test_the_help_says_what_each_does_and_its_defaults(self):
        for script in sorted(SCRIPTS.glob("*/*.py")):
            with self.subTest(script.relative_to(SCRIPTS).as_posix()):
                done = subprocess.run(
                    [sys.executable, "-I", "-X", "utf8", str(script), "--help"],
                    cwd=self.elsewhere, env={**os.environ, "COLUMNS": "1000"}, capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(done.returncode, 0, done.stderr)
                description = done.stdout.split("\n\n")[1]
                self.assertRegex(description, r"^[A-Z].*[.)]$")
                for option, said in re.findall(r"^  (--\S+)((?:.*)(?:\n {3,}.*)*)", done.stdout, re.M):
                    self.assertRegex(said, r"(?:  |\n)\s*\S", f"{option} says what it is")
                    if option == "--out":
                        self.assertIn("default", said)

    @unittest.skipIf(os.name == "nt", "the scripts are shell scripts, run on Linux and macOS")
    @unittest.skipIf(shutil.which("git") is None, "git is not installed")
    def test_the_shell_scripts_write_beside_themselves(self):
        vixen, environment = made_up_vixen.make(self.root)
        for area in ("markup", "styling", "utilities"):
            with self.subTest(area):
                script = self.root / "repo" / "tools" / "conformance" / area / "collect.sh"
                shutil.copytree(SCRIPTS / area, script.parent)
                shutil.copy(SCRIPTS / "vixen.sh", script.parent.parent)
                done = subprocess.run(["sh", str(script), "--vixen", str(vixen)], cwd=self.elsewhere, env=environment, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(list(self.elsewhere.iterdir()), [])
                self.assertTrue((self.root / "repo" / "tools" / "conformance" / "data" / area).is_dir())


if __name__ == "__main__":
    unittest.main()
