"""tools/conformance/generated/measure.py, with a small program in Chrome's
place that speaks the DevTools pipe."""

import contextlib
import importlib.util
import io
import os
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]

if os.name != "nt":
    SPEC = importlib.util.spec_from_file_location("generated_measure", ROOT / "tools" / "conformance" / "generated" / "measure.py")
    measure = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(measure)

# A page with one fixture, a list item and its marker.
CHROME = r"""#!%s -I
import json, os, sys, time

how = os.environ["HOW"]
if how == "ends":
    sys.exit("no display to draw on")
if how == "hangs":
    time.sleep(100)

SNAPSHOT = {
    "strings": ["data-id", "0", "marker", "1. "],
    "documents": [{
        "nodes": {"pseudoType": {"index": [1], "value": [2]}, "attributes": [[0, 1], []], "parentIndex": [-1, 0]},
        "layout": {"nodeIndex": [0, 1, 1], "text": [-1, -1, 3], "bounds": [[0, 0, 200, 40], [0, 0, 20, 40], [2, 0, 18, 40]]},
    }],
}

def value(expression):
    if expression == "navigator.userAgent":
        return "Made-up/1.0"
    if expression.startswith("FIXTURES"):
        return [["one", "li { }"]]
    return [[-1, "li", "", "a"]] if expression == "build(0)" else True

pending = b""
while True:
    while b"\0" not in pending:
        pending += os.read(3, 1 << 16) or sys.exit()
    one, pending = pending.split(b"\0", 1)
    asked = json.loads(one)
    method, given = asked["method"], asked["params"]
    answer = {"targetId": "t", "sessionId": "s"}
    if method == "Runtime.evaluate":
        answer = {"result": {"value": value(given["expression"])}}
        if how == "throws" and given["expression"] == "build(0)":
            answer = {"result": {}, "exceptionDetails": {"text": "Uncaught", "exception": {"description": "TypeError: content is not iterable"}}}
    elif method == "DOMSnapshot.captureSnapshot":
        answer = SNAPSHOT
    os.write(4, json.dumps({"id": asked["id"], "result": answer}).encode() + b"\0")
    if method == "Browser.close":
        break
"""


@unittest.skipIf(os.name == "nt", "the pipe is two descriptors a program is started with")
class GeneratedMeasure(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.chrome = pathlib.Path(folder.name) / "chrome"
        self.chrome.write_text(CHROME.replace("%s", sys.executable, 1))
        self.chrome.chmod(0o755)
        self.out = pathlib.Path(folder.name) / "out.tsv"

    def run_it(self, how, limit=60):
        """What the script ends with, none where it is well."""
        arguments = ["measure.py", "--chrome", str(self.chrome), "--out", str(self.out)]
        with mock.patch.dict(os.environ, {"HOW": how}), mock.patch.object(measure, "LIMIT", limit), mock.patch.object(sys, "argv", arguments), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                measure.main()
            except SystemExit as end:
                self.assertFalse(self.out.exists())
                return end.code
        return None

    def test_what_it_measured_is_written(self):
        self.assertIsNone(self.run_it("works"))
        lines = self.out.read_text(encoding="utf-8").splitlines()
        self.assertIn("Made-up/1.0", lines[1])
        self.assertEqual([line for line in lines if not line.startswith("#")], [
            "case\tone\tli { }", "node\t0\t-1\tli\t-\ta\t0,0,100,20", "box\t0\tmarker\t1. \t1,0,9,20",
        ])

    def test_a_chrome_that_ends_is_told_with_what_it_wrote(self):
        self.assertEqual(self.run_it("ends"), "Chrome closed its pipe, and ended with 1:\nno display to draw on")

    def test_a_chrome_that_never_answers_is_not_waited_for(self):
        began = time.monotonic()
        self.assertEqual(self.run_it("hangs", limit=1), "Chrome did not answer Target.createTarget in 1 seconds")
        self.assertLess(time.monotonic() - began, 50)

    def test_what_a_fixture_throws_is_told_with_its_name(self):
        self.assertEqual(self.run_it("throws"), "one: TypeError: content is not iterable")


if __name__ == "__main__":
    unittest.main()
