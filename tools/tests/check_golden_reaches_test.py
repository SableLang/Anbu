"""tools/check-golden-reaches.py, run over small trees."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "check-golden-reaches.py"

MANIFEST = """\
let manifest = Package {
    tests: TestSelection {
        reaches: [
            // TestReach { code: ["tests/golden/draw/"], tests: ["tests/LateTests.sb"] },
            TestReach { code: ["tests/fonts/"] },
            TestReach {
                code: ["tests/golden/draw/", "tests/Draw.tsv"],
                tests: ["tests/ATests.sb", "tests/BTests.sb"],
            },
            TestReach { code: ["tests/golden/charts/"], tests: ["tests/ATests.sb"] },
        ],
    },
}
"""


class CheckGoldenReachesTest(unittest.TestCase):
    def check(self, tests, manifest=MANIFEST):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for golden in ("draw/paths", "draw/deep/one", "charts/bar-hover", "previews/card"):
                file = root / "tests" / "golden" / f"{golden}.png"
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"")
            for name, text in tests.items():
                (root / "tests" / name).write_text(text, encoding="utf-8")
            if manifest is not None:
                (root / "package.sb").write_text(manifest, encoding="utf-8")
            return subprocess.run([sys.executable, "-I", str(SCRIPT), folder], capture_output=True, text=True, encoding="utf-8")

    def test_a_test_whose_folders_all_name_it_passes(self):
        done = self.check({"ATests.sb": 'ui.expectImage("charts/\\(name)")\nGoldenImage("draw/paths")\n'})
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_a_test_no_reach_of_the_folder_names_is_reported_once_with_its_line(self):
        done = self.check({
            "BTests.sb": '@test(arguments: ["charts/bar-hover"])\nfn drawn(_ name: String) { ui.expectImage(name) }\nlet again = "charts/bar-hover"\n',
            "LateTests.sb": '\nGoldenImage("draw/paths")\n',
        })
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout.splitlines(), [
            "tests/BTests.sb:1: compares a golden of tests/golden/charts/, and no reach of that folder in package.sb names the file",
            "tests/LateTests.sb:2: compares a golden of tests/golden/draw/, and no reach of that folder in package.sb names the file",
        ])

    def test_a_string_that_begins_no_golden_s_name_is_passed_over(self):
        done = self.check({"CTests.sb": 'GoldenImage("fresh", directory: made)\nlet kind = "draw/plain"\n', "DTests.sb": 'let path = "draw/paths"\n'})
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_a_name_in_a_comment_is_none(self):
        self.assertEqual(self.check({"CTests.sb": '// Unlike "draw/paths", nothing here is a golden.\n/* "charts/bar-hover" */\nGoldenImage("fresh", directory: made)\n'}).stdout, "")
        manifest = MANIFEST.replace('"tests/ATests.sb", "tests/BTests.sb"]', '"tests/ATests.sb", // no longer ["tests/BTests.sb"]\n/* } */ "tests/CTests.sb"]')
        done = self.check({"BTests.sb": '// It is one.\nGoldenImage("draw/paths")\n', "CTests.sb": 'GoldenImage("draw/paths")\n'}, manifest)
        self.assertEqual(done.stdout.splitlines(), ["tests/BTests.sb:2: compares a golden of tests/golden/draw/, and no reach of that folder in package.sb names the file"])

    def test_a_reach_s_patterns_are_matched_as_sable_matches_them(self):
        test = '"tests/ATests.sb"'
        for code, tests, passes in [
            ("tests/golden/draw/", "", True), ("tests/golden/draw/", '"tests/"', True), ("tests/golden/draw/", '"tests/*Tests.sb"', True),
            ("tests/golden/draw/", '"*Tests.sb"', True), ("tests/golden/draw/", '"tests/[!B]{Tests,Cases}.sb"', True), ("tests/golden/draw/", '"tests/[B-Z]Tests.sb"', False),
            ("tests/golden/draw", test, True), ("/tests/golden/draw/", test, True), ("tests/golden/draw/paths.png", test, True), ("tests/golden/draw/p*.png", test, True),
            ("tests/**/paths.png", test, True), ("**/paths.png", test, True), ("paths.png", test, True), ("golden", test, True),
            ("tests/golden/*.png", test, False), ("tests/golden/draw/p?.png", test, False), ("tests/golden/draw/deep/", test, False), ("golden/draw/", test, False),
        ]:
            with self.subTest(code=code, tests=tests):
                done = self.check({"ATests.sb": 'GoldenImage("draw/paths")\n'}, f'let p = [TestReach {{ code: ["{code}"], tests: [{tests}] }}]\n')
                self.assertEqual(done.returncode, 0 if passes else 1, done.stdout + done.stderr)

    def test_a_golden_in_a_folder_of_a_folder_is_asked_for_by_its_own(self):
        deep = {"ATests.sb": 'GoldenImage("draw/deep/one")\n'}
        self.assertEqual(self.check(deep, 'let p = TestReach { code: ["tests/golden/draw/deep/"], tests: ["tests/ATests.sb"] }').stdout, "")
        done = self.check(deep, 'let p = TestReach { code: ["tests/golden/draw/*.png"], tests: ["tests/ATests.sb"] }')
        self.assertIn("tests/ATests.sb:1: compares a golden of tests/golden/draw/deep/,", done.stdout)

    def test_a_preview_s_comparison_names_its_folder_alone_or_none(self):
        done = self.check({"CTests.sb": 'drawing.verify(goldens: "draw")\n', "DTests.sb": "let board = PreviewBoard()\nexpect(board.draw()[0].failure() == none)\n", "ETests.sb": "form.verify()\n"})
        self.assertEqual([line.partition(", and")[0] for line in done.stdout.splitlines()], [
            "tests/CTests.sb:1: compares a golden of tests/golden/draw/",
            "tests/DTests.sb:2: compares a golden of tests/golden/previews/",
        ])

    def test_help_says_what_it_does_and_what_it_does_not_know_is_refused(self):
        for arguments, status in [(["--help"], 0), (["--unknown"], 2), ([".", "other"], 2)]:
            done = subprocess.run([sys.executable, "-I", str(SCRIPT), *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, status)
            self.assertIn("usage:", done.stdout + done.stderr)
            self.assertEqual("Fails when a" in done.stdout, status == 0)

    def test_a_folder_with_no_manifest_is_refused(self):
        self.assertEqual(self.check({}, manifest=None).returncode, 2)


if __name__ == "__main__":
    unittest.main()
