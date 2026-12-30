"""The files under tests/ that hold what Chrome measured or drew: each names
the Chrome."""

import pathlib
import re
import unittest

TESTS = pathlib.Path(__file__).resolve().parents[2] / "tests"

# Written before its script wrote its Chrome down, and not made again since:
# it goes from here when it is.
UNNAMED = {"PaintOrderCases.tsv"}


class ChromeReferences(unittest.TestCase):
    def test_each_names_the_chrome_that_made_it(self):
        found = [*TESTS.rglob("*ChromeCases.*"), TESTS / "FloatLinesCases.tsv", TESTS / "PaintOrderCases.tsv", TESTS / "golden" / "chrome" / "MEASURED.tsv"]
        self.assertGreaterEqual(len(found), 9)
        for path in found:
            with self.subTest(path.name), open(path, encoding="utf-8") as file:
                head = "".join(file.readline() for _ in range(5))
                named = re.search(r"Chrome[^\t\n]*?[ /]\d+\.\d+\.\d+\.\d+", head) is not None
                self.assertEqual(named, path.name not in UNNAMED)


if __name__ == "__main__":
    unittest.main()
