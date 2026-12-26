"""tools/check-type-files.py, run over small trees: some with a type that is
used from another file, some with only the look of one."""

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

public struct Home { }
@derive(Equatable) struct OnLine { }
struct InUrl { }
alias Pair = (Int, Int)
public struct Command { }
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

    # ---- Trees with none ---------------------------------------------------

    def test_the_same_name_for_something_else_is_no_use(self):
        self.assert_passes(
            {
                "src/M/Home.sb": """\
module M
struct Home { }
private struct Entry { }
struct Row { }
public struct Shown { }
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

    # ---- A root that is none -----------------------------------------------

    def test_a_root_with_no_sources_is_refused(self):
        done = self.check({"tests/ATests.sb": "module ATests\n"})
        self.assertEqual(done.returncode, 2)
        self.assertIn("has no src/ to check", done.stderr)


if __name__ == "__main__":
    unittest.main()
