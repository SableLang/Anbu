"""What tools/conformance/tailwind/fetch.py reads of Tailwind's tests, and what
it says it did not: made-up tests, a few lines each."""

import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("tailwind_fetch", os.path.join(HERE, "..", "conformance", "tailwind", "fetch.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)

SNAPSHOT = '.toMatchInlineSnapshot(`\n"\n.flex {\n  display: flex;\n}\n"\n`)\n'


def read(text):
    """The cases and the rows of skipped.tsv, and the sheets by their id."""
    themes, cases, skipped = {}, [], []
    fetch.digest("a/x.test.ts", text, themes, cases, skipped)
    return cases, skipped, {number: sheet for sheet, number in themes.items()}


class Digest(unittest.TestCase):
    def one(self, text):
        cases, skipped, _ = read("test('a', async () => {\n" + text + "\n})\n")
        self.assertEqual(len(cases) + len(skipped), 1, (cases, skipped))
        return cases[0][4] if cases else skipped[0][1]

    def test_a_case_is_read_however_it_is_spaced(self):
        for before in ("await run(", "await  run(", "\n  // why\n  await run(", "/* why */ await run(", "await /* why */ run (", "await\n run("):
            self.assertEqual(self.one("expect(" + before + "['flex'])).toEqual('')"), "refused", before)
            self.assertEqual(self.one("expect(" + before + "['flex'], ),\n)" + SNAPSHOT), "rule", before)
        self.assertEqual(self.one("expect(await run(['flex']) /* why */)\n  // why\n  .toEqual('')"), "refused")

    def test_every_other_expect_is_a_row(self):
        for text, why in {
            "expect(await compileCss(css`@tailwind utilities;`, ['flex'])).toMatchInlineSnapshot(`\"\"`)": "something else",
            "expect(run(['flex'])).resolves.toEqual('')": "something else",
            "expect((await run(['flex'])).trim()).toEqual('')": "something else",
            "expect(out).toEqual('')": "something else",
            "expect(awaited).toEqual('')": "something else",
            "expect(await runner(['flex'])).toEqual('')": "something else",
            "expect(await run(['flex']).then(x => x)).toEqual('')": "does something with",
            "expect(await run(['flex']) + 'a').toEqual('')": "does something with",
            "expect(await run(['flex'])).not.toEqual('')": "a matcher",
            "expect(await run(['flex']))": "a matcher",
            "expect(await run(['flex'])).toBe('')": "toBe(...)",
            "expect(await run(['flex'].concat(more))).toEqual('')": "not an array literal",
        }.items():
            self.assertIn(why, self.one(text), text)

    def test_an_expect_in_a_string_or_comment_is_none(self):
        self.assertEqual(read("// expect(a).toBe(1)\nlet a = 'expect(b)'\n")[:2], ([], []))

    def sheets(self, text):
        cases, skipped, themes = read(text)
        return [themes[case[3]] for case in cases], [why for _, why in skipped], [case[1] for case in cases]

    def test_a_variable_has_its_last_value(self):
        call = "expect(await run(['flex'], input)).toEqual('')\n"
        first, second = "css`@theme { --x: 1; }`", "css`@theme { --x: 2; }`"
        one, two, unread = "@theme { --x: 1; }", "@theme { --x: 2; }", "the input sheet is not a css`...` literal without holes"
        for body, sheets, rows in (
            (f"let input = {first}\n{call}input = {second}\n{call}", [one, two], []),
            (f"let input: string = {first}\n{call}", [one], []),
            (f"let input = {first}\n// input = {second}\nlet a = input == b\n{call}", [one], []),
            (f"let input = {first}\ninput += {second}\n{call}", [], [unread]),
            (f"let input = {first}\ninput = other()\n{call}", [], [unread]),
            (f"let input = {first} + more\n{call}", [], [unread]),
            (f"let input = {first}\nlet a = {{ x: my.input }}\n{call}", [one], []),
        ):
            self.assertEqual(self.sheets("test('a', async () => {\n" + body + "})\n")[:2], (sheets, rows), body)

    def test_a_variable_is_its_own_tests(self):
        call = "expect(await run(['flex'], input)).toEqual('')\n})\n"
        before = "test('a', async () => {\nlet input = css`@theme { --x: 1; }`\n" + call
        for start in ("test('b'", "it('b'", "test.skip('b'", "test.each([['x', 'y)']])('b'", "test.each`\n a\n`('b'", "describe('b'", "  it . only('b'"):
            sheets, rows, _ = self.sheets(before + start + ", async () => {\n" + call)
            self.assertEqual((len(sheets), len(rows)), (1, 1), start)
            _, _, names = self.sheets(before + start + ", async () => {\nlet input = css`@theme { --x: 2; }`\n" + call)
            self.assertEqual(names, ["a", "b"], start)


class Run(unittest.TestCase):
    def test_a_damaged_file_is_downloaded_again_and_the_summary_counts_apart(self):
        text = b"""test('a', async () => {
  expect(await run(['flex'])).toEqual('')
  expect(out).toEqual('')
  expect(await run(['a', 'b'], css`@utility c { color: red; }`)).toEqual('')
})
"""
        sha = fetch.download.hashlib.sha256(text).hexdigest()
        with tempfile.TemporaryDirectory() as place:
            path = os.path.join(place, "source", "x.test.ts")
            os.mkdir(os.path.dirname(path))
            with open(path, "wb") as file:
                file.write(text[:20])
            said, printed = io.StringIO(), io.StringIO()
            with mock.patch.object(fetch, "FILES", [("src/x.test.ts", sha)]), mock.patch.object(fetch.download, "read", side_effect=[text]), \
                    mock.patch("sys.argv", ["fetch.py", "--out", place]), contextlib.redirect_stderr(said), contextlib.redirect_stdout(printed):
                fetch.main()
                fetch.main()
            self.assertEqual(said.getvalue().count(path + ": the cached copy is not what is pinned"), 1)
            self.assertIn("1 cases, 0 of them a rule and 1 refused; skipped: 1 calls and 2 candidates of others", printed.getvalue())
            with open(path, "rb") as file:
                self.assertEqual(file.read(), text)


if __name__ == "__main__":
    unittest.main()
