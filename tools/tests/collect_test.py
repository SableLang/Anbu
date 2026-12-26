"""styling/collect.sh and utilities/collect.sh, which build a Vixen checkout,
over a made-up one."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import made_up_vixen  # noqa: E402

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "conformance"
WRITTEN = {
    "styling": ["CombinatorPairs.txt", "INDEX", "MANIFEST", "REVISION", "UNMATCHED", "sheets"],
    "utilities": ["CANDIDATES", "FILES", "REVISION", "RULES", "SAFELIST", "SURFACE", "THEME.acss", "sources"],
}


@unittest.skipIf(os.name == "nt", "the scripts are shell scripts, run on Linux and macOS")
@unittest.skipIf(shutil.which("git") is None, "git is not installed")
class Collect(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve()
        self.vixen, self.environment = made_up_vixen.make(self.root)
        self.out = self.root / "data" / "out"

    def collect(self, area, vixen="vixen", **environment):
        """Runs a script from the folder above the checkout."""
        return subprocess.run(
            ["sh", str(SCRIPTS / area / "collect.sh"), "--vixen", str(vixen), "--out", "data/out"],
            cwd=self.root, env={**self.environment, **environment}, capture_output=True, text=True, encoding="utf-8",
        )

    def test_a_relative_checkout_is_collected(self):
        for area, names in WRITTEN.items():
            with self.subTest(area):
                shutil.rmtree(self.out, ignore_errors=True)
                done = self.collect(area)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(sorted(path.name for path in self.out.iterdir()), names)
                self.assertEqual(list(self.out.parent.iterdir()), [self.out])

    def test_a_run_that_fails_leaves_what_was_there(self):
        self.out.mkdir(parents=True)
        (self.out / "INDEX").write_text("old\n")
        # A PATH of the tools the scripts need and no `dotnet`.
        bare = self.root / "bare"
        bare.mkdir()
        for tool in ("sh", "git", "dirname", "basename", "grep", "sed"):
            (bare / tool).symlink_to(shutil.which(tool))
        for environment, said in (
            ({"PATH": str(bare)}, "dotnet is not installed"),
            ({"MADE_UP_SDK": "10.0.100"}, "no .NET 11 SDK"),
            ({"MADE_UP_FAILURE": "1"}, ""),
        ):
            for area in WRITTEN:
                with self.subTest(area, **environment):
                    done = self.collect(area, **environment)
                    self.assertNotEqual(done.returncode, 0)
                    self.assertIn(said, done.stderr)
                    self.assertEqual([path.read_text() for path in self.out.iterdir()], ["old\n"])
                    self.assertEqual(list(self.out.parent.iterdir()), [self.out])

    def test_the_help_names_what_is_written(self):
        done = subprocess.run(["sh", str(SCRIPTS / "utilities" / "collect.sh"), "--help"], capture_output=True, text=True, encoding="utf-8")
        for name in WRITTEN["utilities"]:
            self.assertRegex(done.stdout, rf"(?m)^  {name}\b")


if __name__ == "__main__":
    unittest.main()
