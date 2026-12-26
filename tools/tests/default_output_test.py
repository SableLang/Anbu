"""Where each conformance script writes with no `--out`: a place found from
the script's own, whatever folder it is run from."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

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

    @unittest.skipIf(os.name == "nt", "the scripts are shell scripts, run on Linux and macOS")
    @unittest.skipIf(shutil.which("git") is None, "git is not installed")
    def test_the_shell_scripts_write_beside_themselves(self):
        # A checkout with the files they ask for, and a `dotnet` that builds
        # nothing and says it did: a run that fails leaves no folder.
        vixen = self.root / "vixen"
        for path in (
            "Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt", "Core/Vixen.Ui/Vixen.Ui.csproj",
            "Core/Vixen.Ui.Styling.Utilities/Vixen.Ui.Styling.Utilities.csproj",
            "Editor/Vixen.Editor.Ui/Theming/vixen.ui.vcss", "Editor/Vixen.Editor.Ui/A.csproj", "Editor/Vixen.Editor.Ui/a.vxml",
        ):
            (vixen / path).parent.mkdir(parents=True, exist_ok=True)
            (vixen / path).write_text("Vixen.Editor.Ui.Styling.targets\n")
        tools = self.root / "bin"
        tools.mkdir()
        (tools / "dotnet").write_text("#!/bin/sh\nexit 0\n")
        (tools / "dotnet").chmod(0o755)
        environment = {
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.root), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@example.com", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@example.com",
        }
        for arguments in (["init", "--quiet"], ["add", "--all"], ["commit", "--quiet", "--message", "files"]):
            subprocess.run(["git", "-C", str(vixen), *arguments], env=environment, check=True)
        for area in ("markup", "styling", "utilities"):
            with self.subTest(area):
                script = self.root / "repo" / "tools" / "conformance" / area / "collect.sh"
                shutil.copytree(SCRIPTS / area, script.parent)
                shutil.copy(SCRIPTS / "vixen.sh", script.parent.parent)
                subprocess.run(["sh", str(script), "--vixen", str(vixen)], cwd=self.elsewhere, env=environment, capture_output=True)
                self.assertEqual(list(self.elsewhere.iterdir()), [])
                self.assertTrue((self.root / "repo" / "tools" / "conformance" / "data" / area).is_dir())


if __name__ == "__main__":
    unittest.main()
