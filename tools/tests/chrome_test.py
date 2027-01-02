"""tools/conformance/chrome.py and the scripts that ask Chrome through it,
with a small script in Chrome's place: it fetches the page and the fonts and
pictures the page names, as Chrome does, says nothing of those it did not
get, and ends with 0."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parents[1]
FAKE = """#!%s -I
import re, sys, urllib.error, urllib.request

def get(url):
    try:
        return urllib.request.urlopen(url, timeout=30).read()
    except urllib.error.HTTPError as error:
        return error.read()

if "--version" in sys.argv:
    print("Made-up Chrome 12.0.34.5 ")
    sys.exit()
url = sys.argv[-1]
page = get(url)
get(url.split("/tools/")[0] + "/favicon.ico")
for name in re.findall(rb'url\\("?([./\\w-]*/fonts/[\\w.-]+)"?\\)', page):
    get(url.split("/tools/")[0] + "/" + name.decode().replace("../", ""))
for argument in sys.argv:
    if argument.startswith("--screenshot="):
        with open(argument.split("=", 1)[1], "wb") as picture:
            picture.write(url.split("/painting/")[1].encode() + b" " + page)
if "--dump-dom" in sys.argv:
    print('<pre id="out"># measured\\na\\tb</pre>')
"""
# Each script, with the page it opens and a font of it.
MEASURING = {
    "painting/decorations.py": ("painting/decorations.html", "TestMono.ttf"),
    "painting/vertical-text.py": ("painting/vertical-text.html", "SableTestVert.otf"),
    "inline/measure.py": ("inline/measure.html", "TestMono.ttf"),
    "floats/measure.py": ("floats/float-lines.html", "TestMono.ttf"),
}


@unittest.skipIf(os.name == "nt", "the script in Chrome's place is started by its first line")
class ChromeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve()
        self.conformance = self.root / "tools" / "conformance"
        shutil.copytree(TOOLS / "conformance", self.conformance, ignore=shutil.ignore_patterns("data", "__pycache__"))
        self.fonts = self.root / "tests" / "fonts"
        self.fonts.mkdir(parents=True)
        for name in ("TestMono.ttf", "SableTestSans.ttf", "SableTestVert.otf", "KufiTestArabic.ttf"):
            (self.fonts / name).write_bytes(b"a font")
        self.browser = self.root / "chrome"
        self.browser.write_text(FAKE % sys.executable)
        self.browser.chmod(0o755)
        self.golden = self.root / "tests" / "golden" / "chrome"

    def run_script(self, script, *arguments):
        return subprocess.run(
            [sys.executable, "-I", str(self.conformance / script), *arguments],
            env={**os.environ, "CHROME": str(self.browser)}, capture_output=True, text=True, encoding="utf-8",
        )

    def measured(self):
        return [line.split("\t") for line in (self.golden / "MEASURED.tsv").read_text().splitlines() if not line.startswith("#")]

    def test_each_scene_is_drawn_and_its_chrome_written(self):
        done = self.run_script("painting/scenes.py")
        self.assertEqual(done.returncode, 0, done.stderr)
        rows = self.measured()
        self.assertEqual({row[0] + ".png" for row in rows}, {path.name for path in self.golden.glob("*.png")})
        self.assertEqual({row[2] for row in rows}, {"Made-up Chrome 12.0.34.5"})
        for name, page, _ in rows:
            self.assertTrue((self.golden / (name + ".png")).read_bytes().startswith(page.encode() + b" <!doctype html>"), name)
        # The pictures that are committed are the table's.
        committed = TOOLS.parent / "tests" / "golden" / "chrome"
        self.assertEqual({row[0] + ".png" for row in rows}, {path.name for path in committed.glob("*.png")})

    def test_one_scene_is_drawn_and_the_others_kept(self):
        self.golden.mkdir(parents=True)
        (self.golden / "MEASURED.tsv").write_text("# a\nfilters\tfilters.html\tan older one\noutlines\toutlines.html\tan older one\n")
        self.assertEqual(self.run_script("painting/scenes.py", "outlines").returncode, 0)
        self.assertEqual([row[2] for row in self.measured()], ["an older one", "Made-up Chrome 12.0.34.5"])
        self.assertEqual([path.name for path in self.golden.glob("*.png")], ["outlines.png"])
        self.assertIn("no scene is called outline", self.run_script("painting/scenes.py", "outline").stderr)

    def refused(self, done, name):
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn(name + " (404)", done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def test_a_page_or_font_that_is_not_there_leaves_the_old_pictures(self):
        self.golden.mkdir(parents=True)
        (self.golden / "stacking.png").write_text("the old one")
        page = self.conformance / "painting" / "stacking.html"
        kept = page.read_bytes()
        page.unlink()
        self.refused(self.run_script("painting/scenes.py"), "/tools/conformance/painting/stacking.html")
        self.assertEqual([path.name for path in self.golden.iterdir()], ["stacking.png"])
        self.assertEqual((self.golden / "stacking.png").read_text(), "the old one")
        page.write_bytes(kept)
        (self.fonts / "TestMono.ttf").unlink()
        self.refused(self.run_script("painting/scenes.py"), "/tests/fonts/TestMono.ttf")
        self.assertEqual([path.name for path in self.golden.iterdir()], ["stacking.png"])

    def test_a_measurement_is_not_written_without_its_page_or_font(self):
        out = self.root / "out.tsv"
        out.write_text("the old one")
        for script, (page, font) in MEASURING.items():
            for missing in (self.conformance / page, self.fonts / font):
                with self.subTest(script, missing=missing.name):
                    kept = missing.read_bytes()
                    missing.unlink()
                    self.refused(self.run_script(script, "--out", str(out)), missing.name)
                    missing.write_bytes(kept)
                    self.assertEqual(out.read_text(), "the old one")

    def test_a_chrome_that_is_named_and_not_there_is_not_replaced(self):
        out = self.root / "out.tsv"
        out.write_text("the old one")
        folder = self.root / "Chrome.app"
        folder.mkdir()
        for script in MEASURING:
            for named in ("/no/such/chrome", str(folder)):
                with self.subTest(script, named=named):
                    done = self.run_script(script, "--chrome", named, "--out", str(out))
                    self.assertEqual(done.returncode, 1, done.stdout)
                    self.assertIn("--chrome names no program that can be run: " + named, done.stderr)
                    self.assertEqual(out.read_text(), "the old one")
        working, self.browser = self.browser, self.root / "gone"
        done = self.run_script("floats/measure.py", "--out", str(out))
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("CHROME names no program that can be run: " + str(self.browser), done.stderr)
        self.assertEqual(out.read_text(), "the old one")
        # The one given is asked, whatever CHROME names.
        done = self.run_script("floats/measure.py", "--chrome", str(working), "--out", str(out))
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_what_goes_wrong_in_a_page_is_told(self):
        for page in ("inline/measure.html", "inline/vertical.html", "floats/float-lines.html"):
            text = (self.conformance / page).read_text(encoding="utf-8")
            self.assertIn('.catch(e => { document.getElementById("out").textContent = "failed: " + measuring + ": " + e; });', text, page)
            self.assertRegex(text, r"of FIXTURES\) \{\n +measuring = name;\n", page)
        self.browser.write_text((FAKE % sys.executable).replace("# measured\\na\\tb", "failed: one: TypeError: x"))
        for script in ("inline/measure.py", "floats/measure.py"):
            done = self.run_script(script, "--out", str(self.root / "out.tsv"))
            self.assertEqual(done.returncode, 1)
            self.assertIn("the page printed no measurements: failed: one: TypeError: x", done.stderr)
            self.assertFalse((self.root / "out.tsv").exists())

    def test_a_chrome_that_says_no_version_is_refused(self):
        self.browser.write_text("#!/bin/sh\necho hello\n")
        done = self.run_script("painting/scenes.py")
        self.assertEqual(done.returncode, 1)
        self.assertIn("--version said no version: hello", done.stderr)


if __name__ == "__main__":
    unittest.main()
