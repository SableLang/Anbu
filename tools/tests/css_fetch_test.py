"""tools/conformance/css/fetch.sh, run over a small repository of made-up
files in place of web-platform-tests: git's `url.<base>.insteadOf` points its
clone there, so nothing is downloaded.

    python3 -I -m unittest discover -s tools/tests -p '*_test.py'
"""

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "conformance" / "css" / "fetch.sh"
ADDRESS = "https://github.com/web-platform-tests/wpt.git"

# Every file the script names, with a case or two in each.
FILES = {
    "css/selectors/a.html": """\
test_valid_selector("a:one");
// test_valid_selector("commented");
test_valid_selector(":is(" + arg + ")");
test_invalid_selector("x" + y);
test_valid_selector("a[href='http://b']"); // test_valid_selector("after");
/* test_valid_selector("in-a-block-comment"); */
<!-- test_valid_selector("in-an-html-comment"); -->
/* it's "one
test_valid_selector("in-a-long-comment");
*/ <!--
test_valid_selector("in-another");
-->
test_valid_selector(/* the case */ "b/* c */d");
test_valid_value("color", "re" + "d");
test_valid_value("co" + "lor", "red");
test_valid_value("color", "blue", "rgb(0, 0, 255)");
""",
    "css/css-grid/parsing/grid-template-areas-valid.html": """\
test_valid_value("grid-template-areas", '"a"');
test_valid_value("grid-template-areas", x);
test_valid_value("grid-template-rows", x);
""",
    "css/css-grid/parsing/grid-template-areas-invalid.html": "test_invalid_value(\"grid-template-areas\", '\"a\" \".');\n",
    "css/css-grid/grid-definition/grid-support-grid-template-areas-001.html": """\
TestingUtils.testGridTemplateAreas("one", '"b"', '"b"');
TestingUtils.testGridTemplateAreas("two", y, '"b"');
""",
    "css/css-conditional/container-queries/at-container-parsing.html": "test_cq_rule_valid('(width)');\n/*\ntest_cq_rule_valid('(height)');\n*/\n",
    "css/css-cascade/at-scope-parsing.html": """\
test_valid("(.a)");
test_valid("(.b)" + x);
test_valid(y);
// test_valid("(.c)");
<!--
test_valid("(.d)");
-->
""",
    "css/css-cascade/scope-evaluation.html": "<title>no templates</title>\n",
    "css/css-properties-values-api/register-property-syntax-parsing.html": """\
assert_valid("<length>", "2px");
assert_valid("<length>", "1" + unit);
assert_valid("<len" + "gth>", "3px");
/*
assert_valid("<length>", "4px");
*/
""",
    "css/css-conditional/js/CSS-supports-L3.html": """\
assert_equals(CSS.supports("color", "red"), true);
// assert_equals(CSS.supports("color", "blue"), true);
/*
assert_equals(CSS.supports("color", "green"), true);
*/
""",
}


@unittest.skipIf(os.name == "nt", "the script is a shell script, run on Linux and macOS")
@unittest.skipIf(shutil.which("git") is None, "git is not installed")
class CssFetchTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        self.origin = self.root / "origin"
        self.out = self.root / "an out"
        self.environment = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.root),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "a",
            "GIT_AUTHOR_EMAIL": "a@example.com",
            "GIT_COMMITTER_NAME": "a",
            "GIT_COMMITTER_EMAIL": "a@example.com",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": f"url.{self.origin}.insteadOf",
            "GIT_CONFIG_VALUE_0": ADDRESS,
        }
        self.origin.mkdir()
        self.git("init", "--quiet")
        self.git("symbolic-ref", "HEAD", "refs/heads/master")
        self.git("config", "uploadpack.allowFilter", "true")
        self.git("config", "uploadpack.allowAnySHA1InWant", "true")
        for path, text in FILES.items():
            self.write(path, text.encode())
        self.first = self.commit()

    def git(self, *arguments):
        done = subprocess.run(["git", "-C", str(self.origin), *arguments], env=self.environment, check=True, capture_output=True, text=True)
        return done.stdout.strip()

    def write(self, path, content):
        file = self.origin / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "cases")
        return self.git("rev-parse", "HEAD")

    def fetch(self, *arguments, **environment):
        return subprocess.run(
            ["sh", str(SCRIPT), "--out", str(self.out), *arguments],
            env={**self.environment, **environment}, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )

    def fetched(self, *arguments, **environment):
        done = self.fetch(*arguments, **environment)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done

    def rows(self, name):
        text = (self.out / name).read_text(encoding="utf-8")
        return [line.split("\t")[:-1] for line in text.splitlines()]

    def revision(self):
        return (self.out / "REVISION").read_text().strip()

    # ---- What is a case ----------------------------------------------------

    def test_a_literal_joined_to_something_else_and_a_commented_call_are_no_cases(self):
        done = self.fetched()
        self.assertEqual(self.rows("selectors.tsv"), [["selector", "valid", "a:one"], ["selector", "valid", "a[href='http://b']"], ["selector", "valid", "b/* c */d"]])
        self.assertEqual(self.rows("container-queries.tsv"), [["cq_rule_valid", "(width)"]])
        self.assertEqual(self.rows("values.tsv"), [["value", "invalid", "grid-template-areas", '"a" ".'], ["value", "valid", "color", "blue"], ["value", "valid", "grid-template-areas", '"a"']])
        self.assertEqual(self.rows("scope-rules.tsv"), [["valid", "(.a)"]])
        self.assertEqual(self.rows("property-syntax.tsv"), [["valid", "<length>", "2px"]])
        self.assertEqual(self.rows("supports.tsv"), [["true", "declaration", "color: red"]])
        self.assertIn("selectors.tsv — 3 unique cases (3 read, 2 left out", done.stdout)
        self.assertIn("property-syntax.tsv left out 2 calls", done.stderr)

    def test_calls_left_out_of_the_areas_and_the_scopes_are_counted(self):
        done = self.fetched()
        self.assertEqual(len(self.rows("grid-areas.tsv")), 3)
        self.assertIn("grid-areas.tsv left out 2 calls", done.stderr)
        self.assertIn("scope-rules.tsv left out 2 calls", done.stderr)

    def test_a_byte_that_is_not_utf8_stops_nothing(self):
        self.write("css/css-syntax/latin1.html", b'<p>caf\xe9</p>\ntest_valid_selector("ok");\n')
        self.commit()
        self.fetched(LC_ALL="en_US.UTF-8")
        self.assertIn(["selector", "valid", "ok"], self.rows("selectors.tsv"))

    # ---- Where it writes ---------------------------------------------------

    def test_a_path_of_any_characters_is_taken_off_every_source(self):
        self.out = self.root / "o+5 (a|b) [c].*"
        self.fetched()
        self.check_sources()

    def test_a_path_from_the_working_directory_may_look_like_an_assignment(self):
        self.out = self.root / "o=5"
        done = subprocess.run(["sh", str(SCRIPT), "--out", "o=5"], cwd=self.root, env=self.environment, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.check_sources()

    def test_without_out_it_writes_beside_itself_and_not_where_it_is_run(self):
        script = self.root / "repo" / "tools" / "conformance" / "css" / "fetch.sh"
        script.parent.mkdir(parents=True)
        shutil.copy(SCRIPT, script)
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        done = subprocess.run(["sh", str(script)], cwd=elsewhere, env=self.environment, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.out = self.root / "repo" / "tools" / "conformance" / "data" / "css"
        self.check_sources()

    def check_sources(self):
        tables = sorted(self.out.glob("*.tsv"))
        self.assertGreater(len(tables), 5)
        for table in tables:
            for line in table.read_text(encoding="utf-8").splitlines():
                if not line.startswith("#"):
                    self.assertIn(line.split("\t")[-1], FILES, table.name)

    def test_an_option_with_no_value_or_an_empty_one_is_refused(self):
        for arguments in (["--out"], ["--out", ""], ["--revision"], ["--revision", ""]):
            done = self.fetch(*arguments)
            self.assertEqual((done.returncode, done.stdout), (2, ""))
            self.assertEqual(done.stderr, f"fetch.sh: {arguments[0]} needs {'a directory' if arguments[0] == '--out' else 'a commit'}\n")
            self.assertFalse(self.out.exists())

    # ---- The clone ---------------------------------------------------------

    def test_a_folder_it_did_not_make_is_left_as_it_is(self):
        theirs = self.out / "wpt"
        theirs.mkdir(parents=True)
        (theirs / "notes.txt").write_text("mine")
        for prepared in (lambda: None, lambda: subprocess.run(["git", "init", "--quiet", str(theirs)], env=self.environment, check=True)):
            prepared()
            done = self.fetch()
            self.assertEqual(done.returncode, 1)
            self.assertIn("was not made by this script", done.stderr)
            self.assertEqual((theirs / "notes.txt").read_text(), "mine")
            self.assertFalse((self.out / "REVISION").exists())

    def test_a_link_is_no_clone_of_its_own(self):
        kept = self.root / "kept"
        kept.mkdir()
        self.out.mkdir()
        (self.out / "wpt").symlink_to(kept)
        self.assertEqual(self.fetch().returncode, 1)
        self.assertTrue((self.out / "wpt").is_symlink())

    def test_its_own_clone_is_removed_unless_it_is_kept(self):
        self.fetched()
        self.assertFalse((self.out / "wpt").exists())
        self.fetched("--keep")
        self.assertTrue((self.out / "wpt").is_dir())
        self.fetched()
        self.assertTrue((self.out / "wpt").is_dir())

    def test_a_kept_clone_is_brought_to_the_tip(self):
        self.write("css/selectors/b.html", b'test_valid_selector("second");\n')
        second = self.commit()
        self.fetched("--keep", "--revision", self.first)
        self.assertEqual(self.revision(), self.first)
        self.fetched("--keep")
        self.assertEqual(self.revision(), second)
        self.write("css/selectors/c.html", b'test_valid_selector("third");\n')
        third = self.commit()
        self.fetched()
        self.assertEqual(self.revision(), third)
        self.assertIn(["selector", "valid", "third"], self.rows("selectors.tsv"))

    # ---- A run that fails --------------------------------------------------

    def test_a_run_that_fails_changes_no_file_and_removes_its_clone(self):
        self.fetched()
        before = {file.name: file.read_bytes() for file in self.out.iterdir()}
        self.write("css/selectors/b.html", b'test_valid_selector("second");\n')
        self.git("rm", "--quiet", "css/css-cascade/at-scope-parsing.html")
        self.commit()
        self.assertNotEqual(self.fetch().returncode, 0)
        self.assertEqual({file.name: file.read_bytes() for file in self.out.iterdir()}, before)

    def test_a_clone_that_could_not_be_made_is_not_left(self):
        tools = self.root / "bin"
        tools.mkdir()
        (tools / "git").write_text("#!/bin/sh\necho no developer tools >&2\nexit 1\n")
        (tools / "git").chmod(0o755)
        done = self.fetch(PATH=f"{tools}:{self.environment['PATH']}")
        self.assertEqual(done.returncode, 1)
        self.assertFalse((self.out / "wpt").exists())
        self.fetched()

    def test_help_says_what_becomes_of_the_clone(self):
        done = self.fetched("--help")
        self.assertIn("--keep", done.stdout)
        self.assertNotIn("set -eu", done.stdout)


if __name__ == "__main__":
    unittest.main()
