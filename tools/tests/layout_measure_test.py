"""tools/conformance/layout/measure.py, with a small script in Chrome's
place that prints what it was asked to open, or fails."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parents[1]


@unittest.skipIf(os.name == "nt", "the script in Chrome's place is a shell script")
class LayoutMeasureTest(unittest.TestCase):
    def run_in(self, folder, chrome):
        """The script, copied under the folder, with the text as its Chrome."""
        with tempfile.TemporaryDirectory() as made:
            root = pathlib.Path(made).resolve() / folder
            shutil.copytree(TOOLS / "conformance" / "layout", root / "tools" / "conformance" / "layout")
            shutil.copy(TOOLS / "conformance" / "chrome.py", root / "tools" / "conformance")
            browser = root / "chrome"
            browser.write_text("#!/bin/sh\n" + chrome)
            browser.chmod(0o755)
            done = subprocess.run(
                [sys.executable, "-I", str(root / "tools" / "conformance" / "layout" / "measure.py"), "--chrome", str(browser), "--out", str(root / "out.json")],
                capture_output=True, text=True, encoding="utf-8",
            )
            return done, root

    def test_the_page_is_opened_by_its_address_whatever_its_folder_is_called(self):
        done, root = self.run_in("a#b c%20?", 'for last; do :; done\necho "opened $last"\n')
        page = root / "tools" / "conformance" / "layout" / "chrome.html"
        self.assertIn("a%23b%20c%2520%3F", page.as_uri())
        self.assertEqual(done.stderr.strip(), "the page printed no measurements: opened " + page.as_uri())

    def test_what_chrome_says_of_its_failure_is_said(self):
        done, _ = self.run_in("plain", "echo 'no such display' >&2\nexit 3\n")
        self.assertEqual(done.returncode, 1)
        self.assertIn("chrome ended with 3:\nno such display", done.stderr)
        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
