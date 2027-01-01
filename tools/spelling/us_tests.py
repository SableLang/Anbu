#!/usr/bin/env python3
"""Tests of us.py, which CI runs with the other tools'. They come from Sable's
repository, as it does.

    python -I tools/spelling/us_tests.py
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("us", os.path.join(HERE, "us.py"))
us = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(us)


def in_us(text, path="lib/a.sb"):
    return us.respelled_text(path, text)


class USSpelling(unittest.TestCase):
    def test_a_word_is_found_in_a_name_and_keeps_its_case(self):
        for british, american in [
            ("recognisably, unrecognisably, analysably, analysability", "recognizably, unrecognizably, analyzably, analyzability"),
            ("manoeuvre, manoeuvres, manoeuvred, manoeuvring, manoeuvrable, manoeuvrer", "maneuver, maneuvers, maneuvered, maneuvering, maneuverable, maneuverer"),
            ("focussed, focusses, focussing, refocussed", "focused, focuses, focusing, refocused"),
            ("isCancelled", "isCanceled"), ("colour_count", "color_count"), ("SABLE_OPTIMISED", "SABLE_OPTIMIZED"), ("JpegColour", "JpegColor"),
            ("SIMDVectorised", "SIMDVectorized"), ("unspecialised", "unspecialized"), ("Initialisers", "Initializers"), ("greyLevel", "grayLevel"),
            ("Devirtualise.sb", "Devirtualize.sb"), ("millimetres", "millimeters"), ("fulfil", "fulfill"), ("misspelt", "misspelled"), ("5 per cent", "5 percent"), ("mitred, noughts, respelt, chequerboard", "mitered, zeros, respelled, checkerboard"),
            ("tunnelled, modelling, labeller", "tunneled, modeling, labeler"), ("centred on the centre", "centered on the center"), ("analysed", "analyzed"), ("colourise", "colorize"),
        ]:
            self.assertEqual(in_us(british), american)

    def test_a_word_that_is_right_stays(self):
        for word in ["precise", "raised", "exercise", "promise", "advertised", "otherwise", "likewise", "noise", "surprised", "madvise", "four", "hour", "contour",
                     "cancellation", "cancellable", "controlled", "installed", "called", "enrolled", "fulfilled", "analyses", "towards", "dialogue", "burnt sienna", "burntOrange",
                     "greyhound", "greyhounds", "exchequer", "exchequers", "focusscope", "focusstyle", "Greyhound", "EXCHEQUER", "focuss",
                     "sameTree", "unmetRequirement", "genres", "programmer", "programmed", "realIsEqual", "unitIsEven", "kerberos", "spelter", "discs", "emphasis"]:
            self.assertEqual(in_us(word), word)
        for word in """advertise advise appraise apprise arise bruise chastise chemise circumcise clockwise comprise compromise concise cruise demise
                       despise devise disguise elementwise enterprise excise exercise expertise franchise guise improvise incise liaise merchandise
                       noise paradise poise praise precise premise promise raise reprise revise supervise surmise surprise televise tortoise
                       treatise turquoise valise wise""".split():
            for form in [word, word + "d", word + "s", word[:-1] + "ing", word[:-1] + "able", word[:-1] + "er"]:
                self.assertEqual(in_us(form), form)

    def test_an_escape_s_letter_is_no_part_of_the_word(self):
        self.assertEqual(in_us(r'"\ncancelled\tcolours\nnormal"'), r'"\ncanceled\tcolors\nnormal"')
        self.assertEqual(in_us(r'"\nought to be"'), r'"\nought to be"')

    def test_analyses_is_a_verb_only_after_what_does_it(self):
        self.assertEqual(in_us("the server analyses the file"), "the server analyzes the file")
        self.assertEqual(in_us("the analyses the server keeps"), "the analyses the server keeps")
        for text in ["It analyses the file", "Which analyses the file", "it analyses this file", "the parser analyses the file",
                     "// the compiler\n// analyses the file", "/// it analyses\r\n    /// the file", "it\nanalyses your file"]:
            self.assertEqual(in_us(text), text.replace("analyses", "analyzes"))
        self.assertEqual(in_us("5 Per Cent"), "5 Percent")

    def test_what_is_from_outside_stays(self):
        for path, text in [
            (".github/workflows/ci.yml", "if: ${{ !cancelled() }}"), ("generators/AcssPropertyTable.sb", "green grey honeydew"),
            ("src/a.sb", 'panel { color: darkslategrey }'), ("src/Markup/ElementTypes.sb", "`Contextualises`"), ("src/a.sb", '"aria-labelledby" labelledby label#name'),
            ("src/Symbols/MaterialDesignIcons.tsv", "theater\ttheatre"), ("src/CommandLine/AnbuCommand.sb", '["--colour"]'),
            ("generators/tests/sheet-mistakes/inputs/ui/app.acss", "colour: blue"), ("tests/CommandLine/LanguageServerTests.sb", "colour: red"),
            ("tests/Testing/TestSelectionTests.sb", """"colour" 'colour'"""), ("tests/Charts/ChartTypesTests.sb", '<Series colour=\\"red'),
            ("tests/CurrentColorTests.sb", "currentcolour"), ("src/Markup/DescribingElement.sb", """colour=\\\"red 'colour' is not a property"""),
        ]:
            self.assertEqual(in_us(text, path), text)
        self.assertEqual(in_us("the job is cancelled", ".github/workflows/ci.yml"), "the job is canceled")
        self.assertEqual(in_us("labelledBy, a grey", "src/a.sb"), "labeledBy, a gray")
        self.assertEqual(in_us("a colour", "tests/Testing/TestSelectionTests.sb"), "a color")

    def test_each_exception_has_a_reason_and_compiles(self):
        for where, _, why in us.EXCEPTIONS:
            self.assertTrue(where and why)

    def test_doing_it_twice_changes_nothing_more(self):
        words = [form for stem in us.ISE for form in (stem + "ise", stem + "isation", stem + "isers")] + [s + "ysed" for s in us.YSE] + [*us.INSIDE, *us.WHOLE]
        once = in_us(" ".join(words))
        self.assertEqual(in_us(once), once)
        for british, american in zip(words, once.split(" ")):
            self.assertNotEqual(british, american)

    def test_bytes_that_are_no_text_and_line_endings_stay(self):
        for data in [b"colour\0", b"colour \xff", b""]:
            self.assertEqual(us.respelled_bytes("a", data), data)
        self.assertEqual(us.respelled_bytes("a", b"colour\r\ngrey\n"), b"color\r\ngray\n")

    @staticmethod
    def git(*arguments, where):
        settings = ["-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", *settings, *arguments], cwd=where, check=True, capture_output=True, encoding="utf-8").stdout

    @staticmethod
    def run_tool(name, *arguments, where):
        return subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(HERE, name), *arguments], cwd=where, capture_output=True, encoding="utf-8")

    def commit(self, where, message, **files):
        for name, text in files.items():
            with open(os.path.join(where, name), "w", encoding="utf-8", newline="") as file:
                file.write(text)
        self.git("add", "-A", where=where)
        self.git("commit", "-q", "-m", message, where=where)

    def test_a_repository_is_checked_respelled_and_renamed(self):
        with tempfile.TemporaryDirectory() as root:
            self.git("init", "-q", where=root)
            self.commit(root, "first", colour="grey\n", other="gray\n")
            checked = self.run_tool("us.py", "--check", where=root)
            self.assertEqual(checked.returncode, 1)
            self.assertEqual(checked.stdout, "colour:1: 'grey' is 'gray' in US spelling\ncolour: the file is 'color' in US spelling\n")
            self.assertEqual(self.run_tool("us.py", "--names", where=root).stdout, "colour\tcolor\n")
            self.assertEqual(self.run_tool("us.py", "--write", where=root).returncode, 0)
            self.assertEqual(self.git("ls-files", where=root), "color\nother\n")
            self.assertEqual(self.run_tool("us.py", "--check", where=root).returncode, 0)

    def test_a_path_is_no_pattern(self):
        with tempfile.TemporaryDirectory() as root:
            self.git("init", "-q", where=root)
            self.commit(root, "first", **{"[a].sb": "x", "a.sb": "colour"})
            checked = self.run_tool("us.py", "--check", "[a].sb", where=root)
            self.assertEqual((checked.returncode, checked.stdout, checked.stderr), (0, "", ""))

    def test_a_folder_left_empty_by_its_renames_is_gone(self):
        with tempfile.TemporaryDirectory() as root:
            self.git("init", "-q", where=root)
            for folder in ["colours/greys", "centres", "metres"]:
                os.makedirs(os.path.join(root, folder))
            self.commit(root, "first", **{"colours/greys/a.sb": "a", "colours/b.sb": "b", "centres/c.sb": "c", ".gitignore": "*.out\n"})
            for name in ["centres/kept.out", "metres/untracked.sb"]:
                with open(os.path.join(root, name), "w", encoding="utf-8") as file:
                    file.write("x")
            self.assertEqual(self.run_tool("us.py", "--write", where=root).returncode, 0)
            self.assertEqual(sorted(os.listdir(root)), [".git", ".gitignore", "centers", "centres", "colors", "meters"])
            self.assertEqual(os.listdir(os.path.join(root, "centres")), ["kept.out"])
            self.assertEqual(sorted(os.listdir(os.path.join(root, "colors"))), ["b.sb", "grays"])

    def test_a_link_has_its_name_respelled_and_what_it_goes_to_left(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            self.git("init", "-q", where=root)
            target = os.path.join(outside, "b")
            with open(target, "w", encoding="utf-8") as file:
                file.write("grey")
            try:
                os.symlink(target, os.path.join(root, "colour.sb"))
            except OSError:
                self.skipTest("no links may be made here")
            self.commit(root, "first")
            self.assertEqual(self.run_tool("us.py", "--check", where=root).stdout, "colour.sb: the file is 'color.sb' in US spelling\n")
            self.assertEqual(self.run_tool("us.py", "--write", where=root).returncode, 0)
            self.assertEqual(self.git("ls-files", where=root), "color.sb\n")
            with open(target, encoding="utf-8") as file:
                self.assertEqual(file.read(), "grey")

    def test_a_path_through_a_link_is_in_its_repository(self):
        with tempfile.TemporaryDirectory() as root:
            real = os.path.join(root, "r")
            os.mkdir(real)
            self.git("init", "-q", where=real)
            self.commit(real, "first", **{"a.sb": "grey"})
            link = os.path.join(root, "link")
            try:
                os.symlink(real, link, target_is_directory=True)
            except OSError:
                self.skipTest("no links may be made here")
            for path in [link, os.path.join(link, "a.sb")]:
                checked = self.run_tool("us.py", "--check", path, where=root)
                self.assertEqual((checked.returncode, checked.stdout), (1, "a.sb:1: 'grey' is 'gray' in US spelling\n"))

    def test_a_path_with_no_file_is_told(self):
        with tempfile.TemporaryDirectory() as root:
            self.git("init", "-q", where=root)
            self.commit(root, "first", **{"a.sb": "grey", ".gitignore": "ignored.sb\n"})
            with open(os.path.join(root, "ignored.sb"), "w", encoding="utf-8") as file:
                file.write("grey")
            for what in ["--check", "--write"]:
                done = self.run_tool("us.py", what, "b.sb", where=root)
                self.assertEqual((done.returncode, done.stdout, done.stderr), (2, "", "us.py: there is no file or folder b.sb\n"))
            done = self.run_tool("us.py", "--check", "ignored.sb", where=root)
            self.assertEqual((done.returncode, done.stderr), (0, "us.py: ignored.sb has no file that git tracks or does not ignore\n"))

    def test_the_paths_are_of_one_repository(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ["one", "two", "none"]:
                os.mkdir(os.path.join(root, name))
            for name in ["one", "two"]:
                self.git("init", "-q", where=os.path.join(root, name))
                self.commit(os.path.join(root, name), "first", a="grey")
            for paths, said in [
                (["nodir/b.sb"], "there is no file or folder nodir/b.sb"), (["none"], "none is in no repository"),
                (["one", "two/a"], "two/a is of another repository than one"),
            ]:
                done = self.run_tool("us.py", "--check", *paths, where=root)
                self.assertEqual((done.returncode, done.stdout, done.stderr), (2, "", f"us.py: {said}\n"))

    def test_two_files_never_become_one(self):
        with tempfile.TemporaryDirectory() as root:
            self.git("init", "-q", where=root)
            self.commit(root, "first", colour="a grey a", color="b", other="grey")
            done = self.run_tool("us.py", "--write", where=root)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("colour would become color, which there is already", done.stderr)
            self.assertEqual(self.git("status", "--short", where=root), "")


if __name__ == "__main__":
    unittest.main()
