"""What tools/conformance/styling/properties.py makes of the W3C's answer:
made-up answers, and no network. A good answer is written whole; any other
ends the run with one line and leaves the old file as it was."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("styling_properties", os.path.join(HERE, "..", "conformance", "styling", "properties.py"))
properties = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(properties)

OLD = "# the old list\ncolor\n"
GOOD = [f"prop-{number}" for number in range(600)]


def listing(entries):
    return json.dumps(entries).encode("utf-8")


def answer(names):
    return listing([{"property": name, "url": "https://example.com/" + name} for name in names])


class StylingProperties(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = os.path.join(folder.name, "CssProperties.txt")
        with open(self.out, "w", encoding="utf-8", newline="\n") as file:
            file.write(OLD)

    def run_it(self, reply):
        asked = []

        def read(request, *_):
            asked.append(request)
            if isinstance(reply, Exception):
                raise reply
            return reply

        said = io.StringIO()
        with mock.patch.object(properties.download, "read", read), contextlib.redirect_stdout(said):
            status = properties.main(["--out", self.out])
        return status, said.getvalue(), asked

    def refused(self, reply):
        asked = []

        def read(request, *_):
            asked.append(request)
            if isinstance(reply, Exception):
                raise reply
            return reply

        said = io.StringIO()
        with mock.patch.object(properties.download, "read", read), contextlib.redirect_stdout(said):
            with self.assertRaises(SystemExit) as end:
                properties.main(["--out", self.out])
        message = str(end.exception)
        self.assertNotIn("\n", message)
        self.assertEqual(asked[0].full_url, properties.SOURCE)
        with open(self.out, encoding="utf-8") as file:
            self.assertEqual(file.read(), OLD)
        self.assertFalse(os.path.exists(self.out + ".part"))
        return message

    def test_a_good_answer_is_written_whole(self):
        entries = [{"property": name, "url": "https://example.com/"} for name in GOOD]
        entries += [{"property": "bad name"}, {"property": None}, {"property": 7}, {"url": "no-property"}]
        status, said, asked = self.run_it(listing(entries))
        self.assertEqual(status, 0)
        self.assertEqual(len(asked), 1)
        self.assertEqual(asked[0].full_url, properties.SOURCE)
        self.assertEqual(asked[0].get_header("User-agent"), properties.download.USER_AGENT)
        with open(self.out, encoding="utf-8") as file:
            lines = file.read().splitlines()
        self.assertEqual(lines[0], f"# Every CSS property, from {properties.SOURCE}")
        self.assertEqual(lines[1], "# (600 of them), by tools/conformance/styling/properties.py.")
        self.assertEqual(lines[2:], sorted(GOOD))
        self.assertEqual(said, f"wrote 600 property names from {properties.SOURCE} to {self.out}\n")

    def test_an_empty_list_leaves_the_old_file(self):
        message = self.refused(b"[]")
        self.assertIn(properties.SOURCE, message)
        self.assertIn("names 0 properties", message)

    def test_a_page_of_html_leaves_the_old_file(self):
        message = self.refused(b"<html><body>busy</body></html>")
        self.assertIn(properties.SOURCE, message)
        self.assertIn("not JSON", message)

    def test_a_dict_answer_is_not_a_list_of_properties(self):
        message = self.refused(b'{"error": "busy"}')
        self.assertIn("not a list of properties", message)

    def test_a_list_that_is_not_of_properties_is_refused(self):
        for reply in (b'["color", "display"]', b'[{"url": "https://example.com/"}]'):
            with self.subTest(reply):
                message = self.refused(reply)
                self.assertIn(properties.SOURCE, message)

    def test_a_short_list_is_refused(self):
        for count in (0, 100, 500):
            with self.subTest(count):
                message = self.refused(answer([f"short-{number}" for number in range(count)]))
                self.assertIn(f"names {count} properties, more than 500 were expected", message)

    def test_a_busy_server_ends_with_one_line(self):
        message = self.refused(urllib.error.HTTPError(properties.SOURCE, 503, "busy", {}, None))
        self.assertTrue(message.startswith(properties.SOURCE + ": "), message)
        self.assertIn("503", message)


if __name__ == "__main__":
    unittest.main()
