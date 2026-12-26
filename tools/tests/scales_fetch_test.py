"""What tools/conformance/scales/fetch.py reads of d3's tests: each assertion
is a case or a row of skipped.tsv."""

import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("scales_fetch", os.path.join(HERE, "..", "conformance", "scales", "fetch.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)

UNREAD = "a shape the script does not read"


def read(text):
    cases, skipped = [], []
    fetch.digest("d3/x-test.js", text, cases, skipped)
    return cases, skipped


class Digest(unittest.TestCase):
    def test_each_assertion_is_in_one_of_the_two(self):
        lines = {
            'import assert from "assert";': None,
            'assert.deepStrictEqual(ticks(0, 1, 2), [0, 0.5, 1]);': "ticks",
            'assert.strictEqual(tickStep(0, 1, -1), -1);': "step",
            'assert.strictEqual(tickIncrement(0, 1, 2), -2);': "increment",
            'assert.deepStrictEqual(scaleLinear().domain([0, 0.96]).nice().domain(), [0, 1]);': "nice",
            'assert.deepStrictEqual(scaleLog().domain([1, 10]).ticks(2), [1, 10]);': "logticks",
            'assert.deepStrictEqual(ticks(0, 1, 2.5), [0]);': "whole number",
            'assert.deepStrictEqual(ticks(0, 1, Math.PI), [0]);': "not a number",
            'assert.deepStrictEqual(scaleLinear().domain([a, 1]).nice(2).domain(), [0, 1]);': "not a number",
            'assert.deepStrictEqual(ticks(0, 1, 2), [0, 1].reverse());': UNREAD,
            'assert.strictEqual(tickStep(0, 1, 2), Math.sqrt(2));': UNREAD,
            'assert.deepStrictEqual(scaleLinear().domain([0, 0.96]).nice(2.5).domain(), [0, 1]);': UNREAD,
            'assert.deepStrictEqual(s.domain([1, 10]).ticks(2), [1, 10]);': UNREAD,
            'assert(isNaN(s(1)));': UNREAD,
            'assertInDelta(x(1), 2);': UNREAD,
            '  // assert.deepStrictEqual(ticks(0, 1, 2), [0, 1]);': None,
        }
        cases, skipped = read("\n".join(lines))
        self.assertEqual(len(cases) + len(skipped), sum(1 for what in lines.values() if what))
        found = {case[1]: case[0] for case in cases} | dict(skipped)
        for number, what in enumerate(lines.values(), 1):
            self.assertIn(what or "", found.get(f"x-test.js:{number}", ""), number)
            self.assertEqual(what is None, f"x-test.js:{number}" not in found)

    def test_an_interval_is_a_row(self):
        cases, skipped = read('''
it("a", () => {
  const x = scaleUtc().domain([utc(2011, 0, 1), utc(2011, 0, 2)]);
  assert.deepStrictEqual(x.ticks(utcHour), [
    utc(2011, 0, 1)
  ]);
  assert.deepStrictEqual(x.ticks(utcMinute.every(10)), [
    utc(2011, 0, 1)
  ]);
  assert.deepStrictEqual(x.ticks(1), [
    utc(2011, 0, 1)
  ]);
});
''')
        self.assertEqual([case[:2] for case in cases], [("utcticks", "x-test.js:10")])
        self.assertEqual(skipped, [("x-test.js:4", "ticks(utcHour): an interval, not a count"), ("x-test.js:7", UNREAD)])


if __name__ == "__main__":
    unittest.main()
