"""The scripts of the repository are written for Python 3.9, which Apple's
command line tools give, whatever runs this test: this is their syntax. What
of its library they need is seen in CI, whose macOS job runs the other tests
with it too. tools/bench/report.py alone asks for a newer one, and says so."""

import ast
import io
import pathlib
import token
import tokenize
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
OLDEST = (3, 9)


def newer_f_strings(source):
    """The lines of f-strings that need Python 3.12: a backslash, a comment,
    the quote of any f-string around it, or a line break in one of a single
    quote mark, inside the braces. The text of an f-string is inside those of
    the ones around it. An older Python has no such tokens, and refuses them
    itself."""
    start, middle, end = (getattr(token, name, None) for name in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END"))
    if start is None:
        return []
    lines = []
    quotes = []
    for part in tokenize.generate_tokens(io.StringIO(source).readline):
        if part.type == end:
            quotes.pop()
            continue
        around = quotes[:-1] if part.type == middle else quotes
        if around and (
            part.type == token.COMMENT
            or "\\" in part.string
            or any(quote in part.string for quote in around)
            or ("\n" in part.string and any(len(quote) == 1 for quote in around))
        ):
            lines.append(part.start[0])
        if part.type == start:
            quotes.append(part.string.lstrip("rRfFbB"))
    return lines


class Versions(unittest.TestCase):
    def test_every_script_is_written_for_the_oldest(self):
        scripts = [path for folder in ("tools", "benches") for path in (ROOT / folder).rglob("*.py") if "data" not in path.parts]
        self.assertGreater(len(scripts), 20)
        for path in scripts:
            with self.subTest(str(path.relative_to(ROOT))):
                source = path.read_text(encoding="utf-8")
                ast.parse(source, feature_version=OLDEST)
                self.assertEqual(newer_f_strings(source), [])

    @unittest.skipUnless(hasattr(token, "FSTRING_START"), "this Python refuses them itself")
    def test_an_f_string_of_a_newer_python_is_found(self):
        self.assertEqual(newer_f_strings('a = 1\nf"{a.count(b\'\\n\'):,}"\n'), [2])
        self.assertEqual(newer_f_strings('f"{a["b"]}"\n'), [1])
        self.assertEqual(newer_f_strings('f"{a[\'b\']}\\n{f\'{a}\'}"\n'), [])
        self.assertEqual(newer_f_strings('a = {"b": 1}\nprint(f"{f\'{a["b"]}\'}")\n'), [2])
        self.assertEqual(newer_f_strings('a = 1\nprint(f"{f\'{a}\\n\'}")\n'), [2])
        self.assertEqual(newer_f_strings('a = 1\nprint(f"{\n  a\n}")\n'), [2, 3])
        self.assertEqual(newer_f_strings('f"""{\n  a  # b\n}"""\n'), [2])
        self.assertEqual(newer_f_strings('f"""{\n  a\n}"""\n'), [])


if __name__ == "__main__":
    unittest.main()
