"""tools/check-type-files.py, run over small trees: some with a type that is
used from another file, some with only the look of one, and some with a public
type that lacks its test file or its example."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "check-type-files.py"


class CheckTypeFilesTest(unittest.TestCase):
    def check(self, files):
        with tempfile.TemporaryDirectory() as folder:
            for path, text in files.items():
                file = pathlib.Path(folder, path)
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text, encoding="utf-8")
            done = subprocess.run([sys.executable, "-I", str(SCRIPT), folder], capture_output=True, text=True, encoding="utf-8")
        return done

    def assert_used(self, files, *expected):
        """That it fails, with one line for each (home, name, first uses)."""
        done = self.check(files)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        lines = [f"{home}: '{name}' is used from {uses}; give it a file of its own, {name}.sb" for home, name, uses in expected]
        self.assertEqual(done.stdout.splitlines()[:-1], lines)

    def assert_passes(self, files):
        done = self.check(files)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))

    # ---- Trees with a use --------------------------------------------------

    def test_a_type_used_from_another_file_is_reported_with_the_first_line_of_each(self):
        self.assert_used(
            {
                "src/M/Home.sb": """\
module M

struct Home { }
@derive(Equatable) struct OnLine { }
struct InUrl { }
alias Pair = (Int, Int)
package struct Command { }
""",
                "src/M/Other.sb": """\
module M

struct Other {
    let a: OnLine
    let b: OnLine
    let u = ("http://x", InUrl())
    let p: Pair
}
""",
                "cli/main.sb": "module Main\n\nimport M\n\nlet x = Command()\n",
                "tests/M/HomeTests.sb": "module HomeTests\n\nimport M\n\nlet y = OnLine()\n",
            },
            ("src/M/Home.sb:4", "OnLine", "src/M/Other.sb:4, tests/M/HomeTests.sb:5"),
            ("src/M/Home.sb:5", "InUrl", "src/M/Other.sb:6"),
            ("src/M/Home.sb:6", "Pair", "src/M/Other.sb:7"),
            ("src/M/Home.sb:7", "Command", "cli/main.sb:5"),
        )

    def test_a_use_in_a_string_s_interpolation_after_a_range_and_by_its_module_s_name_is_one(self):
        self.assert_used(
            {
                "src/M/Home.sb": "module M.N\nstruct Home { }\nstruct A { }\nstruct B { }\nstruct C { }\n",
                "src/M/Other.sb": 'module M.N\nlet a = "(\\(f("x)", A.count))"\nlet b = 0..<B.count\nlet c = M.N.C()\n',
            },
            ("src/M/Home.sb:3", "A", "src/M/Other.sb:2"),
            ("src/M/Home.sb:4", "B", "src/M/Other.sb:3"),
            ("src/M/Home.sb:5", "C", "src/M/Other.sb:4"),
        )

    def test_a_use_through_a_list_or_another_name_of_the_module_is_one(self):
        home = {"src/M/Home.sb": "module M\nstruct Home { }\npackage struct Row { }\n"}
        for text, line in [
            ("import M.{ Row }\n\nlet x = Row()\n", 3), ("import M.{\n    Home,\n    Row as Line\n}\nlet x = Line()\n", 5),
            ("import M.{ * }\nlet x = Row()\n", 4), ("import M as N\nlet x = N.Row()\n", 4), ("import M.{ Home }\nlet x = M.Row()\n", 4),
            ("public import M\nlet x = Row()\n", 4),
        ]:
            self.assert_used({**home, "cli/a.sb": "module Main\n\n" + text}, ("src/M/Home.sb:3", "Row", f"cli/a.sb:{line}"))
        for text in ["import M.{ Home }\nstruct Row { }\n", "import M as N\nlet x = Row()\n", "import M as N\nlet x = O.Row()\n"]:
            self.assert_passes({**home, "cli/a.sb": "module Main\n\n" + text})

    # ---- Trees with none ---------------------------------------------------

    def test_the_same_name_for_something_else_is_no_use(self):
        self.assert_passes(
            {
                "src/M/Home.sb": """\
module M
struct Home { }
private struct Entry { }
struct Row { }
package struct Shown { }
struct Quoted { }
struct Noted { }
struct Letter { }
/*
struct Commented { }
*/
""",
                "src/M/Other.sb": """\
module M
private struct Entry { }
/* Noted /* Noted */ Noted */
// Noted
let text = "Quoted \\" Quoted"
let raw = #"" \\(Quoted) "#
let more = \"\"\"
    Quoted "Quoted"
    \"\"\"
let quote = '"' // Letter
let kind = Kind.Row
let other: Kind = .Row
""",
                "src/N/Kind.sb": """\
module N
enum Kind { Row, Shown }
private struct Entry { }
let commented = Commented()
""",
            }
        )

    def test_a_type_that_is_not_public_is_not_another_module_s_though_it_imports_it(self):
        home = "module M\nstruct Home { }\nstruct Row { }\n"
        self.assert_passes({"src/M/Home.sb": home, "src/N/Kind.sb": "module N\nimport M\nstruct Kind { let row: Row }\nstruct Row { }\n"})

    # ---- What a public type is to have ----------------------------------------

    EXAMPLE = "/// One.\n///\n/// ```sable\n/// assert(true)\n/// ```\n"
    TEST = "module ATests\n\n@test\nfn itIs() { }\n"

    def assert_lacks(self, files, *expected):
        done = self.check(files)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertEqual(done.stdout.splitlines()[:-1], list(expected))

    def test_a_type_with_its_test_file_and_an_example_passes(self):
        # A line of attributes and a plain comment may come between.
        declared = "@derive(Equatable,\n    Debug)\n// Why it is one.\npublic struct Row { }\n"
        self.assert_passes({"src/M/In/Row.sb": f"module M\n\n{self.EXAMPLE}{declared}", "tests/M/In/RowTests.sb": self.TEST})

    def test_a_type_with_neither_is_reported_for_each(self):
        self.assert_lacks(
            {"src/Row.sb": "module M\n\n/// One.\npublic final class Row { }\n"},
            "src/Row.sb:4: 'Row' has no tests: they go in tests/RowTests.sb",
            "src/Row.sb:4: 'Row' has no ```sable example in its doc comment",
        )

    def test_a_test_file_in_another_folder_or_with_no_test_is_none(self):
        lacks = "src/M/Row.sb:8: 'Row' has no tests: they go in tests/M/RowTests.sb"
        home = f"module M\n\n{self.EXAMPLE}public enum Row {{ }}\n"
        self.assert_lacks({"src/M/Row.sb": home, "tests/N/RowTests.sb": self.TEST}, lacks)
        self.assert_lacks({"src/M/Row.sb": home, "tests/M/RowTests.sb": "module RowTests\n// @test\nlet row = 1\n"}, lacks)

    def test_the_example_of_the_type_before_or_of_a_member_is_not_its_own(self):
        text = f"module M\n\n{self.EXAMPLE}struct Before {{ }}\n\npublic union Row {{\n    /// ```sable\n    /// ```\n    A\n}}\n"
        self.assert_lacks(
            {"src/Row.sb": text, "tests/RowTests.sb": self.TEST},
            "src/Row.sb:10: 'Row' has no ```sable example in its doc comment",
        )

    def test_a_protocol_needs_an_example_alone_and_what_is_not_public_or_an_alias_nothing(self):
        files = {"src/Row.sb": f"module M\n\n{self.EXAMPLE}public protocol Row {{ }}\n", "src/B.sb": "module M\npackage struct B { }\n", "src/C.sb": "module M\npublic alias C = Int\n"}
        self.assert_passes(files)
        self.assert_lacks({"src/Row.sb": "module M\npublic protocol Row { }\n"}, "src/Row.sb:2: 'Row' has no ```sable example in its doc comment")

    # ---- Its arguments ---------------------------------------------------------

    def test_help_says_what_it_does_and_what_it_does_not_know_is_refused(self):
        for arguments, status in [(["--help"], 0), (["--unknown"], 2), ([".", "other"], 2)]:
            done = subprocess.run([sys.executable, "-I", str(SCRIPT), *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, status)
            self.assertIn("usage:", done.stdout + done.stderr)
            self.assertEqual("Fails when a" in done.stdout, status == 0)

    # ---- A root that is none -----------------------------------------------

    def test_a_root_with_no_sources_is_refused(self):
        done = self.check({"tests/ATests.sb": "module ATests\n"})
        self.assertEqual(done.returncode, 2)
        self.assertIn("has no src/ to check", done.stderr)


if __name__ == "__main__":
    unittest.main()
