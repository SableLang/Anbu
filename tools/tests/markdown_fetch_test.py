"""What tools/conformance/markdown/fetch.py says of a run of the tests. No
network, and no toolchain: what `sable test` answers is made up."""

import contextlib
import hashlib
import importlib.util
import io
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("markdown_fetch", os.path.join(HERE, "..", "conformance", "markdown", "fetch.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)

LINE = "test MarkdownConformanceTests.commonMarkExample(%s) ... %s\n"
AGREES = "every example agrees"


def run(output, status):
    """What a run gives back and prints, where the tests answer this."""
    said = io.StringIO()
    done = subprocess.CompletedProcess([], status, stdout=output, stderr="")
    with mock.patch.object(fetch.subprocess, "run", lambda *_, **__: done), contextlib.redirect_stdout(said):
        return fetch.run(), said.getvalue()


class Run(unittest.TestCase):
    def test_all_agree(self):
        status, said = run(LINE % (1, "ok (1.00 ms)") + LINE % (2, "ok"), 0)
        self.assertEqual(status, 0)
        self.assertIn(AGREES + " (2)", said)

    def test_the_failed_ones_are_listed(self):
        status, said = run(LINE % (10, "FAILED") + LINE % (9, "FAILED (1.00 ms)") + LINE % (1, "ok") + "test result: FAILED. 1 passed\n", 1)
        self.assertEqual((status, said), (1, "test result: FAILED. 1 passed\nfailing: 9 10\n"))

    def test_a_failure_with_no_example_shows_the_output(self):
        for output in ("error[S0001]: something does not compile\n", LINE % (1, "ok") + "test MarkdownConformanceTests.everyDifferenceIsAnExample ... FAILED\n"):
            status, said = run(output, 3)
            self.assertEqual(status, 3)
            self.assertTrue(said.startswith(output), said)
            self.assertNotIn(AGREES, said)

    def test_skipped_examples_are_said(self):
        for output in (LINE % ("(no cases: run the script)", "skipped: no cases"), LINE % (1, "ok") + LINE % (2, "skipped: why"), "0 tests\n"):
            status, said = run(output, 0)
            self.assertEqual(status, 1)
            self.assertIn("were skipped", said)
            self.assertNotIn(AGREES, said)

    def test_a_toolchain_that_is_not_there_is_named(self):
        with mock.patch.dict(os.environ, {"SABLE": os.path.join(HERE, "no-such-sable")}), self.assertRaises(SystemExit) as end:
            fetch.run()
        self.assertIn("no-such-sable", str(end.exception))


class Main(unittest.TestCase):
    def main(self, *arguments):
        with mock.patch.object(fetch.sys, "argv", ["fetch.py", *arguments]):
            fetch.main()

    def test_a_run_with_another_place_is_refused_before_anything_is_fetched(self):
        said = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(fetch.download, "read", side_effect=AssertionError), \
                contextlib.redirect_stderr(said), self.assertRaises(SystemExit) as end:
            self.main("--run", "--out", folder)
        self.assertEqual(end.exception.code, 2)
        self.assertIn("no other place", said.getvalue())

    def test_the_examples_are_escaped(self):
        data = b'[{"example": 1, "section": "Tabs", "markdown": "\\\\ta\\\\n", "html": "<p>\\\\\\\\</p>"}]'.replace(b"\\\\", b"\\")
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(fetch.download, "read", lambda *_: data), \
                mock.patch.object(fetch, "SHA256", hashlib.sha256(data).hexdigest()), contextlib.redirect_stdout(io.StringIO()):
            self.main("--out", folder)
            self.assertEqual((pathlib.Path(folder) / "cases.tsv").read_text(), "1\tTabs\t\\ta\\n\t<p>\\\\</p>\n")


if __name__ == "__main__":
    unittest.main()
